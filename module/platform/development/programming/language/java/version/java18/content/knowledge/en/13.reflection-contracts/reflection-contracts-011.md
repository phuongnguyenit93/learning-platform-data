# Distinguishing Object[] of Method.invoke() from a Target Parameter of Array or Varargs Type

> **Chapter:** Reflection Contracts  
> **Study module:** JAVA_VERSION_JAVA18 — learning how to verify reflection API contracts on modern JDKs. Java 18 introduced JEP 416, reimplementing Core Reflection with Method Handles; the argument-passing rules of `Method.invoke()` are preserved and remain useful when working with modern JDKs.  
> **Objective:** Distinguish the `Object[]` array representing the **reflective call's parameter list** from an array that is the **value of a single target parameter**; pass values properly into regular methods taking arrays, varargs-declared methods, `null` cases, and primitive arrays.

## 1. An easily confused scenario

Suppose a method takes exactly **one** string array:

~~~java
public static int count(String[] names) {
    return names.length;
}
~~~

Direct invocation is straightforward:

~~~java
String[] names = {"An", "Binh"};
int count = count(names); // 2
~~~

However, when invoking via reflection:

~~~java
Method method = Demo.class.getMethod("count", String[].class);
method.invoke(null, names); // Confusing and can throw IllegalArgumentException!
~~~

The issue is that `Method.invoke()` **also has a varargs parameter `Object... args`**. A `String[]` is both the target method's data array and compatible with `Object[]` at `invoke`'s call site. The Java compiler can interpret each element inside `names` as an individual argument passed to reflection, instead of treating all of `names` as **one** argument.

Fix by stating explicitly that the target array is one value:

~~~java
method.invoke(null, (Object) names);
// Or wrap in an outer Object[]:
method.invoke(null, new Object[] { names });
~~~

Both forms cause the target method to receive exactly one argument of type `String[]`.

## 2. Two argument layers in Method.invoke()

Official signature:

~~~java
public Object invoke(Object obj, Object... args)
        throws IllegalAccessException, InvocationTargetException
~~~

- `obj`: the object receiving the call if the target method is an instance method; for static methods, `null` can be used.
- `args`: the **reflective call's argument array**, each element corresponding to one formal parameter of the target method.
- The return type of `invoke` is `Object`. Primitive results are boxed; a `void` target method returns `null`.

Do not conflate the two meanings of an array:

~~~text
                                  Method.invoke(target, Object... args)
                                               |
                                               v
                           Object[] array at reflection call layer
                             [ argument0, argument1, ... ]
                                               |
                                               v
                               Target method receives each parameter

Target: count(String[] names)  -->  [ String[]{"An", "Binh"} ]
                                    ^ one element, itself the String[] array

Wrong: count(String[] names)   -->  [ "An", "Binh" ]
                                    ^ two elements, wrong parameter count
~~~

**Rule:** If the target method has `N` formal parameters, `invoke`'s actual argument array must have exactly `N` elements, and each element must be compatible with the corresponding formal parameter. An array formal parameter still counts as **one** element.

## 3. How does the compiler pack Object... at the call site?

`Object... args` is equivalent to `Object[] args` at the method declaration level. When calling `invoke` with Java syntax, the compiler has two modes:

- **Fixed arity:** the caller directly provides an `Object[]` as `args`. Its elements are the individual reflection arguments.
- **Variable arity:** the caller provides individual values; the compiler creates an `Object[]` to hold them.

Example:

~~~java
Object[] args = {"An", 23};
method.invoke(target, args);        // Fixed arity: 2 reflection arguments.
method.invoke(target, "An", 23);    // Variable arity: compiler creates Object[]{"An", 23}.
method.invoke(target, (Object) args);
// Variable arity: compiler creates Object[]{args}, only 1 reflection argument.
~~~

Because `String[]` is a subtype of `Object[]`, the statement below selects fixed-arity mode and treats **the string elements** as the argument list:

~~~java
String[] values = {"A", "B"};
method.invoke(target, values); // Equivalent to passing a 2-element Object[].
~~~

