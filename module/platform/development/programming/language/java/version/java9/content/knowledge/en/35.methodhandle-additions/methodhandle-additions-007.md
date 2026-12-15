# The zero, empty, and dropArgumentsToMatch Combinators

`MethodHandles` provides factories and combinators to create or adapt a `MethodHandle` without writing a separate adapter method for every signature. The three APIs `zero()`, `empty()`, and `dropArgumentsToMatch()` address three distinct needs: creating a handle that returns a default value, creating a handle that ignores all arguments with a predefined signature, and adding dummy parameters so a handle matches a larger parameter type list.

To use these APIs properly, you must understand `MethodType` as a handle's type contract: the return type and exact order of parameters. Combinators produce a new handle whose type may differ from the original handle; they do not modify the original method and do not automatically convert mismatched types.

## Objectives

- Understand `MethodHandles.zero(Class<?>)` and the default value returned by the handle.
- Use `MethodHandles.empty(MethodType)` to create a handle that accepts parameters but ignores them.
- Distinguish `zero()` from `empty()` and `constant()`.
- Use `dropArgumentsToMatch()` to align a handle with an existing list of parameter types.
- Understand the exact roles of `skip`, `newTypes`, and `pos`.
- Read and verify signatures before and after adaptation using `MethodHandle.type()`.
- Avoid type errors when calling `invokeExact()`.

## 1. MethodHandle and MethodType

`MethodHandle` is a typed reference to an invokable operation, such as a method, constructor, field accessor, or a handle created by a combinator. Every handle has a `MethodType` specifying its return type and parameter types in order.

Example:

~~~java
MethodType type = MethodType.methodType(
    String.class, String.class, int.class
);
~~~

The corresponding signature is:

~~~text
(String, int)String
~~~

Reading a handle's signature:

~~~java
System.out.println(handle.type());
~~~

When combining multiple handles, treat `type()` as the way to verify the resulting contract. Combinators typically validate types when creating the handle; if the type lists are incompatible, they throw `IllegalArgumentException` instead of producing a handle that could be invoked improperly.

## 2. zero(): a zero-argument handle returning a default value

API:

~~~java
MethodHandle zero = MethodHandles.zero(Class<?> type);
~~~

`zero(type)` creates a handle with no parameters whose return type is `type`. On each invocation, the handle returns the default value of that type and has no side effects.

Example:

~~~java
MethodHandle zeroInt = MethodHandles.zero(int.class);
int value = (int) zeroInt.invokeExact();
System.out.println(value);
~~~

Output:

~~~text
0
~~~

### 2.1. Default values by type

| Return type | Value of zero() |
| --- | --- |
| `boolean` | `false` |
| `byte`, `short`, `int` | `0` |
| `long` | `0L` |
| `char` | `\u0000` |
| `float` | `0.0f` |
| `double` | `0.0d` |
| Reference type | `null` |
| `void` | No return value |

`zero(String.class)` has type `()String` and returns `null`. `zero(int.class)` has type `()int` and returns `0`. `zero(void.class)` creates a handle `()void` that returns no value.

`zero()` is a factory for a default constant handle, not a call to a specified method and not a handle whose value can be mutated.

### 2.2. zero() and constant() differ

`MethodHandles.constant(type, value)` creates a zero-argument handle returning a specified concrete value. `zero(type)` creates a handle returning the default value of the type.

| API | Return value |
| --- | --- |
| `zero(int.class)` | Always `0` |
| `constant(int.class, 42)` | Always `42` |
| `zero(String.class)` | `null` |
| `constant(String.class, "ready")` | `"ready"` |

`constant()` requires a value compatible with the return type. `zero()` takes no value; it determines the default value from the type.

## 3. empty(): a handle that ignores all parameters

API:

~~~java
MethodHandle empty = MethodHandles.empty(MethodType type);
~~~

`empty(type)` creates a handle with the exact requested `MethodType`. The handle accepts all arguments per the signature but ignores all of them, performs no work, and returns the default value appropriate for the return type:

- Primitive return type: returns the zero value.
- Reference return type: returns `null`.
- `void` return type: returns no value.

Example of a handle accepting `String` and `int` without using them:

~~~java
MethodType type = MethodType.methodType(
    String.class, String.class, int.class
);
MethodHandle empty = MethodHandles.empty(type);
String result = (String) empty.invokeExact("ignored", 7);
System.out.println(result == null);
~~~

Output:

~~~text
true
~~~

### 3.1. Relationship between zero() and empty()

