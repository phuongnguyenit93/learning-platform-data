# MethodHandle.type(): Reading the Actual Signature Before Invoking or Adapting

## Lesson Objectives

In the **MethodHandle** chapter of the Java 18 module, this lesson focuses on `java.lang.invoke.MethodHandle.type()` and how to use `MethodType` to determine the **actual signature of a method handle** before invoking it or creating an adapter. This API contract continues to apply on modern JDKs.

After this lesson, you will be able to:

- Read the return type, parameter count, and parameter type order from `handle.type()`.
- Distinguish a declared Java method signature from the signature **of the handle** after lookup, receiver binding, or adaptation.
- Predict the handle type for instance methods, static methods, constructors, and getters/setters.
- Explain why `invokeExact` requires matching both parameter types **and the return type at the call site**.
- Use `type()` to validate preconditions before calling `invoke`, `invokeExact`, `bindTo`, or creating an adapter with `asType`.
- Distinguish signature checks from access checks, runtime conversions, and target method logic.

> **Version context:** The Method Handle API predates Java 18 and remains supported on newer JDKs. Java 18's JEP 416 uses method handles to implement core reflection inside the JDK; this does not alter the public contract of `MethodHandle.type()`. The content below uses only standard APIs in `java.lang.invoke`.

## 1. What Does `MethodHandle.type()` Return?

A `MethodHandle` is a typed reference to an invocable operation: calling a method, instantiating an object, reading/writing a field, or an operation adjusted by an adapter. Every handle is always associated with a **`MethodType`**.

Signature:

~~~java
public MethodType type()
~~~

`type()` returns the `MethodType` describing the **current parameter types and result type of the handle**. This operation reads type metadata; it **does not invoke the target method** and does not process business data.

Key `MethodType` APIs:

| API | Meaning | Example with `(String,int)long` |
| --- | --- | --- |
| `type.parameterCount()` | Number of parameters of the handle | `2` |
| `type.parameterType(0)` | Parameter type at index 0 (0-based) | `String.class` |
| `type.parameterType(1)` | Parameter type at index 1 | `int.class` |
| `type.parameterArray()` | Array of parameter types | `[String.class, int.class]` |
| `type.parameterList()` | Ordered list of parameter types | `[String.class, int.class]` |
| `type.returnType()` | Result type of the handle | `long.class` |
| `type.toMethodDescriptorString()` | JVM type descriptor | `(Ljava/lang/String;I)J` |
| `type.equals(expectedType)` | Full signature comparison | `true` if parameter order and return type match |

`MethodType` is immutable. Transformations such as `changeParameterType(...)`, `insertParameterTypes(...)`, or `changeReturnType(...)` produce a new `MethodType` describing the updated signature instead of modifying the existing object.

To declare an expected signature:

~~~java
import java.lang.invoke.MethodType;

MethodType expected =
        MethodType.methodType(long.class, String.class, int.class);

System.out.println(expected);                     // (String,int)long
System.out.println(expected.parameterCount());    // 2
System.out.println(expected.parameterType(0));    // class java.lang.String
System.out.println(expected.returnType());        // long
~~~

In `MethodType.methodType(...)`, **the first argument is the return type**, followed by the parameter types. Thus `methodType(long.class, String.class, int.class)` expresses `(String,int)long`, not `(long,String)int`.

### Key Type Rules

- Parameters may be primitive, reference, or array types; **`void` is valid only as a return type**, never as a parameter type.
- `String.class` and `Object.class` are distinct types, even though `String` is a subclass of `Object`.
- `int.class` differs from `Integer.class`: handle signatures do not erase primitive/wrapper distinctions.
- Parameter order is part of the signature: `(String,int)long` differs from `(int,String)long`.
- `(String)int` differs from `(String)Integer` because their return types differ.
- Use `MethodType.equals(...)` to compare signature contents. Do not rely on `==` to express type requirements.

## 2. A Handle's Signature Can Differ from the Java Method Signature

The most common point of confusion is the **receiver**.

In Java source code, an instance method might be declared as:

~~~java
class Counter {
    int add(int delta) {
        return delta + 10;
    }
}
~~~

