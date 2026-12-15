# Boxed Primitive Results and Null Result of Void Methods

## 1. What can a reflective call return?

When calling a Java method directly, the compiler knows the return type right at the call site: `int`, `boolean`, `String`, or `void`. When calling through Core Reflection, the signature of `java.lang.reflect.Method.invoke` is:

```java
public Object invoke(Object obj, Object... args)
        throws IllegalAccessException, InvocationTargetException
```

Because the caller-side result type is always `Object`, Reflection needs rules for converting the target method's result into a value representable by `Object`.

The contract of `Method.invoke` is clearly specified in modern JDKs:

- If the target method **returns a primitive**, the value is boxed into its corresponding wrapper before being returned to the caller.
- If the target method **returns `void`** and completes normally, `invoke` returns `null`; the method's side effects still occur.
- If the target method **returns a reference type**, `invoke` returns that reference, including `null` when the target method itself returns `null`.
- If the target method returns a **primitive array** such as `int[]`, `invoke` preserves the array; elements are not turned into `Integer`.
- If the target method **throws an exception**, `invoke` does not return a normal result value; the target method's exception is wrapped in `InvocationTargetException`.

These rules predate Java 18 and remain useful when learning to verify API contracts on modern JDKs. This topic belongs to the **Reflection Contracts** chapter of the **JAVA_VERSION_JAVA18** module; the content focuses solely on behavior that still applies, without relying on legacy mechanisms.

### Learning objectives

After this lesson, you will be able to:

1. Identify the corresponding wrapper for all eight primitive types when receiving results from `Method.invoke`.
2. Explain why a `void` method returns `null` through Reflection even though the method ran.
3. Distinguish `void` from a reference-returning method that returns `null` based on `getReturnType()`.
4. Distinguish an `int[]` result from `Integer[]` and `void.class` from `Void.class`.
5. Write tests confirming declared type, actual type, value, and side effects.
6. Recognize exceptions from the Reflection call versus exceptions thrown by the target method.
7. Compare `Method.invoke` with `MethodHandle.invokeWithArguments` and `invokeExact` at the needed level.

## 2. Return value rule table for `Method.invoke`

| Declared method return type | Type of value received via `invoke` | Can it be `null` on normal completion? |
| --- | --- | --- |
| `boolean` | `Boolean` | No |
| `byte` | `Byte` | No |
| `short` | `Short` | No |
| `char` | `Character` | No |
| `int` | `Integer` | No |
| `long` | `Long` | No |
| `float` | `Float` | No |
| `double` | `Double` | No |
| `void` | `null` | Always returns `null` |
| `String` or another reference type | Original reference | Yes, if target method returns `null` |
| `Integer`, `Boolean`, and directly declared wrappers | Original wrapper reference | Yes, if target method returns `null` |
| `int[]`, `double[]`, ... | Original primitive array | Yes, if target method returns `null` |

The word **boxing** here refers to converting a *primitive return value* into a wrapper object. Do not confuse it with the caller passing `Integer` to an `int` parameter: that is the argument conversion direction, applied before the target method begins running.

Example:

```java
public static int twice(int value) {
    return value * 2;
}
```

When invoking `twice` via `Method.invoke`, the argument `21` is passed to the `int` parameter via the appropriate conversion mechanism; the result `42` has type `int` inside the method, yet emerges as an `Integer` object at the `Object` receiving site.

Conversely, with:

```java
public static void touch() {
    System.out.println("Touched");
}
```

The `invoke` call still prints the text, yet the value assigned to `Object` will be `null`. `null` is not a sign that the method did not run.

## 3. Complete example: comparing primitive, void, reference, and array

