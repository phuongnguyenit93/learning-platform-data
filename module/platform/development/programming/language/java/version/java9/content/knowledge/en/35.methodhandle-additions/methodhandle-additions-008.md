# Spreading and Collecting Arguments at a Specified Position with MethodHandle

Java 9 expanded the `MethodHandle` API with overloads allowing arguments to be spread or collected starting at a specific position in the parameter list. These operations reshape call signatures without writing adapter methods for every parameter combination.

Three mechanisms to distinguish:

- `asSpreader(pos, arrayType, arrayLength)`: accepts an array at the specified position and spreads the array elements into multiple arguments for the original method handle.
- `asCollector(pos, arrayType, arrayLength)`: accepts multiple individual arguments at the specified position, collects them into an array, and invokes the original method handle.
- `MethodHandles.collectArguments(target, pos, filter)`: invokes a filter method handle on a group of arguments, then feeds the filter's result into target's parameter at the specified position.

These APIs operate on the invocation type of a MethodHandle. They are useful when building adapters, dynamic invocation pipelines, call routers, or integration layers between array-based APIs and individual-parameter APIs.

## 1. MethodHandle and MethodType

`MethodHandle` is a typed reference to a method, constructor, or callable operation. Each handle has a `MethodType` describing its return type and parameter type list:

~~~java
MethodType type = handle.type();
~~~

For example, a handle to a static method:

~~~java
static String render(String prefix, int left, int right, String suffix) {
    return prefix + (left + right) + suffix;
}
~~~

has type:

~~~text
(String, int, int, String)String
~~~

This notation means the handle accepts four arguments in order String, int, int, String and returns String.

A handle can be created with `MethodHandles.Lookup.findStatic`:

~~~java
MethodHandle render = MethodHandles.lookup().findStatic(
    Example.class,
    "render",
    MethodType.methodType(
        String.class,
        String.class, int.class, int.class, String.class
    )
);
~~~

The type passed to `findStatic` must match the method signature. If the method cannot be found or access is denied, lookup fails with the corresponding exception.

For a handle to an instance method, the receiver is the first parameter in the MethodType. Therefore, position indices for spread/collect operations include that receiver.

## 2. Spreading arguments with asSpreader

Positional signature:

~~~java
MethodHandle asSpreader(
    int pos,
    Class<?> arrayType,
    int arrayLength
)
~~~

`asSpreader` creates a new handle whose invocation type changes as follows:

1. The original handle accepts a sequence of `arrayLength` individual parameters starting at position `pos`.
2. The new handle replaces that entire sequence of parameters with a single array parameter of type `arrayType`.
3. When the new handle is invoked, the array elements are spread out and passed to the corresponding positions of the original handle.

For example, if the original handle has type:

~~~text
(String, int, int, String)String
~~~

Using:

~~~java
MethodHandle spread = render.asSpreader(1, int[].class, 2);
~~~

The new handle has type:

~~~text
(String, int[], String)String
~~~

The two int parameters at positions 1 and 2 have been replaced by a single int[] parameter at position 1. When invoking:

~~~java
String result = (String) spread.invokeWithArguments(
    "sum=", new int[] {4, 5}, "!"
);
~~~

the array is spread into two int arguments for the original render method. The result is `sum=9!`.

### Meaning of pos and arrayLength

- `pos` is the zero-based starting index of the parameter group in the original handle's MethodType.
- `arrayLength` is the number of consecutive parameters to be replaced by one array argument.
- `arrayType` must be an array type whose component type is compatible with the parameter group being spread.

In the example above, pos = 1 because the first parameter is prefix. Two consecutive int parameters are spread, so arrayLength = 2.

The older overload:

~~~java
handle.asSpreader(arrayType, arrayLength)
~~~

applies to the parameter group at the end of the signature. The overload with pos allows choosing a position in the middle of the parameter list, keeping parameters before and after the spread group intact.

## 3. Collecting arguments with asCollector

Positional signature:

~~~java
MethodHandle asCollector(
    int pos,
    Class<?> arrayType,
    int arrayLength
)
~~~

`asCollector` performs the reverse conversion of `asSpreader`:

1. The original handle has an array-typed parameter at position `pos`.
2. The new handle replaces that array parameter with `arrayLength` individual parameters of the array's component type.
3. When the new handle is invoked, the individual arguments are collected into an array and passed to the original handle.