The declared method signature is `int add(int)`. However, when obtaining a handle via `Lookup.findVirtual(Counter.class, "add", MethodType.methodType(int.class, int.class))`, the handle's type is:

~~~text
(Counter,int)int
~~~

Reason: an instance method handle needs to know the **receiver object** at invocation time. The receiver becomes the **first parameter of the handle**.

For a static method:

~~~java
static int doubleValue(int x) {
    return x * 2;
}
~~~

The handle obtained from `findStatic` has type:

~~~text
(int)int
~~~

It has no instance receiver.

| Lookup Method | Example Member | Typical `handle.type()` |
| --- | --- | --- |
| `findVirtual` | `Counter.add(int) : int` | `(Counter,int)int` |
| `findStatic` | `Counter.label(int) : String` | `(int)String` |
| `findConstructor` | `new Counter(int)` | `(int)Counter` |
| `findGetter` | instance field `Counter.value : int` | `(Counter)int` |
| `findSetter` | instance field `Counter.value : int` | `(Counter,int)void` |
| `findStaticGetter` | static field `Metrics.total : long` | `()long` |
| `findStaticSetter` | static field `Metrics.total : long` | `(long)void` |

**Constructors are a special case:** when calling `Lookup.findConstructor`, you pass `MethodType.methodType(void.class, ...)` to describe the constructor during lookup, yet the **returned handle** has the constructed class as its return type. For example `(int)Counter`, because invoking the handle produces a `Counter`.

The types in the table are direct lookup results without adapters. After `bindTo`, `asType`, `asSpreader`, or other combinators, you **must re-read `type()` on the new handle**.

## 3. Complete Example: Reading the Type Before Invoking

Create a file `HandleTypeDemo.java` with the following standard Java code:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HandleTypeDemo {
    public static class Counter {
        public int value;

        public Counter(int initial) {
            value = initial;
        }

        public int add(int delta) {
            value += delta;
            return value;
        }

        public static String label(int number) {
            return "n=" + number;
        }
    }

    private static void describe(String name, MethodHandle handle) {
        MethodType type = handle.type();

        System.out.println(name + " = " + type);
        System.out.println("  params = " + type.parameterCount());
        System.out.println("  returns = " + type.returnType().getTypeName());
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // Declared signature to look up constructor: (int)void.
        MethodHandle constructor = lookup.findConstructor(
                Counter.class,
                MethodType.methodType(void.class, int.class));

        // Lookup method signature: (int)int.
        // Resulting handle type: (Counter,int)int.
        MethodHandle instance = lookup.findVirtual(
                Counter.class,
                "add",
                MethodType.methodType(int.class, int.class));

        MethodHandle staticMethod = lookup.findStatic(
                Counter.class,
                "label",
                MethodType.methodType(String.class, int.class));

        MethodHandle getter =
                lookup.findGetter(Counter.class, "value", int.class);

        MethodHandle setter =
                lookup.findSetter(Counter.class, "value", int.class);

        describe("constructor", constructor);
        describe("instance", instance);
        describe("static", staticMethod);
        describe("getter", getter);
        describe("setter", setter);

        Counter counter = (Counter) constructor.invokeExact(10);

        int first = (int) instance.invokeExact(counter, 5);
        System.out.println("first = " + first); // 15

        // bindTo fixes the receiver, so the handle no longer takes Counter.
        MethodHandle bound = instance.bindTo(counter);
        describe("bound", bound); // (int)int

        int second = (int) bound.invokeExact(2);
        System.out.println("second = " + second); // 17

        setter.invokeExact(counter, 20);
        int current = (int) getter.invokeExact(counter);
        System.out.println("current = " + current); // 20

        String name = (String) staticMethod.invokeExact(7);
        System.out.println("label = " + name); // n=7
    }
}
~~~

Compile and run with a modern JDK:

~~~sh
javac HandleTypeDemo.java
java HandleTypeDemo
~~~

Notable signature lines:

~~~text
constructor = (int)Counter
instance = (Counter,int)int
static = (int)String
getter = (Counter)int
setter = (Counter,int)void
first = 15
bound = (int)int
second = 17
current = 20
label = n=7
~~~

The program also prints `params` and `returns` after each signature; the listing above keeps only the key lines to focus on reading `type()`.

### Reading Each Result

