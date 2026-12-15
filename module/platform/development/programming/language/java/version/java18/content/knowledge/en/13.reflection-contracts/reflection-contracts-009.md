# Allowed Boxing, Unboxing, and Primitive Widening in Reflective Invocations

> **Scope:** This lesson belongs to the **Reflection Contracts** chapter of the `JAVA_VERSION_JAVA18` module. Among the Java 18 topics that remain useful on modern JDKs, JEP 416 changed how the JDK implements core reflection based on method handles; **the argument conversion contracts of** `Method.invoke`, `Constructor.newInstance`, **and** `Field` **access** still must be understood via the public API. This lesson focuses on boxing, unboxing, primitive widening, rejected conversions, and how to verify with runnable examples. It uses no internal APIs or assumptions about legacy implementations.

## 1. Three stages easily confused in dynamic invocation

Suppose we have a method:

~~~java
public long add(long amount) {
    return amount + 10;
}
~~~

When calling normally with `add(5)`, the compiler knows `5` is `int` and can apply the `int → long` conversion. When invoking via reflection:

~~~java
Method method = target.getClass().getMethod("add", long.class);
Object result = method.invoke(target, Integer.valueOf(5));
~~~

three independent steps must be distinguished:

1. **Member lookup:** `getMethod("add", long.class)` requires the exact **declared** parameter type, here `long`. This API does not find overloads by trying widening.
2. **Passing arguments:** `Method.invoke` accepts `Object...`. `Integer.valueOf(5)` is an object passed in; reflection can **unbox `Integer` to `int` and then primitive widen `int → long`** to match the `long` parameter.
3. **Receiving the result:** Because the target method returns `long`, `Method.invoke` **boxes** the result into `Long` before returning it as reference type `Object`.

~~~text
Exact signature lookup         Passing value                 Result
getMethod("add", long.class)   Integer(5)                    long 15
              |                    |                           |
              v                    v                           v
        Valid Method          unbox int = 5              box Long(15)
                                   |
                                   v
                           widen int -> long
                                   |
                                   v
                              add(5L)
~~~

A reflection call **does not automatically choose the best overload** from runtime arguments. You must retrieve the exact `Method` or `Constructor` first, and only then does the API check whether the passed values can convert to the selected parameter types.

## 2. What are boxing, unboxing, and widening?

**Boxing** converts a primitive value into its corresponding wrapper object: `int → Integer`, `long → Long`, `boolean → Boolean`. **Unboxing** is the reverse direction: extracting the primitive value from a wrapper object, such as `Integer → int`.

Primitive and wrapper pairs:

| Primitive | Wrapper | Example |
|---|---|---|
| `boolean` | `Boolean` | `Boolean.valueOf(true)` |
| `byte` | `Byte` | `Byte.valueOf((byte) 3)` |
| `short` | `Short` | `Short.valueOf((short) 3)` |
| `char` | `Character` | `Character.valueOf('A')` |
| `int` | `Integer` | `Integer.valueOf(3)` |
| `long` | `Long` | `Long.valueOf(3L)` |
| `float` | `Float` | `Float.valueOf(3.0f)` |
| `double` | `Double` | `Double.valueOf(3.0d)` |

Reflection methods such as `Method.invoke(Object, Object...)` accept **object arguments**. If you write `invoke(target, 3)`, Java at the **call site** itself boxes the literal `3` into `Integer` to pass via `Object...`. Reflection receives that object and, if the target method needs `long`, proceeds to perform the allowed unboxing and widening.

### 2.1. Valid primitive widening

**Primitive widening** converts a value to another primitive with a wider numeric type range under the language specification. The following table lists allowed widening targets (excluding identity conversions):

| Source type | Allowed widening target types |
|---|---|
| `byte` | `short`, `int`, `long`, `float`, `double` |
| `short` | `int`, `long`, `float`, `double` |
| `char` | `int`, `long`, `float`, `double` |
| `int` | `long`, `float`, `double` |
| `long` | `float`, `double` |
| `float` | `double` |
| `double` | None |
| `boolean` | None; compatible only with `boolean` |

