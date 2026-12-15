# Primitive Narrowing, Wrong Argument Count or Type, and IllegalArgumentException

## 1. Problem: reflective calls are only fully checked at runtime

In Java, regular method invocations are checked by the compiler against the method signature. When using Core Reflection, you can retrieve a `java.lang.reflect.Method` or `Constructor`, then pass arguments as `Object...` at runtime.

Example:

```java
import java.lang.reflect.Method;

public class ReflectionIntro {
    public static long doubleValue(long number) {
        return number * 2;
    }

    public static void main(String[] args) throws Exception {
        Method method = ReflectionIntro.class.getMethod(
            "doubleValue", long.class
        );

        Object result = method.invoke(null, Integer.valueOf(7));
        System.out.println(result); // 14, result type is Long
    }
}
```

The declared parameter is `long`, while the actual argument is `Integer`. The call still succeeds: reflection unboxes `Integer` to `int`, then performs **primitive widening** from `int` to `long`.

Conversely, reflection **does not automatically perform primitive narrowing** from `int` to `byte`, even when the numeric value is `7` and fits within `byte`'s range.

If the argument count is wrong, a type cannot convert, or narrowing is required, `Method.invoke` and `Constructor.newInstance` can throw `IllegalArgumentException` right at the argument-checking step.

This is the public contract of Java Reflection, still applicable on modern JDKs including JDK 27. Java 18 changed Core Reflection's internal implementation via JEP 416, without removing these argument conversion rules.

## 2. Related APIs and error points

| API | Function | Cases related to IllegalArgumentException |
| --- | --- | --- |
| `Method.invoke(receiver, args...)` | Invoke a method via reflection. | Wrong argument count, wrong type, unboxing failure, requires primitive narrowing, wrong receiver type. |
| `Constructor.newInstance(args...)` | Create an object via the chosen constructor. | Wrong argument count/type, unboxing failure, or requires primitive narrowing. |
| `Field.set(receiver, value)` | Write a field value. | Value cannot convert to field type via identity or widening; wrong receiver type. |
| `Array.set(array, index, value)` | Write an array element via reflection. | Wrong array/value type or incompatible conversion. |
| `Field.getInt`, `Array.getInt`, and typed variants | Read primitive data as the specified target type. | Conversion requires narrowing or source type is incompatible. |

This lesson focuses first on `Method.invoke` and `Constructor.newInstance`, then compares with `Field` and `Array` to show consistent rules.

> `IllegalArgumentException` is an unchecked exception. Thus it need not appear in the `throws` clause of `Method.invoke`'s signature, even though Javadoc explicitly documents this case under Throws.

## 3. Primitive widening and primitive narrowing

### 3.1. Allowed primitive widening

Widening primitive conversion converts from a source primitive type to a wider target type under the Java Language Specification.

Standard widening directions:

| Source type | Allowed widening target types |
| --- | --- |
| `byte` | `short`, `int`, `long`, `float`, `double` |
| `short` | `int`, `long`, `float`, `double` |
| `char` | `int`, `long`, `float`, `double` |
| `int` | `long`, `float`, `double` |
| `long` | `float`, `double` |
| `float` | `double` |
| `double` | No primitive numeric widening to another type. |
| `boolean` | Identity conversion with `boolean` only; does not convert to numeric types. |

Example of a method taking `long`:

```java
public static long acceptLong(long value) {
    return value;
}
```

`Byte`, `Short`, `Character`, `Integer`, or `Long` values can be unboxed and widened if needed to match a `long` parameter.

```java
Method method = Example.class.getMethod("acceptLong", long.class);

method.invoke(null, Byte.valueOf((byte) 5));      // OK
method.invoke(null, Short.valueOf((short) 5));    // OK
method.invoke(null, Integer.valueOf(5));         // OK
method.invoke(null, Long.valueOf(5L));           // OK
```

The examples assume `Example` is a public class with the public static `acceptLong` method shown above.

Widening is a **type-based** rule, not a promise that every numeric value keeps full precision. For instance, `long` to `float` is valid widening in Java, yet can still lose precision for large integers.

### 3.2. Rejected primitive narrowing

Narrowing is conversion in a direction that can lose value range or precision, for example:

- `int` to `short` or `byte`.
- `long` to `int`.
- `double` to `float`.
- `float` to `long`.
- `short` to `char` or vice versa.

