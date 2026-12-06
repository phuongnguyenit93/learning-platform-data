# Wrapper Caching and Identity Guarantee Limits

## 1. Context and objectives

Since Java 5, **autoboxing** allows the compiler to convert a primitive value to an object of its wrapper class in appropriate contexts; **unboxing** performs the reverse direction. For example, `int` has wrapper class `Integer`, `long` has `Long`, and `boolean` has `Boolean`. These mechanisms still appear frequently in modern Java, especially when working with `List<Integer>`, `Map<Long, String>`, and APIs using reference types.

Some wrapper classes **reuse objects representing commonly used values**. This mechanism, often called *wrapper cache*, helps reduce the number of objects that need to be created. However, two variables referencing **the same object** is not synonymous with merely holding **the same value**.

After this lesson, learners can:

- Distinguish identity comparison using `==` from value comparison using `equals()`.
- Identify the limits guaranteed by the Java Language Specification (JLS) and by the `valueOf()` API contract.
- Recognize comparisons whose results depend on caching or inadvertently perform unboxing.
- Write code with wrapper classes that is semantically accurate, null-safe, and suited to modern Java.

## 2. Object identity differs from value

Consider two `Integer` variables:

```java
Integer first = Integer.valueOf(42);
Integer second = Integer.valueOf(42);

System.out.println(first.equals(second)); // true: cùng giá trị 42
System.out.println(first == second);      // true: valueOf(42) dùng đối tượng được cache
```

When **both operands are `Integer` references**, the `==` operator checks whether they refer to the same object. Conversely, `Integer.equals(Object)` checks the integer value and requires the other object to also be an `Integer`. The cache mechanism explains why `first == second` in the example above is `true`; it **does not turn `==` into a general value comparison**.

With primitives, `==` has a different meaning:

```java
int a = 1000;
int b = 1000;
System.out.println(a == b); // true: so sánh hai giá trị int
```

An overarching principle: **business values use `equals()` or primitive comparison; reference identity is only used when genuinely needing to distinguish objects**.

## 3. Which values are shared?

Two layers of guarantees must be distinguished:

1. **JLS §5.1.7 – boxing conversion:** per the current Java specification, when a boxed value is the result of a **constant expression** of type `boolean`, `byte`, `char`, `short`, `int`, or `long`, values within the specified ranges below must produce boxing results with the same identity (`==`). This is a language-level guarantee for the stated case, not a promise that every value is cached.
2. **Java API – `valueOf(...)`:** several wrapper classes also explicitly specify the cache range of their factory method. This guarantee applies even when the argument is a value computed at runtime, provided it lies within the range published by the API.

| Wrapper class | Commonly shared range guaranteed with `valueOf` | What to understand |
| --- | --- | --- |
| `Boolean` | `true`, `false` | `Boolean.valueOf(boolean)` uses representative values for the two states. |
| `Byte` | Entire `byte` range: `-128` to `127` | No `byte` value falls outside this range. |
| `Short` | `-128` to `127` | Values outside this range may additionally be cached, but must not be assumed. |
| `Integer` | `-128` to `127` | This is the range promised by the `Integer.valueOf(int)` API. |
| `Long` | `-128` to `127` | Similar guarantee for `Long.valueOf(long)`. |
| `Character` | `'\u0000'` to `'\u007F'` (`0` to `127`) | Outside this range there is no sharing guarantee. |
| `Float`, `Double` | No equivalent identity caching range promised | Do not infer identity from two floating-point values being equal. |

> **Important limit:** the ranges `-128..127` and `0..127` are **minimum guaranteed ranges**, not the maximum limit of every JVM. An implementation may cache additional values. Experimental results on your machine do not constitute a guarantee applicable to another JVM.

### 3.1. Boxing a constant expression

```java
Integer p = 127;
Integer q = 127;
System.out.println(p == q); // true

Long longP = 127L;
Long longQ = 127L;
System.out.println(longP == longQ); // true

Character charP = 'A';
Character charQ = 'A';
System.out.println(charP == charQ); // true

Integer outsideP = 128;
Integer outsideQ = 128;
System.out.println(outsideP == outsideQ); // Không được bảo đảm true/false
```

The first three pairs fall within the guaranteed range for boxing constant expressions under the current JLS. For the `128` pair specifically, do not hardcode a comment saying `false`: a JVM may or may not share the object. That is what makes writing `Integer x = 128; Integer y = 128; x == y` a poor test for application logic.