For example: `Byte(3)` can be unboxed to `byte` and widened to `long` for a `long` parameter. `Character('A')` can be unboxed to `char` and widened to `int`, yielding numeric code `65`. However, `short → char`, `double → long`, and `boolean → int` are **not** valid widening conversions.

**Widening does not always preserve precision.** `int → float` and `long → float/double` can round because floating-point formats cannot represent every large integer exactly. Java still permits those conversions; financial or high-precision applications must check business rules themselves.

### 2.2. No conversion from one wrapper to another wrapper

`Integer` and `Long` both extend `Number`, yet **there is no inheritance relationship between `Integer` and `Long`**.

~~~java
public static void takeLongWrapper(Long value) { }
public static void takeLongPrimitive(long value) { }
~~~

Assuming the two `Method` objects have been retrieved:

~~~java
Method wrapper = Demo.class.getMethod("takeLongWrapper", Long.class);
Method primitive = Demo.class.getMethod("takeLongPrimitive", long.class);

// Valid: Integer -> int -> long.
primitive.invoke(null, Integer.valueOf(7));

// Invalid: Integer is not a Long.
wrapper.invoke(null, Integer.valueOf(7)); // IllegalArgumentException
~~~

Here `Demo` is an illustrative class containing the public static methods declared above. When a `Long` is needed for a `Long` reference parameter, the application must **explicitly** convert the value, e.g., `Long.valueOf(integer.longValue())`, before calling.

Conversely, `Integer` is a subtype of `Number` and `Object`, so a parameter declared as `Number` or `Object` can accept `Integer` via **widening reference conversion**. That is a reference type compatibility rule, distinct from primitive widening.

## 3. Conversion contracts in each reflection API

| Operation | Input | Supported conversions | Result |
|---|---|---|---|
| `Method.invoke(receiver, args...)` | `Object[]` of arguments | Reference compatibility check; unboxing wrapper and primitive widening if formal parameter is primitive | Primitive return is boxed to wrapper; `void` yields `null` |
| `Constructor.newInstance(args...)` | `Object[]` of arguments | Same as `Method.invoke` for constructor parameters | Returns newly created object |
| `Field.set(receiver, value)` | Single `Object` | Reference compatibility, or unboxing then primitive widening for primitive fields | Writes field value if permitted and field allows |
| `Field.get(receiver)` | Object holding the field (or `null` for static field) | Primitive field is boxed to corresponding wrapper | Returns `Object` |
| `Field.setInt(receiver, intValue)` | `int` determined at call site | Keeps `int` or widens to the field's primitive type if valid | Writes field, no wrapper step |
| `Field.getLong(receiver)` | Object holding the field | Reads primitive field widenable to `long` | Returns primitive `long` |

**Two conditions must always be checked:** valid type conversion **and** member access permission. Conversion can be valid yet still fail with `IllegalAccessException`; a `final` field also has special restrictions on writing.

### The `null` argument

A reference parameter can accept `null` if access rules and signature allow. A primitive parameter **cannot** accept `null`:

~~~java
Method acceptLong = Demo.class.getMethod("takeLongPrimitive", long.class);

// One null argument, target is long -> conversion failure:
acceptLong.invoke(null, new Object[] { null }); // IllegalArgumentException
~~~

Do not confuse `new Object[] { null }` (one argument whose value is null) with `(Object[]) null` passed to `invoke` itself (providing zero arguments). For a target method requiring one parameter, the second form fails due to missing arguments.

## 4. Signature lookup must be exact, even when invocation allows widening

`Class.getMethod`, `getDeclaredMethod`, `getConstructor`, and `getDeclaredConstructor` take `Class<?>` objects representing **exact formal parameter types**. They do not perform overload resolution like the Java compiler.

~~~java
public class SignatureExample {
    public void record(long value) { }
    public void record(Integer value) { }
}
~~~