Suppose a method takes `byte`:

```java
public static byte acceptByte(byte value) {
    return value;
}
```

The following call is rejected:

```java
Method method = Example.class.getMethod("acceptByte", byte.class);

method.invoke(null, Integer.valueOf(7));
// IllegalArgumentException: requires narrowing from int to byte
```

The value `7` fits inside `byte`'s range, yet reflection does not inspect the value to shrink the type. It checks whether a valid conversion exists from the unboxed source primitive type (`int`) to the target parameter type (`byte`).

This is very easy to confuse with compile-time constant assignment syntax:

```java
byte valid = 7; // Valid: constant narrowing in an assignment context.
```

Reflective calls do not apply that special assignment-context rule. Under the JLS, a method invocation context has no implicit narrowing of integer constant expressions.

### 3.3. Explicit cast before invoking

If you genuinely want to pass an `int` value to a method taking `byte`, decide the conversion on the caller side:

```java
int value = 7;
byte converted = (byte) value;

method.invoke(null, Byte.valueOf(converted)); // OK
```

For data that might exceed the range, check first to avoid truncation or sign flipping:

```java
static byte toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        throw new IllegalArgumentException(
            "Value is outside the byte range: " + value
        );
    }
    return (byte) value;
}
```

Then:

```java
byte converted = toByteExact(127);
method.invoke(null, Byte.valueOf(converted));
```

At that point, narrowing happens **explicitly and under control in the caller's code**. Reflection simply receives a `Byte` argument matching the `byte` parameter.

For `long` to `int`, you can use `Math.toIntExact(long)` to detect overflow instead of casting directly.

## 4. Boxing, unboxing, and reference conversion

`Method.invoke` has the signature:

```java
Object invoke(Object obj, Object... args)
```

Elements in `args` are object references. Consequently, when passing a primitive from Java source into `invoke`, the compiler typically boxes it into a wrapper first.

Example:

```java
method.invoke(null, 5);
```

The value `5` has primitive type `int` in the source expression; at the `invoke` call site it is boxed into `Integer`. Reflection then unboxes it to `int` and can widen it to match the target parameter.

### 4.1. Primitive and wrapper parameters differ

Consider two methods:

```java
public static void takesLong(long value) {
}

public static void takesLongObject(Long value) {
}
```

The two signatures are not the same:

| Target parameter type | Argument `Integer.valueOf(5)` | Outcome |
| --- | --- | --- |
| `long` | Unboxes `Integer` to `int`, widens to `long`. | Valid. |
| `Long` | `Integer` is not an instance of `Long`. | `IllegalArgumentException`. |
| `Number` | `Integer` is a subclass of `Number`. | Valid via widening reference. |
| `Object` | `Integer` is an object. | Valid. |

Crucially, reflection does not create a new `Long` wrapper from an `Integer` wrapper just because both hold numbers.

### 4.2. Null for references and primitives

If a method takes a reference parameter like `String`, `null` is a valid argument:

```java
Method text = Example.class.getMethod("echo", String.class);
text.invoke(null, (Object) null); // Sends exactly one null argument.
```

If a method takes a primitive such as `int` or `long`, `null` cannot be unboxed to a primitive:

```java
Method number = Example.class.getMethod("acceptLong", long.class);
number.invoke(null, (Object) null);
// IllegalArgumentException: unboxing conversion fails.
```

The `(Object) null` cast here has a clear purpose: it represents a single `null` element in the target method's argument list.

Do not confuse it with `(Object[]) null` — that passes a `null` argument array, interpreted as zero arguments when the underlying method has no parameters.

### 4.3. No automatic parsing of `String` into numbers

A method with an `int` parameter does not accept the string `"42"` just because it could be read as a number:

```java
Method number = Example.class.getMethod("acceptLong", long.class);
number.invoke(null, "42"); // IllegalArgumentException
```

Parse and validate the data beforehand:

```java
long value = Long.parseLong("42");
number.invoke(null, Long.valueOf(value)); // OK
```

If the string is invalid, `Long.parseLong` throws `NumberFormatException`. That is an error from the caller's parsing step, not a conversion performed inside `Method.invoke`.

## 5. Wrong number of arguments

A `Method` has been retrieved for a specific signature. When calling `invoke`, the number of elements in the argument array must match the number of formal parameters of that method.