Create file `ReflectionReturnDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Arrays;

public final class ReflectionReturnDemo {
    private ReflectionReturnDemo() {
    }

    public static final class Sample {
        private static int touches;

        public static int twice(int input) {
            return input * 2;
        }

        public static void touch() {
            touches++;
        }

        public static String nullableText() {
            return null;
        }

        public static Integer nullableWrapper() {
            return null;
        }

        public static int[] numbers() {
            return new int[] {2, 4, 6};
        }

        public int instanceNumber() {
            return 7;
        }

        public static int fail() {
            throw new IllegalStateException("Example error from target method");
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        Method twice = Sample.class.getMethod("twice", int.class);
        Object primitiveResult = twice.invoke(null, 21);
        check(primitiveResult instanceof Integer, "int must become Integer");
        check(((Integer) primitiveResult) == 42, "Wrong int result");
        check(twice.getReturnType() == int.class, "Wrong declared type");
        System.out.println("int -> " + primitiveResult.getClass().getSimpleName()
                + ": " + primitiveResult);

        Method touch = Sample.class.getMethod("touch");
        int before = Sample.touches;
        Object voidResult = touch.invoke(null);
        check(touch.getReturnType() == void.class, "Wrong void type");
        check(voidResult == null, "void must return null");
        check(Sample.touches == before + 1, "Void method did not run");
        System.out.println("void -> null, touches=" + Sample.touches);

        Method nullableText = Sample.class.getMethod("nullableText");
        Object textResult = nullableText.invoke(null);
        check(textResult == null, "Reference should return null");
        check(nullableText.getReturnType() == String.class, "Not void");
        System.out.println("String -> null");

        Method nullableWrapper = Sample.class.getMethod("nullableWrapper");
        Object wrapperResult = nullableWrapper.invoke(null);
        check(wrapperResult == null, "Wrapper can return null");
        check(nullableWrapper.getReturnType() == Integer.class, "Not int");
        System.out.println("Integer -> null");

        Method numbers = Sample.class.getMethod("numbers");
        Object arrayResult = numbers.invoke(null);
        check(arrayResult instanceof int[], "Primitive array must remain intact");
        check(arrayResult.getClass() == int[].class, "Not Integer[]");
        System.out.println("int[] -> " + Arrays.toString((int[]) arrayResult));

        Method instance = Sample.class.getMethod("instanceNumber");
        Object instanceResult = instance.invoke(new Sample());
        check(instanceResult instanceof Integer, "Instance int must be boxed");
        System.out.println("instance int -> " + instanceResult);

        try {
            Sample.class.getMethod("fail").invoke(null);
            throw new AssertionError("Should have thrown exception");
        } catch (InvocationTargetException ex) {
            check(ex.getCause() instanceof IllegalStateException,
                    "Wrong error cause");
            System.out.println("exception -> "
                    + ex.getCause().getClass().getSimpleName());
        }
    }
}
```

Compile and run with your current JDK:

```bash
javac -encoding UTF-8 ReflectionReturnDemo.java
java ReflectionReturnDemo
```

Expected output:

```text
int -> Integer: 42
void -> null, touches=1
String -> null
Integer -> null
int[] -> [2, 4, 6]
instance int -> 7
exception -> IllegalStateException
```

**Important observation:** `voidResult`, `textResult`, and `wrapperResult` are all `null`. Looking only at the `Object` value is insufficient to know which return type they came from. By contrast, `primitiveResult` comes from `int`, so it always yields an `Integer` when the method completes normally.

In the example, all methods are `public` so they can be looked up with `getMethod` without altering access permissions. In modern module systems, attempting to access non-public methods may also face module encapsulation constraints; boxing and `void` rules do not replace those access rules.

## 4. Testing all eight primitive types

The method's declared type and the received object's class are two distinct pieces of information:

```java
Method m = Sample.class.getMethod("twice", int.class);

Class<?> declared = m.getReturnType();    // int.class
Object result = m.invoke(null, 21);      // Integer holding 42
Class<?> actual = result.getClass();      // Integer.class
```

Distinguish:

- `m.getReturnType()`: the **declared** type in the method signature, such as `int.class`.
- `result.getClass()`: the runtime type of the **received object**, such as `Integer.class`.

To test all eight types, use the following example class:

