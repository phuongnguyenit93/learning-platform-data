# `invokeWithArguments()`: Dynamic Argument Interface, Boxing, and Conversion Cost

## 1. Goals and Scope

This lesson belongs to the **MethodHandle** chapter of the **JAVA_VERSION_JAVA18** module. The focus is `java.lang.invoke.MethodHandle.invokeWithArguments()`: how to invoke a method handle when **the number and values of arguments are only available at runtime**, such as data from a command dispatcher, a form, or a plugin system.

After this lesson, you will be able to:

- Choose the right one between the two overloads `invokeWithArguments(Object... arguments)` and `invokeWithArguments(List<?> arguments)`.
- Explain why primitive arguments are boxed when passing through `Object`, then converted before invoking the target; primitive results also become wrappers because the API's return type is `Object`.
- Distinguish `invokeWithArguments`, `invoke`, and `invokeExact` in terms of invocation style, number of arguments, conversion mechanism, and usage scope.
- Identify errors involving wrong arity, unconvertible values, `null`, array parameters, and varargs collector variants.
- Evaluate the sources of overhead in dynamic invocation and choose an appropriate invocation interface for frequently executed paths.

**Java 18 Context:** `MethodHandle` and `invokeWithArguments` existed prior to Java 18. JEP 416 in Java 18 reimplements the JDK's core reflection on top of method handles and variable handles. This is a relationship regarding **reflection implementation**; it does not change the public contract of `invokeWithArguments`. The content below only uses APIs supported on modern JDKs.

## 2. API Contract: Two Ways to Pass Dynamic Arguments

Key signatures:

```java
public Object invokeWithArguments(Object... arguments) throws Throwable;
public Object invokeWithArguments(java.util.List<?> arguments) throws Throwable;
```

Both invoke the operation represented by the handle, taking the number and order of parameters from a list of values at runtime. The return value has type **`Object`**; if the target operation has return type `void`, the result of `invokeWithArguments` is `null`.

| Overload | Argument Source | When Convenient |
| --- | --- | --- |
| `invokeWithArguments(Object...)` | Arguments written at the call site or an `Object[]`. | There are few arguments, or the system has already received an argument array. |
| `invokeWithArguments(List<?>)` | Ordered list of arguments. | Dynamic arguments are collected in a `List` from data processing, dispatch, or plugins. |

For a handle with type `(int,int)int`, all three invocations below send **two arguments**:

```java
Object a = sum.invokeWithArguments(2, 3);
Object b = sum.invokeWithArguments(new Object[] {2, 3});
Object c = sum.invokeWithArguments(java.util.List.of(2, 3));
```

In this example `sum` is a `MethodHandle` pointing to a method that adds two integers. In every invocation, the result is an `Integer` viewed through an `Object`-typed variable, because the `invokeWithArguments` method returns `Object`.

**Do not equate `Object...` with the target's `MethodType`.** The external interface accepts `Object` values, but the handle still retains its true signature: `sum.type()` does not change and remains `(int,int)int`.

## 3. Conversion Model During Invocation

Consider:

```java
static int add(int x, int y) {
    return x + y;
}
```

Find the handle:

```java
MethodHandle sum = MethodHandles.lookup().findStatic(
        Example.class,
        "add",
        MethodType.methodType(int.class, int.class, int.class));
```

`Example` is the class declaring `add` in the illustration snippet; the complete example in a later section uses a concrete class name.

When calling:

```java
Object result = sum.invokeWithArguments(3, 4);
```

the data flow at the contract level can be understood as follows:

```text
At the call site
    3, 4 (int values in Java code)
       |
       v
Object...  -->  Integer(3), Integer(4) (boxing to store in Object[])
       |
       v
Dynamic invocation: two arguments of type Object
       |
       v
Adaptation according to handle type (int,int)int
    --> type checking/conversion, unboxing Integer to int
       |
       v
add(3, 4) --> int 7
       |
       v
Result of invokeWithArguments has type Object
    --> boxing int to Integer(7)
```