Semantically, `empty(type)` is equivalent to creating a `zero()` for the return type and then adding dummy parameters to match the signature:

~~~java
MethodHandle empty = MethodHandles.dropArguments(
    MethodHandles.zero(type.returnType()),
    0,
    type.parameterList()
);
~~~

This explains the difference:

- `zero(int.class)` has signature `()int`: takes no arguments.
- `empty(methodType(int.class, String.class))` has signature `(String)int`: accepts a string but ignores it and returns `0`.

### 3.2. When to use empty()?

`empty()` is useful when needing a fallback handle with the same signature as another handle, where that branch does not need to perform any work.

For example, `guardWithTest(test, target, fallback)` requires the target and fallback branches to have compatible types. You can use `empty(target.type())` as the fallback branch if the desired behavior is to skip the call and return the default value:

~~~java
MethodHandle fallback = MethodHandles.empty(target.type());
MethodHandle guarded = MethodHandles.guardWithTest(
    test, target, fallback
);
~~~

This is an option only when a no-op/default result fits the application logic. If the fallback branch needs to report an error, return a business value, or log, create a dedicated fallback handle.

## 4. dropArgumentsToMatch(): adding dummy parameters to match a signature

Java 9 API:

~~~java
MethodHandle dropArgumentsToMatch(
    MethodHandle target,
    int skip,
    List<Class<?>> newTypes,
    int pos
);
~~~

`dropArgumentsToMatch()` creates an adapter for `target` so that the parameter list of the resulting handle conforms to an existing type list (`newTypes`). If needed, the API inserts dummy parameters; the newly added parameters are discarded before calling target.

This API preserves target's return type. It does not convert the types of the matched parameter slice and does not change the order of matched parameters.

### 4.1. Meaning of each argument

| Argument | Meaning |
| --- | --- |
| `target` | Original handle to adapt |
| `skip` | Number of leading parameters of target kept unchanged, excluded from the matching step |
| `newTypes` | List of parameter types that the resulting handle needs to match |
| `pos` | Position in `newTypes` where the remaining parameters of target must begin matching |

Target's parameters after `skip` must match an exact contiguous slice of `newTypes`, starting at `pos`.

### 4.2. Rule for constructing the resulting signature

The rule can be expressed with two lists:

- Target: `S..., M...` — `S` are the first `skip` parameters kept unchanged; `M` is the parameter slice to match.
- `newTypes`: `P..., M..., A...` — `P` are the types preceding position `pos`; `M` is the matched slice; `A` are the remaining types after the matched slice.

The resulting handle has parameter list:

~~~text
S..., P..., M..., A...
~~~

The types `P` and `A` are inserted as dummy parameters like `dropArguments()`. When invoking the resulting handle, values at the dummy positions are discarded; only the kept parameters and the `M` slice are forwarded to target.

### 4.3. Example matching in the middle of a list

Suppose target has type:

~~~text
(String)String
~~~

We want the resulting handle to have type:

~~~text
(int, String, long)String
~~~

Target's `String` slice sits at the second position in the new list. Use `skip = 0` and `pos = 1`:

~~~java
MethodHandle adapted = MethodHandles.dropArgumentsToMatch(
    target,
    0,
    Arrays.asList(int.class, String.class, long.class),
    1
);
~~~

The resulting handle takes three arguments. `int` and `long` are dummy parameters, while `String` is passed to target.

~~~java
String result = (String) adapted.invokeExact(7, "hello", 99L);
~~~

If target prepends `"value="` to the string, the result is `value=hello`. The two values `7` and `99L` are discarded.

### 4.4. Meaning of skip

`skip` allows keeping a number of leading parameters of target before starting the match.

For example, suppose target has type:

~~~text
(Request, String)String
~~~

Setting `skip = 1` means keeping the `Request` parameter unchanged. The remaining `(String)` will be matched into `newTypes` at position `pos`.

If `newTypes` is `[int, String, long]` and `pos = 1`, the resulting type is:

~~~text
(Request, int, String, long)String
~~~

`Request` is the original kept parameter; `int` and `long` are dummy parameters inserted before/after the matched `String` slice.

## 5. Comparing dropArguments() and dropArgumentsToMatch()

Both APIs can introduce dummy parameters, but they specify them differently:

| API | How added parameters are specified |
| --- | --- |
| `dropArguments(target, pos, types)` | Explicitly specifies insertion position and list of types to ignore |
| `dropArgumentsToMatch(target, skip, newTypes, pos)` | Supplies target type list and slice that must match; API inserts missing types automatically |

