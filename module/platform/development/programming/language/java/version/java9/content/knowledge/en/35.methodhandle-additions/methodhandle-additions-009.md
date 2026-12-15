# Verifying MethodType at Each Step of MethodHandle Composition in Java

## Objectives

In the **MethodHandle additions** group, composing multiple method handles requires verifying the exact signature at every step. **MethodType** describes the return type and parameter type list of an invocation. Every MethodHandle has a fixed MethodType, which can be read via the **type()** method.

When chaining handles using combinators such as **filterArguments()**, **filterReturnValue()**, **collectArguments()**, **foldArguments()**, **guardWithTest()**, or **permuteArguments()**, the output type of the previous step must be compatible with the input type required by the next step. A pipeline may be valid at each individual handle yet fail at a composition point due to a mismatched return type, wrong parameter position, wrong order, or a difference between primitive and wrapper types.

The safe approach is to determine the initial MethodType, compute the expected type after each combinator, call **type()** to verify the actual result, and use **asType()** only when intentionally adding a type-conversion step.

## 1. MethodType describes a MethodHandle's signature

A MethodType contains:

- The return type of the invocation.
- The number of parameters.
- The type of each parameter in exact order.

Example:

```java
MethodType type = MethodType.methodType(
        String.class, int.class, boolean.class);
```

This signature means the method takes an int and a boolean, and returns String:

```text
(int, boolean)String
```

Some common MethodTypes:

| MethodType | Meaning |
|---|---|
| ()void | Takes no parameters, returns no value |
| ()int | Takes no parameters, returns int |
| (String)int | Takes String, returns int |
| (int, int)int | Takes two ints, returns int |
| (Object)String | Takes Object, returns String |

MethodType distinguishes primitive and reference types precisely. Types int, long, boolean differ from Integer, Long, Boolean. String differs from Object. Parameter count and parameter order are also part of the signature.

Useful methods:

```java
MethodType type = handle.type();

Class<?> returnType = type.returnType();
int count = type.parameterCount();
Class<?> firstParameter = type.parameterType(0);

List<Class<?>> parameters = type.parameterList();
```

MethodType is immutable. Methods like **changeReturnType()**, **changeParameterType()**, **insertParameterTypes()**, and **dropParameterTypes()** create a new MethodType rather than mutating the existing object.

## 2. Creating and verifying MethodType from the start

When looking up a method handle via Lookup, the supplied MethodType must describe the target method accurately.

Example looking up a static method taking String and returning int:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle parser = lookup.findStatic(
        Parser.class,
        "parse",
        MethodType.methodType(int.class, String.class));
```

After obtaining the handle, you can always double-check:

```java
MethodType actual = parser.type();
MethodType expected =
        MethodType.methodType(int.class, String.class);

if (!actual.equals(expected)) {
    throw new IllegalStateException(
            "Unexpected MethodType: " + actual);
}
```

For instance methods, a MethodHandle created by **findVirtual()** adds the receiver as the handle's first parameter. For example, an instance method String transform(int) on class Worker has handle type **(Worker, int)String**. Account for this receiver when checking subsequent composition steps.

If the method being looked up does not exist, Lookup may throw **NoSuchMethodException**. If the caller lacks access permission, it may throw **IllegalAccessException**. A wrong return type or parameter in the descriptor also causes lookup to fail.

## 3. Verifying after each combinator

Do not verify only the initial handle and the final handle. Place a checkpoint after every composition step. When a pipeline is long, this pinpoints exactly which combinator produced an unexpected signature.

A simple helper:

```java
static MethodHandle checkType(
        String step,
        MethodHandle handle,
        MethodType expected) {

    MethodType actual = handle.type();

    if (!actual.equals(expected)) {
        throw new IllegalStateException(
                step + ": expected " + expected
                        + " but got " + actual);
    }

    return handle;
}
```

Usage:

```java
MethodHandle next = checkType(
        "after filterArguments",
        combined,
        MethodType.methodType(int.class, String.class));