Example:

```java
public static int add(int left, int right) {
    return left + right;
}
```

Retrieve the method:

```java
Method add = Example.class.getMethod(
    "add", int.class, int.class
);
```

Cases:

```java
add.invoke(null, 1, 2);      // OK: 2 arguments.
add.invoke(null, 1);         // IllegalArgumentException: missing 1.
add.invoke(null, 1, 2, 3);   // IllegalArgumentException: 1 extra.
add.invoke(null);            // IllegalArgumentException: missing 2.
```

You can check the count and order of parameter types before calling:

```java
System.out.println(add.getParameterCount()); // 2
System.out.println(
    java.util.Arrays.toString(add.getParameterTypes())
);
// [int, int]
```

`getParameterCount()` and `getParameterTypes()` are much more reliable diagnostics than guessing from the method name.

### 5.1. The receiver is not part of `args`

The first parameter of `Method.invoke`, `obj`, is the receiver used for instance methods. It does not count toward the formal parameter count of the target method.

Example:

```java
public int addOne(int value) {
    return value + 1;
}
```

Correct call:

```java
Example receiver = new Example();
Method m = Example.class.getMethod("addOne", int.class);

m.invoke(receiver, 10); // OK: receiver + one int argument.
```

`m.getParameterCount()` returns `1`, not `2`.

### 5.2. Constructors also check arity

Constructors have a similar contract:

```java
public class Invoice {
    private final long amount;

    public Invoice(long amount) {
        this.amount = amount;
    }

    public long amount() {
        return amount;
    }
}
```

Retrieve constructor and invoke:

```java
Constructor<Invoice> ctor =
    Invoice.class.getConstructor(long.class);

Invoice invoice = ctor.newInstance(Integer.valueOf(20));
// OK: Integer -> int -> long.

ctor.newInstance();
// IllegalArgumentException: missing one argument.

ctor.newInstance(20L, "extra");
// IllegalArgumentException: one extra argument.
```

Some constructors have hidden language-generated parameters, such as a non-static inner class constructor needing an enclosing instance. If the count differs from expectations, inspect `Constructor`'s `getParameterCount()` and `getParameterTypes()` instead of relying on the signature visible in source code.

## 6. Distinguishing method lookup from method invocation

`Class.getMethod` or `getDeclaredMethod` needs the **exact** name and formal parameter types to locate the right method.

Suppose a class has:

```java
public static long acceptLong(long value) {
    return value;
}
```

Lookup by exact signature:

```java
Method method = Example.class.getMethod("acceptLong", long.class);
```

Lookup with `int.class`:

```java
Example.class.getMethod("acceptLong", int.class);
// NoSuchMethodException: no int parameter overload.
```

This does not contradict the fact that an `Integer` can be passed when invoking `method.invoke` on `acceptLong(long)`.

Two distinct stages:

| Stage | Input | Behavior |
| --- | --- | --- |
| Lookup | Method name and `Class` array of formal parameter types. | Searches declared signature; does not pick overloads via widening. |
| Invocation | Selected `Method`, receiver, and actual values. | Checks arity/types, applies allowed conversions, and only then calls the method. |

There is no dynamic overload resolution just because you are using reflection. If a class has both `process(int)` and `process(long)`, you must pick the right `Method` first and then invoke.

## 7. Varargs: a method with `...` still has one array parameter

Two varargs levels are easily confused:

1. `Method.invoke(Object obj, Object... args)` is itself varargs on the caller side.
2. The underlying method you invoke may also declare `String...` or `int...`.

Example:

```java
public static int countNames(String... names) {
    return names.length;
}
```

In the JVM, this method's signature has one `String[]` parameter:

```java
Method m = Example.class.getMethod(
    "countNames", String[].class
);

System.out.println(m.isVarArgs());        // true
System.out.println(m.getParameterCount()); // 1
```

Correct invocation: pass a `String[]` array as **one element** in `Method.invoke`'s `Object...` list:

```java
String[] names = {"An", "Binh"};
Object result = m.invoke(null, (Object) names);
System.out.println(result); // 2
```

Or wrap arguments explicitly:

```java
m.invoke(null, new Object[] {names}); // OK.
```

Whereas:

```java
m.invoke(null, "An", "Binh");
// IllegalArgumentException: underlying method only has one String[] parameter.
```