This is a conceptual model, **not a mandatory diagram of the number of objects actually allocated by the JVM**. The JIT may optimize away some steps. However, at the API level, the caller always interacts with `Object` arguments and an `Object` result.

The conversion contract corresponds to invoking a handle with a generic signature that accepts `Object` at each position and returns `Object`, with the conversions supported by `MethodHandle.asType`. This has important limitations:

- Converting from reference to primitive may require type checking and unboxing; converting from primitive to `Object` may require boxing.
- Primitive type conversions may round or alter values according to supported adaptation rules. Do not assume every conversion preserves exact values.
- **There is no automatic numeric string parsing step.** If the target needs an `int`, passing `"3"` does not automatically convert to `3` like a JSON parser.
- For references, the value is cast/checked for compatibility at runtime; a type mismatch may raise `ClassCastException`.
- The number of arguments must match the handle at invocation time, taking into account the argument-collecting capability of a **varargs collector** when used.

Do not attempt to infer conversion capabilities solely from variable assignment rules in Java source. When certainty is needed, check the `asType` contract of the exact JDK and test with actual values.

## 4. Differences from `invokeExact()` and `invoke()`

Suppose `sum.type()` is `(int,int)int`:

```java
int direct = (int) sum.invokeExact(3, 4);
long widened = (long) sum.invoke(3, 4);
Object dynamic = sum.invokeWithArguments(3, 4);
```

Comparison table:

| Feature | `invokeExact` | `invoke` | `invokeWithArguments` |
| --- | --- | --- | --- |
| Invocation type | Call site must match `handle.type()` exactly, including the return type. | Call site has a type determined by Java code; may adapt according to `asType`. | Number of arguments is determined at runtime; values pass through the generic `Object` interface. |
| Dynamic arguments from `List` | Not an interface that accepts a list. | Not an interface that accepts a list. | Has a `List<?>` overload. |
| Primitive result | Can obtain primitive directly. | Can obtain primitive directly via call-site type. | API returns `Object`, so primitive result is boxed to wrapper. |
| Type mismatch | `WrongMethodTypeException` when call-site signature does not match. | Depending on conversion, may throw type error or `WrongMethodTypeException`. | Depending on arity and values, may throw type error or `WrongMethodTypeException`. |
| Typical purpose | Call path with stable, explicit types. | Call site with explicit types that needs adaptation. | Dispatcher with argument structure known only at runtime. |

Important example regarding **return type at the call site**:

```java
int x = (int) sum.invokeExact(3, 4);   // OK, (int,int)int

// Invalid if sum.type() is (int,int)int:
// long y = (long) sum.invokeExact(3, 4);
// Call site requests (int,int)long: WrongMethodTypeException.

Object z = sum.invokeWithArguments(3, 4); // OK, receives Integer
```

`invokeWithArguments` reduces dependence on static types at the call site in exchange for requiring more checking/adaptation. This is **not** an API that allows a single handle to accept any number or any type of values.

## 5. Complete Java Example

Create the file **`InvokeWithArgumentsDemo.java`**. The program uses only the Java standard library and runs on JDK 18 or modern JDKs.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.util.List;

public final class InvokeWithArgumentsDemo {

    public static int add(int a, int b) {
        return a + b;
    }

    public static String describe(String value) {
        return value == null ? "NULL" : "value=" + value;
    }

    public static int size(int[] values) {
        return values.length;
    }

    public static void log(String message) {
        System.out.println("[log] " + message);
    }