~~~java
Class<SignatureExample> type = SignatureExample.class;

Method a = type.getMethod("record", long.class);
Method b = type.getMethod("record", Integer.class);

// No record(int): the following throws NoSuchMethodException.
type.getMethod("record", int.class);
~~~

Even though `Integer(4)` can invoke the `record(long)` overload via unboxing + widening, calling `getMethod("record", Integer.class)` still returns the overload **taking `Integer`** if that overload exists.

In a dynamic dispatch system, the workflow should be:

1. Identify candidate methods by name and parameter count.
2. Read signatures via `getParameterTypes()`; apply an explicit overload-selection policy for the application.
3. Choose a concrete `Method`; only then does `invoke` verify whether arguments convert to the chosen signature.
4. If multiple candidates fit, do not rely on the return order of `getMethods()`; selection rules or ambiguity errors must be decided by the application.

`Class.getMethods()` **does not guarantee ordering**. "Taking the first element with a matching name" can cause nondeterministic behavior, especially when an API adds overloads.

## 5. Runnable example: Constructor, Field, and Method

Create file `ReflectionWideningDemo.java`. The example uses a public nested class, avoids module configuration, and relies only on Java APIs supported on JDK 18 and later.

~~~java
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public class ReflectionWideningDemo {

    public static class Counter {
        public long value;

        public Counter(long initial) {
            this.value = initial;
        }

        public long add(long delta) {
            value += delta;
            return value;
        }

        public void clear() {
            value = 0L;
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        // 1. Constructor with formal parameter long.
        Constructor<Counter> constructor =
                Counter.class.getConstructor(long.class);

        // Integer -> int -> long: valid during newInstance.
        Counter counter = constructor.newInstance(Integer.valueOf(10));

        // 2. Field with declared type long.
        Field value = Counter.class.getField("value");

        // Short -> short -> long: valid during Field.set.
        value.set(counter, Short.valueOf((short) 20));

        Object fieldValue = value.get(counter);
        System.out.println(
                "Field.get: " + fieldValue + " ("
                        + fieldValue.getClass().getSimpleName() + ")");

        // 3. Method declared as add(long).
        Method add = Counter.class.getMethod("add", long.class);

        // Byte -> byte -> long: valid during Method.invoke.
        Object returned = add.invoke(counter, Byte.valueOf((byte) 3));

        System.out.println(
                "Method.invoke: " + returned + " ("
                        + returned.getClass().getSimpleName() + ")");

        // 4. void method has reflection result null.
        Method clear = Counter.class.getMethod("clear");
        System.out.println("Void return: " + clear.invoke(counter));

        // 5. double -> long is narrowing, invalid.
        try {
            add.invoke(counter, Double.valueOf(1.5));
            throw new AssertionError("Must reject double to long");
        } catch (IllegalArgumentException expected) {
            System.out.println("Rejected narrowing: "
                    + expected.getClass().getSimpleName());
        }

        // 6. Lookup does not perform widening/boxing.
        try {
            Counter.class.getMethod("add", Integer.class);
            throw new AssertionError("Method add(Integer) must not exist");
        } catch (NoSuchMethodException expected) {
            System.out.println("Lookup requires long.class");
        }
    }
}
~~~

Compile and run:

~~~shell
javac -encoding UTF-8 ReflectionWideningDemo.java
java ReflectionWideningDemo
~~~

Expected output:

~~~text
Field.get: 20 (Long)
Method.invoke: 23 (Long)
Void return: null
Rejected narrowing: IllegalArgumentException
Lookup requires long.class
~~~

Detailed explanation:

- `constructor.newInstance(Integer.valueOf(10))`: the target constructor requires `long`; reflection unboxes `Integer` to `int` and widens to `long`.
- `value.set(counter, Short.valueOf((short) 20))`: the field is of type `long`; the wrapper value is unboxed to `short` and widened to `long`.
- `value.get(counter)`: the `long` field is boxed to `Long` when returned as `Object`.
- `add.invoke(counter, Byte.valueOf((byte) 3))`: the `long` parameter accepts `Byte` via unboxing + widening. The method returns `long`, so `invoke` returns `Long`.
- `clear.invoke(counter)`: the target method returns `void`; the result of `Method.invoke` is `null`.
- `Double(1.5)` cannot be passed to a `long` parameter because that is **primitive narrowing**. Reflection rejects it before executing the target method.
- `getMethod("add", Integer.class)` cannot find `add(long)`: signature lookup requires the exact declared type.

This example demonstrates behavior on `public` members. It needs no `setAccessible(true)` and does not depend on how the JDK implements reflection internally.

## 6. Rejected conversions and why

The table assumes you already retrieved a `Method` with one parameter matching the **Target parameter** column, and passed an `Object` matching the **Runtime value** column.

| Runtime value | Target parameter | Valid? | Explanation |
|---|---|---|---|
| `Integer.valueOf(7)` | `long` | Yes | `Integer → int → long` |
| `Character.valueOf('A')` | `int` | Yes | `Character → char → int` |
| `Long.valueOf(7L)` | `float` | Yes | `Long → long → float`, may lose precision |
| `Float.valueOf(1.5f)` | `double` | Yes | `Float → float → double` |
| `Byte.valueOf((byte) 1)` | `char` | **No** | `byte → char` is not widening |
| `Double.valueOf(3.0)` | `long` | **No** | `double → long` is narrowing, even when the value looks like a whole number |
| `Integer.valueOf(7)` | `Long` | **No** | `Integer` cannot auto-convert to wrapper `Long` |
| `Integer.valueOf(7)` | `Number` | Yes | Widening reference: `Integer` is a subtype of `Number` |
| `Boolean.TRUE` | `int` | **No** | `boolean` does not widen to numeric types |
| `null` | `long` | **No** | Primitives do not accept null |
| `null` | `Long` | Yes | Reference types can accept null |
| `Long.valueOf(7)` | `long` | Yes | Direct unboxing |

### Why is a value that "fits" a narrower type still rejected?

~~~java
public static void takeInt(int value) { }
~~~

Suppose you already retrieved the `Method` for `takeInt(int)`:

~~~java
Method m = Demo.class.getMethod("takeInt", int.class);
m.invoke(null, Long.valueOf(2L)); // IllegalArgumentException
~~~

Even though the number `2` can be represented by `int`, the **runtime** type of the object is `Long`. Reflection does not inspect value ranges to automatically narrow `long` down to `int`. If an intentional conversion is needed, application code must range-check and convert explicitly:

~~~java
long source = 2L;
int converted = Math.toIntExact(source); // throws ArithmeticException on overflow
m.invoke(null, Integer.valueOf(converted));
~~~

`Math.toIntExact` fits when the application wants to **reject** out-of-range `int` values; it does not solve semantic differences like converting a floating-point number with a fractional part. The example uses the hypothetical `Demo` class from earlier.

## 7. `Method.invoke` has varargs at two different layers

Two mechanisms are easy to conflate:

1. `Method.invoke(Object receiver, Object... args)` is a **Java varargs API**: the compiler can pack the `invoke` call's argument list into an `Object[]`.
2. A **target method** declared with `String...` actually has a final array parameter of type `String[]` in metadata. Reflection requires passing one array argument in that slot; `Method.invoke` does not perform target-method varargs packing on behalf of the compiler.

Example:

~~~java
public static int count(String... names) {
    return names.length;
}
~~~

~~~java
Method count = Demo.class.getMethod("count", String[].class);

// Turn String[] into a single Object in invoke's args.
Object size = count.invoke(null, (Object) new String[] {"A", "B"});
System.out.println(size); // 2 (Integer boxed from int)
~~~

If you write `count.invoke(null, new String[] {"A", "B"})`, Java can interpret `String[]` as the **varargs array for `invoke` itself**, turning `"A"` and `"B"` into two separate arguments. That fails to match the target method's single `String[]` parameter. Casting `(Object)` guarantees passing **one** argument that is the array.

A target method `void accept(int... values)` has metadata parameter `int[].class`; do not expect reflection to pack three `Integer` wrappers into an `int[]` array. The application must create the array first:

~~~java
Method accept = Demo.class.getMethod("accept", int[].class);
accept.invoke(null, (Object) new int[] {1, 2, 3});
~~~

Both snippets in this section assume class `Demo` has the corresponding public static methods; they illustrate varargs passing separately from the complete runnable file in section 5.

## 8. `Field.get/set` vs. primitive getters/setters

The `Field` API provides specialized methods such as `getInt`, `getLong`, `setInt`, and `setLong`. They take or return primitive values, avoiding wrapper object handling in the field API itself, yet **still must obey** the conversion rules.

Suppose:

~~~java
public class Sample {
    public int count = 5;
    public long total = 0L;
}
~~~

~~~java
Sample sample = new Sample();
Field count = Sample.class.getField("count");
Field total = Sample.class.getField("total");

// int -> long is valid when reading via getLong.
long a = count.getLong(sample); // 5L

// setInt takes int and can widen to target field's long.
total.setInt(sample, 12);
long b = total.getLong(sample); // 12L

// getInt cannot read a long field because long -> int is narrowing.
count.getInt(sample); // Valid: count field has type int.
total.getInt(sample); // IllegalArgumentException
~~~

If the target is `long`, `Field.setInt` can write an `int` with widening; conversely, `Field.setLong` cannot write to an `int` field. Choose `getXxx/setXxx` according to the API contract, rather than guessing from similar-sounding names.

With regular `Field.get`, a primitive field is boxed into a wrapper of the **exact field type**; `Field.get` does not widen an `int` result to `Long`:

~~~java
Object boxed = count.get(sample);
System.out.println(boxed.getClass() == Integer.class); // true
~~~

To obtain a `long` from an `int` field, you can use `count.getLong(sample)` or retrieve the `Integer` and convert explicitly.

**Access permissions and `final`:** Type conversions do not grant permission to write `private` fields or mutate `final` ones. For business data, prefer public methods that enforce validation, and use field reflection only when genuinely needed and permitted.

## 9. Exceptions from conversion differ from exceptions thrown by target code

When `Method.invoke` or `Constructor.newInstance` handles dynamic invocation, distinguish two error groups:

| Situation | Typical exception | When does it happen? |
|---|---|---|
| Wrong argument count, wrapper cannot convert to primitive, invalid narrowing, wrong receiver | `IllegalArgumentException` | Checking arguments before successfully running target |
| Lacking permission to invoke member | `IllegalAccessException` | Access control check |
| Target method/constructor itself throws an exception | `InvocationTargetException` | After actually calling target code; inspect `getCause()` |
| Lookup fails to find exact signature | `NoSuchMethodException` | When calling `getMethod` or `getConstructor` |
| No field matching name/scope | `NoSuchFieldException` | When calling `getField` or `getDeclaredField` |

For example, passing `Double.valueOf(1.5)` to `add(long)` causes `IllegalArgumentException` due to wrong type; `add` has not been invoked. However, if `add` actually runs and throws `IllegalStateException`, `Method.invoke` wraps the target's exception in `InvocationTargetException`.

~~~java
try {
    Object value = method.invoke(target, arguments);
    System.out.println(value);
} catch (IllegalArgumentException conversionProblem) {
    System.err.println("Invalid receiver/arguments: "
            + conversionProblem.getMessage());
} catch (java.lang.reflect.InvocationTargetException callProblem) {
    Throwable cause = callProblem.getCause();
    System.err.println("Target method failed: " + cause);
}
~~~

This snippet is illustrative, assuming `method`, `target`, and `arguments` are declared and checked `IllegalAccessException` is handled at the caller or declared with `throws`. When logging in real systems, do not merge both cases into one "method failed" message; that hides whether the fault lies in the dispatcher or business logic.

## 10. Considerations that still apply on modern JDKs

### 10.1. Reflection does not break module encapsulation

Valid primitive widening **does not help** bypass access control limits. Even with properly typed arguments, invoking a non-public method or a public member in an unexported package can still fail. When deep reflection in a named module is needed, configure `opens` on the right package under JPMS contracts; `trySetAccessible()` may return `false` if the module does not allow it.

### 10.2. JEP 416 does not alter conversion contracts

Since Java 18, JEP 416 reimplemented core reflection on top of method handles. This is a change in **how the JDK implements it**, not a promise that `Method.invoke` shares identical casting rules with every `java.lang.invoke.MethodHandle` API. `MethodHandle.invokeExact` has exact call-site type requirements; `MethodHandle.invoke` has its own adaptation rules. When migrating from reflection to method handles for performance or architecture, re-read the API contract and test rather than extrapolating from `Method.invoke` to all method handle conversions.

### 10.3. Numeric widening can lose precision

~~~java
int original = 16_777_217;
float widened = original; // Java permits int -> float.

System.out.println(original);            // 16777217
System.out.println((int) widened);       // 16777216
~~~

This difference arises from `float` representation, not a reflection-specific bug. If the target method takes `float` and reflection unboxes `Integer` and widens to `float`, the precision issue still exists. For data requiring exactness, the API should pick an appropriate type by design or add explicit validation.

### 10.4. Avoid silent guessing and casting in dispatchers

If input comes from JSON, a database, or a CLI, the runtime object may be `Integer`, `Long`, `Double`, `BigDecimal`, or `String` depending on the library. Never assume a numeric value that "looks like 1" will always be accepted by reflection for every primitive. The mapping layer should publish explicit conversion rules and check overflow, fractional parts, and `null` before passing arguments to `invoke`.

## 11. Practice exercises and self-assessment questions

1. Given `public void save(long id)`, why does `getMethod("save", Integer.class)` fail even though `Integer.valueOf(5)` can invoke `save(long)` via `Method.invoke`?
2. Can `Character.valueOf('A')` be passed to a method taking `int` or `short`? Explain using the primitive widening table.
3. Why can `Long.valueOf(3L)` not be passed to an `Integer` parameter even when the value `3` is within `int` range?
4. When `Field.get` reads an `int` field, what wrapper does it return? Why can `Field.getLong` be used to get primitive `long`?
5. What does `Method.invoke` return when the target method is declared `void`? When the target returns `double`?
6. Why is `int → float` a valid widening conversion yet able to lose precision?
7. Can you pass three separate `Integer` arguments for a target method taking `int...` via `Method.invoke` and expect the JDK to pack them into an array?
8. Distinguish `IllegalArgumentException` due to unconvertible arguments from `InvocationTargetException` thrown by target code.
9. When calling a constructor taking `long`, is `Constructor.newInstance(Short.valueOf((short) 2))` valid? Why?
10. If a module does not open a package to the caller, does primitive widening allow `Method.invoke` to access a private method?

**Remember:** Reflection **looks up the exact signature**, and only then applies allowed conversions to the arguments of the **selected member**. Corresponding wrappers can be unboxed and primitives widened per the standard table; there is no automatic narrowing, no `Integer → Long` conversion between wrappers, and `null` does not fit primitives. Primitive results from `Method.invoke` / `Field.get` are boxed, while `void` returns from `invoke` yield `null`. These rules remain in effect on modern JDKs.

## Official references

- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
- [Java SE 25: `Method.invoke`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html).
- [Java SE 25: `Constructor.newInstance`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Constructor.html).
- [Java SE 25: `Field.get/set` and primitive getters/setters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html).
- [Java SE 25: `Class.getMethod` / `getConstructor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html).
- [Java Language Specification §5.1.2 — Widening Primitive Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.2).
- [Java SE 25: `AccessibleObject` and reflection access control](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
