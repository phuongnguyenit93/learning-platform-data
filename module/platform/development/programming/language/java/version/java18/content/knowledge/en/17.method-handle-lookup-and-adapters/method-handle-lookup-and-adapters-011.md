# `dropArguments()` and `permuteArguments()`: Adding or Reordering Signatures While Keeping `MethodType` Under Control

## 1. Lesson Objectives

When using `java.lang.invoke.MethodHandle`, every handle has a **fixed `MethodType`**: a return type and an ordered list of parameter types. This enables building call routers, callbacks, framework adapters, or data-processing pipelines without writing a dedicated wrapper method for every signature variant.

Two combinators in `java.lang.invoke.MethodHandles` address two common scenarios:

- `dropArguments(target, pos, types...)`: creates a new handle that **accepts additional unused parameters**, then invokes `target` with the original parameters.
- `permuteArguments(target, newType, reorder...)`: creates a new handle that **reorders, duplicates, or discards** incoming arguments before invoking `target`, according to the index map `reorder`.

This lesson belongs to the **Lookup and Adapters** chapter of module `JAVA_VERSION_JAVA18`. The module explores Java 18 changes that remain useful on modern JDKs, including default UTF-8, the Simple Web Server, Javadoc snippets, reflection, and `MethodHandle`. JEP 416 in Java 18 changed Core Reflection's implementation to build on method handles, yet both combinators in this lesson are **supported public APIs**, not access to deprecated implementation details.

After this lesson, you will be able to:

1. Distinguish **adapter input** parameters from **target input** parameters.
2. Compute the new handle type after `dropArguments` at the front, middle, or end of the parameter list.
3. Read `reorder` in the direction from each **target** parameter back to an **adapter** parameter.
4. Design `permuteArguments` to swap parameter order, use one argument twice, or drop excess arguments.
5. Distinguish **exact type matching** constraints at adapter creation from `invokeExact`/`invoke` at invocation time.
6. Combine both combinators and verify the resulting `MethodType`.
7. Diagnose `IllegalArgumentException`, `WrongMethodTypeException`, and adapter mistakes.
8. Independently verify standalone Java programs on the current JDK.

## 2. Foundations: Target, Adapter, and `MethodType`

A `MethodHandle` has a fixed type, for instance:

~~~text
(int, int)int
~~~

This means the handle takes two `int`s and returns one `int`. You can inspect its type:

~~~java
MethodType signature = handle.type();
int numberOfParams = signature.parameterCount();
Class<?> returnClass = signature.returnType();
Class<?> firstParameter = signature.parameterType(0);
~~~

In `MethodType.methodType`, pass the **return type first**, followed by parameter types:

~~~java
MethodType type = MethodType.methodType(
        int.class, int.class, int.class);
System.out.println(type); // (int,int)int
~~~

When creating an adapter, the data flow looks like:

~~~text
Caller
   │   Arguments matching the adapter's MethodType
   ▼
Adapter ─── transforms argument list ───► Target
                                            │
                                            ▼
                                      Return value
~~~

Combinators **do not modify `target`**. They return a new handle. You can reuse the same target to create multiple adapters for different contexts.

### 2.1. Two Sides of the Transformation

Let us name them:

- **Incoming (I):** parameters the caller passes to the **new handle**.
- **Outgoing (O):** parameters the adapter supplies to the **original target**.

Example target:

~~~text
target.type() = (String, int)String
~~~

An adapter might accept an extra `boolean`:

~~~text
adapter.type() = (boolean, String, int)String

incoming: [boolean, String, int]
                     │     │
outgoing:          [String, int]
~~~

The `boolean` value is accepted at the call site yet not forwarded to the target.

**Rule:** read `target.type()`, compute `adapter.type()`, and verify it before calling `invokeExact`.

## 3. API Signatures of the Two Combinators

~~~java
public static MethodHandle dropArguments(
        MethodHandle target,
        int pos,
        Class<?>... valueTypes);

public static MethodHandle dropArguments(
        MethodHandle target,
        int pos,
        List<Class<?>> valueTypes);

public static MethodHandle permuteArguments(
        MethodHandle target,
        MethodType newType,
        int... reorder);
~~~

| Parameter | Meaning |
| --- | --- |
| `target` | Handle invoked after the adapter processes incoming arguments |
| `pos` of `dropArguments` | Position where **new parameters are inserted into the signature**, zero-based |
| `valueTypes` | Types of arguments the adapter accepts yet does not pass to `target` |
| `newType` of `permuteArguments` | Desired `MethodType` of the new handle, including return type |
| `reorder` | For each parameter of `target`, specifies the **incoming argument index** to take |

`dropArguments` has overloads taking varargs `Class<?>...` or `List<Class<?>>`. `permuteArguments` requires declaring `newType` explicitly; it does not infer all types solely from `reorder`.

These are `MethodHandle` adapters, not a way to modify Java source declarations. Do not confuse `dropArguments` with `insertArguments` (pre-binding values and reducing parameter count) or `dropReturn` (discarding a return value).

## 4. `dropArguments()`: Adding Parameters While Discarding Their Values

Suppose the target is addition:

~~~text
target.type() = (int, int)int
~~~