- `constructor.type()` is `(int)Counter`: the handle accepts the initialization value and returns an instance.
- `instance.type()` is `(Counter,int)int`: the `Counter` receiver appears before `delta`.
- `staticMethod.type()` is `(int)String`: no receiver.
- `getter.type()` is `(Counter)int`; `setter.type()` is `(Counter,int)void`.
- After `instance.bindTo(counter)`, the new type is `(int)int` because the receiver has been fixed onto the handle.

**Remember:** a handle's type is the type at the moment you **use the handle you hold**. Do not infer backwards from the original method signature if the handle has passed through adapters.

## 4. `invokeExact`: Both Parameters and Result Must Match at the Call Site

`MethodHandle.invokeExact(...)` is a *signature-polymorphic* method. The Java compiler synthesizes the call-site signature from the **static types of the argument expressions and the expected result type context**.

Consider a handle with:

~~~text
(Counter,int)int
~~~

Invocations:

~~~java
Counter c = new Counter(10);

// CORRECT: argument types (Counter,int), result type int.
int result = (int) instance.invokeExact(c, 5);

// WRONG RESULT TYPE: call site asks for Object, handle returns int.
// Object wrong = instance.invokeExact(c, 5);

// WRONG PARAMETER TYPE: Integer is a reference type, different from int.
// int wrongArg = (int) instance.invokeExact(c, Integer.valueOf(5));
~~~

The two commented "WRONG" lines **compile, but throw `WrongMethodTypeException` at runtime** against a `(Counter,int)int` handle. `invokeExact` does not perform automatic boxing/unboxing or adjust signatures to reconcile `Object` vs. `int` at the call site.

In this example, `instance` refers to the `HandleTypeDemo` code from the previous section. `WrongMethodTypeException` indicates a type mismatch between the call site and `handle.type()`, not an exception thrown by the body of `Counter.add`.

### How to Check Before Invoking

~~~java
MethodType actual = instance.type();
MethodType expected = MethodType.methodType(
        int.class, Counter.class, int.class);

if (!actual.equals(expected)) {
    throw new IllegalStateException(
            "Signature mismatch: expected=" + expected + ", actual=" + actual);
}

int result = (int) instance.invokeExact(new Counter(10), 5);
~~~

This check is useful when code retrieves handles from a registry, factory, or plugin at runtime. It catches an **unexpected signature** before the actual call runs. However, checking `type()` does not replace handling exceptions thrown by the target method.

### Methods Returning `void`

If a handle has type `(Counter,int)void` (such as a setter), call `invokeExact` in a **statement context that requires no result**:

~~~java
setter.invokeExact(counter, 30);
~~~

Writing `Object result = setter.invokeExact(counter, 30);` produces a call-site return type other than `void`; that is not a valid exact call for a `(Counter,int)void` handle.

## 5. `invoke` Adapts, but Not Without Limits

`MethodHandle.invoke(...)` is also a signature-polymorphic invocation, but it can apply type compatibility rules like `asType(...)` to reconcile the call-site signature with the handle's actual type.

For example, a handle of type `(Counter,int)int` can be called with:

~~~java
Counter counter = new Counter(10);

// Call site requests Object; invoke allows boxing int to Integer.
Object boxed = instance.invoke(counter, 5);
System.out.println(boxed); // 15
~~~

With `invokeExact`, the same `Object` result type would fail to match `int`. The difference lies in **`invoke`'s adaptation mechanism**, not in any change to `handle.type()`.

However, `invoke` can still throw `WrongMethodTypeException` if the call-site signature cannot be adapted under permitted rules. When converting actual reference values, `ClassCastException` or null-unboxing errors can also occur. Never treat `invoke` as an arbitrary type cast.

| API | Usage | Points to Note |
| --- | --- | --- |
| `invokeExact(...)` | When `handle.type()` and call-site types are known to match | No automatic conversions at the call site |
| `invoke(...)` | When Method Handle supported conversions are needed | Conversion must be valid; not guaranteed to succeed for every call |
| `invokeWithArguments(...)` | When argument count/values are supplied dynamically, often via array or list | More flexible but incurs overhead; not implicitly equivalent to `invokeExact` |