Suppose a method accepts an array:

~~~java
static String renderArray(String prefix, int[] values, String suffix) {
    return prefix + (values[0] + values[1]) + suffix;
}
~~~

The original handle has type:

~~~text
(String, int[], String)String
~~~

Using:

~~~java
MethodHandle collector =
    renderArray.asCollector(1, int[].class, 2);
~~~

The new handle has type:

~~~text
(String, int, int, String)String
~~~

When invoking:

~~~java
String result = (String) collector.invokeWithArguments(
    "sum=", 4, 5, "!"
);
~~~

the two int arguments are collected into an int[] and passed to renderArray. The result is still `sum=9!`.

### Choosing arrayType and element count

- `arrayType` must be an array type accepted by the original handle's parameter.
- The component type of the array must be compatible with the types of the arguments being collected.
- `arrayLength` specifies the number of elements in the array created on each invocation.
- `pos` must point to the array parameter in the original handle's signature.

The older overload:

~~~java
handle.asCollector(arrayType, arrayLength)
~~~

applies to an array parameter at the end of the signature. The overload with pos allows collecting arguments at any valid position, even when the handle has additional parameters following it.

## 4. Comparing asSpreader and asCollector

| Characteristic | asSpreader | asCollector |
|---|---|---|
| Original handle signature | Multiple individual parameters | One array parameter |
| New handle signature | One array parameter | Multiple individual parameters |
| Conversion direction | Array into arguments | Arguments into array |
| Position | `pos` is start of original parameter group | `pos` is position of original array parameter |
| Count | `arrayLength` elements spread | `arrayLength` elements collected |

They can be viewed as symmetric adapters in argument shape:

~~~text
asSpreader:
(String, int, int, String)
          |
          | spread two ints from array
          v
(String, int[], String)

asCollector:
(String, int[], String)
          |
          | collect two ints into array
          v
(String, int, int, String)
~~~

Both create a new MethodHandle; the original handle continues to exist unmodified.

## 5. collectArguments: running a filter and inserting the result

`MethodHandles.collectArguments` is a different combinator from `MethodHandle.asCollector`.

Signature:

~~~java
MethodHandle collectArguments(
    MethodHandle target,
    int pos,
    MethodHandle filter
)
~~~

For a filter returning a non-void value:

1. Arguments in the corresponding slice are passed to filter.
2. Filter runs and returns a value.
3. The returned value is supplied to target's parameter at position `pos`.
4. Remaining parameters of target come from the invocation of the new handle.

For example, given two methods:

~~~java
static int add(int left, int right) {
    return left + right;
}

static String format(String prefix, int total, String suffix) {
    return prefix + total + suffix;
}
~~~

Handle `format` has type:

~~~text
(String, int, String)String
~~~

Handle `add` has type:

~~~text
(int, int)int
~~~

Create the combined handle:

~~~java
MethodHandle combined =
    MethodHandles.collectArguments(format, 1, add);
~~~

Filter `add` returns int and its result is inserted into the second parameter of format (position 1). The new handle has type:

~~~text
(String, int, int, String)String
~~~

When invoking:

~~~java
String result = (String) combined.invokeWithArguments(
    "sum=", 4, 5, "!"
);
~~~

the processing order is:

1. Keep prefix `sum=` for the first parameter of format.
2. Call add(4, 5), receiving result 9.
3. Supply 9 to the total parameter of format.
4. Pass suffix `!` to the final parameter of format.

The result is `sum=9!`.

### Difference from filterArguments

`MethodHandles.filterArguments` applies filters to one or more corresponding parameters of target, typically on a one-filter-per-parameter-position basis.

`collectArguments` allows a single filter to accept multiple input arguments and produce one value to substitute for one parameter of target. Thus, it fits cases where data must be combined or computed before calling target.

### Difference from asCollector

- `asCollector` only packs multiple arguments into an array and passes that array into the original handle.
- `collectArguments` invokes an arbitrary filter; the filter can sum, convert, look up, or construct an object and pass its result to target.

If you only need to pack values into an array, use asCollector. If you need to execute logic to produce a parameter value, use collectArguments.

## 6. Parameter positions and instance method receivers