```

Comparing with **equals()** checks the return type, parameter count, individual parameter types, and ordering. Simply printing types to the console without comparing them risks overlooking discrepancies in long logs.

## 4. Type rules of commonly used combinators

### filterArguments()

This combinator inserts one or more filters before corresponding parameters of target.

For each filtered position:

- The filter's return type must match the corresponding parameter type of target.
- The filter's parameters replace that target parameter in the new MethodType.
- The return type of the resulting handle preserves target's return type.

For example, target is (String)int and filter is (String)String. The filter transforms the String input before target runs. The result still has type (String)int.

```java
MethodHandle normalizedParser =
        MethodHandles.filterArguments(
                parser, 0, normalizer);

System.out.println(normalizedParser.type());
// (String)int
```

If the filter returns a type that does not match target's parameter at that position, the combinator cannot build the pipeline with the requested signature.

### filterReturnValue()

This combinator attaches a filter to the return value of target:

- The filter's parameter must accept target's return type.
- The parameters of the resulting handle match target's parameters.
- The return type of the resulting handle is the filter's return type.

For example, target (String)int and formatter (int)String produce handle (String)String:

```java
MethodHandle formatted =
        MethodHandles.filterReturnValue(
                normalizedParser, formatter);

System.out.println(formatted.type());
// (String)String
```

If target returns void, the filter must be a zero-argument handle; the result preserves target's parameters and uses the filter's return type.

### collectArguments()

This combinator feeds the result of a handle into one parameter position of target:

- The filter's return type must match target's parameter type at the chosen position.
- The filter's parameters are inserted into the resulting MethodType at that position.
- Other target parameters remain in order.

For example, target accepts (int, String)String and filter accepts (String)int. When calling collectArguments at position 0, the result accepts (String, String)String: the first String parameter passes through filter to become int, and the second String parameter continues directly to target.

For a void-returning filter, the filter executes as a side step and target's parameters at the insertion position are preserved. Therefore, verify the exact MethodType after creation rather than inferring from parameter counts alone.

### foldArguments()

This combinator combines a computation step with target, feeding the combiner's result into target per the rules of the chosen overload. Input parameters can be shared between combiner and target.

There are two main overloads: **foldArguments(target, combiner)** and **foldArguments(target, pos, combiner)**. The pos position affects which parameter group combiner consumes and where target receives the result.

Because the rules depend on the overload and combiner's return type, determine both handles' signatures, build the result, and immediately check **result.type()**. Do not use foldArguments purely on the intuition that combiner runs before target; parameter ordering is also part of the contract.

### guardWithTest()

This combinator selects one of two targets based on the boolean result of test:

- Test must return boolean.
- Test's parameters must match a leading prefix of target's parameter list.
- Target and fallback must have the exact same MethodType.
- The resulting handle has the same MethodType as target.

For example, test (String)boolean, target (String)String, and fallback (String)String produce result (String)String:

```java
MethodHandle guarded = MethodHandles.guardWithTest(
        test, target, fallback);

System.out.println(guarded.type());
// (String)String
```

If target and fallback differ in return type or parameter types, they cannot be combined into a single consistently typed branch.

### permuteArguments()

This combinator reorders, duplicates, or drops input parameters when forwarding them to target.

- The new MethodType must have the same return type as target.
- The reorder array has one element per target parameter.
- Each index specifies which parameter in the new MethodType supplies data for the corresponding target parameter.
- The type at the selected position must match target's parameter type.

For example, target (String, String)String can be turned into handle (String, String, String)String with reorder {2, 0}. The resulting handle takes three Strings, uses the third parameter as target's first argument and the first parameter as target's second argument; the second parameter of the resulting handle is unused.

### catchException()

This combinator creates a handle that catches a type of exception from target and transfers control to handler:

- Handler's return type must match target's return type.
- Handler's first parameter must accept the chosen exception type.
- Handler's subsequent parameters correspond to a leading prefix of target's parameter list.
- The resulting handle preserves target's MethodType.

Inspect handler's signature carefully when only a subset of target's parameters is needed. If handler takes the wrong exception type or returns the wrong type, composition will fail.

## 5. Difference between exact checking and type adaptation

A common source of confusion is that an **exact MethodType** and a **convertible MethodType** are not the same concept.

### asType()

**asType()** creates an adapter handle with a new MethodType if parameter and return conversions are permitted:

```java
MethodType genericType =
        MethodType.methodType(Object.class, Object.class);

MethodHandle generic = formatted.asType(genericType);

