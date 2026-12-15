# Exploring MethodHandle with Different Typed Signatures

## 1. What Is MethodHandle and Why Do Signatures Matter?

`java.lang.invoke.MethodHandle` is a **typed** reference to an executable operation: a static method, instance method, constructor, field access, or a chain of call transformations. A handle holds more than a "method name"; it carries an **invocation signature** (*method type*) consisting of:

- **Return type**: `int`, `String`, `void`, `Object`, ...;
- **Parameter count and order**;
- **Type of each parameter** (including primitives, references, and the receiver object for instance methods).

`MethodHandle.type()` returns an immutable `MethodType` object. Examples:

| MethodHandle signature | Meaning |
| --- | --- |
| `(int,int)int` | Accepts two `int` values, returns `int` |
| `(String,int)String` | Accepts `String` then `int`, returns `String` |
| `(short,short)long` | Accepts two `short` values, returns `long` |
| `(MethodHandleTypesDemo,String)String` | Accepts an instance of that class as receiver, followed by `String`, returns `String` |
| `(Object,Object)Object` | Accepts two `Object` references, returns `Object` |

**Core takeaway:** you can reference the same underlying behavior yet invoke it through different signatures, provided proper conversions or adapters are applied. Conversely, invoking a `MethodHandle` with an incompatible signature is rejected by the JVM with a runtime type error.

This API was introduced in Java 7 and **remains a supported public API** in modern JDKs. Learn and test on JDK 17 or later; there is no need to run legacy JDK 7. Most ordinary applications do not need `MethodHandle` for direct method calls; it excels when building dynamic dispatchers, runtimes, frameworks, and mechanisms composing typed operations.

## 2. Creating MethodType: Return Type Comes First

`MethodType.methodType(returnType, parameterTypes...)` specifies the **return type first**, followed by parameter types:

```java
MethodType addType =
        MethodType.methodType(int.class, int.class, int.class);
System.out.println(addType); // (int,int)int

MethodType joinType =
        MethodType.methodType(String.class, String.class, int.class);
System.out.println(joinType); // (String,int)String

MethodType noArgs =
        MethodType.methodType(void.class);
System.out.println(noArgs); // ()void
```

This is a **snippet inside a method with `java.lang.invoke.MethodType` imported**, not a standalone program. `void.class` is valid as a **return type**; `void` is not a valid parameter type.

A `MethodType`'s signature uses `Class<?>` objects, distinguishing `int.class` from `Integer.class`, and `String.class` from `Object.class`. `MethodType.equals(...)` compares both return type and all parameter types. Two overloads sharing a name with different parameter types produce distinct `MethodType` instances.

Useful inspection APIs:

- `type.returnType()` — return type;
- `type.parameterCount()` — parameter count;
- `type.parameterType(index)` — 0-based parameter type;
- `type.parameterList()` or `parameterArray()` — all parameter types;
- `type.changeReturnType(...)` or `changeParameterType(...)` — creates a new `MethodType` without mutating the original.

**Do not confuse:** changing a `MethodType` only describes a new signature; it **does not** alter an existing `MethodHandle`'s behavior. To make a handle accept a new signature, use a conversion mechanism such as `asType(...)` when applicable.

## 3. Finding Handles with MethodHandles.Lookup

A `MethodHandles.Lookup` locates members and checks access permissions when creating handles:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle add = lookup.findStatic(
        MethodHandleTypesDemo.class,
        "add",
        MethodType.methodType(int.class, int.class, int.class));