The index `pos` is always counted on the MethodHandle's parameter list, not by parameter positions in source code.

For a static method:

~~~java
static String render(String prefix, int left, int right, String suffix)
~~~

the positions are:

| pos | Parameter |
|---:|---|
| 0 | prefix |
| 1 | left |
| 2 | right |
| 3 | suffix |

For a handle to an instance method:

~~~java
class Calculator {
    int add(int left, int right) {
        return left + right;
    }
}
~~~

A MethodHandle created by `findVirtual` has the receiver as the first parameter:

~~~text
(Calculator, int, int)int
~~~

Consequently:

- pos 0 is the receiver Calculator.
- pos 1 is left.
- pos 2 is right.

If you want to spread two int arguments, use pos = 1. If you use pos = 0, you are targeting the receiver position and the array component type would have to match that position; this is usually not what is intended.

Inspect `handle.type()` before choosing pos, especially when working with dynamically created handles or handles that have gone through multiple adaptation steps.

## 7. Type checking, arity, and common errors

Combinators validate MethodType when creating a new handle. Conditions that must hold:

- `pos` is within the appropriate parameter range.
- `arrayType` is an array class.
- `arrayLength` is non-negative and does not exceed the number of modifiable parameters.
- For asSpreader, the array's component type is compatible with the target parameter slice.
- For asCollector, target's parameter at pos accepts arrayType.
- For collectArguments, filter's return type is compatible with target's parameter at pos; filter's parameters match the argument slice of the new handle.

If the type structure cannot be formed, adaptation may fail with `IllegalArgumentException` or `WrongMethodTypeException`, depending on the specific error. Method handle lookup errors can raise `NoSuchMethodException` or `IllegalAccessException`.

When invoking the handle, runtime errors from the target method can be thrown as normal. Dynamic invocation APIs such as `invokeWithArguments` declare throwing Throwable, so callers must handle or declare appropriate exceptions.

### Checking MethodType after each step

~~~java
MethodHandle adapted = target.asSpreader(1, int[].class, 2);
System.out.println(adapted.type());
~~~

Do not guess the type after adaptation. Inspect `type()` and compare it against how it will actually be called.

If type conversions are needed beyond spreading/collecting arguments, `asType(newType)` can be used when conversions are supported by MethodHandle. `asType` cannot turn two completely incompatible signatures into a valid invocation.

## 8. Varargs and fixed arity

A MethodHandle pointing to a varargs method may carry variable-arity collector behavior. In that case, the invocation mechanism can automatically collect trailing arguments into the varargs array type.

~~~java
static String join(String separator, String... values) {
    return String.join(separator, values);
}
~~~

If you want to invoke strictly with a fixed signature taking the array parameter, use:

~~~java
MethodHandle fixed = handle.asFixedArity();
~~~

`asFixedArity()` produces a handle with fixed-arity invocation behavior that does not automatically collect trailing arguments under variable-arity rules.

While learning or building adapters, prefer `asSpreader(pos, arrayType, length)` and `asCollector(pos, arrayType, length)` to express explicitly the count and position of arguments to transform. That avoids confusion between explicit adaptation and automatic varargs behavior.

## 9. Chaining multiple adaptation steps

Adaptations can be chained. For example, first spread an array into individual arguments, then change types if needed:

~~~java
MethodHandle spread = target.asSpreader(1, int[].class, 2);
MethodHandle adapted = spread.asType(
    MethodType.methodType(
        String.class, String.class, int[].class, String.class
    )
);
~~~

When chaining multiple combinators:

1. Check the initial handle type.
2. Apply one adaptation.
3. Re-check `type()`.
4. Determine the argument order of the new handle.
5. Proceed to the next step only when the new type matches the goal.

Each combinator creates a new handle. Chaining multiple steps does not modify the original handle, though it can make the final signature harder to read. Keep intermediate variables with role-indicating names such as `spread`, `collector`, or `combined`.

## 10. Runnable Java example

The example below demonstrates all three mechanisms:

- `asSpreader`: converts two int parameters into one int[].
- `asCollector`: converts one int[] parameter into two int parameters.
- `collectArguments`: calls filter add to compute a sum and inserts the sum into format.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class MethodHandleCollectExample {
    public static String render(String prefix, int left, int right,
            String suffix) {
        return prefix + (left + right) + suffix;
    }

    public static String renderArray(String prefix, int[] values,
            String suffix) {
        return prefix + (values[0] + values[1]) + suffix;
    }

    public static int add(int left, int right) {
        return left + right;
    }

    public static String format(String prefix, int total, String suffix) {
        return prefix + total + suffix;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle render = lookup.findStatic(
            MethodHandleCollectExample.class,
            "render",
            MethodType.methodType(
                String.class, String.class, int.class, int.class, String.class
            )
        );

        MethodHandle spread = render.asSpreader(1, int[].class, 2);
        System.out.println("spread type=" + spread.type());
        System.out.println("spread result="
            + spread.invokeWithArguments("sum=", new int[] {4, 5}, "!"));

        MethodHandle renderArray = lookup.findStatic(
            MethodHandleCollectExample.class,
            "renderArray",
            MethodType.methodType(
                String.class, String.class, int[].class, String.class
            )
        );

        MethodHandle collector = renderArray.asCollector(1, int[].class, 2);
        System.out.println("collector type=" + collector.type());
        System.out.println("collector result="
            + collector.invokeWithArguments("sum=", 4, 5, "!"));

        MethodHandle add = lookup.findStatic(
            MethodHandleCollectExample.class,
            "add",
            MethodType.methodType(int.class, int.class, int.class)
        );
        MethodHandle format = lookup.findStatic(
            MethodHandleCollectExample.class,
            "format",
            MethodType.methodType(
                String.class, String.class, int.class, String.class
            )
        );

        MethodHandle combined = MethodHandles.collectArguments(format, 1, add);
        System.out.println("collectArguments type=" + combined.type());
        System.out.println("collectArguments result="
            + combined.invokeWithArguments("sum=", 4, 5, "!"));
    }
}
~~~

Save in `MethodHandleCollectExample.java`, compile, and run with Java 9 or later:

~~~shell
javac --release 9 -Xlint:all MethodHandleCollectExample.java
java MethodHandleCollectExample
~~~

Exact stdout output:

~~~text
spread type=(String,int[],String)String
spread result=sum=9!
collector type=(String,int,int,String)String
collector result=sum=9!
collectArguments type=(String,int,int,String)String
collectArguments result=sum=9!
~~~

Output analysis:

1. Handle spread replaces two int parameters with one int[] at position 1.
2. Handle collector replaces the int[] parameter with two int parameters at position 1.
3. collectArguments invokes add(4, 5), then inserts value 9 into format's total parameter.
4. All three new handles have types and outputs printed in exact accordance with the adaptation contract.

## 11. Common mistakes

- **Confusing conversion direction:** asSpreader accepts an array to invoke a target with multiple parameters; asCollector accepts multiple parameters to invoke a target with an array.
- **Confusing asCollector with collectArguments:** one creates an array; the other invokes a filter and inserts its result into target.
- **Using pos based on source parameter position while forgetting the receiver:** for instance methods, the receiver is the first parameter of the MethodHandle.
- **Choosing an incompatible arrayType:** the component type must match the parameters being spread or collected.
- **Choosing the wrong arrayLength:** the element count must match the parameter slice to convert.
- **Assuming the overload without pos handles any position:** the older overload operates at the end of the signature; use the positional overload to choose a middle position.
- **Not checking type() after adaptation:** each step can change arity and parameter order.
- **Using collectArguments when only array packing is needed:** asCollector expresses the intent more directly.
- **Using asCollector when a value computation is needed:** use collectArguments with an appropriate filter.
- **Confusing varargs with an explicit collector:** use asFixedArity when a fixed array signature is needed.
- **Ignoring Throwable on dynamic invocation:** invokeWithArguments can throw target errors and call-linkage errors.
- **Using MethodHandle adaptation as a way to bypass access checks:** Lookup still checks access privileges when creating handles.

## 12. Official references

- [MethodHandle — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html): handle types, asSpreader, asCollector, asFixedArity, and invokeWithArguments.
- [MethodHandles — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): collectArguments, filterArguments, Lookup, and combinators.
- [MethodType — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodType.html): representation of return type and parameter list.
- [JEP 274: Enhanced Method Handles](https://openjdk.org/jeps/274): enhancements to MethodHandle combinators introduced in Java 9.