Reflection does not automatically pack two separate arguments into a `String[]` array for the target method's varargs.

### 7.1. Why is an `(Object)` cast needed for the array?

An uncast call like the following can be interpreted by the compiler as passing the `String[]` array to serve as `Method.invoke`'s own `Object...` list:

```java
m.invoke(null, names);
```

Because `String[]` is also an `Object[]`, the compiler can treat each string element as an individual argument to `invoke`. That easily leads to wrong count or wrong type errors.

Casting `(Object) names` tells the compiler explicitly that you are passing **one argument**, and that argument is an object whose runtime type is `String[]`.

Similarly, when the target method is `main(String[] args)`, the familiar reflection call is:

```java
mainMethod.invoke(null, (Object) new String[]{"alpha", "beta"});
```

### 7.2. Null array vs. one null argument

For a zero-parameter target method:

```java
Method noArgs = Example.class.getMethod("ping");

noArgs.invoke(null);                     // OK.
noArgs.invoke(null, new Object[0]);       // OK.
noArgs.invoke(null, (Object[]) null);    // OK: treated as zero arguments.
```

For a target method requiring one reference argument:

```java
Method echo = Example.class.getMethod("echo", String.class);

echo.invoke(null, (Object) null);        // OK: exactly one null argument.
echo.invoke(null, (Object[]) null);      // IllegalArgumentException: 0 arguments.
```

This difference concerns **how `Method.invoke` packages its argument array**, before the target method's body is involved.

## 8. Wrong receiver: instance method vs. static method

If the underlying method is an instance method, `invoke`'s `obj` parameter must be an instance compatible with the class/interface declaring the method.

Example:

```java
Method instance = Example.class.getMethod("addOne", int.class);

instance.invoke(new Example(), 5); // OK.
instance.invoke("wrong receiver", 5);
// IllegalArgumentException: wrong receiver type.

instance.invoke(null, 5);
// NullPointerException: null receiver for instance method.
```

If the underlying method is static, `obj` is unused and may be `null`:

```java
Method staticMethod = Example.class.getMethod(
    "acceptLong", long.class
);

staticMethod.invoke(null, 5); // OK.
```

Distinguish:

- Wrong receiver type for an instance method → `IllegalArgumentException`.
- `null` receiver for an instance method → `NullPointerException`.
- Invalid argument for a primitive parameter → typically `IllegalArgumentException`.
- Looking up a nonexistent method name/signature → `NoSuchMethodException` at lookup time.

## 9. Separating pre-call errors from errors inside the target method

This is one of the most important points in exception handling.

Suppose the target method itself throws `IllegalArgumentException`:

```java
public static int validatePositive(int value) {
    if (value <= 0) {
        throw new IllegalArgumentException("value must be positive");
    }
    return value;
}
```

When reflection accepts a valid argument count and type, the target method runs and throws:

```java
Method m = Example.class.getMethod(
    "validatePositive", int.class
);

m.invoke(null, 0);
```

The exception emerging from `Method.invoke` in this situation is **`InvocationTargetException`**. The root cause lies in `getCause()` (or `getTargetException()`) and is the target method's `IllegalArgumentException("value must be positive")`.

Conversely:

```java
m.invoke(null, "not a number");
```

has the wrong argument type, so the reflection layer itself throws `IllegalArgumentException` before the target method is called. There is no `InvocationTargetException` in this case.

| Situation | Outer exception | Did target method run? |
| --- | --- | --- |
| Missing/extra arguments. | `IllegalArgumentException`. | No. |
| Requires primitive narrowing. | `IllegalArgumentException`. | No. |
| Reference argument of wrong type. | `IllegalArgumentException`. | No. |
| Target method actively throws `IllegalArgumentException`. | `InvocationTargetException`, cause is `IllegalArgumentException`. | Yes. |
| Target method throws `IOException` or another exception. | `InvocationTargetException`, cause is target exception. | Yes. |
| Method lacks access permission. | `IllegalAccessException` or corresponding access error. | No. |

If you only `catch (IllegalArgumentException)` around `invoke`, you **do not directly catch** business errors wrapped inside `InvocationTargetException`.

Explicit handling example:

```java
try {
    Object result = m.invoke(null, 0);
    System.out.println(result);
} catch (java.lang.reflect.InvocationTargetException ex) {
    Throwable targetFailure = ex.getCause();
    System.err.println(
        "Method body failed: " + targetFailure
    );
} catch (IllegalArgumentException ex) {
    System.err.println(
        "Reflection arguments invalid: " + ex
    );
} catch (IllegalAccessException ex) {
    System.err.println(
        "Method is not accessible: " + ex
    );
}
```

Do not rely on exception message strings to determine contracts. Messages and stack traces can differ across JDKs or implementations.

## 10. Complete lab program: `Method.invoke`

Save the following code as `ReflectionArgumentContractDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public class ReflectionArgumentContractDemo {
    public static final class Api {
        public static long widen(long value) {
            return value + 1;
        }

        public static byte acceptByte(byte value) {
            return value;
        }

        public static String echo(String value) {
            return value;
        }

        public static String join(String left, String right) {
            return left + "-" + right;
        }

        public static int count(String... values) {
            return values.length;
        }

        public static int throwFromBody(int value) {
            throw new IllegalArgumentException(
                "Invalid business value: " + value
            );
        }

        public int instance(int value) {
            return value;
        }
    }

    @FunctionalInterface
    interface CheckedCall {
        Object run() throws Exception;
    }

    private static void attempt(String label, CheckedCall call) {
        try {
            System.out.println(label + " -> " + call.run());
        } catch (InvocationTargetException ex) {
            System.out.println(
                label + " -> InvocationTargetException, cause="
                + ex.getCause().getClass().getSimpleName()
            );
        } catch (IllegalArgumentException ex) {
            System.out.println(label + " -> IllegalArgumentException");
        } catch (Exception ex) {
            System.out.println(
                label + " -> " + ex.getClass().getSimpleName()
            );
        }
    }

    public static void main(String[] args) throws Exception {
        Method widen = Api.class.getMethod("widen", long.class);
        Method byteMethod = Api.class.getMethod(
            "acceptByte", byte.class
        );
        Method echo = Api.class.getMethod("echo", String.class);
        Method join = Api.class.getMethod(
            "join", String.class, String.class
        );
        Method count = Api.class.getMethod(
            "count", String[].class
        );
        Method body = Api.class.getMethod(
            "throwFromBody", int.class
        );
        Method instance = Api.class.getMethod(
            "instance", int.class
        );

        attempt("int -> long", () ->
            widen.invoke(null, Integer.valueOf(7)));

        attempt("double -> long", () ->
            widen.invoke(null, Double.valueOf(7.0)));

        attempt("int -> byte", () ->
            byteMethod.invoke(null, Integer.valueOf(7)));

        attempt("Byte -> byte", () ->
            byteMethod.invoke(null, Byte.valueOf((byte) 7)));

        attempt("wrong reference type", () ->
            echo.invoke(null, Integer.valueOf(7)));

        attempt("reference null", () ->
            echo.invoke(null, (Object) null));

        attempt("too few arguments", () ->
            join.invoke(null, "A"));

        attempt("too many arguments", () ->
            join.invoke(null, "A", "B", "C"));

        attempt("varargs flattened", () ->
            count.invoke(null, "A", "B"));

        attempt("varargs packed", () ->
            count.invoke(null, (Object) new String[]{"A", "B"}));

        attempt("wrong receiver", () ->
            instance.invoke("wrong", 7));

        attempt("null receiver", () ->
            instance.invoke(null, 7));

        attempt("exception from body", () ->
            body.invoke(null, 0));
    }
}
```

Compile and run on a modern JDK:

```sh
javac ReflectionArgumentContractDemo.java
java ReflectionArgumentContractDemo
```

Expected result by case label:

| Case | Outcome |
| --- | --- |
| `int -> long` | `8`. |
| `double -> long` | `IllegalArgumentException`. |
| `int -> byte` | `IllegalArgumentException`. |
| `Byte -> byte` | `7`. |
| `wrong reference type` | `IllegalArgumentException`. |
| `reference null` | `null`. |
| `too few arguments` | `IllegalArgumentException`. |
| `too many arguments` | `IllegalArgumentException`. |
| `varargs flattened` | `IllegalArgumentException`. |
| `varargs packed` | `2`. |
| `wrong receiver` | `IllegalArgumentException`. |
| `null receiver` | `NullPointerException`. |
| `exception from body` | `InvocationTargetException`, cause is `IllegalArgumentException`. |

