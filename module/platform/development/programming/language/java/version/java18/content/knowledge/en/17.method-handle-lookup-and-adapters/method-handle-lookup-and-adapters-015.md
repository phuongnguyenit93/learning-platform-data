# `asCollector()`: Collecting Parameters Into an Array and Checking Element Count

## 1. Scenario: Target Method Takes an Array, Yet the Caller Has Individual Arguments

Suppose a Java library provides a method accepting a label and a string array:

~~~java
public static String render(String label, String[] items) {
    return label + ": " + String.join(", ", items);
}
~~~

The target method accepts exactly **two parameters**: `String label` and `String[] items`. At a dynamic call site, however, the application holds individual values `"A"`, `"B"`, `"C"`. How can we invoke a `MethodHandle` accepting those separate values without manually creating `new String[] {...}` at every call site?

`MethodHandle.asCollector(Class<?> arrayType, int arrayLength)` creates a **handle adapter**. The adapter accepts a fixed number of element arguments, packs them into an array, and passes that array into the trailing array parameter of the original method handle.

~~~text
Target method:                 render(String, String[])
Initial handle:                (String,String[])String

asCollector(String[].class, 3)
               |
               v
Adapted handle:                (String,String,String,String)String
                                 label item[0] item[1] item[2]
               |
               v
Packed:                        String[] {"A", "B", "C"}
               |
               v
Target call:                   render("batch", items)
~~~

**The number `3` in `asCollector(String[].class, 3)` is the number of elements collected into the array**, not the total parameter count of the adapted handle. The resulting handle has four parameters because it preserves the `label` parameter.

This lesson belongs to the **Lookup and Adapters** chapter of the Java 18 module. `MethodHandle` and `asCollector` are public APIs still usable on modern JDKs; this lesson focuses on type contracts, argument counts, and current error handling.

## 2. Distinguishing Handle Types Before and After `asCollector`

`MethodType` describes the return type and all parameter types of a handle in order.

~~~java
import java.lang.invoke.MethodType;

MethodType original = MethodType.methodType(
        String.class, String.class, String[].class);

System.out.println(original); // (String,String[])String
~~~

When `render` is looked up with `findStatic`, the handle's `type()` matches `original`. Calling:

~~~java
MethodHandle collect3 = originalHandle.asCollector(String[].class, 3);
System.out.println(collect3.type());
// (String,String,String,String)String
~~~

Meaning of each type:

| Value | Arguments Caller Must Provide | Arguments Target Method Receives |
| --- | --- | --- |
| Original handle: `(String,String[])String` | One `String` and one `String[]` | One `String` and one `String[]` |
| 0-element collector: `(String)String` | One `String` | One `String` and an empty array `String[0]` |
| 1-element collector: `(String,String)String` | Two `String`s | One `String` and `String[1]` |
| 3-element collector: `(String,String,String,String)String` | Four `String`s | One `String` and `String[3]` |

`asCollector` returns **a new `MethodHandle`**. It neither alters the declared Java method signature nor mutates `originalHandle`'s type. You can keep multiple distinct collectors pointing to the same original handle.

## 3. The Two Arguments `arrayType` and `arrayLength`

The common overload is:

~~~java
MethodHandle adapted = target.asCollector(
        String[].class,
        3);
~~~

The two parameters of `asCollector` have distinct meanings:

- `arrayType` is the **array type created to collect the elements**, such as `String[].class` or `int[].class`. It must be a valid array type compatible with the array parameter at the target collection position.
- `arrayLength` is the **number of element arguments** that will replace the array parameter. This count is fixed when creating the adapter, must be non-negative, and must satisfy JVM method-type limits.

With the two-argument overload, **the collection position is the final parameter** of the original handle. For example, in `render(String, String[])`, `label` remains first; only `String[]` is expanded into multiple `String`s.

If you need to collect an array at a different position, modern JDKs provide `asCollector(int collectArgPos, Class<?> arrayType, int arrayLength)`, covered in section 7.

### Zero Length Is Valid

~~~java
MethodHandle collect0 = originalHandle.asCollector(
        String[].class, 0);
~~~

This handle accepts **zero elements** for the array, while still accepting all other parameters of the original handle. When calling `render("batch", ...)`, the adapter allocates `String[0]`. The output of `render` can be `"batch: "`.

Thus "collecting 0 elements" is different from "not calling the target method": **the target method is still invoked** and receives an empty array in the array position.

## 4. Complete Java Example: Creating Collectors and Testing 0, 1, and 3 Elements