A framework wants a callback accepting extra metadata `String requestId` before the two integers, while the target needs only those two integers:

~~~java
MethodHandle withRequestId =
        MethodHandles.dropArguments(add, 0, String.class);
~~~

New signature:

~~~text
add.type()           = (int, int)int
withRequestId.type() = (String, int, int)int
                        ──────
                        dropped
~~~

Invocation:

~~~java
int result = (int) withRequestId.invokeExact("REQ-123", 2, 3);
System.out.println(result); // 5
~~~

The target `add` still receives `2` and `3`, never seeing `"REQ-123"`.

### 4.1. Rules for `pos`

If the target has `N` formal parameters, valid `pos` ranges from **0 to N inclusive**. All `valueTypes` are inserted contiguously at `pos`.

For a target concatenating two strings with type `(String,String)String` (for instance a handle obtained via `findVirtual(String.class, "concat", MethodType.methodType(String.class, String.class))`, where the first parameter is the receiver):

| Adapter | New Signature | Passing Three Values `"x", "y", "z"` |
| --- | --- | --- |
| `dropArguments(cat, 0, String.class)` | `(String,String,String)String` | Drops `"x"`, target receives `"y","z"` |
| `dropArguments(cat, 1, String.class)` | `(String,String,String)String` | Drops `"y"`, target receives `"x","z"` |
| `dropArguments(cat, 2, String.class)` | `(String,String,String)String` | Drops `"z"`, target receives `"x","y"` |

Because all three parameters are `String`, the `MethodType` of these three adapters **looks identical**. `pos` determines which value is dropped, so verification must test **behavior**, not just types.

### 4.2. Inserting Multiple Parameters at Once

~~~java
MethodHandle withContext = MethodHandles.dropArguments(
        add, 1, long.class, String.class);
~~~

Given `add.type() == (int,int)int`:

~~~text
withContext.type() = (int, long, String, int)int

incoming: [ 7, 123L, "trace", 5 ]
target:   [ 7,                 5 ]  -> 12
~~~

Invocation:

~~~java
int total = (int) withContext.invokeExact(
        7, 123L, "trace", 5);
~~~

The two arguments `123L` and `"trace"` are not forwarded to the target.

### 4.3. Inserting at the End

Since `N == 2` for `add`, `pos == 2` is valid:

~~~java
MethodHandle trailing = MethodHandles.dropArguments(
        add, 2, boolean.class);
~~~

The new signature is `(int,int,boolean)int`. The trailing boolean argument is discarded.

### 4.4. Constraints and Errors When Creating `dropArguments`

- `pos` negative or greater than `target.type().parameterCount()`: `IllegalArgumentException`.
- Any element of `valueTypes` is `void.class`: `IllegalArgumentException`, because `void` cannot be a parameter type.
- `target`, the `valueTypes` array/list, or any of its elements is `null`: `NullPointerException`.
- The new type exceeds `MethodHandle`/JVM parameter slot limits: `IllegalArgumentException`.
- **The return type stays unchanged**; only the parameter type list is expanded.

Distinguish "discarding an argument" from "not evaluating an expression at the caller." In a Java call, an expression like `expensive()` is still evaluated to produce the value passed into the adapter, even though that value is later discarded before calling the target. Combinators do not eliminate side effects of input expressions.

## 5. `permuteArguments()`: Reordering via an Index Map

`permuteArguments` takes a `newType` and a `reorder` array. The rule:

> For the `k`-th target parameter, the adapter pulls the incoming argument at index `reorder[k]`.

**`reorder` has length equal to the target's parameter count**, not necessarily the adapter's parameter count.

Let:

- `I = newType.parameterCount()`: number of incoming parameters.
- `O = target.type().parameterCount()`: number of outgoing parameters.

Conditions:

1. `reorder.length == O`.
2. Every `reorder[k]` is a valid index: `0 <= reorder[k] < I`.
3. `newType.parameterType(reorder[k])` must be **identical** to `target.type().parameterType(k)`.
4. `newType.returnType()` must be **identical** to `target.type().returnType()`.
5. The adapter performs no type conversions on arguments or return values.

### 5.1. Reordering Three Parameters

Target:

~~~java
static String describe(String user, int count, boolean urgent) {
    return user + ":" + count + ":" + urgent;
}
~~~

Original signature:

~~~text
target.type() = (String,int,boolean)String
~~~

Caller wants to pass arguments in order `(boolean,String,int)String`:

~~~java
MethodType newType = MethodType.methodType(
        String.class, boolean.class, String.class, int.class);

MethodHandle reordered = MethodHandles.permuteArguments(
        target, newType, 1, 2, 0);
~~~

Diagram:

~~~text
incoming per newType:
index:        0        1        2
type:      boolean   String    int
value:      true     "Mai"      4

target slot 0 (String)  <- incoming[1] = "Mai"
target slot 1 (int)     <- incoming[2] = 4
target slot 2 (boolean) <- incoming[0] = true

reorder = [1, 2, 0]
~~~

Reading each entry:

- `reorder[0]=1`: target parameter `String user` takes incoming index `1`.
- `reorder[1]=2`: target parameter `int count` takes incoming index `2`.
- `reorder[2]=0`: target parameter `boolean urgent` takes incoming index `0`.