```

This snippet lives inside a method of class `MethodHandleTypesDemo` declaring `public static int add(int a, int b)`, with `MethodHandle`, `MethodHandles`, and `MethodType` imported.

- `findStatic(owner, name, type)`: references a **static method** matching the requested name and signature. For instance, handle `add` has type `(int,int)int`.
- `findVirtual(owner, name, type)`: references an **instance** method. The passed `MethodType` describes **method parameters excluding the receiver**; the returned handle places the receiver **first** in its parameter list.
- `findConstructor(owner, MethodType.methodType(void.class, ...))`: looks up a constructor; the returned handle has **the constructed class as its return type**, not `void`.
- `findGetter`/`findSetter`: creates field access handles with corresponding read/write types when access permissions allow.

For example, `String` has instance method `String.toUpperCase()` taking no arguments: `lookup.findVirtual(String.class, "toUpperCase", MethodType.methodType(String.class))` produces a handle with signature `(String)String` because the `String` receiver becomes the first runtime argument.

If no member matches the signature, `Lookup` throws `NoSuchMethodException` or `NoSuchFieldException`; if access is denied, it throws `IllegalAccessException`. `MethodHandles.lookup()` **does not** bypass Java access or module boundaries; it accesses only what its lookup privileges permit. Never hand handles pointing to sensitive methods to untrusted code: access is checked at handle-creation time, so anyone holding the handle can invoke that operation.

## 4. invokeExact and invoke: Why Call-Site Signatures Matter

The two primary invocation modes of `MethodHandle` are:

- **`invokeExact(...)`**: the *call-site* signature must **match 100%** with `handle.type()`, including parameter count, parameter types, and **return type**. No automatic boxing/unboxing, widening, or casting occurs.
- **`invoke(...)`**: if the call-site signature differs, the JVM applies conversions equivalent to `handle.asType(callSiteType)`. Only valid conversions are allowed; not all types convert automatically.

Given handle `add.type() == (int,int)int`:

```java
int sum = (int) add.invokeExact(2, 3);  // Valid, result 5

Number number = (Number) add.invoke(2, 3);
// Valid: int result is boxed to Integer and viewed as Number.
```

**Return type is not a minor detail.** The expression below is **rejected at runtime** even though both arguments are right:

```java
long x = (long) add.invokeExact(2, 3); // WrongMethodTypeException
```

The call site expects `(int,int)long` whereas the handle is `(int,int)int`. Similarly:

```java
int y = (int) add.invokeExact(2L, 3L); // WrongMethodTypeException
```

The second call site expects `(long,long)int`. For *signature polymorphic* calls like `invokeExact`, the compiler records static argument types and the return type inferred from context/cast. Invoking `invokeExact(...)` as an unused **statement** gives a `void` call-site return type; if the handle returns `int`, that call also fails to match.

Note: `invoke` is still a **typed** invocation (the JVM knows the call-site signature), only permitting valid type adaptations. To invoke a handle when argument count/types are known only at runtime as `Object[]` or `List`, `invokeWithArguments(...)` can be used, though it adds boxing/dynamic checks and is generally unsuitable for hot paths.

## 5. Intentional Conversion with asType

`handle.asType(newType)` returns a **new handle** whose `type()` equals `newType`. The original handle keeps its signature and behavior. The adapter converts arguments to what the target expects, invokes the target, and converts the result as declared.

Example with `add: (int,int)int`:

```java
MethodHandle widened = add.asType(
        MethodType.methodType(long.class, short.class, short.class));
System.out.println(widened.type()); // (short,short)long
long result = (long) widened.invokeExact((short) 3, (short) 4);
System.out.println(result); // 7
```

The call is now **exact** because the adapter has type `(short,short)long`: each `short` widens to `int` for `add`, and the returned `int` widens to `long`. This is a clean illustration of **two distinct signatures** representing the same addition.

Another adapter accepting `Object`:

```java
MethodHandle objects = add.asType(
        MethodType.methodType(Object.class, Object.class, Object.class));
Object result = (Object) objects.invokeExact(
        (Object) Integer.valueOf(2),
        (Object) Integer.valueOf(3)); // Integer(5) as Object