Save the program as `AsCollectorDemo.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class AsCollectorDemo {

    public static String render(String label, String[] items) {
        return label + ": " + String.join(", ", items);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodType declared = MethodType.methodType(
                String.class, String.class, String[].class);

        MethodHandle base = lookup.findStatic(
                AsCollectorDemo.class, "render", declared);

        MethodHandle collect0 = base.asCollector(String[].class, 0);
        MethodHandle collect1 = base.asCollector(String[].class, 1);
        MethodHandle collect3 = base.asCollector(String[].class, 3);

        System.out.println("base     = " + base.type());
        System.out.println("collect0 = " + collect0.type());
        System.out.println("collect1 = " + collect1.type());
        System.out.println("collect3 = " + collect3.type());

        String a = (String) collect0.invokeExact("batch");
        String b = (String) collect1.invokeExact("batch", "A");
        String c = (String) collect3.invokeExact(
                "batch", "A", "B", "C");

        System.out.println(a);
        System.out.println(b);
        System.out.println(c);

        try {
            // Missing one element: call site has 3 args, handle expects 4.
            String wrong = (String) collect3.invokeExact(
                    "batch", "A", "B");
            System.out.println(wrong);
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrong number of arguments");
        }

        // Original handle still takes a complete array.
        String original = (String) base.invokeExact(
                "batch", new String[] {"A", "B", "C"});
        System.out.println(original);
    }
}
~~~

Compile and run with a modern JDK:

~~~bash
javac AsCollectorDemo.java
java AsCollectorDemo
~~~

Expected output:

~~~text
base     = (String,String[])String
collect0 = (String)String
collect1 = (String,String)String
collect3 = (String,String,String,String)String
batch:
batch: A
batch: A, B, C
wrong number of arguments
batch: A, B, C
~~~

The line `batch:` is printed with a trailing space because `render` concatenates `": "`. In terminal output, trailing whitespace can be subtle; it does not affect the empty-array semantics.

**Two takeaways from the example:** `asCollector` does not make the `label` parameter disappear, and a collector with `arrayLength = 3` requires three separate elements on every invocation.

## 5. Element Count Checks Happen at Two Different Times

Distinguish **adapter-creation errors** from **adapter-invocation errors**.

### At Adapter Creation

~~~java
MethodHandle collect2 = base.asCollector(String[].class, 2);
~~~

The JDK checks the array type, parameter position, and length to collect. If any are invalid, creating the collector can throw `IllegalArgumentException` (or `NullPointerException` when the passed array type is `null` per API contract).

Example of an invalid negative count:

~~~java
try {
    base.asCollector(String[].class, -1);
    throw new AssertionError("Expected IllegalArgumentException");
} catch (IllegalArgumentException expected) {
    System.out.println("negative arrayLength is invalid");
}
~~~

### At Adapter Invocation

Once `collect2` is created successfully, its type is fixed as:

~~~text
(String,String,String)String
        |      |
       item0  item1
~~~

With `invokeExact`, **the call site must match `collect2`'s parameter types and return type exactly**. If only one item is passed:

~~~java
try {
    String result = (String) collect2.invokeExact("batch", "A");
    System.out.println(result);
} catch (java.lang.invoke.WrongMethodTypeException expected) {
    System.out.println("Expected two collected items");
}
~~~

The error stems from the invocation type `(String,String)String` mismatching `(String,String,String)String`; `render` never received a two-element array.

Similarly, passing **more than** two items causes the `invokeExact` call site to mismatch the collector's arity:

~~~java
// Illustration of an ill-typed call, never reaches target:
// String result = (String) collect2.invokeExact(
//         "batch", "A", "B", "C");
~~~

A collector will never "automatically pick" two of the three items and discard the third. **The element count is baked into the `MethodType` created when calling `asCollector`.**

## 6. Two Distinct Errors: Wrong Length vs. Wrong Element Type

`arrayLength` governs element count; `arrayType` governs each element's type.

Suppose `collect2` expects:

~~~text
(String,String,String)String
 label  item0  item1
~~~

Each collected element must be `String` at the `invokeExact` call site. For example:

~~~java
String ok = (String) collect2.invokeExact(
        "batch", "A", "B");
~~~

However:

~~~java
// int is not String, even though argument count is right.
String wrong = (String) collect2.invokeExact(
        "batch", 123, "B");
~~~

The second call throws `WrongMethodTypeException` because the second argument type is `int`, while the handle expects `String`. The issue here is **element type**, not array length.

With `invoke(...)`, certain conversions/type adaptations may occur under the `MethodHandle` contract; adaptation failures can still happen. Do not rely on `invoke(...)` to silently coerce mistyped data or ignore argument counts: library design should validate metadata and inputs before execution.

### Primitive Arrays Work Too

`asCollector` is not limited to reference-type arrays. For a method accepting `int[]`:

~~~java
import java.util.Arrays;

public static int sum(int[] numbers) {
    return Arrays.stream(numbers).sum();
}
~~~

Corresponding adapter:

~~~java
MethodHandle base = MethodHandles.lookup().findStatic(
        AsCollectorDemo.class,
        "sum",
        MethodType.methodType(int.class, int[].class));

MethodHandle sum3 = base.asCollector(int[].class, 3);
// sum3.type(): (int,int,int)int

int total = (int) sum3.invokeExact(2, 3, 5);
System.out.println(total); // 10
~~~

Both snippets above are extensions to add to `AsCollectorDemo`; `sum` must be a static method in the same class and `Arrays` must be imported. With `int[].class`, the collector's element parameters have type `int`, not `Integer` under `invokeExact`.

## 7. Collecting an Array at a Non-Trailing Parameter Position

On modern JDKs, you can specify the array parameter's position with:

~~~java
MethodHandle adapted = target.asCollector(
        int collectArgPos,
        Class<?> arrayType,
        int arrayLength);
~~~

For example, a target method whose array is at **position 0**, followed by an integer:

~~~java
public static String repeat(String[] words, int times) {
    return String.join("-", words).repeat(times);
}
~~~

Original type:

~~~text
(String[],int)String
~~~

Creating a collector at position 0:

~~~java
MethodHandle base = MethodHandles.lookup().findStatic(
        AsCollectorDemo.class,
        "repeat",
        MethodType.methodType(String.class, String[].class, int.class));

MethodHandle collect2 = base.asCollector(0, String[].class, 2);

System.out.println(collect2.type());
// (String,String,int)String

String result = (String) collect2.invokeExact("A", "B", 2);
System.out.println(result); // A-BA-B
~~~

`collectArgPos = 0` identifies the array parameter inside `base.type()`, not the first item's index in some external data structure. The adapter accepts two `String`s in sequence to build `String[]` at position 0, keeping `int times` behind them.

This snippet is also an extension to `AsCollectorDemo`, not a new standalone Java file.

Points to remember:

- Positions are **zero-based**, like most Java APIs.
- The specified position must be a parameter position capable of accepting the corresponding array type.
- `arrayLength` replaces only that single array parameter with a sequence of element parameters; it does not absorb other parameters.
- The two-argument overload `asCollector(arrayType, arrayLength)` is handier when the array is last; the three-argument overload provides explicit position control.

## 8. General Type Model

Suppose the original handle has type:

~~~text
(P0, ..., Pk-1, ArrayType, Pk+1, ..., Pn)Return
                     ^
              collectArgPos = k
~~~

After `asCollector(k, ArrayType.class, m)`, when the array element type is `E`:

~~~text
(P0, ..., Pk-1, E, E, ... m times ..., E, Pk+1, ..., Pn)Return
~~~

The new total parameter count is:

\[
\text{newParameterCount} = \text{originalParameterCount} - 1 + m
\]

For example, `(String,String[])String` has 2 parameters; when collecting 3 elements:

\[
2 - 1 + 3 = 4
\]

When collecting 0 elements:

\[
2 - 1 + 0 = 1
\]

This formula counts **parameters in `MethodType`**, not total JVM descriptor slots across all parameters. Types `long` and `double` occupy two slots in a JVM descriptor; when constructing large signatures, the JDK must still enforce method-type slot limits. Thus some non-negative `arrayLength` values can still be rejected if they push the method type beyond supported limits.

## 9. Differences Among `asCollector`, `asSpreader`, and `asVarargsCollector`

All three APIs deal with arrays, yet they are not interchangeable:

| API | Conceptual Transformation | Example |
| --- | --- | --- |
| `asCollector(String[].class, 2)` | Multiple individual `String` arguments → one `String[]` to invoke target | `(String,String[])String` → `(String,String,String)String` |
| `asSpreader(String[].class, 2)` | One `String[]` at call site → two individual `String` arguments for target | `(String,String,String)String` → `(String,String[])String` |
| `asVarargsCollector(String[].class)` | Creates a handle exhibiting varargs collection across compatible call types | Supports more flexible varargs invocation than fixed-length `asCollector` |

`asCollector` creates a **fixed parameter shape**. The element count must be chosen when building the adapter. `asVarargsCollector` fits better when an API needs to support varying element counts across arities under method handle varargs rules.

`asSpreader` transforms in the opposite parameter-shape direction, while imposing its own type and length checks. Never equate these APIs with how normal Java compilation handles `String...` syntax: these are dynamic `MethodHandle` transformations.

### Two-Way Verification Example With `asSpreader`

Given `collect2`:

~~~java
MethodHandle collect2 = base.asCollector(String[].class, 2);
// (String,String,String)String

MethodHandle spreadAgain = collect2.asSpreader(String[].class, 2);
// (String,String[])String

String value = (String) spreadAgain.invokeExact(
        "batch", new String[] {"A", "B"});
System.out.println(value); // batch: A, B
~~~

This example illustrates two symmetric type transformations in parameter count and values for a simple case; do not assume every adapter chain cancels all effects, costs, or edge behaviors of individual adapters.

## 10. Always Check `handle.type()` Before Invoking

In libraries constructing method handles from dynamic metadata, printing `type()` is a concise diagnostic step. It confirms both parameter count and parameter type order.

~~~java
MethodHandle collector = base.asCollector(String[].class, 3);

MethodType t = collector.type();
System.out.println(t.returnType());          // class java.lang.String
System.out.println(t.parameterCount());      // 4
System.out.println(t.parameterType(0));      // class java.lang.String
System.out.println(t.parameterType(1));      // class java.lang.String
System.out.println(t.parameterType(2));      // class java.lang.String
System.out.println(t.parameterType(3));      // class java.lang.String
~~~

To validate against an expected schema:

~~~java
MethodType required = MethodType.methodType(
        String.class,
        String.class, String.class, String.class, String.class);

if (!collector.type().equals(required)) {
    throw new IllegalStateException(
            "Unexpected collector type: " + collector.type());
}
~~~

This step is useful with `invokeExact`: every parameter type and the return type at the call site must match `MethodType`. There is no need to "probe arities" by trial calls when `handle.type()` already tells you the exact types.

## 11. Applying This in Dispatchers and Plugin APIs

Suppose a system receives JSON data containing a `label` and a list of `items`. Depending on configuration, it needs to call target method `render(String, String[])` with a specific number of elements.

An appropriate workflow:

1. **Identify target method and signature:** use lookup with `MethodType.methodType(String.class, String.class, String[].class)`, verifying member access permissions.
2. **Determine the element count to collect:** for instance, a command's item count is `3`.
3. **Create the collector for that size:** `base.asCollector(String[].class, 3)`.
4. **Verify the resulting handle type:** `collector.type()` must align with how the application prepares arguments.
5. **Invoke with matching count and data types:** pick `invokeExact` when the call-site signature is fixed and known, or an appropriate invocation API for dynamic runtime data after validation.

**Do not automatically build a new collector per request** if a request can just invoke the `String[]`-accepting handle directly. When item counts vary frequently, keeping the array-accepting handle and passing an already-built array can be simpler than creating many fixed-arity collectors. Choose an adapter because it matches a specific call contract, not on the assumption it is always faster.

If caching collectors by length, consider bounding the cache size and class-loader lifetimes so resources are not retained unnecessarily. This lesson focuses on the API contract; performance measurement must be grounded in your target workload and JDK.

## 12. Common Errors and How to Distinguish Them

| Symptom | Cause to Examine | How to Verify |
| --- | --- | --- |
| `IllegalArgumentException` immediately at `asCollector` | `arrayType` is not an array, incompatible with parameter at collection position, invalid `arrayLength`, or exceeds type limits | Print `base.type()`; verify array position, array type, and length. |
| `WrongMethodTypeException` at `invokeExact` when missing an item | Call site has fewer parameters than collector type | Print `collector.type()` and verify exact item count. |
| `WrongMethodTypeException` at `invokeExact` when extra item is passed | Call site has more parameters than collector type | Check the element count used when creating the collector. |
| `WrongMethodTypeException` even with the right item count | Item type or return type at call site mismatches | Compare `collector.type()` against call-site `MethodType`; watch primitives vs. wrappers. |
| `NoSuchMethodException` at `findStatic` | Declared name or `MethodType` mismatches target method | Check return type and parameter type order. |
| `IllegalAccessException` at lookup | Lookup lacks permission to access target method | Check JPMS, class, and member privileges; adapters do not grant access. |
| Target method throws business exception | Adapter delivered arguments to target; target itself threw error | Record original exception and debug business logic separately. |
| Cannot call `asCollector` on a handle without a suitable array parameter | No array-accepting slot exists | Check `base.type()`, adjust method design, or pick another suitable adapter. |

A `WrongMethodTypeException` does not mean the target method executed. Call-site type mismatches occur before `render` is ever invoked. To verify behavior thoroughly, write a test confirming a valid call path alongside separate negative tests for missing and extra element counts.

## 13. Useful Verification Test Matrix

On the same modern JDK, run the following cases with handle `base` accepting `(String,String[])String`:

| Test | Adapter Created | Invocation | Expected Outcome |
| --- | --- | --- | --- |
| Collect zero elements | `asCollector(String[].class, 0)` | `invokeExact("batch")` returning `String` | Succeeds; target receives an empty array. |
| One element | `asCollector(String[].class, 1)` | `invokeExact("batch", "A")` | Succeeds; target receives a 1-element array. |
| Two elements | `asCollector(String[].class, 2)` | `invokeExact("batch", "A", "B")` | Succeeds; target receives a 2-element array. |
| Missing one element | `asCollector(String[].class, 2)` | `invokeExact("batch", "A")` | `WrongMethodTypeException`. |
| Extra element | `asCollector(String[].class, 2)` | `invokeExact("batch", "A", "B", "C")` | `WrongMethodTypeException`. |
| Negative count | `asCollector(String[].class, -1)` | Target not invoked | Adapter creation rejected. |
| Incompatible array kind | `asCollector(int[].class, 2)` | Target not invoked | Adapter creation rejected. |
| Right array, wrong item type | `asCollector(String[].class, 2)` | `invokeExact("batch", 10, "B")` | `WrongMethodTypeException`. |
| Collect at position 0 | `asCollector(0, String[].class, 2)` on `(String[],int)String` handle | `invokeExact("A", "B", 2)` | Succeeds; target receives `String[]{"A", "B"}` and `2`. |

In real tests, assign the result in an expression expecting the exact return type. For example, an `invokeExact` call on a `String`-returning handle requires a matching context:

~~~java
String text = (String) collector.invokeExact(
        "batch", "A", "B");
~~~

If you accidentally write:

~~~java
collector.invokeExact("batch", "A", "B");
~~~

as a standalone statement discarding the result, the call site may expect return type `void`, causing `WrongMethodTypeException` even though all three arguments were right. That is a **call-site return type error**, not an element-collection error.

## 14. Self-Check Questions

1. Given original handle `(String,int[])long`, how many parameters does `asCollector(int[].class, 4)` produce? List all types in order.
2. Given original handle `(String,String[])String`, does a collector with `arrayLength = 0` invoke the target? What does the target receive?
3. Why does `asCollector(String[].class, 3)` not mean the collector always has three parameters total?
4. Why must a fixed `arrayLength = 2` collector not silently accept three items and drop the last one?
5. When `invokeExact` throws `WrongMethodTypeException`, how do you distinguish wrong item count from wrong item type or wrong return type?
6. For method `repeat(String[] words, int times)`, why is the two-argument overload of `asCollector` less suitable than the overload with `collectArgPos = 0`?
7. How does `asCollector` differ from `asSpreader` in the direction of type transformation?
8. If element counts vary per JSON request, when should you keep a handle accepting `String[]` directly instead of creating many collectors?
9. Does a successful lookup guarantee `asCollector` can build an adapter for any `arrayType` and `arrayLength`? Why or why not?
10. Why is checking `handle.type()` before invocation so helpful in systems building dynamic signatures?

## 15. Key Takeaways

- **`asCollector(arrayType, arrayLength)`** replaces a trailing array parameter of a handle with exact `arrayLength` element parameters and packs them into an array when invoking the target.
- **`arrayLength = 0` is valid:** the target is still invoked with an empty array.
- **The count is fixed in the collector's type**; missing or extra arguments at `invokeExact` cause an invocation type error.
- **Element types must also match:** `String[].class` creates `String` parameters, while `int[].class` creates `int` parameters.
- **`asCollector(collectArgPos, arrayType, arrayLength)`** lets you collect at a specific array parameter position.
- **`asCollector`, `asSpreader`, and `asVarargsCollector`** serve three distinct needs; pick the API matching the parameter shape required by caller and target.
- **Verifying with `base.type()` and `collector.type()`** clarifies parameter counts, type ordering, and root causes of errors before optimizing a system.