Use `dropArguments()` when the insertion position and dummy parameter types are already known directly. Use `dropArgumentsToMatch()` when needing to align a handle with an existing parameter list, such as a common signature that multiple handles in a combinator must conform to.

`dropArgumentsToMatch()` does not remove real parameters from target. It adds dummy positions to the adapter so target can be invoked from a broader signature.

## 6. Checking MethodType before and after adaptation

Do not guess a handle's signature after combining. Print `type()` to confirm:

~~~java
System.out.println("target type: " + target.type());
System.out.println("adapted type: " + adapted.type());
~~~

For the middle-matching example:

~~~text
target type: (String)String
adapted type: (int,String,long)String
~~~

The return type is unchanged. The new parameter list includes the dummy types before and after the real `String` parameter.

## 7. invokeExact() and argument types

`MethodHandle.invokeExact()` is signature-polymorphic. The types inferred by the compiler at the call site must match the handle's type exactly. For example:

~~~java
int value = (int) zeroInt.invokeExact();
String text = (String) zeroText.invokeExact();
~~~

With `invokeExact()`, the return type is also part of the call-site signature. If the expression is inferred by the compiler as `Object` while the handle returns `String`, `WrongMethodTypeException` may occur.

Primitive arguments also need exact types: `7` is `int`, while `99L` is `long`. If more flexible type conversion is desired, `invoke()` can perform permitted conversions per MethodHandle rules, though it should not be used to mask a wrong signature.

Before calling, check:

1. Number of arguments.
2. Order of parameter types.
3. Primitive vs. reference types.
4. Return type at the call site if using `invokeExact()`.

## 8. Errors and invalid conditions

| Situation | Result | How to handle |
| --- | --- | --- |
| `type` passed to `zero()` is null | `NullPointerException` | Pass a valid `Class<?>` |
| `MethodType` passed to `empty()` is null | `NullPointerException` | Construct the MethodType before calling |
| `newTypes` or an element in the list is null | `NullPointerException` | Validate the type list |
| `newTypes` contains `void.class` | `IllegalArgumentException` | `void` may only be used as a return type, not a parameter type |
| `skip` is negative or exceeds target parameter count | `IllegalArgumentException` | Choose leading parameter count within arity bounds |
| `pos` is negative or exceeds `newTypes` size | `IllegalArgumentException` | Choose a valid matching start position |
| Type slice in `newTypes` does not match target after skip | `IllegalArgumentException` | Ensure `Class<?>` entries match exactly and in order |
| Call site mismatches signature with `invokeExact()` | `WrongMethodTypeException` | Check `MethodHandle.type()` and call expression types |

`dropArgumentsToMatch()` checks type compatibility when creating the adapter. If the type slice does not match, there is no automatic guessing, reordering, or type conversion.

## 9. Complete example running on Java 9

The following program tests all three APIs:

- `zero(int.class)` returns `0`; `zero(String.class)` returns `null`.
- `empty()` ignores parameters; with `void` return type it returns no value, with `String` return type it returns `null`.
- `dropArgumentsToMatch()` adds dummy parameters before and after the real `String` parameter to create signature `(int,String,long)String`.

**File:** `MethodHandleZeroEmptyDropMatchDemo.java`

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Arrays;