```java
import java.lang.reflect.Method;

public final class PrimitiveResults {
    public static boolean flag() { return true; }
    public static byte smallByte() { return 1; }
    public static short smallShort() { return 2; }
    public static char letter() { return 'A'; }
    public static int integer() { return 3; }
    public static long large() { return 4L; }
    public static float fractional() { return 5.0f; }
    public static double decimal() { return 6.0d; }

    public static void main(String[] args) throws ReflectiveOperationException {
        Object[][] cases = {
                {"flag", boolean.class, Boolean.class},
                {"smallByte", byte.class, Byte.class},
                {"smallShort", short.class, Short.class},
                {"letter", char.class, Character.class},
                {"integer", int.class, Integer.class},
                {"large", long.class, Long.class},
                {"fractional", float.class, Float.class},
                {"decimal", double.class, Double.class}
        };

        for (Object[] testCase : cases) {
            String name = (String) testCase[0];
            Class<?> primitiveType = (Class<?>) testCase[1];
            Class<?> wrapperType = (Class<?>) testCase[2];

            Method method = PrimitiveResults.class.getMethod(name);
            Object value = method.invoke(null);

            if (method.getReturnType() != primitiveType
                    || value == null
                    || value.getClass() != wrapperType) {
                throw new AssertionError("Contract mismatch: " + name);
            }
            System.out.println(name + " -> " + wrapperType.getSimpleName());
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 PrimitiveResults.java
java PrimitiveResults
```

If all checks pass, the program prints each method name alongside its corresponding wrapper type. The code uses `==` comparisons on `Class<?>` objects because each runtime type has a corresponding `Class` object.

Note that **boxing does not turn `int[]` into `Integer[]`**. `int[]` is already a reference type (an array object), so `invoke` simply returns the array reference without boxing individual elements. If an API truly needs `Integer[]`, convert the array explicitly.

## 5. Why does `void` return `null`, yet `null` does not prove `void`?

`Method.invoke` has return type `Object`. A `void` method produces no Java value assignable to a variable, so the Reflection API uses `null` to represent *no result value*. This is `Method.invoke`'s output contract when the target method completes normally.

Do not reason backward:

```java
Object result = method.invoke(receiver, args);
if (result == null) {
    // Cannot conclude the method returns void yet!
}
```

A method declared to return `String`, `Integer`, `Void`, or another reference type can also validly return `null`. Even a method returning `int[]` can return `null` because an array itself is a reference type.

**The right way to distinguish** is checking the method's signature:

```java
Class<?> returnType = method.getReturnType();

if (returnType == void.class) {
    // Method has void return signature.
} else if (returnType.isPrimitive()) {
    // One of the eight primitives; result becomes a wrapper on completion.
} else {
    // Reference or array type; result may be null.
}
```

The order above matters: `void.class.isPrimitive()` also returns `true` under the `Class.isPrimitive()` contract. If the `isPrimitive()` branch ran first without excluding `void.class`, the program would misclassify `void` as a primitive with a wrapper.

### 5.1. `void.class` differs from `Void.class`

These two expressions are not equivalent:

| Expression | Meaning |
| --- | --- |
| `void.class` | `Class` object representing pseudo-type `void`; equivalent to `Void.TYPE`. |
| `Void.class` | `Class` object of reference class `java.lang.Void`. |
| `method.getReturnType() == void.class` | Method declares the `void` keyword. |
| `method.getReturnType() == Void.class` | Method declares returning a `java.lang.Void` reference. |

`java.lang.Void` is a class that cannot be normally instantiated; a method declared to return `Void` typically returns `null`. Yet this kind of method still differs from a method declared `void`. The difference lies in the signature, even though `invoke` can return `null` for both.

```java
public static void noValue() { }
public static Void nullableVoidReference() { return null; }
```

These two methods have different return types:

```java
Method a = Example.class.getMethod("noValue");
Method b = Example.class.getMethod("nullableVoidReference");

boolean firstIsVoid = a.getReturnType() == void.class;   // true
boolean secondIsVoid = b.getReturnType() == void.class;  // false
```

The snippet illustrates the logic if both methods are placed in class `Example`; the class name and lookups should change if you put the methods in another class.

### 5.2. Rule for identifying results in dynamic invocation tools

In a dynamic method-calling framework, retain signature info instead of storing only `Object`:

```java
record CallOutcome(boolean returnedVoid, Object value) {
}

static CallOutcome call(Method method, Object receiver, Object... args)
        throws ReflectiveOperationException {
    Object value = method.invoke(receiver, args);
    return new CallOutcome(method.getReturnType() == void.class, value);
}
```