~~~java
String result = (String) reordered.invokeExact(
        true, "Mai", 4);
// result: "Mai:4:true"
~~~

`reordered.type()` equals `newType`. `target.type()` stays unchanged.

**Tip to avoid reversing:** write down a "target slot ← incoming index" table before writing `reorder`. Do not write the array in the direction "where does incoming go"; that is the opposite of the API contract.

## 6. `permuteArguments()` Is More Than Simple Permutation

The name `permuteArguments` easily leads learners to think `reorder` must contain every index exactly once, like `[2,0,1]`. In reality, **it need not be a mathematical permutation**: indices can repeat and can be omitted.

### 6.1. Repeating Indices: Using One Incoming Argument Multiple Times

Target:

~~~java
static int add(int left, int right) {
    return left + right;
}
~~~

`add.type() = (int,int)int`. Suppose we want a handle accepting **one `int`** and sending that value to both target parameters:

~~~java
MethodHandle twice = MethodHandles.permuteArguments(
        add,
        MethodType.methodType(int.class, int.class),
        0, 0);

int result = (int) twice.invokeExact(21);
System.out.println(result); // 42
~~~

Analysis:

~~~text
incoming: index 0 -> 21

target argument 0 <- incoming[0] = 21
target argument 1 <- incoming[0] = 21

reorder = [0, 0]
target: add(21, 21)
~~~

The adapter signature is `(int)int`, **fewer parameters** than the target `(int,int)int`. No default value is synthesized: the same incoming value is supplied to two outgoing slots.

If the incoming argument comes from an expression with a side effect, the expression is evaluated **once** at the call site, and that value is copied to both target slots; the combinator does not re-evaluate the expression.

### 6.2. Omitting Indices: Unused Incoming Arguments

Still with target `add(int,int)`, suppose the caller has three parameters `(String,int,int)` where `String` is a trace ID unused by the target:

~~~java
MethodHandle withUnusedTrace = MethodHandles.permuteArguments(
        add,
        MethodType.methodType(
                int.class, String.class, int.class, int.class),
        1, 2);

int result = (int) withUnusedTrace.invokeExact(
        "trace-1", 7, 5);
System.out.println(result); // 12
~~~

`reorder = [1,2]` never mentions incoming index `0`, so the incoming `String` is ignored.

~~~text
incoming[0]: "trace-1"  (unused)
incoming[1]: 7          -> target argument 0
incoming[2]: 5          -> target argument 1
~~~

The new signature is `(String,int,int)int`, **more parameters** than the target.

### 6.3. Incoming and Outgoing Parameter Counts Can Differ

| Target Arity | NewType Arity | Example `reorder` | Effect |
| ---: | ---: | --- | --- |
| 3 | 3 | `[1,2,0]` | Reorder parameters |
| 2 | 1 | `[0,0]` | Reuse one incoming argument twice |
| 2 | 3 | `[1,2]` | Drop incoming index `0` |
| 2 | 2 | `[1,0]` | Swap two parameters |
| 0 | 1 | `[]` | Drop incoming argument when target takes no parameters |

Even so, every `reorder` must satisfy **length equal to target arity, valid indices, and exact type matches**.

### 6.4. No Conversions Are Performed

If the target expects `String`, the selected incoming slot in `newType` must also have type `String.class`. Even though `Object` could hold a `String` at runtime, the adapter **does not** permit passing `Object.class` instead of `String.class` at the `permuteArguments` step.

To perform type conversions under a clear contract, use another adapter API such as `asType` or `filterArguments` where suitable; `permuteArguments` does not insert casts, boxing, or unboxing.

One caveat to note: `permuteArguments` returns a handle **without variable-arity mode**, even if the original target was a varargs collector. Reordering parameters does not preserve all characteristics of varargs collection mode.

## 7. When to Use `dropArguments` Instead of `permuteArguments`?

Both can build a handle taking unused parameters. Compare:

~~~java
// add.type() = (int,int)int

MethodHandle byDrop = MethodHandles.dropArguments(
        add, 0, String.class);

MethodHandle byPermute = MethodHandles.permuteArguments(
        add,
        MethodType.methodType(
                int.class, String.class, int.class, int.class),
        1, 2);
~~~

Both handles share the same `MethodType`:

~~~text
(String,int,int)int
~~~

With `"trace",7,5`, both compute `7+5`. Yet the expressed intent differs:

- `dropArguments` clearly states: "keep target parameters in order, **insert** an unused parameter at position `0`."
- `permuteArguments` clearly states: "target receives incoming index `1`, then index `2`."

| Goal | Preference |
| --- | --- |
| Add metadata/callback parameters not needed by target | `dropArguments` for simplicity and directness |
| Change parameter ordering | `permuteArguments` |
| Duplicate one incoming argument to multiple target parameters | `permuteArguments` |
| Reorder while dropping some incoming arguments | `permuteArguments` or combining both combinators |
| Bind a parameter to a fixed value | `insertArguments`, neither of these combinators |
| Transform argument types or values | `asType` / `filterArguments` where appropriate |