**Important:** after calling `invoke(...)`, the original handle's `handle.type()` **remains unchanged**. Invocation-time adaptation does not mean the handle object itself was modified.

## 6. Using `type()` Before Creating an Adapter with `asType`

`MethodHandle.asType(MethodType newType)` creates a **new handle** of type `newType`, wrapping valid conversion logic to bridge the new signature to the original handle. This technique is commonly used when a framework wants to normalize multiple handles to a uniform signature.

Suppose the original handle for `Counter.label(int)` is:

~~~text
(int)String
~~~

We want callers to use a general interface:

~~~text
(Object)Object
~~~

Illustrative code (continuing in the `HandleTypeDemo` context):

~~~java
MethodType wanted =
        MethodType.methodType(Object.class, Object.class);

MethodHandle generic = staticMethod.asType(wanted);

System.out.println(staticMethod.type()); // (int)String
System.out.println(generic.type());      // (Object)Object

Object result = (Object) generic.invokeExact(
        (Object) Integer.valueOf(8));

System.out.println(result);              // n=8
~~~

In this adapter:

1. The value at the call site has static type `Object`, yet the runtime value must be convertible to `int` per permitted rules (`Integer` in this example).
2. The target method's result is `String`, viewed as `Object` through the adapter.
3. The original handle still has `type() == (int)String`; only `generic` has type `(Object)Object`.

If the caller passes `"not-an-int"` to the adapter, the call-site signature still matches `(Object)Object`, but converting the **value** to `int` fails at runtime. `type()` validates the **static type contract of the handle**, not that all runtime input values are valid.

### Checking Adaptation Before and After

~~~java
MethodHandle adaptOrFail(MethodHandle original, MethodType required) {
    MethodType actual = original.type();

    if (actual.equals(required)) {
        return original;
    }

    try {
        MethodHandle adapted = original.asType(required);

        if (!adapted.type().equals(required)) {
            throw new IllegalStateException("Adapter signature mismatch");
        }

        return adapted;
    } catch (java.lang.invoke.WrongMethodTypeException ex) {
        throw new IllegalArgumentException(
                "Cannot adapt " + actual + " to " + required, ex);
    }
}
~~~

This pattern shows a helper method inside a Java class that imports `MethodHandle` and `MethodType` as in the earlier example. Not every pair of types can be adapted. If a valid adapter cannot be created, `asType` throws `WrongMethodTypeException`; even when adapter creation succeeds, an invocation **can still** fail if runtime values cannot convert or the target method throws an exception.

**Avoid overgeneralizing:** `asType` does not allow arbitrary primitive narrowing conversions. Stronger or explicitly distinct conversions require appropriate APIs and separate semantic evaluation.

## 7. `bindTo` Changes the Signature Returned by `type()`

`bindTo(Object x)` pre-binds value `x` to the handle's **first reference-typed parameter**; the new handle has one fewer parameter. For instance methods, this parameter is usually the receiver.

Starting from:

~~~text
instance.type() = (Counter,int)int
~~~

After binding:

~~~java
Counter receiver = new Counter(10);
MethodHandle bound = instance.bindTo(receiver);

System.out.println(instance.type()); // (Counter,int)int
System.out.println(bound.type());    // (int)int

int result = (int) bound.invokeExact(5); // 15
~~~

If you still pass `receiver` to `bound.invokeExact(receiver, 5)`, the call site supplies two arguments whereas `bound.type()` accepts only one. This is a common wiring bug when handles are obtained elsewhere.

`bindTo` requires the handle's first parameter to be a reference type and the value to match it. It cannot be used directly to bind an `int` first parameter of a `(int)int` handle. When you need to insert or bind arguments at other positions, explore `MethodHandles.insertArguments(...)` and always check `type()` on the resulting handle.

### `type()` Reflects the Current Adapter

The following adapters can alter the parameter list:

| Adapter | Idea | What to Re-read |
| --- | --- | --- |
| `bindTo(receiver)` | Binds the first reference argument | Handle type no longer has the first parameter |
| `MethodHandles.insertArguments(...)` | Pre-binds one or more arguments at specified positions | Remaining parameter count and positions |
| `MethodHandles.dropArguments(...)` | Adds dummy parameters ignored when calling the target | Handle type gains the added parameters |
| `asType(newType)` | Creates an invocation wrapper with a new signature via valid conversions | New type equals `newType` |
| `asSpreader(...)` | Collects a trailing group of arguments into an array parameter at the call site | Array position and element type |
| `asCollector(...)` | Spreads an array parameter into multiple individual parameters at the call site | Number and types of the new handle's parameters |

