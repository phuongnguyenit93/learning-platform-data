# MethodType.methodType(): Declaring Return Type and Parameter Type Order

## 1. Why Does `MethodType` Require Exact Types and Exact Order?

With traditional reflection, developers are often used to looking up a method by name and parameter types. When using `java.lang.invoke.MethodHandle`, an invocation signature is also described by a `java.lang.invoke.MethodType` object: it specifies the **return type** and the **parameter type list in exact order**.

For example, given the method:

~~~java
static String describe(int level, String message) {
    return level + ": " + message;
}
~~~

The corresponding method type is created as follows:

~~~java
import java.lang.invoke.MethodType;

MethodType type = MethodType.methodType(
        String.class,  // RETURN type
        int.class,     // first parameter: level
        String.class   // second parameter: message
);

System.out.println(type); // (int,String)String
~~~

Formula to remember:

~~~text
MethodType.methodType(RETURN_TYPE, PARAMETER_TYPE_1, PARAMETER_TYPE_2, ...)
                      ^             ^                 ^
                      return type   first parameter   second parameter
~~~

This is not syntax for declaring a new Java method. `MethodType.methodType(...)` creates a **type descriptor** for lookup, validation, or composition with `MethodHandle`. It contains no method name, no method body, and executes no code by itself.

In the Java 18 module, this covers the `MethodHandle` contract that remains useful on modern JDKs. The `MethodType` API existed prior to Java 18 and remains supported; this lesson uses only current, supported capabilities.

## 2. Reading Both Parts of a MethodType Correctly

Consider the declaration:

~~~java
public static long total(String group, int amount, boolean active) {
    return active ? amount : 0L;
}
~~~

Its type declaration is:

~~~java
MethodType type = MethodType.methodType(
        long.class,
        String.class,
        int.class,
        boolean.class
);
~~~

Read each position in order:

| Position in `methodType(...)` | Value | Role |
| --- | --- | --- |
| First argument | `long.class` | **Return type** of the method. |
| Second argument | `String.class` | Type of parameter 1: `group`. |
| Third argument | `int.class` | Type of parameter 2: `amount`. |
| Fourth argument | `boolean.class` | Type of parameter 3: `active`. |

The compact string representation of `MethodType` is:

~~~text
(String,int,boolean)long
~~~

The types **inside parentheses** represent the parameters in declaration order; the type **after the parentheses** represents the return type. Even though the printed output places the return type at the end, the `methodType(...)` factory call places the return type **first**.

Parameter order is part of the type. The following two descriptors are not equal:

~~~java
MethodType first = MethodType.methodType(
        long.class, String.class, int.class);

MethodType second = MethodType.methodType(
        long.class, int.class, String.class);

System.out.println(first.equals(second)); // false
~~~

Two `MethodType` instances are equal only when their **return types** and **all parameter types at every position** are equal. Parameter names (`group`, `amount`), method names, and declaring class names do not participate in this comparison.

## 3. Common Ways to Call methodType

The `MethodType` class provides overloads for constructing method types without manually concatenating descriptor strings.

| Need | Example | Represented Type |
| --- | --- | --- |
| No parameters | `MethodType.methodType(void.class)` | `()void` |
| Single parameter | `MethodType.methodType(String.class, int.class)` | `(int)String` |
| Multiple parameters | `MethodType.methodType(long.class, String.class, int.class)` | `(String,int)long` |
| Parameter types as an array | `MethodType.methodType(String.class, new Class<?>[] {int.class, String.class})` | `(int,String)String` |
| Parameter types as a `List` | `MethodType.methodType(String.class, List.of(int.class, String.class))` | `(int,String)String` |

The first argument is **always** the return type, even when passing parameters via an array or `List`. In the two forms below, the element order of the array or list is the parameter order:

~~~java
import java.lang.invoke.MethodType;
import java.util.List;

MethodType fromArray = MethodType.methodType(
        String.class,
        new Class<?>[] {int.class, String.class});

MethodType fromList = MethodType.methodType(
        String.class,
        List.of(int.class, String.class));

System.out.println(fromArray.equals(fromList)); // true
~~~

Choose the overload that reads cleanest for the situation: pass types directly for a few fixed parameters, or use an array or `List` when signature metadata is gathered dynamically.