The program intentionally uses public methods and a public nested class so it does not have to alter access via `setAccessible(true)`. This keeps the lab focused on argument contracts.

## 11. `Constructor.newInstance`: same conversion rules, different API

`Constructor.newInstance(Object... initargs)` also unboxes wrappers and allows the corresponding method invocation conversions.

Complete example:

```java
import java.lang.reflect.Constructor;

public class ReflectionConstructorDemo {
    public static class Item {
        private final long count;

        public Item(long count) {
            this.count = count;
        }

        public long count() {
            return count;
        }
    }

    public static void main(String[] args) throws Exception {
        Constructor<Item> ctor =
            Item.class.getConstructor(long.class);

        Item item = ctor.newInstance(Integer.valueOf(12));
        System.out.println(item.count()); // 12

        try {
            ctor.newInstance(Double.valueOf(12.0));
        } catch (IllegalArgumentException ex) {
            System.out.println("Narrowing is not supported");
        }

        try {
            ctor.newInstance(); // Passing no arguments.
        } catch (IllegalArgumentException ex) {
            System.out.println("Wrong argument count");
        }
    }
}
```

The constructor requires a `long`, so `Integer -> int -> long` is valid, while `Double -> double -> long` is narrowing and rejected.

If **code inside the constructor** throws an exception, the reflective `Constructor.newInstance` call wraps that exception in `InvocationTargetException`, just like `Method.invoke`.

If the constructor is looked up with `getConstructor` for a nonexistent signature, the error is `NoSuchMethodException` at lookup time. Enum constructors cannot be invoked to instantiate enum constants this way, because `newInstance` has a specific rule rejecting enums.

## 12. `Field.set` and `Array.set`: matching widening/narrowing rules

This contract does not appear only when invoking methods or constructors. Core Reflection also allows reading/writing fields and array elements.

### 12.1. `Field.set`

```java
import java.lang.reflect.Field;

public class ReflectionFieldDemo {
    public static class Holder {
        public long total;
        public byte small;
    }

    public static void main(String[] args) throws Exception {
        Holder holder = new Holder();

        Field total = Holder.class.getField("total");
        total.set(holder, Integer.valueOf(8)); // int -> long, OK.
        System.out.println(holder.total);       // 8

        Field small = Holder.class.getField("small");
        try {
            small.set(holder, Integer.valueOf(8));
        } catch (IllegalArgumentException ex) {
            System.out.println("Cannot narrow int to byte");
        }

        small.set(holder, Byte.valueOf((byte) 8)); // OK.
        System.out.println(holder.small);          // 8
    }
}
```

`Field.set` unboxes the argument if the field has a primitive type and then permits identity or widening conversions. There is no automatic primitive narrowing.

If the field is an instance field and the receiver has the wrong type, `Field.set` can throw `IllegalArgumentException`. If the receiver is `null` for an instance field, the error is `NullPointerException`.

`final` or inaccessible fields are also governed by their own write-permission rules. Do not modify modifiers or cross module boundaries just to force a `set` operation to succeed.

### 12.2. `Array.set`

```java
import java.lang.reflect.Array;

public class ReflectionArrayDemo {
    public static void main(String[] args) {
        int[] values = new int[2];

        Array.set(values, 0, Short.valueOf((short) 3));
        System.out.println(values[0]); // 3, short -> int.

        try {
            Array.set(values, 1, Long.valueOf(3L));
        } catch (IllegalArgumentException ex) {
            System.out.println("Cannot narrow long to int");
        }

        Array.set(values, 1, Integer.valueOf(3));
        System.out.println(values[1]); // 3
    }
}
```

When an array has a primitive element type, `Array.set` unboxes the wrapper and accepts only appropriate conversions. A `long` cannot be automatically narrowed to `int`.

Variants like `Array.setLong` or `Array.getInt` also follow the primitive widening rules documented in the API. Out-of-bounds indices cause `ArrayIndexOutOfBoundsException`; a `null` array causes `NullPointerException`. Those are distinct from `IllegalArgumentException` caused by invalid conversions.

## 13. Generic types are not checked as concrete types at `Method.invoke`

For a generic parameter like `List<String>`, the runtime signature uses the erased type, usually `List`.

```java
public static void consume(java.util.List<String> names) {
    for (String name : names) {
        System.out.println(name.toUpperCase());
    }
}
```