Always read `type()` on the **adapter result**, never relying on the original handle to guess.

## 8. Verifying `asSpreader` and `asCollector`

These two adapters are helpful when framework code receives arguments as an array while the target method expects individual parameters, or vice versa.

Example with a static method:

~~~java
public static String join(String left, String right) {
    return left + "/" + right;
}
~~~

Direct handle type:

~~~text
(String,String)String
~~~

Convert into a handle taking an array:

~~~java
MethodHandle join = lookup.findStatic(
        Example.class,
        "join",
        MethodType.methodType(String.class, String.class, String.class));

MethodHandle spreader = join.asSpreader(String[].class, 2);

System.out.println(join.type());     // (String,String)String
System.out.println(spreader.type()); // (String[])String

String text = (String) spreader.invokeExact(
        new String[] {"a", "b"});
~~~

In this snippet, `Example` is the class declaring `join`, and `lookup` is a `MethodHandles.Lookup` with appropriate permissions. The resulting `text` is `"a/b"`.

Conversely, if the original handle takes `String[]`, `asCollector(String[].class, 2)` creates a handle accepting two separate `String` arguments. `type()` immediately confirms the parameter count and positions after creation.

**Distinction from varargs:** a handle marked as a varargs collector can accept flexible argument counts through certain `invoke` paths, while `type()` still describes a concrete signature (typically with a trailing array parameter). To check this status, call `handle.isVarargsCollector()` rather than inspecting `toString()` or counting parameters.

## 9. Using `type()` When Building Registries or Calling Plugins

An application may receive a handle from a factory or plugin without knowing its signature until runtime. A safe workflow is:

1. Define the signature supported by the system via `MethodType.methodType(...)`.
2. Receive the handle and read `actual = handle.type()`.
3. If `actual.equals(expected)`, use the handle with that exact signature.
4. If different yet legally convertible, create an adapter with `asType(expected)` and verify the new type.
5. If unadaptable or if adaptation violates the data contract, reject the configuration and report the actual signature.
6. When invoking the handle, still handle data-conversion errors and exceptions from the target method.

Example validating a handler normalized to `(String)String`:

~~~java
static MethodHandle requireStringHandler(MethodHandle candidate) {
    MethodType expected =
            MethodType.methodType(String.class, String.class);

    MethodType actual = candidate.type();
    if (!actual.equals(expected)) {
        throw new IllegalArgumentException(
                "Handler must have type " + expected +
                ", got " + actual);
    }

    return candidate;
}
~~~

If a system allows `(Object)Object` handles as well, **explicitly define** which conversions are permitted before creating adapters. Automatically calling `asType` for every handle merely because an adapter can be constructed is risky: runtime values might be incompatible, or the plugin contract might forbid such coercion.

### Distinguishing Type Checks from Access Checks

`MethodHandle.type()` **does not tell you**:

- Whether the handle was created from a private or public method, or from a complex adapter chain.
- Which module had lookup permission for the target member.
- Which exceptions the target method will throw at runtime.
- Whether invoking the handle produces side effects or is thread-safe.
- Whether the handle will be faster than a reflective call on a given workload.

Access privileges are checked under the contract of `MethodHandles.Lookup` and related mechanisms when **creating/looking up the handle**; `type()` only describes the operation signature of the handle you already hold. Do not use `type()` as a way to bypass access checks or infer JDK internals.