`dropArguments` does not shrink **adapter input** parameter count: on the contrary, it increases the number of parameters accepted. The name "drop" refers to **dropping arguments before forwarding to the target**.

## 8. Combining Both Combinators in One Adapter Chain

Suppose a callback requires the signature:

~~~text
(boolean urgent, Context context, String user, int count) -> String
~~~

Yet the original target accepts only:

~~~text
(String user, int count, boolean urgent) -> String
~~~

If `Context` exists solely for callback interface compatibility and is not passed to the target, we can do this in two steps.

### Step 1: Add `Context` to the Front of the Target Signature

~~~java
MethodHandle withContext = MethodHandles.dropArguments(
        describe, 0, Context.class);
~~~

Types:

~~~text
describe.type()    = (String,int,boolean)String
withContext.type() = (Context,String,int,boolean)String
~~~

### Step 2: Reorder Into the Callback Signature

~~~java
MethodType callbackType = MethodType.methodType(
        String.class,
        boolean.class, Context.class, String.class, int.class);

MethodHandle callback = MethodHandles.permuteArguments(
        withContext, callbackType, 1, 2, 3, 0);
~~~

Mapping:

~~~text
Incoming callback: (boolean, Context, String, int)
index:                 0         1        2    3

Target of permute = withContext:
slot 0 Context <- incoming[1]
slot 1 String  <- incoming[2]
slot 2 int     <- incoming[3]
slot 3 boolean <- incoming[0]

reorder = [1, 2, 3, 0]

withContext drops Context slot:
describe(String, int, boolean)
~~~

Invocation:

~~~java
String result = (String) callback.invokeExact(
        true, new Context("trace-42"), "Mai", 4);
// "Mai:4:true"
~~~

Although `Context` enters `withContext`, it is discarded before calling `describe`.

### 8.1. Check Types at Every Step

~~~java
System.out.println(describe.type());
System.out.println(withContext.type());
System.out.println(callback.type());
~~~

Output:

~~~text
(String,int,boolean)String
(Context,String,int,boolean)String
(boolean,Context,String,int)String
~~~

`callback.type()` matches the requested `callbackType` exactly. If you intend to actually use `Context` to compute the result, **you cannot merely drop it**: you need a target or another filter/combiner that knows how to process `Context`.

### 8.2. Combinator Composition Order Matters

In principle, you could call `permuteArguments` first and `dropArguments` second, though insertion positions and the `reorder` array would change. When chaining multiple adapters:

1. Record `MethodType` before and after each step.
2. Number incoming and target slots separately.
3. Derive every `reorder` index using a mapping table.
4. Assert `handle.type().equals(expectedType)`.
5. Test with **easily distinguishable** values; avoid using all `0`s or identical strings that can hide index-swap bugs.

## 9. Complete Java Example: Valid and Invalid Cases