At the reflection step, `getParameterTypes()` sees runtime type `List.class`. If the caller passes a `List<Integer>`, the reference type check may accept it because the object is still a `List` at runtime. When the body tries to use an element as a `String`, an exception can arise **inside the target method**.

Therefore, `IllegalArgumentException` at the reflection check step does not replace validating collection contents and the application's generic contracts. For data from JSON or external sources, validate thoroughly before invoking.

## 14. Diagnosing by error kind, not by message text

When encountering an error, separate by stage:

```text
Lookup Method / Constructor
          |
          +-- Signature not found --> NoSuchMethodException
          |
          v
Check receiver / access
          |
          +-- Null receiver for instance --> NullPointerException
          +-- Wrong receiver type --> IllegalArgumentException
          +-- Insufficient permission --> IllegalAccessException / access error
          |
          v
Check argument count and types
          |
          +-- Wrong arity --> IllegalArgumentException
          +-- Unboxing failed --> IllegalArgumentException
          +-- Narrowing / incompatible type --> IllegalArgumentException
          |
          v
Run method / constructor body
          |
          +-- Body throws exception --> InvocationTargetException (cause is root error)
          |
          v
Return result
```

Note that processes such as class initialization can throw `ExceptionInInitializerError` under the API contract. The diagram focuses on common errors related to arguments and invocation.

### 14.1. Diagnostic information to record when debugging

Record:

- Selected class, method, or constructor name.
- `getParameterCount()` and `getParameterTypes()`.
- `isVarArgs()` and the final array parameter type.
- Actual element count in `Object[]` passed to invocation.
- Runtime type of each argument, e.g., `Integer`, `Long`, `String[]`, or `null`.
- Whether the receiver is `null` or an instance of which class.
- Outermost exception and `getCause()` if it is `InvocationTargetException`.

Example argument diagnostic helper:

```java
static void printArguments(java.lang.reflect.Method method, Object[] args) {
    System.out.println("Method: " + method);
    System.out.println("Formal: " +
        java.util.Arrays.toString(method.getParameterTypes()));

    System.out.println("Varargs: " + method.isVarArgs());
    System.out.println("Actual count: " + args.length);

    for (int i = 0; i < args.length; i++) {
        Object arg = args[i];
        System.out.println(i + ": " +
            (arg == null ? "null" : arg.getClass().getTypeName()));
    }
}
```

This helper does not resolve every conversion case by itself; it helps you observe the exact signature and data that reflection will check. In production systems, do not write secrets or personal data to logs merely for diagnostics.

## 15. Common real-world mistakes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Method taking `byte` rejects `Integer(7)` with IAE. | `int -> byte` is narrowing, even though value is in range. | Range-check, cast explicitly, and pass `Byte`. |
| Method taking `long` rejects `Double(7.0)` with IAE. | `double -> long` is narrowing. | Choose explicit rounding/range-checking rules before converting. |
| Method taking `Long` rejects `Integer` with IAE. | Two wrappers are distinct reference types. | Use `Long.valueOf(...)` if appropriate to contract. |
| Method taking primitive rejects `null`. | Cannot unbox `null` to primitive. | Supply a valid primitive value or change API to reference type if null is allowed. |
| Method taking two parameters receives only one. | Wrong arity. | Check `getParameterCount()`. |
| Passing `String[]` array hits wrong arity. | `Method.invoke`'s varargs may flatten the array. | Use `(Object) names` or `new Object[]{names}`. |
| Method has `String...` parameter yet individual strings are passed. | Target actually has one `String[]` parameter. | Pack strings into an array of the right type. |
| Lookup with `int.class` for method taking `long` fails. | Lookup requires exact formal signature. | Use `long.class`; widening happens at invoke time. |
| Instance method called with `null` receiver. | No object to dispatch on. | Pass a valid receiver. |
| Wrong receiver type. | Receiver is not an instance of the declaring class/interface. | Check `method.getDeclaringClass()`. |
| Target method throws `IllegalArgumentException` but catching IAE misses it. | Body error is wrapped in `InvocationTargetException`. | Catch the wrapper and inspect `getCause()`. |
| Reflection call succeeds, then casting result fails. | Primitive result is boxed, e.g., `long` becomes `Long`. | Check `getReturnType()` and cast to the right type. |

## 16. Safe design rules for reflection callers