```

It can cast/unbox `Integer` arguments and box the `int` result. However, passing `"two"` instead of `Integer.valueOf(2)` causes `ClassCastException` at call time—`asType` does not parse numeric text via `Integer.parseInt`.

When a conversion **cannot be constructed** for the requested signature, `asType` or `invoke` throws `WrongMethodTypeException`. When the adapter is constructed but a specific runtime value fails to cast/unbox, `ClassCastException` or `NullPointerException` (e.g., unboxing `null`) occurs. Never lump both together as "wrong method": distinguish **incompatible signatures** from **wrong runtime value types**.

Also remember `asType` cannot alter **parameter count** for fixed-arity handles; to add, drop, reorder, or bind arguments, use `MethodHandles` combinators/adapters.

## 6. Changing Signatures via Adapters Without Modifying the Target Method

### 6.1 Binding an argument with insertArguments

Method `join(String prefix, int n)` yields handle `(String,int)String`. When always using prefix `"item-"`, bind the first parameter:

```java
MethodHandle fixedPrefix = MethodHandles.insertArguments(
        join, 0, "item-");
System.out.println(fixedPrefix.type()); // (int)String

String text = (String) fixedPrefix.invokeExact(7);
System.out.println(text); // item-7
```

The adapter **reduced arity** from 2 to 1. This is useful when building dispatchers where configuration or partial arguments are already known.

### 6.2 Receiver is included in an instance method's signature

Given method:

```java
public String surround(String text) {
    return "[" + text + "]";
}
```

Inside `MethodHandleTypesDemo`. Look up the handle via:

```java
MethodHandle surround = lookup.findVirtual(
        MethodHandleTypesDemo.class, "surround",
        MethodType.methodType(String.class, String.class));
```

Although the `MethodType` passed to `findVirtual` is `(String)String`, `surround.type()` returns `(MethodHandleTypesDemo,String)String` because the receiver comes first:

```java
String a = (String) surround.invokeExact(
        new MethodHandleTypesDemo(), "ok"); // [ok]