If `returnedVoid == true`, `value` is always `null` when the call succeeds. If `returnedVoid == false` and `value == null`, the method returned a `null` reference. If the method throws an exception, `call` does not produce a normal `CallOutcome`.

This is a safer design for RPC adapters, plugin systems, or metadata-driven invokers because it never mixes "no return value" with "return value is null."

## 6. Boxing, unboxing, and safe casting

When you know a method is declared `int`, you can receive the result in two steps:

```java
Method method = Sample.class.getMethod("twice", int.class);
Object raw = method.invoke(null, 21);

Integer boxed = (Integer) raw;
int value = boxed.intValue();  // 42
```

Or use auto-unboxing:

```java
int value = (Integer) method.invoke(null, 21);
```

If the method declares `long`, the wrapper is `Long`. Casting an `Integer` result directly to `Long` throws `ClassCastException`:

```java
// Wrong if target method returns int:
Long wrong = (Long) method.invoke(null, 21);

// Right when target method returns int:
Integer correct = (Integer) method.invoke(null, 21);
```

To handle multiple numeric types with the goal of converting to `long`, you can use `Number` and call `longValue()` after verifying the contract and convertibility:

```java
Object raw = method.invoke(null, 21);
if (!(raw instanceof Number number)) {
    throw new IllegalStateException("Result is not a numeric type");
}
long asLong = number.longValue();
```

This approach can lose precision or alter values when converting `float`/`double` or large numbers to `long`. Hence it does not replace checking concrete types and the conversion rules required by the API.

### 6.1. Do not call `getClass()` on a `null` result

```java
Object result = method.invoke(receiver);
System.out.println(result.getClass()); // NPE if void or null reference
```

In a dynamic inspection tool, record the type from metadata first, then record the runtime type when a value exists:

```java
Class<?> declaredType = method.getReturnType();
Object result = method.invoke(receiver);
String actualType = result == null
        ? "<null>"
        : result.getClass().getTypeName();

System.out.println("declared=" + declaredType.getTypeName());
System.out.println("actual=" + actualType);
```

The `<null>` label in the log is just display text; it is not a Java type name. When a method returns `void`, the key observation is `declared=void` together with `actual=<null>`.

## 7. Reflection errors must not be mistaken for "returning null"

Only a **normally completed** invocation has a result according to the table in section 2. If the call fails, there is no normal return value:

| Situation | Behavior |
| --- | --- |
| Target method throws `IllegalStateException` | `Method.invoke` throws `InvocationTargetException`, cause is in `getCause()`. |
| Calling instance method with `null` receiver | `NullPointerException` thrown at Reflection operation. |
| Passing wrong number of parameters | `IllegalArgumentException`; target method was not called. |
| Passing `null` to primitive `int` parameter | `IllegalArgumentException` because `null` cannot be unboxed to `int`. |
| Lacking permission to access method | May throw `IllegalAccessException` or access error per module rules. |
| Target method returns `void` and finishes | `invoke` returns `null`; this is success, not an exception. |

To extract the target method's error:

```java
try {
    Object result = method.invoke(receiver, args);
    // Only process result after invoke has completed.
} catch (InvocationTargetException ex) {
    Throwable targetFailure = ex.getCause();
    System.err.println("Target method failed: " + targetFailure);
}
```

`getCause()` separates business errors in the target method from Reflection invocation errors such as an incompatible receiver or unconvertible arguments. Do not catch all exceptions and return `null`, as that hides the difference between a failure and a valid `void` result.

### 7.1. Static methods vs. instance methods

For static methods, the first receiver parameter of `Method.invoke` is ignored; `null` may be passed. For instance methods, a valid object must be passed:

```java
Method staticMethod = Sample.class.getMethod("twice", int.class);
Object a = staticMethod.invoke(null, 3); // Integer holding 6

Method instanceMethod = Sample.class.getMethod("instanceNumber");
Object b = instanceMethod.invoke(new Sample()); // Integer holding 7
```