The compiler may emit a warning about an unclear varargs call, suggesting casting to `Object` to pass one argument or `Object[]` to pass an argument list array. That warning should be resolved with accurate semantics, not merely suppressed.

## 4. Difference between (Object) and (Object[])

Suppose:

~~~java
public static int count(String[] values) {
    return values.length;
}

Method m = Example.class.getMethod("count", String[].class);
String[] values = {"A", "B"};
~~~

| Call | `args` received by Method.invoke | Outcome |
| --- | --- | --- |
| `m.invoke(null, (Object) values)` | `new Object[]{values}` | Right: target receives one `String[]`. |
| `m.invoke(null, new Object[]{values})` | `new Object[]{values}` | Right: outer array is argument list, first element is `String[]`. |
| `m.invoke(null, values)` | `values` used as 2-element argument list | Wrong argument count → `IllegalArgumentException`. |
| `m.invoke(null, (Object[]) values)` | `values` used as 2-element argument list | Wrong argument count → `IllegalArgumentException`. |
| `m.invoke(null, (Object) new Object[]{values})` | `new Object[]{new Object[]{values}}` | Wrong type: target expects `String[]` but receives `Object[]`. |

**Exact interpretation:** Casting `(Object)` **does not modify or copy the array**; it changes the expression's static type so the compiler chooses single-element packing. Casting `(Object[])` tells the compiler that this array itself is the **argument list** for `invoke`. If an inner array argument is needed, create an outer array holding it.

For a target method taking `Object[]` instead of `String[]`, the same bug still occurs:

~~~java
public static int countObjects(Object[] values) {
    return values.length;
}

Object[] payload = {"A", "B"};
Method m = Example.class.getMethod("countObjects", Object[].class);

m.invoke(null, (Object) payload);       // Right: 1 parameter, the Object[] itself.
m.invoke(null, new Object[]{payload}); // Right: outer Object[] has 1 element.
m.invoke(null, payload);               // Wrong: 2 parameters instead of 1.
~~~

If `payload.length == 1`, calling incorrectly via `m.invoke(null, payload)` can still fail because the single element is not of type `Object[]`; if that element happens to be an `Object[]`, the call could run yet pass the **wrong array level**. Thus never rely on payload's accidental length.

## 5. A varargs-declared target method still has an array formal parameter

Consider a method:

~~~java
public static String format(String prefix, String... parts) {
    return prefix + String.join("-", parts);
}
~~~

`String... parts` is varargs syntax at a **direct call site**. At the formal parameter level, the last parameter is `String[]`. Reflection sees **two** parameters:

~~~java
Method format = Example.class.getMethod(
        "format", String.class, String[].class);

System.out.println(format.isVarArgs());           // true
System.out.println(format.getParameterCount());   // 2
System.out.println(format.getParameterTypes()[1] == String[].class); // true
~~~

Direct call:

~~~java
format("v=", "A", "B"); // Compiler packs the strings into a String[].
~~~

Reflective call must supply the trailing array explicitly:

~~~java
String[] parts = {"A", "B"};
Object answer = format.invoke(null, "v=", (Object) parts); // "v=A-B"

// Equivalent: outer Object[] has two elements.
answer = format.invoke(null, new Object[]{"v=", parts});
~~~

The following call is **not equivalent**:

~~~java
format.invoke(null, "v=", "A", "B");
// IllegalArgumentException: target has only 2 formal parameters, not 3.
~~~

`Method.isVarArgs() == true` only indicates the target method declaration uses varargs. It **does not** cause `Method.invoke()` to pack trailing elements into a `String[]`. The target method's varargs mechanism and `Method.invoke()`'s own varargs mechanism are **two independent layers**.

### Varargs target method with no preceding parameters

~~~java
public static int size(String... items) {
    return items.length;
}

Method size = Example.class.getMethod("size", String[].class);
String[] items = {"A", "B"};

size.invoke(null, (Object) items); // Right: one String[] with 2 elements.
size.invoke(null, items);          // Wrong: Method.invoke sees 2 arguments.
size.invoke(null, "A", "B");       // Similarly wrong.
~~~