MethodHandle bound = surround.bindTo(new MethodHandleTypesDemo());
System.out.println(bound.type());          // (String)String
String b = (String) bound.invokeExact("hi"); // [hi]
```

`bindTo` binds the **first reference-typed receiver parameter**. Do not confuse with `findStatic`, which has no receiver. When a class has overloads, supply the exact `MethodType` of the intended overload.

### 6.3 Other adapters worth recognizing

- `MethodHandles.dropArguments(target, position, types...)`: creates a handle accepting extra parameters that `target` **ignores**. Pay attention to the new signature and insertion index.
- `MethodHandles.permuteArguments(target, newType, reorder...)`: permutes/reorders parameters according to an index map; types must remain compatible.
- `MethodHandles.filterArguments(...)`, `filterReturnValue(...)`: transforms arguments or return value via another handle.
- `MethodHandles.guardWithTest(...)`: branches between target and fallback based on a test predicate; test/target/fallback signatures must align properly.
- `asSpreader(...)` and `asCollector(...)`: converts between individual parameters and fixed-size array arguments.

Adapters produce **new `MethodHandle` instances** without mutating the original target; adapters can be chained into processing pipelines. Never use complex adapter chains merely to replace a straightforward Java call—their purpose is dynamic dispatch and typed composition.

## 7. Standalone Java Program: Four Signature Forms and Two Error Kinds

The program below demonstrates:

1. Static handle `(int,int)int` with `invokeExact` and `invoke`.
2. Adapter `(short,short)long` built from the same add handle.
3. `(String,int)String` with prefix bound down to `(int)String`.
4. Instance handle `(MethodHandleTypesDemo,String)String` and binding receiver to `(String)String`.
5. Adapter `(Object,Object)Object`, one valid call and one value-cast failure.
6. Two `WrongMethodTypeException` failures from return-type and argument-type mismatches at `invokeExact` call sites.

Create **`MethodHandleTypesDemo.java`**:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class MethodHandleTypesDemo {
    public static int add(int a, int b) {
        return a + b;
    }

    public static String join(String prefix, int n) {
        return prefix + n;
    }

    public String surround(String text) {
        return "[" + text + "]";
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle add = lookup.findStatic(
                MethodHandleTypesDemo.class, "add",
                MethodType.methodType(
                        int.class, int.class, int.class));

        System.out.println("add.type=" + add.type());
        System.out.println("add.exact=" + (int) add.invokeExact(2, 3));

        Number boxed = (Number) add.invoke(2, 3);
        System.out.println("add.invoke=" + boxed);

        MethodHandle widened = add.asType(
                MethodType.methodType(
                        long.class, short.class, short.class));
        System.out.println("widened.type=" + widened.type());
        System.out.println("widened="
                + (long) widened.invokeExact((short) 3, (short) 4));

        MethodHandle join = lookup.findStatic(
                MethodHandleTypesDemo.class, "join",
                MethodType.methodType(
                        String.class, String.class, int.class));
        MethodHandle fixedPrefix = MethodHandles.insertArguments(
                join, 0, "item-");

        System.out.println("join.type=" + join.type());
        System.out.println("prefix.type=" + fixedPrefix.type());
        System.out.println("prefix.value="
                + (String) fixedPrefix.invokeExact(7));

        MethodHandle surround = lookup.findVirtual(
                MethodHandleTypesDemo.class, "surround",
                MethodType.methodType(String.class, String.class));
        System.out.println("virtual.type=" + surround.type());
        System.out.println("virtual.value="
                + (String) surround.invokeExact(
                        new MethodHandleTypesDemo(), "ok"));

        MethodHandle bound = surround.bindTo(
                new MethodHandleTypesDemo());
        System.out.println("bound.type=" + bound.type());
        System.out.println("bound.value="
                + (String) bound.invokeExact("hi"));

        try {
            long wrongReturn = (long) add.invokeExact(2, 3);
            System.out.println("UNEXPECTED=" + wrongReturn);
        } catch (WrongMethodTypeException expected) {
            System.out.println(
                    "wrong.return=WrongMethodTypeException");
        }

        try {
            int wrongArgs = (int) add.invokeExact(2L, 3L);
            System.out.println("UNEXPECTED=" + wrongArgs);
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrong.args=WrongMethodTypeException");
        }

        MethodHandle objects = add.asType(
                MethodType.methodType(
                        Object.class, Object.class, Object.class));
        System.out.println("objects.type=" + objects.type());
        System.out.println("objects.value="
                + objects.invokeExact(
                        (Object) Integer.valueOf(2),
                        (Object) Integer.valueOf(3)));

        try {
            Object wrongValue = (Object) objects.invokeExact(
                    (Object) "two", (Object) Integer.valueOf(3));
            System.out.println("UNEXPECTED=" + wrongValue);
        } catch (ClassCastException expected) {
            System.out.println("wrong.value=ClassCastException");
        }
    }
}
```

**Compile and run** with JDK 17+:

```bash
javac -encoding UTF-8 MethodHandleTypesDemo.java
java MethodHandleTypesDemo
```

**Verified output on a modern JDK**:

```text
add.type=(int,int)int
add.exact=5
add.invoke=5
widened.type=(short,short)long
widened=7
join.type=(String,int)String
prefix.type=(int)String
prefix.value=item-7
virtual.type=(MethodHandleTypesDemo,String)String
virtual.value=[ok]
bound.type=(String)String
bound.value=[hi]
wrong.return=WrongMethodTypeException
wrong.args=WrongMethodTypeException
objects.type=(Object,Object)Object
objects.value=5
wrong.value=ClassCastException
```

**Explaining key lines:**

- `add.exact=5`: two `int` arguments and `int` return type required at the call site match `add.type()`.
- `add.invoke=5`: call site requests `Number`, JVM converts the `int` result to the appropriate object.
- `widened.type=(short,short)long`: type adapter converts `short` → `int` arguments and `int` → `long` return.
- `prefix.type=(int)String`: `insertArguments` removed the `String prefix` parameter from the call signature.
- `virtual.type=(MethodHandleTypesDemo,String)String`: receiver appears in handle signature despite not being listed in `findVirtual`'s input `MethodType`.
- `bound.type=(String)String`: receiver is bound, so the caller passes only `text`.
- `wrong.return` and `wrong.args`: calling `invokeExact` with mismatched return or argument types throws `WrongMethodTypeException`; `add` itself stays untouched.
- `objects.value=5`: `Object` references holding valid `Integer` instances succeed; `wrong.value`: an `Object` holding `String` fails when the adapter attempts to unbox to `int`.