### 3.2. Values computed at runtime

```java
int runtimeNumber = Integer.parseInt("127");

Integer x = Integer.valueOf(runtimeNumber);
Integer y = Integer.valueOf(runtimeNumber);
System.out.println(x == y); // true: hợp đồng Integer.valueOf(127)

int largerNumber = Integer.parseInt("1000");
Integer m = Integer.valueOf(largerNumber);
Integer n = Integer.valueOf(largerNumber);
System.out.println(m == n); // Không được bảo đảm
```

`runtimeNumber` is not a constant expression at the `valueOf` call site. The `true` result in the `x/y` pair is explained by the **API contract** of `Integer.valueOf(int)`, which guarantees caching the entire `-128..127` range. This is a different basis from the JLS rule specifically for boxing constant expressions.

With ordinary autoboxing, the Java compiler typically emits calls to `valueOf`. Even so, when designing APIs or business logic, writing `x.equals(y)` remains more accurate and clearer because it directly expresses the intent to compare values.

## 4. `==` can change meaning when one side is a primitive

Consider the same numeric value while changing variable types:

```java
Integer objectA = Integer.valueOf(1000);
Integer objectB = Integer.valueOf(1000);
int primitive = 1000;

System.out.println(objectA.equals(objectB)); // true
System.out.println(objectA == objectB);      // Không được bảo đảm
System.out.println(objectA == primitive);    // true
```

On the last line, `objectA` is **unboxed** to `int`, and then the two integer values are compared. This line yields `true` due to primitive comparison, **unrelated to caching**.

Unboxing also explains a dangerous bug:

```java
Integer maybeCount = null;

// boolean enough = maybeCount > 0; // NullPointerException do unboxing
boolean enough = maybeCount != null && maybeCount.intValue() > 0;
```

When a reference can be `null`, check before unboxing. In cases where `null` carries a distinct business meaning, such as "no result yet", do not silently replace it with `0` without an explicit rule.

## 5. How to compare properly in application code

### 5.1. Comparing two wrappers of the same type

```java
Integer expected = Integer.valueOf(1000);
Integer actual = Integer.valueOf(1000);

boolean matches = expected.equals(actual); // true
```

This works consistently both inside and outside the cache. `equals()` on integer wrappers also requires **the same wrapper class**:

```java
Integer intValue = Integer.valueOf(42);
Long longValue = Long.valueOf(42L);

System.out.println(intValue.equals(longValue)); // false
```

The two objects have the same mathematical value but different types (`Integer` and `Long`). If the application needs to compare them as integers in the same value domain, explicitly determine the target type and convert to the appropriate primitive before comparing.

### 5.2. Comparing when `null` is possible

In modern Java, `Objects.equals(a, b)` compares safely when one or both variables are `null`:

```java
import java.util.Objects;

Integer a = null;
Integer b = null;
Integer c = Integer.valueOf(42);

System.out.println(Objects.equals(a, b)); // true
System.out.println(Objects.equals(a, c)); // false
```

`Objects.equals` has existed since Java 7, and remains the appropriate choice today. When writing a library strictly compatible with Java 5, you can use `a == null ? b == null : a.equals(b)`.

### 5.3. Using wrappers as `Map` keys

```java
import java.util.HashMap;
import java.util.Map;

Map<Integer, String> labels = new HashMap<Integer, String>();
labels.put(Integer.valueOf(1000), "Đã xử lý");

String label = labels.get(Integer.valueOf(1000));
System.out.println(label); // Đã xử lý
```

`HashMap` relies on the key's `hashCode()` and `equals()`. Thus, lookup does not depend on whether two calls to `Integer.valueOf(1000)` return the same reference. This is the desired behavior when working with numeric IDs, statuses, or statistics.

## 6. Do not rely on wrapper caching for synchronization or identity

Numeric wrappers and `Boolean` are treated by modern Java documentation as **value-based classes**: programs should treat two value-equal objects as interchangeable values. They are unsuitable as lock objects for `synchronized` or as the basis for identity-based algorithms.

Problematic example:

```java
Integer lock = Integer.valueOf(42);

// Không nên làm:
// synchronized (lock) {
//     updateSharedState();
// }
```

Caching can cause two pieces of code that think they use "private locks" to synchronize on the same object. Changes in wrapper representation in future Java versions can also make identity assumptions even less reliable. Modern Java compilers also warn about synchronizing on many value-based types.