**Even when the target method is declared varargs, lookup still uses the array type:** `getMethod("size", String[].class)`, not `getMethod("size", String.class)`.

## 6. Outer Object[]: a clear way to pack arguments

In general-purpose reflection management code, construct an explicit argument list:

~~~java
String[] names = {"An", "Binh"};
Object[] invokeArgs = { names }; // One argument: String[].
Object result = method.invoke(receiver, invokeArgs);
~~~

If the target method has multiple parameters:

~~~java
Object[] invokeArgs = {
    "Employees: ",                 // Parameter 0: String
    new String[]{"An", "Binh"}     // Parameter 1: String[]
};

Object result = method.invoke(null, invokeArgs);
~~~

Do not cast `invokeArgs` to `Object` when calling `invoke`. Doing so wraps **the entire argument list** as one new element, causing the target method to receive a single `Object[]` instead of the expected two parameters.

You can write a dedicated helper for methods taking exactly one array parameter:

~~~java
static Object invokeOneArray(
        Method method, Object receiver, Object array)
        throws ReflectiveOperationException {
    if (method.getParameterCount() != 1
            || !method.getParameterTypes()[0].isArray()) {
        throw new IllegalArgumentException(
                "Target method must take exactly one array parameter");
    }
    return method.invoke(receiver, new Object[]{array});
}
~~~

This helper explicitly indicates **one target parameter** even when `array` is `String[]`, `Object[]`, `int[]`, or `null`. Reflection still checks type assignability of the value against the exact array kind the method requires.

## 7. Primitive arrays and multidimensional arrays

`int[]` is an `Object`, yet **is not** an `Object[]`. Therefore:

~~~java
public static int sum(int[] values) {
    return Arrays.stream(values).sum();
}

Method sum = Example.class.getMethod("sum", int[].class);
sum.invoke(null, (Object) new int[]{1, 2, 3}); // Right, returns Integer(6).
sum.invoke(null, new Object[]{new int[]{1, 2, 3}}); // Also right.
~~~

With a 1D `int[]`, writing `sum.invoke(null, new int[]{1, 2, 3})` is also packed by the compiler into a single argument because `int[]` is not `Object[]`. Nevertheless, using `(Object)` or outer `new Object[]{...}` keeps intent clear.

Do not generalize this rule to multidimensional arrays:

~~~java
int[][] matrix = {{1, 2}, {3, 4}};
// int[][] is an array of int[], so it is itself an Object[].
// If target expects int[][], use:
matrixMethod.invoke(null, (Object) matrix);
matrixMethod.invoke(null, new Object[]{matrix});
~~~

Similarly, `String[][]` and all multidimensional arrays are compatible with `Object[]` at the outer layer. Whenever an array is **data for one formal parameter**, explicit packing remains the safest approach.

## 8. Null: zero arguments vs. one null-valued argument

The following expressions have different meanings:

| Call | Meaning for `Method.invoke` |
| --- | --- |
| `m.invoke(receiver)` | Zero arguments, `args` is an empty array. |
| `m.invoke(receiver, new Object[0])` | Zero arguments. |
| `m.invoke(receiver, (Object[]) null)` | `args` at the reflection layer is null; valid if the target method has no formal parameters. |
| `m.invoke(receiver, (Object) null)` | **One** argument, whose value is null. |
| `m.invoke(receiver, new Object[]{null})` | **One** argument, whose value is null. |

Example with a target expecting `String[]`:

~~~java
public static String inspect(String[] names) {
    return names == null ? "null-array" : "size=" + names.length;
}

Method m = Example.class.getMethod("inspect", String[].class);

m.invoke(null, (Object) null);         // Right: "null-array".
m.invoke(null, new Object[]{null});   // Right: "null-array".
m.invoke(null, (Object[]) null);      // Wrong: 0 arguments -> IllegalArgumentException.
m.invoke(null, new Object[0]);        // Wrong: 0 arguments -> IllegalArgumentException.
~~~

In an uncast call `m.invoke(receiver, null)`, the compiler may warn about varargs interpretation. Write `(Object) null` when you want **one null argument**, or `(Object[]) null` when you want a **null argument list**. Explicit writing removes ambiguity.