System.out.println(generic.type());
// (Object)Object
```

In this example, the adapter accepts Object, converts the input to String to call the original handle, and returns the String result as Object. The original handle retains its original MethodType; only the adapter handle has the new type.

Reference conversions may require a runtime cast. Boxing and unboxing may also be applied for primitives/wrappers. If a runtime value is incompatible, the invocation can throw ClassCastException or NullPointerException. If no valid conversion exists, **asType()** throws WrongMethodTypeException.

### explicitCastArguments()

**explicitCastArguments()** permits a broader set of explicit conversions than asType in certain primitive cases. Use it only when you genuinely want those casting semantics and have tested edge cases. It is not a substitute for designing the right MethodType for combinators.

### invokeExact() and invoke()

**invokeExact()** requires the descriptor at the call site to match the handle's MethodType exactly. Both argument types and return type at the call expression participate in the descriptor.

```java
String result =
        (String) formatted.invokeExact(" 21 ");
```

Here the call site has type (String)String. Passing Object or receiving the result as another type without creating an adapter may raise WrongMethodTypeException.

**invoke()** permits type adaptation according to MethodHandle conversion rules. **invokeWithArguments()** is convenient when holding a dynamic Object list, but is less explicit and should not be used to hide signature errors in a known pipeline.

## 6. Step-by-step verification process

For a real pipeline, verify in sequence:

1. Identify the exact original method and its MethodType.
2. List every filter, combiner, test, fallback, or handler with its own MethodType.
3. For each combinator, determine the consumed parameter positions, required matching return type, and new parameter types.
4. Create the new handle with the appropriate combinator.
5. Call type() immediately after that step.
6. Compare against the expected MethodType using equals().
7. If conversion is needed, create an adapter via asType() as a separate step and re-verify type().
8. Check that the call site of invokeExact() has the exact descriptor.
9. Run normal, boundary, and error data cases to uncover runtime cast or invocation exceptions.

A pipeline can be represented in a table:

| Step | Handle | Expected MethodType |
|---|---|---|
| 1 | Initial parser | (String)int |
| 2 | After filterArguments | (String)int |
| 3 | After filterReturnValue | (String)String |
| 4 | After guardWithTest | (String)String |
| 5 | After asType | (Object)Object |

If a step yields a type different from expected, stop at that step. Do not continue chaining subsequent combinators, because the error may only surface at a distant call site later.

## 7. Complete Java example: verifying MethodType after every step

The following program builds a pipeline consisting of string normalization, number parsing, result formatting, and branching via guardWithTest. After each step, a helper verifies the exact MethodType. Finally, the example creates an Object adapter and a parameter-reordering handle using permuteArguments.

Create the file **MethodTypeCompositionDemo.java**:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class MethodTypeCompositionDemo {
    private static String normalize(String text) {
        return text == null ? "" : text.trim();
    }

    private static int parse(String text) {
        return Integer.parseInt(text);
    }

    private static String format(int value) {
        return "value=" + value;
    }

    private static boolean isPositiveText(String text) {
        try {
            return Integer.parseInt(normalize(text)) >= 0;
        } catch (NumberFormatException exception) {
            return false;
        }
    }

    private static String rejected(String text) {
        return "rejected: " + text;
    }

    private static String join(String first, String second) {
        return first + "|" + second;
    }

    private static MethodHandle checkType(
            String step,
            MethodHandle handle,
            MethodType expected) {
        MethodType actual = handle.type();
        if (!actual.equals(expected)) {
            throw new IllegalStateException(
                    step + ": expected " + expected + " but got " + actual);
        }
        System.out.println(step + ": " + actual);
        return handle;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle normalizer = lookup.findStatic(
                MethodTypeCompositionDemo.class, "normalize",
                MethodType.methodType(String.class, String.class));
        MethodHandle parser = lookup.findStatic(
                MethodTypeCompositionDemo.class, "parse",
                MethodType.methodType(int.class, String.class));
        MethodHandle formatter = lookup.findStatic(
                MethodTypeCompositionDemo.class, "format",
                MethodType.methodType(String.class, int.class));
        MethodHandle test = lookup.findStatic(
                MethodTypeCompositionDemo.class, "isPositiveText",
                MethodType.methodType(boolean.class, String.class));
        MethodHandle fallback = lookup.findStatic(
                MethodTypeCompositionDemo.class, "rejected",
                MethodType.methodType(String.class, String.class));

        MethodHandle normalizedParser = checkType(
                "after filterArguments",
                MethodHandles.filterArguments(parser, 0, normalizer),
                MethodType.methodType(int.class, String.class));

        MethodHandle pipeline = checkType(
                "after filterReturnValue",
                MethodHandles.filterReturnValue(normalizedParser, formatter),
                MethodType.methodType(String.class, String.class));

        MethodHandle guarded = checkType(
                "after guardWithTest",
                MethodHandles.guardWithTest(test, pipeline, fallback),
                MethodType.methodType(String.class, String.class));

        MethodHandle adapted = checkType(
                "after asType",
                guarded.asType(MethodType.methodType(Object.class, Object.class)),
                MethodType.methodType(Object.class, Object.class));

        System.out.println("positive: " + (String) guarded.invokeExact(" 21 "));
        System.out.println("negative: " + (String) guarded.invokeExact("-4"));
        System.out.println("invalid: " + (String) guarded.invokeExact("abc"));
        System.out.println("adapted: "
                + (Object) adapted.invokeExact((Object) " 7 "));

        MethodHandle join = lookup.findStatic(
                MethodTypeCompositionDemo.class, "join",
                MethodType.methodType(String.class, String.class, String.class));
        MethodType permutedType = MethodType.methodType(
                String.class, String.class, String.class, String.class);
        MethodHandle permuted = checkType(
                "after permuteArguments",
                MethodHandles.permuteArguments(join, permutedType, 2, 0),
                permutedType);

        System.out.println("permuted: "
                + (String) permuted.invokeExact("first", "unused", "third"));
    }
}
```