Here `Sample` is the nested class in the complete example from section 3. Do not pass `null` for an instance method and treat `NullPointerException` as a "null result."

## 8. Verifying with JUnit

If an application or library relies on Reflection, test both **declared types** and **returned values**. The example below uses JUnit Jupiter and `ReflectionReturnDemo.Sample` from section 3:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ReflectionReturnDemoTest {
    @Test
    void primitiveReturnIsBoxed() throws ReflectiveOperationException {
        Method method = ReflectionReturnDemo.Sample.class
                .getMethod("twice", int.class);
        Object value = method.invoke(null, 5);

        assertSame(int.class, method.getReturnType());
        assertInstanceOf(Integer.class, value);
        assertEquals(10, ((Integer) value).intValue());
    }

    @Test
    void voidReturnIsNullEvenWhenMethodRuns()
            throws ReflectiveOperationException {
        Method method = ReflectionReturnDemo.Sample.class
                .getMethod("touch");

        Object value = method.invoke(null);

        assertSame(void.class, method.getReturnType());
        assertNull(value);
    }

    @Test
    void referenceNullIsNotVoid() throws ReflectiveOperationException {
        Method method = ReflectionReturnDemo.Sample.class
                .getMethod("nullableText");

        Object value = method.invoke(null);

        assertSame(String.class, method.getReturnType());
        assertNull(value);
    }

    @Test
    void primitiveArrayIsNotConvertedToWrapperArray()
            throws ReflectiveOperationException {
        Method method = ReflectionReturnDemo.Sample.class
                .getMethod("numbers");

        Object value = method.invoke(null);

        assertSame(int[].class, method.getReturnType());
        assertInstanceOf(int[].class, value);
        assertArrayEquals(new int[] {2, 4, 6}, (int[]) value);
    }

    @Test
    void targetExceptionIsNotAResult() throws ReflectiveOperationException {
        Method method = ReflectionReturnDemo.Sample.class
                .getMethod("fail");

        InvocationTargetException ex = assertThrows(
                InvocationTargetException.class,
                () -> method.invoke(null)
        );
        assertInstanceOf(IllegalStateException.class, ex.getCause());
    }
}
```

To verify `touch`'s side effects in a test, add a getter or an injected dependency controlled by the test and confirm the counter increments after the call. The test above verifies the `void → null` form; the standalone program in section 3 also checks the side effect.

A strong test must assert type, value, and error paths. `assertNull(method.invoke(...))` alone is not enough to prove a method is declared `void`.

## 9. Connection with MethodHandle on modern JDKs

Core Reflection `Method.invoke` always has a declared Java return type of `Object`. MethodHandle offers more strongly typed invocation forms:

- `MethodHandle.invokeWithArguments(...)` returns `Object`; primitives are boxed and `void` maps to `null` per this method's specification.
- `MethodHandle.invokeExact(...)` is a *signature-polymorphic* call: call-site parameter types and return type must match the handle's `MethodType` exactly. Primitive results do not have to pass through an `Object`; a `void` call can be a statement.

The example below assumes `ReflectionReturnDemo.Sample` from section 3 exists:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class MethodHandleResultDemo {
    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle twice = lookup.findStatic(
                ReflectionReturnDemo.Sample.class,
                "twice",
                MethodType.methodType(int.class, int.class)
        );
        MethodHandle touch = lookup.findStatic(
                ReflectionReturnDemo.Sample.class,
                "touch",
                MethodType.methodType(void.class)
        );

        Object boxed = twice.invokeWithArguments(21);
        Object noValue = touch.invokeWithArguments();
        if (!(boxed instanceof Integer) || !boxed.equals(42)
                || noValue != null) {
            throw new AssertionError("invokeWithArguments contract mismatch");
        }

        int exact = (int) twice.invokeExact(21);
        touch.invokeExact(); // Call site has void return type.
        System.out.println("exact=" + exact);
    }
}
```

The `(int)` cast at the `invokeExact` site specifies the call-site return type; if the actual handle has a different return type, the call can throw `WrongMethodTypeException`. MethodHandle generally propagates target method exceptions under its own rules; do not assume `InvocationTargetException` always appears as with `Method.invoke`.