For a zero-parameter method, both `m.invoke(receiver)` and `m.invoke(receiver, (Object[]) null)` are valid. For a method with one array parameter, only passing **one null element** provides the right argument count.

## 9. Complete Java example for self-verification

Save the following as `ReflectiveArrayArguments.java`. The example uses only APIs available on Java 18 and runs on modern JDKs:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Arrays;

public class ReflectiveArrayArguments {
    public static int countStrings(String[] values) {
        return values == null ? -1 : values.length;
    }

    public static int countObjects(Object[] values) {
        return values == null ? -1 : values.length;
    }

    public static int countInts(int[] values) {
        return values.length;
    }

    public static String join(String prefix, String... values) {
        return prefix + Arrays.toString(values);
    }

    public static String ping() {
        return "pong";
    }

    public static void failInside() {
        throw new IllegalStateException("Error from target method");
    }

    @FunctionalInterface
    interface CheckedCall {
        void run() throws Exception;
    }

    static void expectIllegalArgument(String label, CheckedCall call)
            throws Exception {
        try {
            call.run();
            throw new AssertionError("Should have failed: " + label);
        } catch (IllegalArgumentException expected) {
            System.out.println(label + ": IllegalArgumentException");
        }
    }

    public static void main(String[] args) throws Exception {
        Method strings = ReflectiveArrayArguments.class.getMethod(
                "countStrings", String[].class);
        Method objects = ReflectiveArrayArguments.class.getMethod(
                "countObjects", Object[].class);
        Method ints = ReflectiveArrayArguments.class.getMethod(
                "countInts", int[].class);
        Method join = ReflectiveArrayArguments.class.getMethod(
                "join", String.class, String[].class);
        Method ping = ReflectiveArrayArguments.class.getMethod("ping");
        Method fail = ReflectiveArrayArguments.class.getMethod("failInside");

        String[] names = {"An", "Binh"};
        Object[] values = {"A", "B"};

        System.out.println("strings parameterCount = "
                + strings.getParameterCount());             // 1
        System.out.println("strings isVarArgs = "
                + strings.isVarArgs());                     // false
        System.out.println("join parameterCount = "
                + join.getParameterCount());                // 2
        System.out.println("join isVarArgs = "
                + join.isVarArgs());                        // true
        System.out.println("join last is String[] = "
                + (join.getParameterTypes()[1] == String[].class)); // true

        System.out.println("String[] as one = "
                + strings.invoke(null, (Object) names));       // 2
        System.out.println("String[] outer args = "
                + strings.invoke(null, new Object[]{names})); // 2
        System.out.println("Object[] as one = "
                + objects.invoke(null, (Object) values));      // 2
        System.out.println("int[] as one = "
                + ints.invoke(null, (Object) new int[]{3, 5})); // 2
        System.out.println("varargs target = "
                + join.invoke(null, "prefix=", (Object) names));
        System.out.println("varargs outer args = "
                + join.invoke(null, new Object[]{"prefix=", names}));
        System.out.println("single null array = "
                + strings.invoke(null, new Object[]{null}));   // -1
        System.out.println("no-arg null vector = "
                + ping.invoke(null, (Object[]) null));          // pong

        expectIllegalArgument("spreading String[]",
                () -> strings.invoke(null, (Object[]) names));
        expectIllegalArgument("spreading Object[]",
                () -> objects.invoke(null, values));
        expectIllegalArgument("extra varargs target values",
                () -> join.invoke(null, "prefix=", "A", "B"));
        expectIllegalArgument("null args vector for 1 parameter",
                () -> strings.invoke(null, (Object[]) null));

        try {
            fail.invoke(null);
            throw new AssertionError("Expected InvocationTargetException");
        } catch (InvocationTargetException e) {
            System.out.println("target failure = "
                    + e.getCause().getClass().getSimpleName());
        }
    }
}
~~~

Compile and run:

~~~bash
javac ReflectiveArrayArguments.java
java ReflectiveArrayArguments
~~~

Expected output:

~~~text
strings parameterCount = 1
strings isVarArgs = false
join parameterCount = 2
join isVarArgs = true
join last is String[] = true
String[] as one = 2
String[] outer args = 2
Object[] as one = 2
int[] as one = 2
varargs target = prefix=[An, Binh]
varargs outer args = prefix=[An, Binh]
single null array = -1
no-arg null vector = pong
spreading String[]: IllegalArgumentException
spreading Object[]: IllegalArgumentException
extra varargs target values: IllegalArgumentException
null args vector for 1 parameter: IllegalArgumentException
target failure = IllegalStateException
~~~

This is a self-checking program: if a case that ought to fail does not throw `IllegalArgumentException`, the helper throws `AssertionError`. The example uses `public static` methods to focus on argument packaging without needing to handle private member access permissions.

## 10. Why does IllegalArgumentException occur?

Under the `Method.invoke` contract, `IllegalArgumentException` can occur when:

- The number of **actual arguments** differs from the target method's formal parameters.
- An argument value cannot be converted to the corresponding formal parameter type.
- For an instance method, `obj` is not an instance of the declaring class/interface.
- For primitive types, unboxing/widening conversion is invalid.

In this lesson, the two most common scenarios are:

~~~java
// Target has 1 String[] parameter, yet reflection receives 2 String arguments.
m.invoke(null, (Object[]) new String[]{"A", "B"});

// Target has 1 String[] parameter, yet reflection receives 1 String.
m.invoke(null, (Object[]) new String[]{"A"});
~~~

The first case has the wrong **count**; the second has the right count but wrong **element type**. Both can throw `IllegalArgumentException`.

Distinguish from other exceptions:

| Exception | Typical origin | How to diagnose |
| --- | --- | --- |
| `IllegalArgumentException` | Wrong argument count/type, or incompatible receiver | Inspect outer `Object[]`, `getParameterCount()`, and `getParameterTypes()`. |
| `InvocationTargetException` | Code **inside the target method** threw an exception | Read `getCause()` to obtain the root exception. |
| `IllegalAccessException` | Reflection is not permitted to access the target method | Check visibility and module access rules; do not enable permissions blindly. |
| `NullPointerException` | Calling an instance method with `obj == null` | Supply a valid receiver; `null` only suits static methods. |

Do not wrap everything in one `catch (Exception)` and conclude the error is due to varargs. An error inside the target method will be wrapped in `InvocationTargetException` and must be examined separately.

## 11. Workflow to debug a Method.invoke call

When hitting `wrong number of arguments` or `argument type mismatch`, proceed in order:

1. **Read target method signature:** determine formal parameter count, remembering `T...` corresponds to one `T[]`.
2. **Check reflection metadata:** print `getParameterCount()`, `Arrays.toString(getParameterTypes())`, and `isVarArgs()`.
3. **Build the outer argument list:** prepare `Object[] invokeArgs` whose length matches the formal parameter count.
4. **Inspect each element:** if the formal parameter is `String[]`, the corresponding element must be `String[]` or `null`, not a lone `String`.
5. **Do not confuse `invoke`-level varargs:** `m.invoke(target, array)` with static type `Object[]` can be treated as the whole argument list.
6. **Check receiver:** static methods allow `target == null`; instance methods need a valid object.
7. **Classify exceptions:** `IllegalArgumentException` before the target method runs; `InvocationTargetException` for exceptions thrown by the target method.

Example printing metadata and argument list to verify before calling:

~~~java
System.out.println(Arrays.toString(method.getParameterTypes()));
System.out.println("Parameter count = " + method.getParameterCount());
System.out.println("Declared varargs = " + method.isVarArgs());

Object[] invokeArgs = { new String[]{"A", "B"} };
System.out.println("Invoke args count = " + invokeArgs.length); // 1
System.out.println("Argument type = "
        + invokeArgs[0].getClass().getTypeName()); // java.lang.String[]

Object result = method.invoke(null, invokeArgs);
~~~

Note: `Arrays.toString(invokeArgs)` when containing nested arrays does not display deep contents legibly. If you need to view nested array structure, use `Arrays.deepToString(invokeArgs)` for debugging; **do not** use debug output to infer runtime types while skipping `getClass()`/`getParameterTypes()`.