**Why does the example use `throws Throwable`?** By API specification, `invokeExact` and `invoke` can propagate any `Throwable` from the target operation. Production applications need an exception-handling strategy fitting the application layer; `throws Throwable` on `main` here keeps the sample readable, not a mandatory convention for business code.

## 8. Why "Same Behavior" Does Not Mean "Same Signature"

Common points of confusion:

| Situation | Handle signature | Call-site signature | Outcome |
| --- | --- | --- | --- |
| Adding two `int` values, returning `int` via `invokeExact` | `(int,int)int` | `(int,int)int` | Succeeds |
| Adding two `int` values, casting result to `long` via `invokeExact` | `(int,int)int` | `(int,int)long` | `WrongMethodTypeException` |
| Passing two `long` values to `invokeExact` | `(int,int)int` | `(long,long)int` | `WrongMethodTypeException` |
| Using `invoke` and receiving `Number` | `(int,int)int` | `(int,int)Number` | Succeeds with supported conversion |
| Using `asType` to accept two `short` values, return `long` | `(short,short)long` | `(short,short)long` | Succeeds via adapter |
| Passing `Object("two")` into adapter expecting `int` | `(Object,Object)Object` | `(Object,Object)Object` | Call site matches, runtime value wrong → `ClassCastException` |
| Looking up instance method via `findVirtual` | `(Receiver,Args...)Return` | Requires typed receiver first | Missing receiver → type/arity error |
| Binding receiver | `(Args...)Return` | Receiver no longer passed | Succeeds if `bindTo` valid |

Never infer types casually by glancing at an expression. `invokeExact` is especially sensitive to return casts and **static** argument types at the call site. For example, `Object x = Integer.valueOf(2)` differs from `int x = 2` in call-site signature even when both represent the number 2.

## 9. Applying Handles Appropriately and Avoiding Premature Optimization

A dynamic task registry can hold `MethodHandle` references to validated callbacks. When callbacks have varied signatures, `asType` can normalize them to an intentional **canonical signature**, such as `(Object)Object`; the dispatcher then needs not know whether each original method returned `String` or another class, provided conversions are checked and runtime values conform.

Safe steps:

1. Define the dispatcher's **canonical signature** and the contract of each argument.
2. Obtain `MethodHandles.Lookup` with minimal required privileges to find methods. Never hand overly broad lookups or sensitive handles to untrusted plugins.
3. Inspect `handle.type()`, verify argument counts/types and return type, and build adapters once during registration where possible.
4. Clearly separate signature adaptation errors (`WrongMethodTypeException`), runtime value errors (`ClassCastException`/`NullPointerException`), and business exceptions thrown by target methods.
5. Test with valid and invalid inputs; measure performance under realistic load before optimizing.

Never assume `MethodHandle` is always faster than `java.lang.reflect.Method` or direct calls. The JVM optimizes stable handles/call sites well, yet performance depends on call-site shape, JIT inlining, target stability, and attached adapters. `invokeWithArguments` is handy for dynamic invocations, though it adds conversion/boxing overhead compared to normalized exact calls. Benchmark on your target JDK and real workload if performance motivates using handles.

## 10. Common Mistakes and Fixes