Own an explicit lock for the state that needs protection:

```java
public final class Counter {
    private final Object lock = new Object();
    private int count;

    public void increment() {
        synchronized (lock) {
            count++;
        }
    }

    public int get() {
        synchronized (lock) {
            return count;
        }
    }
}
```

If you only need an atomic counter, `AtomicInteger` (introduced in Java 5 and still widely used) is usually more suitable than a counter with a self-managed lock:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger count = new AtomicInteger();
int updated = count.incrementAndGet();
```

Similarly, do not use `System.identityHashCode(wrapper)`, `IdentityHashMap`, or `==` as a mechanism to recognize numeric *values*. Those tools have purposes related to object identity, which differs from comparing business values.

## 7. Avoiding unnecessary object creation

When a wrapper object is needed, use autoboxing or `valueOf()`:

```java
Integer viaBoxing = 250;
Integer viaFactory = Integer.valueOf(250);
```

Constructors like `new Integer(250)` have been marked deprecated and deprecated for removal in modern Java. Do not use constructors to "force" two equal values to have distinct identities; doing so both goes against the purpose of wrappers and aligns poorly with the platform's direction.

Caching also does not mean autoboxing is free. A loop creating many boxed values can incur conversion and allocation overhead when values are not reused. When reference-type properties are not needed, keeping data in primitives (`int`, `long`, `double`...) is the natural choice. When an API requires wrappers, let the code express values accurately first; only evaluate optimizations after actual measurement.

For `Float` and `Double`, also note that the wrapper's `equals()` has rules for `NaN` and `+0.0/-0.0` that differ from `==` on primitives. Therefore, choosing how to compare must fit both the data type and the problem semantics, not just rely on caching.

## 8. Complete runnable example

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class WrapperIdentityDemo {
    public static void main(String[] args) {
        Integer small1 = Integer.valueOf(127);
        Integer small2 = Integer.valueOf(127);
        System.out.println(small1 == small2);       // true

        Integer large1 = Integer.valueOf(1000);
        Integer large2 = Integer.valueOf(1000);
        System.out.println(large1.equals(large2));  // true
        // Không giả định large1 == large2 là true hay false.

        int primitive = 1000;
        System.out.println(large1 == primitive);    // true (unboxing)

        Map<Integer, String> names = new HashMap<Integer, String>();
        names.put(large1, "Mã đơn hàng");
        System.out.println(names.get(large2));      // Mã đơn hàng

        Integer missing = null;
        System.out.println(Objects.equals(missing, large1)); // false
    }
}
```

The example uses `Objects.equals` so it compiles on Java 7 or higher; the rules for boxing, `valueOf`, `equals`, and `Map` in this lesson remain core Java 5 knowledge still applicable today.

## 9. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Two `Integer`s with the same number always have `==` equal `true`." | `==` on two references checks identity; use `equals()` to compare values. |
| "`Integer` outside `-128..127` always has `==` equal `false`." | Outside the guaranteed range, object reuse may vary by implementation. |
| "JLS guarantees all equal `Integer` objects share the same reference." | JLS only guarantees identity under specific boxing conditions; `valueOf` has its own cache contract. |
| "Comparing a wrapper with a primitive using `==` is still a reference comparison." | The wrapper is typically unboxed; the comparison becomes a primitive value comparison and can cause `NullPointerException`. |
| "Caching is a good way to create shared locks for threads." | Caching is a value-reuse detail. Use an application-owned lock object or dedicated synchronization utilities. |
| "Printed output on one JVM is the standard rule for every JVM." | Rely only on explicit JLS or API guarantees; cache extensions may vary. |

**Rule to apply in code reviews:** if the goal is to check whether two numbers or two states have **the same value**, avoid `==` between two wrapper classes. Check `null` before unboxing; use `equals()` or `Objects.equals()` when needed. Do not rely on wrapper identity in algorithms, synchronization, or data structures.

## References

- [Java Language Specification, Java SE 25, §5.1.7 Boxing Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7) — conditions guaranteeing identity during boxing.
- [Java SE 25 API: Integer.valueOf(int)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html#valueOf(int)) — cache range promised by the API.
- [Java SE 25 API: Long](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Long.html), [Short](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Short.html), [Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html) — the respective `valueOf` contracts.
- [JEP 390: Warnings for Value-Based Classes](https://openjdk.org/jeps/390) — why synchronization and relying on identity of wrapper classes should be avoided.