Do not invoke `invokeExact` and cast every result to `Object` to reason about `void`. The two APIs serve two different invocation mechanisms; the `void → null` rule at the beginning of this lesson applies to `Method.invoke` and `MethodHandle.invokeWithArguments`.

## 10. Common mistakes and fixes

| Mistake | Why is it wrong? | How to check/fix |
| --- | --- | --- |
| Seeing `null` and concluding the method returns `void` | Reference methods can also return `null` | Check `getReturnType() == void.class` |
| Seeing a method declared `int` and casting the result directly to `Long` | `invoke` boxes using `Integer` | Check wrapper matching the declared type |
| Assuming `int[]` turns into `Integer[]` | Primitive arrays are already objects | Check `result instanceof int[]` |
| Calling `result.getClass()` without checking `null` | `void` and null references cause NPE | Guard with `result == null` first |
| Using `isPrimitive()` to confirm one of the eight types while forgetting `void` | `void.class.isPrimitive()` is also `true` | Compare `void.class` first |
| Confusing `Void.class` with `void.class` | One is a reference class, the other a pseudo-type | Use `method.getReturnType()` |
| Swallowing `InvocationTargetException` and returning `null` | Hides target method failures | Extract `getCause()` and handle/rethrow |
| Passing `null` receiver to an instance method | Reflection throws NPE | Pass an actual instance object |
| Thinking a `void` method has no side effects | `void` only describes the return type | Test state, logs, or side effects appropriately |
| Applying `invokeExact` rules identically to `Method.invoke` | MethodHandle call sites have their own type contract | Check `MethodType` and invocation style |

## 11. Verification checklist in projects

When writing a metadata-driven method invocation adapter, use this checklist:

1. Read `getReturnType()` before interpreting the return value.
2. Branch separately for `void.class`.
3. For primitives, check the wrapper and unbox the exact type; do not cast to the wrong wrapper.
4. For references, allow `null` if the method contract allows it.
5. For primitive arrays, keep the exact array type; do not unintentionally box elements.
6. Distinguish errors during Reflection invocation from exceptions thrown by the target method.
7. Test static/instance methods, primitive/void/reference returns, and an error path.
8. Add MethodHandle only when genuinely needed and test its invocation style separately.

### Self-practice exercises

1. Write a method returning `boolean` and use `Method.invoke` to verify the result is `Boolean.TRUE`.
2. Write a method returning `double` `0.0`; explain why the result is still non-`null`.
3. Create two methods: one returning `void`, one returning `String` that always `return null`. Compare `invoke` results and `getReturnType()`.
4. Write a method returning `Void`. Why is `getReturnType() == void.class` `false` even though it typically returns `null`?
5. Write a method returning `int[]`. Compare `result.getClass()` with `int[].class` and `Integer[].class`.
6. Intentionally pass `null` as the argument for an `int` parameter; explain what exception occurs before the target method runs.
7. Write a `void` method with a side effect; verify both the side effect and the `null` result.
8. Write a method returning `int` that throws `IllegalStateException`; extract the cause from `InvocationTargetException`.
9. Try `invokeWithArguments` and `invokeExact` on handles returning `int`/`void`; distinguish call styles and results.

## 12. Official references

- [Method.invoke — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html#invoke(java.lang.Object,java.lang.Object...)): contract for boxing primitive results, `null` for `void`, preserving primitive arrays, and exceptions from target methods.
- [Class.isPrimitive — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#isPrimitive()): primitive check and the `void.class` case.
- [Void — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Void.html): distinguishing `java.lang.Void`, `Void.TYPE`, and `void.class`.
- [InvocationTargetException — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/InvocationTargetException.html): exceptions thrown by the target method and retrieving the cause via `getCause()`.
- [MethodHandle — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeWithArguments`, `invokeExact`, call-site types, and conversion rules.

**Remember:** `Method.invoke` returns `Object`. Primitive results are boxed into the exact wrapper; normally completing `void` methods return `null`; primitive arrays are kept intact. A `null` value by itself cannot tell the method's declared return type, because reference methods can also return `null`. Read `getReturnType()` and handle exceptions separately to verify the contract accurately.