    public static void main(String[] args) throws Throwable {
        System.out.println("JDK: " + Runtime.version());

        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle sum = lookup.findStatic(
                InvokeWithArgumentsDemo.class,
                "add",
                MethodType.methodType(int.class, int.class, int.class));

        System.out.println("sum type: " + sum.type());

        // An invocation checked for exact types at the call site.
        int exact = (int) sum.invokeExact(2, 3);
        System.out.println("invokeExact: " + exact);

        // Two ints are boxed to pass through Object...
        Object fromVarargs = sum.invokeWithArguments(2, 3);
        System.out.println("from Object...: " + fromVarargs);
        System.out.println("result wrapper: "
                + fromVarargs.getClass().getSimpleName());

        Object[] dynamicArguments = {4, 6};
        Object fromArray = sum.invokeWithArguments(dynamicArguments);
        System.out.println("from Object[]: " + fromArray);

        List<?> inputRow = List.of(7, 8);
        Object fromList = sum.invokeWithArguments(inputRow);
        System.out.println("from List: " + fromList);

        // illustrates manual adaptation to an all-Object signature
        MethodHandle generic = sum.asType(MethodType.genericMethodType(2));
        Object fromGeneric = (Object) generic.invokeExact(
                (Object) Integer.valueOf(10),
                (Object) Integer.valueOf(20));
        System.out.println("generic handle type: " + generic.type());
        System.out.println("generic result: " + fromGeneric);

        MethodHandle describe = lookup.findStatic(
                InvokeWithArgumentsDemo.class,
                "describe",
                MethodType.methodType(String.class, String.class));

        // Cast to Object to pass a single null argument through Object...
        Object nullReference = describe.invokeWithArguments((Object) null);
        System.out.println("null reference: " + nullReference);

        MethodHandle arraySize = lookup.findStatic(
                InvokeWithArgumentsDemo.class,
                "size",
                MethodType.methodType(int.class, int[].class));

        // Pass an int[] in a single argument position.
        Object arrayResult =
                arraySize.invokeWithArguments((Object) new int[] {5, 6, 7});
        System.out.println("array size: " + arrayResult);

        MethodHandle logger = lookup.findStatic(
                InvokeWithArgumentsDemo.class,
                "log",
                MethodType.methodType(void.class, String.class));

        Object voidResult = logger.invokeWithArguments("hello");
        System.out.println("void result is null: " + (voidResult == null));

        try {
            sum.invokeWithArguments(1); // missing second parameter
            throw new AssertionError("Expected WrongMethodTypeException");
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrong arity: WrongMethodTypeException");
        }

        try {
            sum.invokeWithArguments("3", 4); // String does not auto-convert to int
            throw new AssertionError("Expected ClassCastException");
        } catch (ClassCastException expected) {
            System.out.println("wrong value type: ClassCastException");
        }
    }
}
```

Compile and run in the directory containing the file:

```shell
java -version
javac -version
javac -encoding UTF-8 InvokeWithArgumentsDemo.java
java InvokeWithArgumentsDemo
```

Expected output example (JDK version not fixed):

```text
sum type: (int,int)int
invokeExact: 5
from Object...: 5
result wrapper: Integer
from Object[]: 10
from List: 15
generic handle type: (Object,Object)Object
generic result: 30
null reference: NULL
array size: 3
[log] hello
void result is null: true
wrong arity: WrongMethodTypeException
wrong value type: ClassCastException
```

The program also prints the `JDK: ...` line at the beginning. The exception messages above are based on the data types and handles in the example. When using other data, the actual error also depends on the handle's type/signature and the specific conversion.

**Key verification point:** `sum.type()` is always `(int,int)int` even though the caller used multiple ways to pass arguments. The fact that `generic.type()` is `(Object,Object)Object` shows that a new handle can be explicitly adapted using `asType`, while the original `sum` handle is not modified.

## 6. Common Pitfalls with Arrays and the `Object...` Overload

In Java, `Object...` is a varargs parameter packaged into an `Object[]`. This makes **an array of arguments** and **an array as a single argument** easy to confuse.

Suppose `sum` accepts exactly two `int` parameters:

```java
Object[] pair = {2, 3};
sum.invokeWithArguments(pair);       // Two arguments: 2 and 3
```

But the `arraySize` handle accepts **one** `int[]`:

```java
int[] values = {1, 2, 3};
arraySize.invokeWithArguments((Object) values); // One argument, which is int[]
```

Casting `values` to `Object` makes the intent explicit at the call site. If you have an `Object[]` that needs to be passed as **one** single argument, also use a cast:

```java
Object[] values = {"a", "b"};
someHandle.invokeWithArguments((Object) values); // One Object[] argument
```

In contrast, `someHandle.invokeWithArguments(values)` treats each element of `Object[]` as a separate argument at the varargs interface.

Another subtle case is `null`:

```java
describe.invokeWithArguments((Object) null); // One null argument
```

Use the `(Object)` cast to clarify that this is **one null value**. If you want to represent zero arguments precisely, use `invokeWithArguments()` or an empty list; these two cases differ from an invocation with one null argument.

**The handle's own varargs collector:** Some handles are marked as *variable arity* and have the ability to collect trailing arguments into an array parameter. That behavior stems from the state/signature of the **handle**, which differs from how Java packages `Object...` parameters for the `invokeWithArguments` method. When you need to execute with a fixed number of parameter slots, see `isVarargsCollector()`, `asFixedArity()`, and the corresponding handle creation method. Do not infer collection rules solely from the fact that the original target method declared `...`.

## 7. Runtime Types and Exceptions to Distinguish

There is no “auto-convert at all costs”. Failures typically come from several different stages:

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `WrongMethodTypeException` | Slot count mismatch or no suitable signature adaptation exists. | Print `handle.type()`, check the list element count and varargs collector form. |
| `ClassCastException` | Runtime reference value cannot be used at the argument type required by the handle, e.g., a string instead of an integer. | Normalize/validate input data before invoking. |
| `NullPointerException` | A target operation dereferences null, or converting/unboxing a null value where it is not accepted. | Locate where the error originates in the stack trace and the contract of the target parameter. |
| Exception thrown by the target method | For example, the target explicitly throws `IllegalArgumentException`. | Handle according to the business contract of the target method; do not attribute every error to `MethodHandle`. |
| `NoSuchMethodException` / `IllegalAccessException` when finding the handle | Name/signature does not exist or `Lookup` lacks permission. | Check `MethodType`, caller lookup, and JPMS `exports`/`opens`. |

Important: `invokeWithArguments` declares `throws Throwable`. Unlike `Method.invoke`, it **does not forcibly wrap** exceptions from the target method into `InvocationTargetException`. When using in a framework, clearly distinguish caller data errors from errors thrown by the target operation.

When accessing a member belonging to another named module, permissions are still checked when finding/creating the handle via `MethodHandles.Lookup`. `invokeWithArguments` does not grant additional access permissions and does not bypass JPMS.

## 8. Conversion Cost and Choices in Real-World Applications

`invokeWithArguments` is very convenient when a system has a dynamic set of values. However, for a path executed millions of times, consider the costs that may arise:

1. **Creating or passing argument arrays/lists:** the `Object...` syntax may require an `Object[]` array; if the data is already in a `List`, you can call the `List<?>` overload directly.
2. **Boxing/unboxing:** primitives pass through `Object` arguments, while primitive results return as `Object`. This creates conversion work and may cause object allocation; the JVM may optimize it in some situations.
3. **Type checking and adaptation:** the generic signature needs to adapt to the handle's `MethodType`. Cost depends on handle structure, data types, and JVM optimization level.
4. **Call-site stability:** unstable types and repeated handle creation can make it harder for the JVM to optimize. You should create and store the handle once if the operation's identity is stable.
5. **Actual cost of the target method:** I/O, network access, or database operations often dominate dispatch cost; you need to measure **the entire application flow** before micro-optimizing.

| Use Case | Reasonable Choice |
| --- | --- |
| Plugin dispatcher receiving a `List<?>` whose element count is decided at runtime | `invokeWithArguments(List<?>)` keeps code clear. |
| Processing flow with stable types and called repeatedly | Consider a cached handle and `invokeExact` with a consistent signature. |
| Call-site types are stable but controlled conversion is needed | `asType` once, then use `invokeExact` on the adapted handle. |
| Parameters may have incorrect types | Validate/normalize data before the call, with per-parameter error messages. |
| Performance comparison needed | Benchmark using JMH with warmup, realistic data, and the same JDK/configuration; avoid drawing conclusions from a single `System.nanoTime()` run. |

**There is no fixed slowdown ratio** between `invokeWithArguments` and `invokeExact`: JDK implementation, JIT optimizations, how the handle is obtained, data, and execution environment all have an effect. Choose based on clarity and type contract first, then measure when there are specific performance requirements.

## 9. Application Pattern: Boundary Between Dynamic Data and Typed API

When reading from an external data source, the string `"17"` is still a `String`. `invokeWithArguments` has **no** obligation to parse it into a number. At the data ingestion layer, you can validate and then convert it into the value the target actually accepts:

```java
static Object callAdd(MethodHandle sum, List<String> input)
        throws Throwable {
    if (input.size() != 2) {
        throw new IllegalArgumentException("Exactly 2 arguments required");
    }

    int a = Integer.parseInt(input.get(0));
    int b = Integer.parseInt(input.get(1));

    return sum.invokeWithArguments(a, b);
}
```

This example is a standalone snippet to apply in a program that has a `sum` handle of type `(int,int)int`. Type checking, validation, and data parsing errors are the responsibility of the business layer, while `MethodHandle` is responsible for invoking the typed operation.

Important design point: keep the **dynamic data boundary** responsible for normalizing data; then perform the invocation on a known signature. If the flow runs many times and always with the same signature, consider routing the data into a more typed API to reduce conversion on invocation.

## 10. Verification Exercises

1. Run the `InvokeWithArgumentsDemo.java` program on **the exact JDK the application uses**; record `java -version`, `sum.type()`, and the runtime type of `fromVarargs`.
2. Replace `List.of(7, 8)` with `List.of("7", "8")`. Observe the exception, then parse the strings into numbers before calling and explain why.
3. Run `sum.invokeWithArguments(1)` and `sum.invokeWithArguments(1, 2, 3)` in two JVMs/test runs; verify how many arguments there are and the corresponding error type.
4. Create a handle accepting `Object[]` as **one** parameter, then try `invokeWithArguments(values)` and `invokeWithArguments((Object) values)`; compare the arity at runtime.
5. Create a handle for a method returning `void`, check the return value from `invokeWithArguments`.
6. Compare the code paths using `invokeExact`, `asType + invokeExact`, and `invokeWithArguments` with the same input. State the boxing and adaptation steps and why benchmarking is needed before claiming a performance advantage.

### Self-Check Questions

**1. Why does `invokeWithArguments` return `Object` while the target method returns `int`?**

Because the method interface is designed for use in dynamic invocation, where the return type of every handle is not known in advance. The primitive result is boxed to be returned via `Object`.

**2. Does `invokeWithArguments(List.of(3, 4))` change the original `MethodType` of the handle?**

No. The handle keeps its `type()`. Conversion occurs when the call adapts from the list of values to the handle's signature.

**3. If an `Object[]` with two elements is passed, does the handle always receive exactly two parameters?**

With the `Object...` overload, an `Object[]` normally supplies arguments element by element. However, if the handle is a varargs collector, the rules for collecting elements into an array parameter also depend on the handle's state. To pass the entire array as a single argument, use `(Object) array` or create a list containing the array as its single element.

**4. Why doesn't `sum.invokeWithArguments("3", 4)` automatically compute `7`?**

Because the API performs controlled type conversion, not parsing of numeric strings. The caller must convert `"3"` to a numeric value before invoking.

**5. When should `invokeWithArguments` be avoided on a hot path?**

When the number and types of arguments are fixed and measurements show that array creation, boxing, or call adaptation becomes a significant cost. In that case, using a stable handle with an explicit signature may be more appropriate.

## 11. References

- Java SE API — `MethodHandle.invokeWithArguments`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html#invokeWithArguments(java.lang.Object...)
- Java SE API — `MethodHandle.asType`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html#asType(java.lang.invoke.MethodType)
- Java SE API — `MethodType`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html
- Java SE API — `MethodHandles`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html
- OpenJDK JEP 416 — *Reimplement Core Reflection with Method Handles* (Java 18): https://openjdk.org/jeps/416

The Java SE 25 links are documentation for a modern JDK. When building type conversion contracts, exception handling, or performance measurements, cross-check against the **Javadoc and runtime of the exact JDK version being used**.