Compile and run on Java 17+:

```bash
javac --release 17 -Xlint:all MethodTypeCompositionDemo.java
java MethodTypeCompositionDemo
```

Exact stdout:

```text
after filterArguments: (String)int
after filterReturnValue: (String)String
after guardWithTest: (String)String
after asType: (Object)Object
positive: value=21
negative: rejected: -4
invalid: rejected: abc
adapted: value=7
after permuteArguments: (String,String,String)String
permuted: third|first
```

The output shows that each combinator produces a predictable and verifiable MethodType. The main pipeline accepts String and returns String. The asType adapter widens the external signature to Object without altering the original handle. permuteArguments creates a three-parameter signature and passes the third and first parameters to target.

## 8. Common mistakes and how to avoid them

1. **Checking only the first and last handles**: a mismatch in an intermediate combinator becomes hard to trace. Check type() after every step.
2. **Confusing int with Integer**: MethodType distinguishes primitives and wrappers. Use the exact declared type or build an explicit adapter.
3. **Wrong parameter order**: the same count and set of types in a different order is still a different MethodType.
4. **Forgetting the receiver of findVirtual()**: the receiver becomes the first parameter of an instance handle.
5. **Assuming filterArguments changes the return type**: this combinator keeps target's return type; the filter must return the exact type of the filtered parameter.
6. **Assuming filterReturnValue keeps target's return type**: the new return type is the filter's return type.
7. **Forgetting target and fallback must have the same type in guardWithTest()**: both branches must have the exact same MethodType to form a unified handle.
8. **Using asType() to mask composition mistakes**: an adapter only makes sense for intentional type conversions; it does not fix wrong parameter positions or counts.
9. **Forgetting the descriptor of invokeExact()**: the static type of the call expression, including the return type, must match exactly.
10. **Assuming printing MethodType is enough**: compare against the expected type using equals() and stop immediately on mismatch.
11. **Ignoring errors that happen when an adapter runs**: reference casts, unboxing, or null values can cause runtime errors.
12. **Not testing invalid data**: filters or tests can throw exceptions; test valid, empty, malformed, and boundary values.

## Conclusion

MethodType is the signature contract of a MethodHandle. When composing handles, determine the return type and each parameter at every step, follow the combinator's exact rules, and check **type().equals(expected)** right after creating each new handle.

Keep type conversions via asType() as explicit steps, distinguish invokeExact() from invoke(), and pay special attention to receivers, parameter ordering, and primitive/reference distinctions. Step-by-step verification ensures MethodType errors are caught right at the composition point rather than surfacing late when the pipeline runs.