1. **Swapping parameter order in `MethodType.methodType`:** the first argument is the **return type**, not the first parameter. Check `handle.type()` right after lookup.
2. **Forgetting the instance method receiver:** `findVirtual` takes the method's `MethodType` yet produces a handle with the receiver prepended; use `bindTo` or pass the properly typed receiver.
3. **Omitting return cast on `invokeExact`:** with a handle returning `int`, invoking it as a statement or casting to `long`/`Object` changes the call-site return type, causing `WrongMethodTypeException`.
4. **Assuming `invokeExact` auto-boxes/widens:** it performs no type conversions; use `asType`/`invoke` when valid conversions are needed.
5. **Assuming `invoke` converts anything:** it will not parse `String` into `int`; write explicit conversion code if business rules require parsing.
6. **Confusing `WrongMethodTypeException` with `ClassCastException`:** signature errors happen when method types mismatch/cannot convert; value cast errors happen when runtime values fail conversion.
7. **Assuming `asType` adds/removes parameters:** use `insertArguments`, `dropArguments`, or appropriate adapters to change arity.
8. **Trying to invoke `MethodHandle.invokeExact` via Reflection as a normal varargs method:** it uses special *signature polymorphic* bytecode dispatch, not a regular reflection wrapper.
9. **Ignoring `Lookup` access rules:** `lookup()` does not bypass Java access/module boundaries. For inaccessible members, handle `IllegalAccessException` via proper module design and legitimate privileges.
10. **Confusing primitives with wrappers:** `int.class` and `Integer.class` are distinct in `MethodType`; conversions require matching adaptation.
11. **Passing `null` into a primitive slot:** unboxing adapters throw `NullPointerException`; validate inputs if nulls are invalid.
12. **Recreating lookups/adapters on hot paths:** cache normalized handles with matching privilege/type scopes and benchmark; avoid leaking class loaders or sharing sensitive handles out of scope.
13. **Failing to account for target exceptions:** targets can throw any exception; handles propagate them directly rather than always wrapping in `InvocationTargetException` like Reflection does.

## 11. Reinforcement Exercises with Solutions

**Exercise 1.** A handle has type `(int,int)int`. Why is `(long) mh.invokeExact(2,3)` not equivalent to `(long) ((int) mh.invokeExact(2,3))`?

**Answer:** In the first expression, the outer cast makes the **call-site return type** `long`, which mismatches the handle. In the second, the `(int)` cast applies directly to the invocation, making the call site `(int,int)int`; after receiving `int`, Java widens it to `long`.

**Exercise 2.** Given instance method `String surround(String)` and handle `(MyClass,String)String`, how do you invoke it with just one `String` argument?

**Answer:** Bind the receiver with `bindTo(instance)` to obtain `(String)String`. Without binding, you must pass the instance as the first argument.

**Exercise 3.** Does `asType` from `(int,int)int` to `(short,short)long` alter the definition of `add(int,int)`?

**Answer:** No. The new adapter accepts `short`, widens to `int` for the target, and widens the `int` result to `long`; both the original handle and method remain unchanged.

**Exercise 4.** What is the signature of `lookup.findVirtual(String.class, "length", MethodType.methodType(int.class))`?

**Answer:** `(String)int`, because the `String` receiver is prepended to the handle's parameter list; `String.length()` normally takes no arguments.

**Exercise 5.** An adapter has type `(Object,Object)Object`, and the caller passes `"not-a-number"` and `Integer.valueOf(3)` to an `int`-adding target. Does the call site match the signature? Is it guaranteed to succeed?

**Answer:** The call site matches `(Object,Object)Object`, but when the adapter tries to unbox the first argument to `int`, the runtime value is a `String` and fails (`ClassCastException`). Matching `MethodType` does not guarantee valid runtime values.

**Exercise 6.** When should `MethodHandle` not be introduced just to call a method?

**Answer:** When the target is known at compile time and a direct Java call is already clear. `MethodHandle` brings lookup/type-adaptation machinery meant for dynamic composition; benefits or performance gains must be justified by real requirements and measurements.

### Current Java Documentation

- [Oracle Java SE 25 — `MethodHandle`, `invokeExact`, `invoke` and `asType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html)
- [Oracle Java SE 25 — `MethodType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html)
- [Oracle Java SE 25 — `MethodHandles` and adapters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html)
- [Oracle Java SE 25 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [Oracle Java SE 25 — `WrongMethodTypeException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html)