## 10. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `WrongMethodTypeException` with `invokeExact` | Call-site parameter types or result type differ from `handle.type()` | Print/check `type()`, fix casts and call-site expression types |
| `WrongMethodTypeException` when calling `asType` | The two method types cannot be adapted under supported rules | Review conversions and design another adapter or reject |
| `ClassCastException` in adapter despite matching `type()` | Underlying runtime value under a reference type is incompatible | Validate input values and conversion steps before calling |
| Calling a bound handle while still passing receiver | Receiver was already bound via `bindTo`, reducing parameter count by one | Inspect `bound.type()` |
| Assuming constructor handle returns `void` | Confused lookup method type with returned handle type | Check `constructor.type()`; result is the constructed class |
| Confusing `Integer.class` with `int.class` | Primitives and wrappers are distinct types | Compare types strictly and decide boxing/unboxing explicitly |
| Misjudging array parameter position after `asSpreader` | Adapter changed parameter shape | Read `type()` on the new adapter |
| Confusing instance and static handles | Instance handles have a receiver parameter; static ones do not | Rely on `type()` and lookup mode, not method name |
| Reading `type()` and assuming logic must succeed | Valid type does not guarantee permissions, state, or valid data | Handle target operation errors separately |

### Checklist Before Invoking a Dynamically Received Handle

~~~text
[ ] Read handle.type() and noted full returnType + parameterTypes?
[ ] Distinguished instance receiver from actual parameters?
[ ] Checked type() on the handle AFTER bindTo/asType/adapter?
[ ] If invokeExact, do static types at the call site match completely?
[ ] If invoke/asType, explicitly accepted the conversion rules?
[ ] Handled runtime errors and exceptions from the target method?
[ ] Verified lookup privileges when creating the handle in the right module?
~~~

## 11. Self-Check Questions

**Question 1.** An instance method is declared `String name(int id)` on class `Account`. If obtained via `findVirtual`, what is the direct handle's type?

**Answer:** `(Account,int)String`. The `Account` receiver is the handle's first parameter, even though it is not written in the Java method's declared parameter list.

**Question 2.** Does `Lookup.findConstructor(Account.class, methodType(void.class, String.class))` return a handle of type `(String)void` or `(String)Account`?

**Answer:** `(String)Account`. `void` describes the constructor during lookup, while the handle constructs and returns an `Account`.

**Question 3.** `handle.type()` is `(int)int`. Why is `Object result = handle.invokeExact(5)` a type mismatch?

**Answer:** The call site requests an `Object` result, while the handle returns `int`. `invokeExact` requires exact return-type matching. Change it to `int result = (int) handle.invokeExact(5)` if the context fits, or use intentional adaptation.

**Question 4.** A handle of type `(Account,int)int` is adapted via `bindTo(account)`. Does invoking the new handle still require passing `account`?

**Answer:** No. `bindTo` fixes the first reference argument, so the new handle's type is `(int)int`; only the `int` parameter remains.

**Question 5.** An adapter `asType(methodType(Object.class, Object.class))` is created successfully from a `(int)String` handle. Can you pass any `Object` and guarantee a successful call?

**Answer:** No. The adapter's signature is `(Object)Object`, but the runtime argument value must still be convertible to `int`. For instance, `Integer` is compatible; an arbitrary `String` object will not automatically convert to `int`.

**Question 6.** Why must you re-read `type()` after `asSpreader` or `asCollector`?

**Answer:** Because these adapters can change the number and structure of the handle's parameters. The call site must match the **post-adaptation** signature, not the original one.

## Takeaways

- **`MethodHandle.type()` is the direct source of truth for a handle's current signature**: parameter order, parameter types, and return type.
- Instance handles typically carry the receiver as the **first parameter**; static handles have no receiver; constructor handles return the **constructed object type**.
- `invokeExact` requires the call-site signature to match exactly, **including the return type**. `invoke` permits certain adaptations, yet can still fail if conversions are invalid.
- `bindTo`, `asType`, `asSpreader`, and other adapters can change the `type()` of the **new handle**; always inspect it after creation.
- `type()` confirms the **type shape of the operation**, not access permissions, runtime value validity, or target logic success.
- On modern JDKs, check actual signatures, construct adapters under explicit contracts, and handle exceptions at the proper layer.

**Reference documentation:** Javadoc for `java.lang.invoke.MethodHandle` (especially `type`, `invokeExact`, `invoke`, `asType`, `bindTo`); `java.lang.invoke.MethodType`; `java.lang.invoke.MethodHandles.Lookup`. JEP 416 — *Reimplement Core Reflection with Method Handles* (`https://openjdk.org/jeps/416`) explains the role of method handles in core reflection's implementation since Java 18.