### Methods That Return No Value

In Java, `void` is a valid return type:

~~~java
static void log(String message) {
    System.out.println(message);
}
~~~

The corresponding signature is:

~~~java
MethodType loggerType = MethodType.methodType(
        void.class, String.class);

System.out.println(loggerType); // (String)void
~~~

For **no parameters and no return value**:

~~~java
MethodType noArgs = MethodType.methodType(void.class);
System.out.println(noArgs); // ()void
~~~

**`void.class` is valid only in the return type position**, never as a parameter type:

~~~java
// Invalid: a Java parameter cannot have type void.
MethodType invalid = MethodType.methodType(String.class, void.class);
// Throws IllegalArgumentException when creating MethodType.
~~~

The erroneous snippet above illustrates the constraint; do not place it in normal runnable code without catching the exception.

## 4. Primitives, Wrappers, Arrays, and Varargs

`MethodType` operates on `Class<?>` objects. You must describe the types that **actually appear in the Java signature**, rather than assuming boxing always occurs.

| Method Declaration | Correct MethodType |
| --- | --- |
| `int plus(int a, int b)` | `methodType(int.class, int.class, int.class)` |
| `Integer plus(Integer a, Integer b)` | `methodType(Integer.class, Integer.class, Integer.class)` |
| `String[] split(String text)` | `methodType(String[].class, String.class)` |
| `void consume(byte[] payload)` | `methodType(void.class, byte[].class)` |
| `void printAll(String... parts)` | `methodType(void.class, String[].class)` |

The following two types are **different**, even though Java sometimes allows boxing/unboxing in ordinary calls:

~~~java
MethodType primitive = MethodType.methodType(
        int.class, int.class);

MethodType boxed = MethodType.methodType(
        Integer.class, Integer.class);

System.out.println(primitive.equals(boxed)); // false
~~~

A parameter declared as `String... parts` has runtime type `String[]`. Therefore, the descriptor of a varargs method has **one array parameter**, not an arbitrary number of `String.class` parameters.

Similarly, `int[].class` is an integer array type, whereas `int.class` is a single primitive integer. They are not interchangeable when looking up methods with `MethodHandles.Lookup`.

## 5. Complete Example: findStatic and invokeExact

The following example demonstrates a practical workflow: creating a `MethodType`, looking up a `static` method with `MethodHandles.Lookup.findStatic`, and calling it with `invokeExact`.