When input data comes from configuration, JSON, CLI, or plugins:

1. **Select Method/Constructor by exact signature.** Do not use reflection to guess overloads from runtime values.
2. **Compare arity before invoking.** Use `getParameterCount()` and the contents of `Object[]`.
3. **Package varargs with the exact array type.** Remember `Method.invoke` is also varargs.
4. **Normalize numeric input explicitly.** Parse strings, range-check, and decide casts or rounding if needed.
5. **Do not expect reflection to auto-narrow.** In-range numeric values do not alter type-based conversion rules.
6. **Match null against primitive/reference.** Primitives do not accept null; references can accept null.
7. **Distinguish reflection errors from business errors.** Catch `InvocationTargetException` separately and inspect cause.
8. **Respect module access contracts.** Use public members or a valid access mechanism; do not try to modify JDK internals.
9. **Do not depend on exception messages.** Classify by exception type and input state.
10. **Test a matrix of valid and invalid cases.** Include widening, narrowing, wrong arity, wrong type, null, varargs, and target exceptions.

Do not use `MethodHandle` or other casting mechanisms merely to dodge the `Method.invoke` contract. `java.lang.invoke` APIs have their own adaptation rules and exceptions; if switching to them, read their contract instead of mechanically applying Core Reflection rules.

## 17. Self-check exercises

1. Write method `acceptLong(long)` and try passing `Byte`, `Integer`, `Long`, and `Double` via `Method.invoke`. Explain each case's result.
2. Write method `acceptByte(byte)` and pass `Integer.valueOf(7)`. Why does an error occur even though `7` is within byte range?
3. Convert `int` to `byte` with a range check before invoking.
4. Write a two-parameter method. Test one fewer and one extra argument; observe the exceptions.
5. Use `getParameterCount()` and `getParameterTypes()` to print the method's runtime signature.
6. Write one method taking `String` and one taking `int`. Try passing `null` with `(Object) null` cast; compare the two outcomes.
7. Write a method taking `String...`. Compare `m.invoke(null, "A", "B")` with `m.invoke(null, (Object) new String[]{"A","B"})`.
8. Use `getMethod` to look up `int.class` on a method whose only parameter is `long.class`. Identify the exception at lookup.
9. Call an instance method with a valid receiver, wrong-type receiver, and `null`. Distinguish `IllegalArgumentException` from `NullPointerException`.
10. Have the target method itself throw `IllegalArgumentException`. Catch `InvocationTargetException` and read the root cause.
11. Create a constructor taking `long` and test passing `Integer`, `Double`, and zero arguments.
12. Test `Field.set` on `long` and `byte` fields with `Integer`; explain why one is accepted and the other rejected.
13. Test `Array.set` with `Short` and `Long` on an `int[]` array; record the outcomes.
14. Build a test matrix ensuring results do not change when upgrading the JDK in your project.

**Completion criteria:** you can distinguish primitive widening from narrowing, explain why narrowing is not automatic in Core Reflection, predict `IllegalArgumentException` for wrong arity/argument types, pack varargs properly, and separate reflection exceptions from `InvocationTargetException` coming from the target method/constructor.

## 18. References

- [Oracle Java SE 27 — Method API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html): contract of `Method.invoke`, narrowing/widening, receiver, unboxing, wrong count/type, and `InvocationTargetException`.
- [Oracle Java SE 27 — Constructor API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Constructor.html): contract of `Constructor.newInstance`, arity, unboxing, widening/narrowing, and target constructor exceptions.
- [Oracle Java SE 27 — Field API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Field.html): `Field.set`, identity/widening conversion, receiver, and access checks.
- [Oracle Java SE 27 — Array API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Array.html): `Array.set` and typed accessors, widening/narrowing of primitive arrays.
- [Oracle Java SE 27 — Java Language Specification, Chapter 5](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-5.html): conversion kinds, method invocation context, and differences from assignment context.
- [Oracle Java SE 27 — Executable API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Executable.html): `getParameterCount()`, `getParameterTypes()`, and `isVarArgs()`.
- [Oracle Java Tutorials — Invoking Methods](https://docs.oracle.com/javase/tutorial/reflect/member/methodInvocation.html): practical examples of array packing in `Method.invoke`.
- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): context of the Java 18 implementation change; Core Reflection API contracts remain the standard to verify.