public class MethodHandleZeroEmptyDropMatchDemo {
    private static String label(String value) {
        return "value=" + value;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle zeroInt = MethodHandles.zero(int.class);
        MethodHandle zeroText = MethodHandles.zero(String.class);
        System.out.println("zero int: " + (int) zeroInt.invokeExact());
        System.out.println("zero reference is null: "
            + ((String) zeroText.invokeExact() == null));

        MethodHandle emptyVoid = MethodHandles.empty(
            MethodType.methodType(void.class, String.class, int.class));
        emptyVoid.invokeExact("ignored", 7);
        System.out.println("empty void: completed");

        MethodHandle emptyText = MethodHandles.empty(
            MethodType.methodType(String.class, String.class, int.class));
        System.out.println("empty reference is null: "
            + ((String) emptyText.invokeExact("ignored", 7) == null));

        MethodHandle target = MethodHandles.lookup().findStatic(
            MethodHandleZeroEmptyDropMatchDemo.class,
            "label",
            MethodType.methodType(String.class, String.class)
        );
        MethodHandle adapted = MethodHandles.dropArgumentsToMatch(
            target,
            0,
            Arrays.asList(int.class, String.class, long.class),
            1
        );

        System.out.println("target type: " + target.type());
        System.out.println("adapted type: " + adapted.type());
        System.out.println("adapted result: "
            + (String) adapted.invokeExact(7, "hello", 99L));
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 MethodHandleZeroEmptyDropMatchDemo.java
java MethodHandleZeroEmptyDropMatchDemo
~~~

Output:

~~~text
zero int: 0
zero reference is null: true
empty void: completed
empty reference is null: true
target type: (String)String
adapted type: (int,String,long)String
adapted result: value=hello
~~~

Explanation:

1. `zeroInt` has type `()int`; takes no parameters and returns `0`.
2. `zeroText` has type `()String`; takes no parameters and returns `null`.
3. `emptyVoid` has type `(String,int)void`; accepts two parameters but performs no action.
4. `emptyText` has type `(String,int)String`; ignores two parameters and returns `null`.
5. `target` points to method `label(String)` so it has type `(String)String`.
6. `dropArgumentsToMatch()` places `String` at position `pos = 1`, inserting `int` before and `long` after, creating handle `(int,String,long)String`.
7. When invoked, only the string `"hello"` is forwarded to `label`; the other two parameters are discarded.

## 10. Common mistakes

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Thinking `zero()` accepts parameters on call | Confusing factory argument with handle signature | `zero(type)` always creates a zero-argument handle |
| Thinking `empty()` takes no arguments | Confusing with `zero()` | `empty()` keeps all parameters of MethodType but ignores them |
| Thinking `empty()` always returns `null` | Ignoring return type | Primitives return zero value, references return null, void returns no value |
| Using `zero()` when a parameterized signature is needed | `zero()` only creates `()T` | Use `empty(MethodType)` or add parameters with a combinator |
| Thinking `dropArgumentsToMatch()` has three arguments | Omitting the final argument | Java 9 takes four arguments: target, skip, newTypes, pos |
| Setting `pos` as an index in target | `pos` is an index in `newTypes` | Compute the start index of the matching slice in the new list |
| Thinking `skip` counts parameters of newTypes | `skip` counts leading target parameters to keep | Count from the start of target's parameter list |
| Thinking the combinator converts types automatically | Matching requires corresponding types to match exactly | Use a separate type-conversion adapter if truly needed |
| Not checking the resulting type | Signature changed after combinator ran | Print `type()` before invoking |
| Calling `invokeExact()` with wrongly inferred return type | Call site mismatches MethodType | Cast the return value to the handle's exact type |

## 11. Practice guidelines

1. Use `zero(type)` when needing a `()type` handle returning a default value.
2. Use `empty(methodType)` when needing a handle with a full signature that ignores all arguments.
3. Use `constant(type, value)` when needing to return a specific value instead of a default value.
4. Use `dropArguments()` when dummy parameter positions and types are already known.
5. Use `dropArgumentsToMatch()` when needing to match target against an existing parameter type list.
6. Remember `dropArgumentsToMatch(target, skip, newTypes, pos)` has four arguments in Java 9.
7. Determine `skip` from the start of target's list and `pos` from the start of `newTypes`.
8. Ensure the matched type slice is identical in types and order.
9. Print `MethodHandle.type()` after each complex composition step.
10. Use `invokeExact()` when the call site knows the exact signature and preserves the exact return type.

## 12. Self-check

- What is the signature of `zero(int.class)`? `()int`.
- What does `zero(String.class)` return? `null`.
- What does `empty((String,int)void)` do? Accepts two parameters, ignores them, and returns no result.
- What does `empty((String,int)String)` return? `null`.
- What composition can `empty()` be understood as? `dropArguments(zero(returnType), 0, parameterList)`.
- How many arguments does `dropArgumentsToMatch()` take in Java 9? Four.
- What does `skip` indicate? The number of leading parameters of target kept unchanged, excluded from matching.
- What does `pos` indicate? The position in `newTypes` where target's remaining parameter slice must match.
- For target `(String)String`, newTypes `[int,String,long]`, pos=1, what is the resulting type? `(int,String,long)String`.
- Are dummy parameters forwarded to target? No; they are discarded.
- Does `dropArgumentsToMatch()` convert or reorder types automatically? No.
- How do you verify the new signature? Call `adapted.type()`.

Key takeaway: **`zero()` creates a zero-argument handle returning a default value; `empty()` preserves a signature while ignoring all parameters; `dropArgumentsToMatch()` adds dummy parameters to match an existing type list.** Always check `MethodType` before invoking a handle.