Create a single file `ArgumentAdaptersDemo.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class ArgumentAdaptersDemo {

    private static final class Context {
        private final String traceId;

        Context(String traceId) {
            this.traceId = traceId;
        }
    }

    private static String describe(
            String user, int count, boolean urgent) {
        return user + ":" + count + ":" + urgent;
    }

    private static int add(int left, int right) {
        return left + right;
    }

    private static String pair(String left, String right) {
        return left + "|" + right;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle describe = lookup.findStatic(
                ArgumentAdaptersDemo.class,
                "describe",
                MethodType.methodType(
                        String.class,
                        String.class, int.class, boolean.class));

        MethodHandle add = lookup.findStatic(
                ArgumentAdaptersDemo.class,
                "add",
                MethodType.methodType(
                        int.class, int.class, int.class));

        MethodHandle pair = lookup.findStatic(
                ArgumentAdaptersDemo.class,
                "pair",
                MethodType.methodType(
                        String.class, String.class, String.class));

        // 1. Same new MethodType, yet dropping different positions.
        MethodHandle dropHead =
                MethodHandles.dropArguments(
                        pair, 0, String.class);
        MethodHandle dropMiddle =
                MethodHandles.dropArguments(
                        pair, 1, String.class);
        MethodHandle dropTail =
                MethodHandles.dropArguments(
                        pair, 2, String.class);

        String head = (String) dropHead.invokeExact(
                "x", "y", "z");
        String middle = (String) dropMiddle.invokeExact(
                "x", "y", "z");
        String tail = (String) dropTail.invokeExact(
                "x", "y", "z");

        System.out.println(
                "drop: " + head + ", " + middle + ", " + tail);

        // 2. Drop two parameters inserted in the middle.
        MethodHandle extra = MethodHandles.dropArguments(
                add, 1, long.class, String.class);
        int extraResult = (int) extra.invokeExact(
                7, 123L, "trace", 5);
        System.out.println("middle extras: " + extraResult);

        // 3. Reorder (boolean,String,int) -> target.
        MethodType reorderedType = MethodType.methodType(
                String.class,
                boolean.class, String.class, int.class);

        MethodHandle reordered = MethodHandles.permuteArguments(
                describe, reorderedType, 1, 2, 0);

        String reorderedResult = (String) reordered.invokeExact(
                true, "Mai", 4);

        System.out.println("reordered: " + reorderedResult);
        System.out.println("type matches: "
                + reordered.type().equals(reorderedType));

        // 4. One incoming int feeds two target parameters.
        MethodHandle twice = MethodHandles.permuteArguments(
                add,
                MethodType.methodType(int.class, int.class),
                0, 0);

        int doubled = (int) twice.invokeExact(21);
        System.out.println("duplicate: " + doubled);

        // 5. Drop incoming index 0 in two ways.
        MethodType traceType = MethodType.methodType(
                int.class,
                String.class, int.class, int.class);

        MethodHandle skipped = MethodHandles.permuteArguments(
                add, traceType, 1, 2);

        MethodHandle dropped = MethodHandles.dropArguments(
                add, 0, String.class);

        int viaPermute = (int) skipped.invokeExact(
                "trace", 7, 5);
        int viaDrop = (int) dropped.invokeExact(
                "trace", 7, 5);

        System.out.println("ignore: "
                + viaPermute + ", " + viaDrop);

        // 6. Combine dropArguments and permuteArguments.
        MethodHandle withContext = MethodHandles.dropArguments(
                describe, 0, Context.class);

        MethodType callbackType = MethodType.methodType(
                String.class,
                boolean.class,
                Context.class,
                String.class,
                int.class);

        MethodHandle callback = MethodHandles.permuteArguments(
                withContext, callbackType, 1, 2, 3, 0);

        Context context = new Context("trace-42");
        String callbackResult = (String) callback.invokeExact(
                true, context, "Mai", 4);

        System.out.println("callback: " + callbackResult);
        System.out.println("callback type matches: "
                + callback.type().equals(callbackType));

        // 7. Adapter construction rejects invalid pos.
        try {
            MethodHandles.dropArguments(add, 3, String.class);
        } catch (IllegalArgumentException expected) {
            System.out.println("drop invalid position");
        }

        // 8. void cannot be a parameter type.
        try {
            MethodHandles.dropArguments(add, 0, void.class);
        } catch (IllegalArgumentException expected) {
            System.out.println("drop void parameter");
        }

        // 9. reorder array must match target arity.
        try {
            MethodHandles.permuteArguments(
                    add,
                    MethodType.methodType(
                            int.class, int.class, int.class),
                    1);
        } catch (IllegalArgumentException expected) {
            System.out.println("permute wrong reorder length");
        }

        // 10. Parameter types must be identical.
        try {
            MethodHandles.permuteArguments(
                    add,
                    MethodType.methodType(
                            int.class, String.class, int.class),
                    0, 1);
        } catch (IllegalArgumentException expected) {
            System.out.println("permute type mismatch");
        }

        // 11. newType return type must match target exactly.
        try {
            MethodHandles.permuteArguments(
                    add,
                    MethodType.methodType(
                            Object.class, int.class, int.class),
                    0, 1);
        } catch (IllegalArgumentException expected) {
            System.out.println("permute return mismatch");
        }

        // 12. invokeExact does not reorder at the call site.
        try {
            String impossible = (String) reordered.invokeExact(
                    "Mai", 4, true);
            System.out.println(impossible);
        } catch (WrongMethodTypeException expected) {
            System.out.println("invokeExact wrong signature");
        }
    }
}
~~~

Run:

~~~bash
javac ArgumentAdaptersDemo.java
java ArgumentAdaptersDemo
~~~

Expected output:

~~~text
drop: y|z, x|z, x|y
middle extras: 12
reordered: Mai:4:true
type matches: true
duplicate: 42
ignore: 12, 12
callback: Mai:4:true
callback type matches: true
drop invalid position
drop void parameter
permute wrong reorder length
permute type mismatch
permute return mismatch
invokeExact wrong signature
~~~

### 9.1. Why Did the Example Not Need to Open Private Members to a Framework?

`describe`, `add`, and `pair` are private static methods of **the very class calling `MethodHandles.lookup()`**. The caller lookup in `ArgumentAdaptersDemo` has permission to look up those methods, so it can create handles with `findStatic`.

If you replace the target with a private member in another module, creating the **target handle** must obey `Lookup` privileges and JPMS. Both combinators only transform an existing handle; they **do not** bypass lookup access checks.

### 9.2. What Does `"type matches"` Prove?

~~~java
reordered.type().equals(reorderedType)
~~~

This comparison proves the adapter has the **requested `MethodType`**, not that the `reorder` array captures the right business semantics. For instance, if all parameters are `String`, swapping indices mistakenly can still produce a valid adapter that yields wrong results.

Therefore you need at least two verification layers:

1. **Types:** `handle.type().equals(expectedType)`.
2. **Behavior:** pass distinguishable values and verify the exact order the target receives.

### 9.3. Catching Errors at the Right Stage

`IllegalArgumentException` inside `dropArguments`/`permuteArguments` blocks belongs to **adapter creation time**. `WrongMethodTypeException` from `invokeExact` belongs to **adapter invocation time**. Separating these error classes is vital when building dispatchers: a broken signature mapping differs from a caller invoking an established signature incorrectly.

## 10. Virtual Method Targets: The Receiver Is Also in `MethodType`

Not every target is a static method. With `Lookup.findVirtual`, the resulting `MethodHandle` has **the receiver as its first parameter**.

For example:

~~~java
MethodHandle concat = MethodHandles.lookup().findVirtual(
        String.class,
        "concat",
        MethodType.methodType(String.class, String.class));
~~~

Even though `String.concat` in Java declares one parameter `String str`, the virtual method handle has type:

~~~text
(String receiver, String argument)String
~~~

Both strings therefore participate in the parameter list that `permuteArguments` can reorder.

### 10.1. Swapping Receiver and Argument Positions

~~~java
MethodHandle reversedConcat = MethodHandles.permuteArguments(
        concat,
        MethodType.methodType(
                String.class, String.class, String.class),
        1, 0);

String result = (String) reversedConcat.invokeExact("A", "B");
System.out.println(result); // BA
~~~

Analysis:

~~~text
incoming: ["A", "B"]
target receiver <- incoming[1] = "B"
target argument <- incoming[0] = "A"
target executes "B".concat("A") -> "BA"
~~~

This is **a receiver routed through the adapter**, not a receiver re-resolved by name at runtime. You can move the receiver's position in the new signature when types match, while the target remains the method resolved by `Lookup`.

### 10.2. Inserting a Parameter Before the Receiver

~~~java
MethodHandle tracedConcat = MethodHandles.dropArguments(
        concat, 0, long.class);
~~~

The new signature is `(long,String,String)String`, consisting of an ignored `long` trace, the `String` receiver, and the `String` argument.

Remember to count the receiver in `target.type().parameterCount()`. A common mistake is counting one parameter on a virtual method and assuming `reorder.length == 1`, when the target handle actually has **two parameters including the receiver**.

### 10.3. Adapters Do Not Bypass Lookup Privileges

`findVirtual`, `findStatic`, `findGetter`, or other factories must first create the target handle under `MethodHandles.Lookup` permissions. `dropArguments` and `permuteArguments` neither look up new members nor grant unauthorized private access.

An already-created handle can carry the capability to execute that member. When sharing it with another module or plugin, assess its privilege scope; adapters are not a default sandbox or safe delegation mechanism.

## 11. Error Table: Adapter Creation and Adapter Invocation Are Two Stages

| Case | Stage | Result | How to Handle |
| --- | --- | --- | --- |
| `dropArguments` with `pos=-1` | Adapter creation | `IllegalArgumentException` | `pos` must be in `[0,N]` |
| `dropArguments` with `pos>N` | Adapter creation | `IllegalArgumentException` | Count target parameters accurately |
| `valueTypes` contains `void.class` | Adapter creation | `IllegalArgumentException` | Use only valid parameter types |
| `target` or required argument is `null` | Adapter creation | `NullPointerException` | Supply non-null handles and types |
| `reorder.length` differs from target arity | Adapter creation | `IllegalArgumentException` | One index for **each target parameter** |
| `reorder[k]` is negative or outside incoming arity | Adapter creation | `IllegalArgumentException` | Indices must be in `[0,I)` |
| Selected incoming type differs from target slot `k` | Adapter creation | `IllegalArgumentException` | `Class` at both positions must match identically |
| `newType.returnType()` differs from target return type | Adapter creation | `IllegalArgumentException` | Keep return type or use another conversion adapter |
| Inserting too many parameters, exceeding JVM limits | Adapter creation | `IllegalArgumentException` | Reduce arity, pack data into objects/arrays |
| `invokeExact` uses wrong types or order at call site | Adapter invocation | `WrongMethodTypeException` | Match `handle.type()` |
| `invoke` requests an unsupported conversion | Adapter invocation | `WrongMethodTypeException` or related conversion error | Check `asType` and runtime types |
| Target throws an exception itself | Adapter invocation | Target's exception | Handle per target contract |

### 11.1. Type Mismatch Even Though Java Can Box

Target `add` takes `int`, yet `newType` uses `Integer.class`:

~~~java
// add.type() = (int,int)int
MethodType wrong = MethodType.methodType(
        int.class, Integer.class, int.class);

MethodHandle invalid = MethodHandles.permuteArguments(
        add, wrong, 0, 1);
~~~

`Integer.class` is not identical to `int.class`, so the adapter is rejected. Java having boxing/unboxing in other contexts does not give `permuteArguments` conversion capabilities.

If you genuinely want a handle taking `Integer` and converting it to `int`, consider `asType` in a separate step:

~~~java
MethodHandle converted = add.asType(
        MethodType.methodType(
                int.class, Integer.class, int.class));
~~~

`asType` has its own conversion contract; it does not relax `permuteArguments`'s strict type-equality requirement.

### 11.2. Reversed `reorder` Direction

Target `describe(String,int,boolean)String` and incoming `(boolean,String,int)String`. The right array is `[1,2,0]`. Writing `[0,1,2]` has target slot 0 expecting `String` while incoming index 0 is `boolean`, so it fails **immediately at adapter creation**.

However, when parameters share the same type, a wrongly ordered array still passes type checks and computes wrong results. Value-based testing is therefore essential to catch logic bugs.

### 11.3. The Return Type Is Part of the Contract

These two signatures:

~~~text
(String,int)String
(String,int)Object
~~~

are different. `permuteArguments` does not allow changing the return type from `String` to `Object`. To adapt the result, use `asType` or `filterReturnValue` where appropriate rather than changing `newType.returnType()` and expecting the combinator to convert it.

## 12. Which Adapter Fits Your Practical Requirement?

| Need | Appropriate API | Key Point to Remember |
| --- | --- | --- |
| Add unused metadata before/after parameters | `dropArguments` | Inserts at `pos`, preserves return type |
| Reorder arguments to match a callback | `permuteArguments` | `reorder[k]` is the incoming index for target slot `k` |
| Reuse one argument for two target slots | `permuteArguments` | Repeat the index if corresponding types are identical |
| Drop incoming arguments and reorder remaining ones | `permuteArguments` | Omitted incoming indices are dropped |
| Bind a parameter to a constant value | `insertArguments` | Differs from inserting a dummy argument |
| Convert parameter or return types | `MethodHandle.asType` | Only conversions permitted by the contract |
| Transform each parameter via another function | `filterArguments` | Differs from merely shifting indices |
| Process the result before returning to caller | `filterReturnValue` | Both main combinators preserve return type |
| Align a type sublist by inserting dummies at matching spots | `dropArgumentsToMatch` | Has its own `skip`/`pos` contract |
| Reorder `VarHandle` coordinates | `permuteCoordinates` | Not `MethodHandle`'s `permuteArguments` |

When designing pipelines, **each step should have one clear responsibility**: `dropArguments` models unused parameters, `permuteArguments` models positional mapping, and `asType` models type conversion. That separation keeps code reviews and diagnostics crisp.

## 13. `MethodType` Verification Checklist

When writing adapters, verify:

- [ ] Read `target.type()`, rather than inferring solely from source method signatures.
- [ ] For virtual targets, counted the receiver in the parameter list.
- [ ] `dropArguments`: `pos` is between `0` and `N`; no `void.class` or `null` in `valueTypes`.
- [ ] `dropArguments`: original parameter order and return type stay unchanged.
- [ ] `permuteArguments`: `reorder.length == target.type().parameterCount()`.
- [ ] Every `reorder[k]` is a valid index of `newType`.
- [ ] `newType.parameterType(reorder[k]) == target.type().parameterType(k)`.
- [ ] `newType.returnType() == target.type().returnType()`.
- [ ] If an index repeats, that is an **intentional reuse of the same incoming value**.
- [ ] If an index is omitted, that is an **intentional drop of the incoming value**.
- [ ] Checked `adapter.type().equals(expectedType)`.
- [ ] `invokeExact` uses matching compile-time types, including the call-site return type.
- [ ] Tested with distinguishable values to catch ordering mistakes.
- [ ] Separated exceptions at adapter **creation** from adapter **invocation**.
- [ ] Did not use combinators to bypass `Lookup` permissions or module boundaries.
- [ ] Whenever source or callback signatures change, re-ran `MethodType` and behavioral checks.

### 13.1. Automated Checking With `assert`

In a method declaring `throws Throwable`:

~~~java
MethodType expected = MethodType.methodType(
        String.class, boolean.class, String.class, int.class);

MethodHandle reordered = MethodHandles.permuteArguments(
        describe, expected, 1, 2, 0);

assert reordered.type().equals(expected);

String result = (String) reordered.invokeExact(
        true, "Mai", 4);

assert result.equals("Mai:4:true");
~~~

To enable Java assertions:

~~~bash
java -ea ArgumentAdaptersDemo
~~~

Without `-ea`, `assert` statements are normally disabled. In real projects, add unit tests so results are checked regardless of launcher assertion flags.

## 14. Self-Check Exercises

### Exercise 1 — Insert a Leading Parameter

Target has type `(String,int)String`. What type does `dropArguments(target,0,long.class)` produce?

**Answer:** `(long,String,int)String`. The new leading `long` is discarded before the target receives its two original parameters.

### Exercise 2 — Insert Two Middle Parameters

Target `(int,int)int`. What handle type does `dropArguments(target,1,boolean.class,String.class)` return?

**Answer:** `(int,boolean,String,int)int`. The middle `boolean` and `String` are ignored.

### Exercise 3 — Trailing `pos`

Target has three parameters. Is `dropArguments(target,3,String.class)` valid?

**Answer:** Yes. `pos == N` is valid and appends `String` at the end of the adapter signature.

### Exercise 4 — Compute `reorder`

Target is `(String,int,boolean)String`, yet caller wants `(boolean,String,int)String`. What is the right `reorder` array?

**Answer:** `[1,2,0]`, because target `String` comes from incoming 1, target `int` from incoming 2, and target `boolean` from incoming 0.

### Exercise 5 — Reversed Direction Causes Error

In Exercise 4, what happens if `[0,1,2]` is used?

**Answer:** `IllegalArgumentException` immediately at adapter creation because target slot 0 expects `String`, whereas incoming slot 0 has type `boolean`.

### Exercise 6 — Duplicate a Value

Target `subtract(int,int)int` returns `a-b`. How do you build a new handle taking one `int` and passing that value to both target parameters?

**Answer:**

~~~java
MethodHandle sameValue = MethodHandles.permuteArguments(
        subtract,
        MethodType.methodType(int.class, int.class),
        0, 0);
~~~

The new `(int)int` handle always returns `0` if the target performs ordinary arithmetic subtraction (ignoring exceptional effects or side behaviors).

### Exercise 7 — Drop an Incoming Argument

Target `(int,int)int`; incoming `(String,int,int)int`. How do you drop `String` using `permuteArguments`?

**Answer:**

~~~java
MethodHandle adapted = MethodHandles.permuteArguments(
        add,
        MethodType.methodType(
                int.class, String.class, int.class, int.class),
        1, 2);
~~~

Incoming index 0 is absent from `reorder` and is therefore dropped.

### Exercise 8 — Are Two Ways of Dropping Equivalent?

For `add(int,int)`, compare `dropArguments(add,0,String.class)` and `permuteArguments(add,(String,int,int)int,1,2)`.

**Answer:** Both yield `(String,int,int)int` and forward the two integers to `add`. However, the first combinator expresses the insertion position, while the second expresses an index mapping.

### Exercise 9 — Type Mismatch From Boxing

Target `(int,int)int`; `newType` `(Integer,int)int` and `reorder` `[0,1]`. Does `permuteArguments` auto-unbox `Integer`?

**Answer:** No. The factory requires parameter types in every mapping pair to be identical. You can use `asType` in a separate step if a valid conversion is desired.

### Exercise 10 — Return Type Mismatch

Target returns `String`; `newType` returns `Object`, while all parameter types and `reorder` match. Is this valid?

**Answer:** No. `newType.returnType()` must be identical to the target's return type. `permuteArguments` performs no return conversion.

### Exercise 11 — Virtual Handle Receiver

How many parameters does `lookup.findVirtual(String.class,"concat",methodType(String.class,String.class))` have in `handle.type()`?

**Answer:** Two: the `String` receiver and the method's `String` parameter. The signature is `(String,String)String`.

### Exercise 12 — Swapped Signature at `invokeExact`

Adapter has type `(boolean,String,int)String`. Caller invokes `(String)adapter.invokeExact("Mai",4,true)`. What can happen?

**Answer:** `WrongMethodTypeException`, because the call-site types and order differ from the handle signature. The combinator reorders inside the adapter, yet the caller must invoke using the **adapter's type**, not the target's type.

### Exercise 13 — Does Dropping an Argument Skip Side Effects?

A caller invokes a `dropArguments`-adapted handle and passes the result of `expensive()`. Will `expensive()` be skipped?

**Answer:** No. Java evaluates argument expressions before invoking the handle. The return value of `expensive()` is discarded by the adapter before calling the target, yet its side effects already occurred.

### Exercise 14 — Combining Both Combinators

Target `(String,int,boolean)String`. Insert an unused `Context` at the front, then create a `(boolean,Context,String,int)String` callback. What is the `reorder` array in the second step?

**Answer:** `[1,2,3,0]`, because `permuteArguments`'s target at that point is `(Context,String,int,boolean)String`.

### Exercise 15 — When Source Changes

A `describe` method changes an `int` parameter to `long`. Can you keep the old `newType` and `reorder` because the method name stayed the same?

**Answer:** No. The new target handle has a different parameter type, so corresponding slots in `newType` must also change to `long.class`, or an explicit type adaptation is needed. Re-check `target.type()` and re-run unit tests.

## Summary

- `dropArguments` creates a new handle accepting **extra** parameters that are discarded before calling the target; `pos` lies in `[0,N]` and the return type stays unchanged.
- `permuteArguments` creates a new handle matching `newType`; for each target slot `k`, it takes incoming index `reorder[k]`.
- `reorder.length` must equal the **target** parameter count, every index must be valid, parameter types and return type must **match identically**; the combinator performs no conversions.
- `permuteArguments` can repeat indices to duplicate values or omit indices to discard incoming arguments, not merely permute one-to-one.
- Both combinators can be chained to adapt callback signatures, provided you map types after each step.
- For virtual method handles, **the receiver is also a parameter**, so it must be included in arity and mappings.
- `handle.type()` verifies the type contract; testing with distinguishable values verifies the **behavioral** contract.
- `IllegalArgumentException` typically occurs on invalid adapter creation; `WrongMethodTypeException` typically comes from a mismatched `invokeExact` call site.
- Combinators do not alter `Lookup` privileges or switch a target to a different method.
- This knowledge remains applicable on modern JDKs and composes cleanly with `asType`, `insertArguments`, and other adapters under public API contracts.

## Official References

1. [Oracle — MethodHandles, Java SE 26: dropArguments and permuteArguments](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): syntax, position rules, reorder map, duplicating/dropping parameters, errors, and examples.
2. [Oracle — MethodType, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodType.html): return type, parameter type order, and constructing `MethodType`.
3. [Oracle — MethodHandle, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html): `type()`, `invokeExact()`, `invoke()`, and `WrongMethodTypeException`.
4. [Oracle — MethodHandles.Lookup, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `findStatic`, `findVirtual`, access permissions, and virtual handle receiver.
5. [OpenJDK — JEP 416: Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Java 18 reimplementation of Core Reflection on `MethodHandle`, without requiring dependence on implementation details.