File `MethodTypeOrderDemo.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class MethodTypeOrderDemo {

    public static String describe(int level, String message) {
        return level + ": " + message;
    }

    public static void main(String[] args) throws Throwable {
        // 1. Return type first; parameters in order (int, String).
        MethodType signature = MethodType.methodType(
                String.class, int.class, String.class);

        // 2. Lookup requires the method name and a matching MethodType.
        MethodHandle handle = MethodHandles.lookup().findStatic(
                MethodTypeOrderDemo.class,
                "describe",
                signature);

        System.out.println("type = " + handle.type());
        System.out.println("same type = " + handle.type().equals(signature));

        // 3. invokeExact requires argument and return types at the call site
        //    to match the MethodHandle's type exactly.
        String result = (String) handle.invokeExact(3, "ready");
        System.out.println("result = " + result);

        // 4. Swapping parameter types produces a different method type.
        MethodType reversed = MethodType.methodType(
                String.class, String.class, int.class);

        try {
            MethodHandles.lookup().findStatic(
                    MethodTypeOrderDemo.class, "describe", reversed);
            throw new AssertionError("Unexpected method found");
        } catch (NoSuchMethodException expected) {
            System.out.println("wrong order: NoSuchMethodException");
        }

        // 5. invokeExact also does not adapt return type String -> Object.
        try {
            Object unexpected = (Object) handle.invokeExact(3, "ready");
            System.out.println(unexpected);
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrong call site: WrongMethodTypeException");
        }
    }
}
~~~

Run:

~~~bash
javac MethodTypeOrderDemo.java
java MethodTypeOrderDemo
~~~

Expected output:

~~~text
type = (int,String)String
same type = true
result = 3: ready
wrong order: NoSuchMethodException
wrong call site: WrongMethodTypeException
~~~

Key takeaways:

1. `MethodType.methodType(String.class, int.class, String.class)` matches `describe(int, String): String` accurately.
2. `findStatic` requires the method **name**, enclosing **class**, and **`MethodType`**. When parameter order differs, no method with that signature exists, so lookup can throw `NoSuchMethodException`.
3. `handle.type()` reflects the type of the created handle. For the static method handle in this example, it matches `signature`.
4. `invokeExact` uses the **call-site** type, consisting of the argument types **and** the return type inferred by the compiler. Assigning a `String` result directly to an `Object` variable in an `invokeExact` call creates a call site expecting `Object`, which mismatches a handle returning `String`.

In practice, `MethodHandle.invoke(...)` can apply valid type adaptations; `invokeExact(...)` requires an exact match. Do not treat `invoke` as an automatic fixer for arbitrary mismatched signatures: invalid conversions still fail.

## 6. Parameter Order Is Declaration Order, Not "Pretty" Order

Suppose there are two methods with the same name:

~~~java
public static String build(String code, int count) {
    return code + ":" + count;
}

public static String build(int count, String code) {
    return count + ":" + code;
}
~~~

The two overloads are distinguished by **parameter type positions**:

~~~java
MethodType stringThenInt = MethodType.methodType(
        String.class, String.class, int.class);

MethodType intThenString = MethodType.methodType(
        String.class, int.class, String.class);
~~~

A `findStatic(..., "build", stringThenInt)` call selects the overload taking `(String, int)`; `findStatic(..., "build", intThenString)` selects the overload taking `(int, String)`. Having the same name and same return type is not enough for two signatures to be identical.

A common mistake is looking at variable names and building the list in the order of a data table, JSON fields, or map keys. `MethodType` knows nothing about those names; only the list of **types in exact declaration order** matters.

### Does MethodType Contain Parameter Names?

No. A `MethodType` object does not store names like `code` or `count`, parameter annotations, or method names. It stores only:

- One `Class<?>` for the return type.
- An ordered list of `Class<?>` objects for parameter types.

If a framework needs to map JSON field names to argument positions, that is a separate framework step performed before using `MethodHandle`.

## 7. For Instance Methods, Distinguish Declared Type from Handle Type

An easy point of confusion: `Lookup.findVirtual(...)` accepts a `MethodType` describing the **parameters declared in the method**, **without adding the receiver**. After finding the instance method, the returned `MethodHandle` has the receiver in the first parameter slot.

For example, with the built-in method `String.substring(int beginIndex, int endIndex)`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

MethodType declaredType = MethodType.methodType(
        String.class, int.class, int.class);

MethodHandle substring = MethodHandles.lookup().findVirtual(
        String.class, "substring", declaredType);

System.out.println(declaredType);    // (int,int)String
System.out.println(substring.type()); // (String,int,int)String

String value = (String) substring.invokeExact("method", 1, 4);
System.out.println(value);           // eth
~~~

In `findVirtual`:

- `String.class` specifies the **class that owns the method**.
- `declaredType` describes `substring(int, int): String`.
- `substring.type()` includes the additional `String` receiver parameter at the front, because the handle needs to know **which object** to invoke the method on.

Therefore, do not pass `MethodType.methodType(String.class, String.class, int.class, int.class)` as the argument to `findVirtual` for `String.substring(int, int)`. The descriptor passed to lookup must match the **declared signature**; the receiver appears in the type of the created handle.

This distinction is especially important when building dynamic invocations in object-processing libraries: the argument order when calling `invokeExact` on an instance method handle is **receiver first, actual arguments after**.

## 8. For Constructors, the Lookup Return Type Is void

Constructors do not declare a return type in Java syntax. The `Lookup.findConstructor(...)` API uses a `MethodType` whose **return type is `void.class`** to describe the constructor's parameters.

For example:

~~~java
public record Ticket(String code, int quantity) {}
~~~

Look up the constructor by signature:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

MethodType constructorType = MethodType.methodType(
        void.class, String.class, int.class);

MethodHandle constructor = MethodHandles.lookup().findConstructor(
        Ticket.class, constructorType);

System.out.println(constructorType); // (String,int)void
System.out.println(constructor.type()); // (String,int)Ticket

Ticket ticket = (Ticket) constructor.invokeExact("T-01", 2);
System.out.println(ticket); // Ticket[code=T-01, quantity=2]
~~~

Points to distinguish:

- `constructorType` passed to `findConstructor` has a `void` return type per the constructor lookup contract.
- `constructor.type()` of the returned handle **returns the newly created object** of type `Ticket`.
- The order of the two parameters must still be `String.class` then `int.class`, matching the constructor's parameter order.

Do not pass `MethodType.methodType(Ticket.class, String.class, int.class)` directly as the descriptor to `findConstructor`; the constructor lookup signature and the returned handle signature differ in return type.

## 9. Inspecting MethodType Instead of Guessing from Strings

`MethodType` provides methods to inspect type descriptors structurally:

~~~java
import java.lang.invoke.MethodType;
import java.util.Arrays;

MethodType type = MethodType.methodType(
        long.class, String.class, int.class, boolean.class);

System.out.println(type.returnType() == long.class);    // true
System.out.println(type.parameterCount());              // 3
System.out.println(type.parameterType(0) == String.class); // true
System.out.println(type.parameterType(1) == int.class);    // true
System.out.println(type.parameterType(2) == boolean.class);// true

System.out.println(Arrays.toString(type.parameterArray()));
// [class java.lang.String, int, boolean]
~~~

**Parameter indices start at 0.** `parameterType(0)` is the first parameter, **not the return type**. The return type is read separately via `returnType()`.

If you need the JVM descriptor representation, you can use:

~~~java
MethodType type = MethodType.methodType(
        String.class, int.class, String.class);

System.out.println(type.toMethodDescriptorString());
// (ILjava/lang/String;)Ljava/lang/String;
~~~

The JVM descriptor notation differs from the human-readable format `(int,String)String`. In a descriptor, `I` is `int`, `Ljava/lang/String;` is `java.lang.String`, and the part after `)` is the return type. This is useful for inspecting signatures when working with bytecode or JVM tools; for ordinary Java logic, prefer reading `returnType()`, `parameterCount()`, and `parameterType(i)`.

## 10. MethodType Is Immutable: Transformations Return New Type Objects

A `MethodType` is never mutated in place. Operations like `changeReturnType(...)` and `insertParameterTypes(...)` return **a new type descriptor**.

~~~java
import java.lang.invoke.MethodType;

MethodType base = MethodType.methodType(
        String.class, int.class);
// base: (int)String

MethodType differentReturn = base.changeReturnType(Object.class);
// differentReturn: (int)Object

MethodType withPrefix = base.insertParameterTypes(0, long.class);
// withPrefix: (long,int)String

System.out.println(base);            // (int)String
System.out.println(differentReturn); // (int)Object
System.out.println(withPrefix);      // (long,int)String
~~~

This is helpful when building `MethodHandle` pipelines: a library can construct a base type and derive target types for different adapters. However, **changing a type descriptor does not change the Java method that a handle invokes**. When you need to convert a `MethodHandle` to a compatible type, use the appropriate handle adaptation APIs (such as `asType(...)`) and respect supported conversion rules.

### Input Mistakes to Avoid

- **`null` return type:** `MethodType` requires a valid `Class<?>`; passing `null` causes a `NullPointerException`.
- **A `null` parameter type:** invalid; cannot create a signature containing an unspecified type.
- **`void.class` in a parameter position:** invalid; `void` is allowed only as a return type.
- **Reversed parameter order:** creates a completely valid `MethodType`, but fails to find the intended method if that signature does not exist.
- **Using a wrapper instead of a primitive:** creates a different descriptor, which can cause lookup to miss the method.

On modern JDKs, there is also a limit on method type size imposed by JVM constraints. `MethodType` factory APIs may reject overly large descriptors; this is rare for ordinary business methods, though worth noting if a framework generates signatures from dynamic data.

## 11. Distinguishing Lookup Errors from Invocation Errors

Three key failure points in the `MethodType` workflow:

| Stage | Example | Typical Error | Meaning |
| --- | --- | --- | --- |
| **Type creation** | `methodType(String.class, void.class)` | `IllegalArgumentException` | Type descriptor violates `MethodType` rules. |
| **Method/constructor lookup** | `findStatic(..., wrongType)` | `NoSuchMethodException` or `IllegalAccessException` | No member matches the signature, or lookup lacks sufficient privileges. |
| **MethodHandle invocation** | `handle.invokeExact(...)` with a mismatched call site | `WrongMethodTypeException` | Handle exists, but the call-site type does not match. |

A short flow diagram:

~~~mermaid
flowchart TD
    A["Declare MethodType"] --> B{"Valid type?"}
    B -->|No| X["Error creating MethodType"]
    B -->|Yes| C["Lookup by name + class + MethodType"]
    C --> D{"Found and accessible?"}
    D -->|No| Y["NoSuchMethodException or IllegalAccessException"]
    D -->|Yes| E["Receive MethodHandle"]
    E --> F["Call invokeExact with call-site type"]
    F --> G{"Matches handle.type()?"}
    G -->|No| Z["WrongMethodTypeException"]
    G -->|Yes| H["Execute target method"]
~~~

In addition to signature errors, the target method's own code can throw an exception. In that case, the issue lies in the method body, and you should not automatically conclude `MethodType` is wrong.

When building library APIs, log `handle.type()`, `methodType.returnType()`, and `parameterArray()` at failure points for diagnostics. Avoid logging sensitive data contained in actual argument values.

## 12. Real-World Scenario: Mapping Dynamic Configuration to MethodHandle

Suppose a dispatcher only knows the task name `"validate"` and wants to call:

~~~java
public static boolean validate(String token, int retryCount) {
    return token != null && retryCount >= 0;
}
~~~

The framework's metadata must preserve the type list **in declaration order**:

~~~java
MethodType signature = MethodType.methodType(
        boolean.class, String.class, int.class);
~~~

Next, the framework looks up `validate` via `findStatic` in the target class and passes arguments in the exact order. If the framework receives input as a map with keys `retryCount` and `token`, the map's iteration order **does not determine** the method handle's argument order. It needs an explicit mapping step from field names to **positions 0, 1, ...** corresponding to the target signature.

This approach applies to mappers, RPC dispatchers, and plugins accessed through public APIs. With named modules, `MethodHandles.Lookup` still enforces JDK access control rules; `MethodType` only describes the type and grants no extra permission to private members.

## 13. Self-Verification Exercises

Perform these using a modern JDK, relying only on public `java.lang.invoke` APIs.

1. Write a method `static double scale(int count, double factor)`. Create the proper `MethodType`, then use `findStatic` and `invokeExact` to obtain the result.
2. Swap `int.class` and `double.class` in `methodType(...)`. Record the lookup outcome; explain why **both types are valid** yet only one matches the method you wrote.
3. Replace `double.class` with `Double.class` in the second parameter position. Note the difference between primitive and wrapper types.
4. Create `MethodType.methodType(void.class)` and `MethodType.methodType(int.class)`. Compare the meaning of return type and parameter count.
5. Look up an instance method using `findVirtual`, then compare the descriptor passed to lookup with the returned `handle.type()`. Identify the receiver's position.
6. Look up a simple constructor using `findConstructor`. Compare the return type of the input `MethodType` with the return type of the created handle.
7. Use `returnType()`, `parameterCount()`, `parameterType(i)`, and `toMethodDescriptorString()` to record the same signature in multiple representations.

### Self-Assessment Questions

- Why does the return type appear **first** in the `methodType(...)` argument list but **after the parentheses** when printing `MethodType`?
- Do two methods with the same return type and the same set of parameter types, but in different parameter order, share the same `MethodType`?
- What does `MethodType.methodType(void.class, String.class)` describe?
- Why is `MethodType.methodType(Integer.class, Integer.class)` different from `MethodType.methodType(int.class, int.class)`?
- Why does `findVirtual` not take the receiver in its input `MethodType`, while the resulting `handle.type()` includes the receiver?
- How do `NoSuchMethodException` and `WrongMethodTypeException` arise in two distinct stages?

## 14. Takeaways

**`MethodType.methodType(...)` places the return type first, followed by parameter types in exact declaration order.** `MethodType` describes a strongly typed signature without storing method names or executing code.

When using `MethodHandles.Lookup`, supply the exact return type, parameter types, and parameter order; keep in mind `int.class` differs from `Integer.class`. For instance methods and constructors, distinguish the **type used for lookup** from **`handle.type()` after lookup**. When calling `invokeExact`, both the argument types and the return type at the call site must match the handle exactly.