## 12. Distinguishing reflection varargs from MethodHandle

In Java 18, JEP 416 changed how Core Reflection is implemented internally using Method Handles. This is an implementation change; it **does not alter** the meaning of `Method.invoke(Object, Object...)`, the target method's formal parameter count, or the need to package arguments into `Object[]`.

`MethodHandle.invoke`, `invokeExact`, and `invokeWithArguments` have their own contracts regarding call-site types and argument conversion/spreading/collecting. Do not extrapolate rules of `MethodHandle.invokeWithArguments` to explain `Method.invoke`. In this lesson, all examples use **`java.lang.reflect.Method`**.

## 13. Mistakes to avoid

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking a `String...` target method accepts any number of reflective args directly | `IllegalArgumentException` due to wrong arg count | Pack elements into `String[]` at the last formal parameter. |
| Passing `String[]` directly into `invoke` | Compiler treats it as `Object[]` argument list | Cast `(Object)` or use `new Object[]{stringArray}`. |
| Passing payload `Object[]` directly | Payload elements get spread into separate args | Wrap payload in an outer `Object[]` or cast `(Object)`. |
| Casting the entire outer argument list to `Object` | Turns multiple parameters into one `Object[]` parameter | Pass the outer `Object[]` directly. |
| Using `getMethod("f", String.class)` for `f(String...)` | Method not found | Look up with `String[].class`. |
| Thinking `null` is always one null argument | Can be treated as `args == null`, equal to 0 args | Use `(Object)null` or `new Object[]{null}`. |
| Confusing `int[]` with `Object[]` | Wrong packing prediction | Remember `int[]` is not `Object[]`; multidimensional arrays can be `Object[]`. |
| Treating `InvocationTargetException` as an array-packing error | Misdiagnosing an error inside the method | Read `getCause()` and inspect the target method. |

## 14. Self-check questions and practice exercises

1. What does the `Object... args` parameter of `Method.invoke` represent?
2. Why can a `String[]` be interpreted as the argument list when passed directly to `invoke`?
3. How do `(Object) array` and `(Object[]) array` differ at the call site?
4. If a target method declares `f(String...)`, what does `getParameterCount()` return when the method has only that parameter?
5. Why does `f.invoke(null, "A", "B")` not auto-pack into `String[]`?
6. What is the safe way to pass an `Object[]` to a target method taking `Object[]`?
7. Why do `int[]` and `int[][]` behave differently with respect to `Object[]`?
8. How does `m.invoke(null, (Object)null)` differ from `m.invoke(null, (Object[])null)`?
9. What are two different causes that can make `Method.invoke` throw `IllegalArgumentException`?
10. Where does an error wrapped inside `InvocationTargetException` come from?
11. When debugging, which APIs identify the count and types of a method's formal parameters?
12. Did JEP 416 change the reflective invocation contract or only the implementation?

**Practice exercise:** run `ReflectiveArrayArguments`, then try changing `(Object) names` to `(Object[]) names` and observe `IllegalArgumentException`. Change the `names` array to a single element to distinguish wrong-count errors from wrong-type errors. Create target method `report(String title, int... ids)`, find it with `getMethod("report", String.class, int[].class)`, and invoke with `new Object[]{"IDs: ", new int[]{1, 2, 3}}`. Finally test empty-array and `null` cases using an outer `Object[]` with the exact element count.

## Official references

- [Oracle JDK 18 — `Method.invoke`](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/reflect/Method.html): `invoke(Object, Object...)` signature, argument count/type errors, and static method handling.
- [Oracle JDK 26 — `Method.invoke`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Method.html): confirms the reflection contract remains supported on modern JDKs.
- [Oracle — Reflection Troubleshooting: `Method.invoke()`](https://docs.oracle.com/javase/tutorial/reflect/member/methodTrouble.html): Oracle's examples on varargs, `null`, `Object`, and `Object[]` casts.
- [Java Language Specification — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): compiler rules choosing fixed-arity vs. variable-arity when calling `invoke` in Java code.
- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): reflection implementation change in JDK 18.
