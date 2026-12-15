# Java 7 — MethodHandle: Distinguishing invokeExact from invoke

## 1. Why Distinguish Between These Two Ways to Invoke?

`java.lang.invoke.MethodHandle` is a typed reference to an executable operation such as a static method, instance method, constructor, getter/setter, or composed operation. The API has existed since Java 7 and **remains current in Java 17+**. A MethodHandle itself carries an exact type represented by `MethodType`, such as `(int,int)int`: taking two `int` arguments and returning an `int`.

The two most widely used invokers:

- **`invokeExact(...)`:** The call site must match `handle.type()` **exactly**: argument count, order, and static types of every argument including any receiver, and the **return value** type must also be identical. No boxing/unboxing/widening/reference-casting is performed to fix a type mismatch.
- **`invoke(...)`:** If the call site already matches, it behaves like `invokeExact`. If it differs, the JVM attempts to adapt types via valid conversions equivalent to `handle.asType(callSiteType)`. It can perform boxing, unboxing, primitive widening, reference casting, and return-type adaptation; not every arbitrary cast is accepted.

When `invokeExact` encounters a mismatch or `invoke` cannot establish a valid conversion, the error is typically `WrongMethodTypeException`. If `invoke` builds an adapter but the actual runtime object cannot be cast or unboxed, `ClassCastException` or `NullPointerException` can occur.

**Most critical difference:** The return type **at the call site** is also part of the checked signature. Two expressions calling the same handle with identical arguments can behave differently simply because of differing surrounding casts.

```java
int exact = (int) handle.invokeExact(3, 4);    // OK if type is (int,int)int.
long wrong = (long) handle.invokeExact(3, 4); // Wrong return type: WMT.
long flexible = (long) handle.invoke(3, 4);   // Can widen int -> long.
```

This snippet assumes a method with `MethodHandle handle` of type `(int,int)int` and a method declaring `throws Throwable`. `WMT` in the comment abbreviates `WrongMethodTypeException`; the second line is **deliberately wrong at runtime**, even though it compiles.

## 2. From MethodHandles.Lookup to MethodType

A standard example:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle handle = lookup.findStatic(
        Example.class, "add",
        MethodType.methodType(int.class, int.class, int.class));
```

This is a snippet requiring class `Example` with static method `int add(int,int)`. Imports:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
```

`MethodType.methodType(returnType, parameterTypes...)` takes the **return type first**, not three `int` parameters. The handle created in the example has:

```text
handle.type() = (int,int)int
returnType    = int
parameter[0]  = int
parameter[1]  = int
```

For an `invokeExact` call, this **entire** descriptor must match the descriptor emitted by the Java compiler at the call site. It is not enough to merely note that "arguments 3 and 4 are both `int`."

### 2.1. A MethodHandle has a type; method name does not determine the final type

After creating a handle, you can apply `asType`, `bindTo`, `insertArguments`, or other combinators to obtain a **new handle** with a different `MethodType`. When calling with `invokeExact`, you must match **`type()` of the current handle**, not necessarily the original method's signature.

### 2.2. Lookup can also fail before invoke

`findStatic`/`findVirtual` can throw `NoSuchMethodException` or `IllegalAccessException` when the method signature does not match or the lookup lacks permission. These are **handle-creation phase** errors, distinct from `WrongMethodTypeException` at the invocation phase.

### 2.3. Is MethodHandle reflection?

`MethodHandle` belongs to the `java.lang.invoke` package and is commonly used in runtimes, frameworks, and dynamic language support. Although its purpose overlaps with reflection, it is **not** the same as `java.lang.reflect.Method.invoke` in terms of binding, arguments, exceptions, and how the JVM invokes it. `MethodHandle` carries concrete types and dedicated signature-polymorphic rules.

## 3. Why Does the Compiler Determine Return Type from the Cast?

`MethodHandle.invokeExact` and `MethodHandle.invoke` are **signature-polymorphic invokers**. In Java source code, you can write invocations with varying argument lists and result types; the compiler emits a concrete *symbolic method descriptor* for each call site.

Java SE 17 Javadoc describes how the return type is determined:

1. **Direct cast on the invocation**, e.g. `(int)handle.invokeExact(...)` → call-site return type is `int`.
2. **Expression without a cast**, e.g. `Object result = handle.invokeExact(...)` → call-site return type is `Object`.
3. **Statement discarding the result**, e.g. `handle.invokeExact(...)` → call-site return type is `void`.
4. Argument types are taken from the **static types of the argument expressions**, without applying normal method-invocation conversions.
5. Uncast `null` literals are a special edge case: the compiler may record the argument descriptor as `Void`. To pass `null` to `invokeExact` for a `String` parameter, write `(String)null`.

Suppose `handle.type() == (int,int)int`:

```text
Source                                         Call-site descriptor    Result
(int) handle.invokeExact(3, 4)               (int,int)int           OK
(long) handle.invokeExact(3, 4)              (int,int)long          WMT
Object x = handle.invokeExact(3, 4)          (int,int)Object        WMT
handle.invokeExact(3, 4)                     (int,int)void          WMT
(long) handle.invoke(3, 4)                   (int,int)long          OK, widen result
Object x = handle.invoke(3, 4)               (int,int)Object        OK, box result
```

**WMT** = `WrongMethodTypeException`. The table illustrates a handle to a non-varargs-collector static method without significant side effects.

### 3.1. Why is String normally assignable to Object, yet exact fails?

In ordinary Java, a `String` is assignable to `Object`. With a signature-polymorphic call, the syntax:

```java
Object value = stringHandle.invokeExact("hello");
```

gives the call site a return descriptor of `Object`, whereas `stringHandle.type()` might be `(String)String`. This is a **`MethodType` mismatch**, not ordinary Java assignment compatibility. The right approaches are:

```java
String value = (String) stringHandle.invokeExact("hello");
```

or, if `Object` is desired:

```java
Object value = stringHandle.invoke("hello");
```

In the third case, `invoke` can widen the `String` result to `Object`.

### 3.2. Invoking without using the result

```java
int x = (int) handle.invokeExact(3, 4); // exact if return is int.
handle.invokeExact(3, 4);               // mismatch because call site expects void.
handle.invoke(3, 4);                    // can drop the result via adaptation.
```

A handle that actually returns `void`, such as one for `PrintStream.println(String)`, can be called with `invokeExact` as a statement provided the arguments and receiver also match.

## 4. Exact Comparison of Each Conversion Kind

| Call site vs target `(int,int)int` | `invokeExact` | `invoke` | Reason |
| --- | --- | --- | --- |
| `(int,int)int` | OK | OK | Descriptors match completely |
| `(int,int)long` | WMT | OK | `int → long` result widening |
| `(Integer,Integer)int` | WMT | OK | Unboxing to `int` |
| `(Object,Object)Object`, both Objects hold `Integer` | WMT | OK | Cast/unbox arguments, box result |
| `(long,int)int` | WMT | WMT | Narrowing `long → int` is not implicitly permitted by `asType` |
| `(Object,int)int`, actual Object is `String` | WMT | ClassCastException | Adapter is constructed, but runtime cast/unboxing fails |
| `(int,int)void` | WMT | OK | Return value can be discarded |
| `(int)int` | WMT | WMT | Wrong arity for a fixed-arity handle |
| `(int,int)String` | WMT | WMT | Cannot convert `int` result to `String` via `asType` |

Do not interpret the table as implying any `Throwable` from the target is caught. Exceptions thrown by the **target method** still propagate out.

### 4.1. What does invoke allow?

Conversions following `asType` rules:

- **Primitive widening**: `byte→int`, `int→long`, `float→double`.
- **Boxing**: target returns `int`, call site expects `Object`.
- **Unboxing**: target expects `int`, call site supplies `Integer` or an `Object` holding a compatible wrapper.
- **Reference cast**: call site supplies `Object`, target expects `String`; the cast is checked at runtime.
- **Drop result**: target returns a value, yet call site expects `void`.

### 4.2. What does invoke not do automatically?

- Does not implicitly narrow `long→int` as an `asType` conversion.
- Does not parse `"42"` into `int`.
- Does not add or drop arguments for a fixed-arity handle.
- Does not turn a `StringBuilder` into a `String` simply because both implement `CharSequence`.
- Does not suppress exceptions thrown by the target.
- Does not mutate the original handle's `MethodType` in place.

When intentional **narrowing** conversions are required, see `MethodHandles.explicitCastArguments` and guard against data loss.

## 5. Complete Program 1: ExactVersusInvokeDemo

A Java 17+ program obtaining a handle for `static int add(int,int)`. Errors are caught so that all stdout output is deterministic.

**File `ExactVersusInvokeDemo.java`:**

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class ExactVersusInvokeDemo {
    public static int add(int a, int b) { return a + b; }

    public static void main(String[] args) throws Throwable {
        MethodHandle mh = MethodHandles.lookup().findStatic(
                ExactVersusInvokeDemo.class, "add",
                MethodType.methodType(int.class, int.class, int.class));

        int exact = (int) mh.invokeExact(3, 4);
        int flexible = (int) mh.invoke(3, 4);
        long widened = (long) mh.invoke(3, 4);
        int unboxed = (int) mh.invoke(
                Integer.valueOf(3), Integer.valueOf(4));
        Object boxed = mh.invoke(3, 4);

        boolean exactReturnMismatch = false;
        try {
            long ignored = (long) mh.invokeExact(3, 4);
        } catch (WrongMethodTypeException expected) {
            exactReturnMismatch = true;
        }

        boolean exactArgumentMismatch = false;
        try {
            int ignored = (int) mh.invokeExact(Integer.valueOf(3), 4);
        } catch (WrongMethodTypeException expected) {
            exactArgumentMismatch = true;
        }

        boolean narrowingRejected = false;
        try {
            int ignored = (int) mh.invoke(3L, 4);
        } catch (WrongMethodTypeException expected) {
            narrowingRejected = true;
        }

        boolean wrongReferenceRejected = false;
        try {
            int ignored = (int) mh.invoke((Object) "bad", 4);
        } catch (ClassCastException expected) {
            wrongReferenceRejected = true;
        }

        System.out.println("type = " + mh.type());
        System.out.println("invokeExact int = " + exact);
        System.out.println("invoke int = " + flexible);
        System.out.println("invoke long result = " + widened);
        System.out.println("invoke boxed arguments = " + unboxed);
        System.out.println("invoke Object result = " + boxed);
        System.out.println("exact return mismatch = " + exactReturnMismatch);
        System.out.println("exact argument mismatch = " + exactArgumentMismatch);
        System.out.println("invoke rejects narrowing long->int = " +
                narrowingRejected);
        System.out.println("invoke bad reference cast = " +
                wrongReferenceRejected);
    }
}
```

Compile and run:

```bash
javac --release 17 ExactVersusInvokeDemo.java
java ExactVersusInvokeDemo
```

**Stdout verified on Windows/JDK 24, Java 17 compatible:**

```text
type = (int,int)int
invokeExact int = 7
invoke int = 7
invoke long result = 7
invoke boxed arguments = 7
invoke Object result = 7
exact return mismatch = true
exact argument mismatch = true
invoke rejects narrowing long->int = true
invoke bad reference cast = true
```

### 5.1. Why does exact with Integer fail?

`Integer.valueOf(3)` is an expression with static type `Integer`, whereas the target expects `int`. `invokeExact` does not unbox automatically. `invoke` can unbox and call the target.

### 5.2. Why does invoke with a long result succeed, while a long argument fails?

In `(long) mh.invoke(3,4)`, the target returns `int` and the call site expects `long`: that is **widening**, which is allowed.

In `(int) mh.invoke(3L,4)`, the call site supplies `long` to a target expecting `int`: that is **narrowing**, which is not an implicit `asType` conversion.

### 5.3. Why does Object "bad" throw ClassCastException?

The call site has type `Object`, so the JVM can construct an `Object→int` adapter. When the actual runtime object is `String`, it cannot be unboxed to `int`, producing a runtime value cast/unboxing failure rather than a failure to define the adapter.

## 6. Receiver in findVirtual: Don't Forget the Hidden Argument

For `String.substring(int,int)`, we look up the virtual method:

```java
MethodHandle mh = MethodHandles.lookup().findVirtual(
        String.class, "substring",
        MethodType.methodType(String.class, int.class, int.class));
```

The `MethodType` passed during **lookup** is `(int,int)String`, describing the `substring` method signature. Yet the type of the **resulting handle** is:

```text
(String,int,int)String
 ^^^^^^
 receiver sits at the first argument position
```

An exact invocation must pass the `String` receiver, `int start`, `int end`, and cast the return to `String`:

```java
String value = (String) mh.invokeExact("world", 1, 4);
```

### 6.1. Static type matters more than runtime class for exact

Given:

```java
CharSequence cs = "world";
String value = (String) mh.invokeExact(cs, 1, 4);
```

the receiver's static type is `CharSequence`, not `String`: `invokeExact` throws `WrongMethodTypeException` even though the runtime object is a `String`.

You can change it to:

```java
String value = (String) mh.invoke((Object) cs, 1, 4);
```

if the runtime object is actually a `String`. With a `StringBuilder`, the runtime cast to `String` fails.

### 6.2. Complete Program 2: VirtualHandleDemo

**File `VirtualHandleDemo.java`:**

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class VirtualHandleDemo {
    public static void main(String[] args) throws Throwable {
        MethodHandle substring = MethodHandles.lookup().findVirtual(
                String.class, "substring",
                MethodType.methodType(String.class, int.class, int.class));

        String exact = (String) substring.invokeExact("world", 1, 4);
        String adapted = (String) substring.invoke(
                (Object) "world", Integer.valueOf(1), Integer.valueOf(4));
        Object resultAsObject = substring.invoke("world", 1, 4);

        boolean receiverMismatch = false;
        try {
            String ignored = (String) substring.invokeExact(
                    (CharSequence) "world", 1, 4);
        } catch (WrongMethodTypeException expected) {
            receiverMismatch = true;
        }

        boolean wrongReceiver = false;
        try {
            String ignored = (String) substring.invoke(
                    (Object) new StringBuilder("abc"), 0, 1);
        } catch (ClassCastException expected) {
            wrongReceiver = true;
        }

        MethodHandle bound = substring.bindTo("world");
        String boundResult = (String) bound.invokeExact(1, 4);

        System.out.println("virtual type = " + substring.type());
        System.out.println("exact substring = " + exact);
        System.out.println("adapted substring = " + adapted);
        System.out.println("invoke Object return = " + resultAsObject);
        System.out.println("exact receiver mismatch = " + receiverMismatch);
        System.out.println("invoke wrong receiver = " + wrongReceiver);
        System.out.println("bound type = " + bound.type());
        System.out.println("bound exact result = " + boundResult);
    }
}
```

Run:

```bash
javac --release 17 VirtualHandleDemo.java
java VirtualHandleDemo
```

**Verified stdout:**

```text
virtual type = (String,int,int)String
exact substring = orl
adapted substring = orl
invoke Object return = orl
exact receiver mismatch = true
invoke wrong receiver = true
bound type = (int,int)String
bound exact result = orl
```

### 6.3. bindTo changes the type and argument count

`substring.bindTo("world")` binds the receiver, changing the new handle's type from `(String,int,int)String` to `(int,int)String`. Consequently:

```java
String text = (String) bound.invokeExact(1, 4);
```

is a valid exact call. Passing the receiver again to the bound handle would fail due to wrong arity.

`bindTo` binds a leading reference argument on the handle. To fix a primitive argument or an argument at any position, consider `MethodHandles.insertArguments`.

## 7. asType: An Adapter with a New Exact Signature

Suppose the original handle has type `(int,int)int`, while the caller needs a `long` result. You can build an adapter once:

```java
MethodHandle longReturn = original.asType(
        MethodType.methodType(long.class, int.class, int.class));
long value = (long) longReturn.invokeExact(4, 9);
```

This snippet assumes `original` targets a method taking two `int`s and returning `int`. `longReturn.type() == (int,int)long`, so `invokeExact` **matches the adapter**. The adapter widens the target's `int` return value to `long`.

```text
Caller:           (int,int)long
                       |
                   invokeExact
                       |
Adapter:          (int,int)long
                       |
                call target + widen
                       |
Original:         (int,int)int
```

**Important:** `asType` does not turn `invokeExact` into `invoke`. It creates **a new handle carrying a different type**. `invokeExact` still requires a 100% match against the type of the handle it is called on.

### 7.1. Does asType allow narrowing?

Not every conversion is valid. If `long→int` is needed on an argument, standard `asType` rejects it and throws `WrongMethodTypeException`. Never rely on `invoke` or `asType` as an implicit truncation mechanism.

### 7.2. When explicit narrowing is needed

`MethodHandles.explicitCastArguments(target,newType)` can build an adapter using explicit narrowing; validate value ranges because `long→int` can lose data. For example:

```java
MethodHandle explicit = MethodHandles.explicitCastArguments(
        maxHandle, MethodType.methodType(int.class, long.class, long.class));
int result = (int) explicit.invokeExact(4L, 9L);
```

This snippet assumes `maxHandle.type() == (int,int)int`. The result is `9`, though for `long` values exceeding `int` range, cast semantics will alter the value. Use this only when requirements genuinely permit narrowing.

### 7.3. insertArguments binds arguments

```java
MethodHandle bound = MethodHandles.insertArguments(maxHandle, 0, 10);
int result = (int) bound.invokeExact(9);
```

The original has type `(int,int)int`, while `bound.type()` is `(int)int`. If the target computes `max(10,9)`, the result is `10`. After transforming a handle, always inspect `bound.type()` to confirm the new exact signature.

## 8. Complete Program 3: TypeAdapterDemo

**File `TypeAdapterDemo.java`:**

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class TypeAdapterDemo {
    public static int max(int a, int b) { return Math.max(a, b); }

    public static void main(String[] args) throws Throwable {
        MethodHandle mh = MethodHandles.lookup().findStatic(
                TypeAdapterDemo.class, "max",
                MethodType.methodType(int.class, int.class, int.class));

        MethodHandle widenedReturn = mh.asType(
                MethodType.methodType(long.class, int.class, int.class));
        long adaptedExact = (long) widenedReturn.invokeExact(4, 9);
        int originalExact = (int) mh.invokeExact(4, 9);
        long plainInvoke = (long) mh.invoke(4, 9);

        boolean implicitNarrowingRejected = false;
        try {
            int ignored = (int) mh.invoke(4L, 9L);
        } catch (WrongMethodTypeException expected) {
            implicitNarrowingRejected = true;
        }

        MethodHandle explicitNarrow = MethodHandles.explicitCastArguments(
                mh, MethodType.methodType(int.class, long.class, long.class));
        int explicitValue = (int) explicitNarrow.invokeExact(4L, 9L);

        MethodHandle boundFirst = MethodHandles.insertArguments(mh, 0, 10);
        int boundValue = (int) boundFirst.invokeExact(9);

        MethodHandle boxedAdapter = mh.asType(
                MethodType.methodType(Object.class, Object.class, Object.class));
        Object result = (Object) boxedAdapter.invokeExact(
                (Object) Integer.valueOf(4), (Object) Integer.valueOf(9));
        Object varargs = mh.invokeWithArguments(4, 9);

        System.out.println("original type = " + mh.type());
        System.out.println("adapted type = " + widenedReturn.type());
        System.out.println("original exact = " + originalExact);
        System.out.println("widened invoke = " + plainInvoke);
        System.out.println("adapted exact long = " + adaptedExact);
        System.out.println("implicit narrowing rejected = " +
                implicitNarrowingRejected);
        System.out.println("explicit cast result = " + explicitValue);
        System.out.println("bound first argument = " + boundValue);
        System.out.println("boxed adapter result = " + result);
        System.out.println("invokeWithArguments result = " + varargs);
    }
}
```

Run:

```bash
javac --release 17 TypeAdapterDemo.java
java TypeAdapterDemo
```

**Verified stdout:**

```text
original type = (int,int)int
adapted type = (int,int)long
original exact = 9
widened invoke = 9
adapted exact long = 9
implicit narrowing rejected = true
explicit cast result = 9
bound first argument = 10
boxed adapter result = 9
invokeWithArguments result = 9
```

### 8.1. Four transformations in the example

1. `asType` creates the adapted handle `(int,int)long` without modifying the original.
2. `explicitCastArguments` allows `long` arguments to be cast down to `int`.
3. `insertArguments` reduces arity from two `int`s to one `int`.
4. `asType((Object,Object)Object)` creates a handle where `invokeExact` must pass **two Objects and receive Object**.

Specifically, when the adapter expects `Object`, you must write `(Object) Integer.valueOf(4)`; passing `Integer.valueOf(4)` directly has static type `Integer`, not `Object`, so `invokeExact` fails.

### 8.2. invokeWithArguments differs from invoke

`invokeWithArguments(Object...)` is a convenience method for runtime argument lists, converting from `Object` elements and returning `Object`. It does not require a statically typed call site like `invokeExact`, yet it still throws if argument count or conversions are invalid. Avoid using it in hot loops merely to bypass thinking about `MethodType` when a typed invocation is already clear.

## 9. Complete Program 4: Return Type and Statement Context

**File `CallSiteReturnDemo.java`:**

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.WrongMethodTypeException;

public class CallSiteReturnDemo {
    public static void main(String[] args) throws Throwable {
        MethodHandle identity = MethodHandles.identity(String.class);
        String exact = (String) identity.invokeExact("hello");
        Object adaptedReturn = identity.invoke("hello");

        boolean wrongReturn = false;
        try {
            Object ignored = identity.invokeExact("hello");
        } catch (WrongMethodTypeException expected) {
            wrongReturn = true;
        }

        boolean statementRequiresVoid = false;
        try {
            identity.invokeExact("hello");
        } catch (WrongMethodTypeException expected) {
            statementRequiresVoid = true;
        }

        String nullExact = (String) identity.invokeExact((String) null);

        System.out.println("type = " + identity.type());
        System.out.println("exact = " + exact);
        System.out.println("invoke Object return = " + adaptedReturn);
        System.out.println("exact Object return fails = " + wrongReturn);
        System.out.println("exact statement fails = " + statementRequiresVoid);
        System.out.println("typed null exact = " + (nullExact == null));
    }
}
```

Run:

```bash
javac --release 17 CallSiteReturnDemo.java
java CallSiteReturnDemo
```

**Verified stdout:**

```text
type = (String)String
exact = hello
invoke Object return = hello
exact Object return fails = true
exact statement fails = true
typed null exact = true
```

### 9.1. Why does exact Object return fail?

The `identity` handle has type `(String)String`. The statement `Object ignored = identity.invokeExact("hello")` produces a call-site type `(String)Object`, which mismatches the `String` return. `invoke`, by contrast, widens the `String` result to `Object`.

### 9.2. Why does exact statement fail?

An invocation that discards its result has return descriptor `void`. When the target returns `String`, `invokeExact` fails. With `invoke`, the adapter drops the result. If a handle truly returns `void`, an exact statement call is completely valid when arguments match.

### 9.3. Why cast null?

`(String) identity.invokeExact((String)null)` ensures static type `String` for both the argument and the return. If a `null` literal is left uncast, the compiler emits a different descriptor, causing an exact mismatch even though runtime `null` is assignable to any reference type.

## 10. Exceptions: Classifying Errors Accurately

| Exception | Typically occurs when | How to handle |
| --- | --- | --- |
| `WrongMethodTypeException` | Exact type mismatch, or `invoke`/`asType` adaptation cannot be formed | Compare `handle.type()` against call-site signature |
| `ClassCastException` | Reference adaptation is valid structurally, but runtime object has wrong type | Validate/cast inputs before invoking |
| `NullPointerException` | E.g., unboxing `null` into a primitive | Check nullability and contract |
| `NoSuchMethodException` | `Lookup.findXxx` cannot find matching method descriptor | Fix lookup signature/name |
| `IllegalAccessException` | Lookup lacks permission to access method/field | Respect access/module rules |
| Exception from target | Business method throws, such as `ArithmeticException` | Handle per business logic; do not blame MethodType |

`invokeExact` and `invoke` declare `throws Throwable` because a handle can invoke a target throwing any `Throwable`. Demos declare `main(String[] args) throws Throwable`. In production, design intentional exception boundaries rather than catching `Throwable` and ignoring it.

### 10.1. Narrowing case: configuration error, not random data error

If a handle expects `int` yet the caller passes `long`, `invoke` will not narrow implicitly. The cleanest fix is **standardizing the API on `int`** when inputs are semantically `int`. If the caller genuinely manages `long` values and business rules allow narrowing, validate the range and intentionally create an `explicitCastArguments` adapter.

### 10.2. ClassCastException happens at a different stage

If a caller passes `(Object)"bad"` to a target expecting `int`, the JVM can build an `Object→int` adapter at the descriptor level. At runtime, `String` cannot be unboxed to `int`, throwing `ClassCastException`. This differs from `long→int`, which is rejected immediately by adapter conversion rules.

### 10.3. Do not swallow all errors

Anti-pattern:

```java
try {
    mh.invokeExact(x, y);
} catch (Throwable ignored) {
    // Wrong: can silently drop MethodType bugs or real target failures.
}
```

This snippet is intentionally bad error handling. Check `MethodType`, fix the caller, or surface a clear exception. Never replace type errors with a `null` result that misleads the rest of the program.

## 11. Reflection, Invoker Factories, and Convenience APIs

`java.lang.reflect.Method.invoke` differs from `MethodHandle.invoke`. Using reflection to invoke the placeholder method named `MethodHandle.invokeExact` on a `MethodHandle` instance is **not** a signature-polymorphic invocation and, per Java 17 Javadoc, throws `UnsupportedOperationException`.

If you genuinely need a **MethodHandle representing an invoker with a specific type**, `MethodHandles.exactInvoker(type)` and `MethodHandles.invoker(type)` serve that purpose. These are advanced tools for framework/bytecode generation and are unnecessary for calling a simple handle in application code.

### 11.1. When is invokeWithArguments appropriate?

- Arguments are stored in an `Object[]` or constructed at runtime.
- Bridge/framework code must invoke handles with dynamic signatures.
- Test harnesses exercise many input combinations.
- You accept boxing, runtime type checks, and the extra overhead where warranted.

Still, do not treat `invokeWithArguments` as "untyped." It still enforces validation, exception semantics, and variable-arity rules.

### 11.2. Varargs collectors have special rules

If `mh.isVarargsCollector() == true`, `invoke` can automatically gather trailing arguments under collector rules. Conversely, for fixed-arity handles, a wrong argument count generally triggers `WrongMethodTypeException`. In this lesson, demos use fixed-arity handles; do not mix varargs behavior into baseline conclusions.

## 12. Lookup, Static/Virtual/Constructor, and Field Handles

### 12.1. Static method

`findStatic` creates a handle with the static method's parameters and no receiver. For example, `static int add(int,int)` yields type `(int,int)int`.

### 12.2. Virtual method

`findVirtual` creates a handle with a leading receiver. For example, `String.substring(int,int)` yields type `(String,int,int)String`.

### 12.3. Constructor

`findConstructor` follows its own type rules during constructor lookup; the resulting handle typically returns an instance of the class. Check `handle.type()` **after lookup** before calling `invokeExact`, rather than assuming a constructor handle returns `void` just because constructors have no return type in Java syntax.

### 12.4. Field getter/setter

Getters return the field value, setters return `void`; instance field handles take a receiver, static field handles do not. `Lookup.findGetter/findSetter/findStaticGetter/findStaticSetter` have distinct signatures, yet still obey exact/invoke rules per `MethodType`.

### 12.5. MethodHandles combinators

`asType`, `bindTo`, `insertArguments`, `dropArguments`, `filterArguments`, `permuteArguments`, `asCollector`, and `asSpreader` transform or coordinate arguments/results. After each step, print `type()` on the resulting handle to verify it. Never assume the original handle's type stays unchanged.

## 13. Pattern for Debugging WrongMethodTypeException

A useful sequence:

1. **Print `mh.type()`**.
2. Confirm whether the handle is fixed arity or a varargs collector.
3. Check whether `invokeExact` or `invoke` is used.
4. Count arguments, including any receiver on a virtual handle.
5. Check the static type of each argument, not just its runtime class.
6. Check the direct cast on the return value.
7. If invoked as a statement, check whether the return descriptor is `void`.
8. If invoked on an adapter, check **`adapter.type()`**, not the original type.
9. If using `invoke`, classify whether the conversion is `asType`-compatible.
10. If the type is adaptable but object casting fails, handle `ClassCastException`/nulls.
11. If narrowing is needed, validate business ranges before choosing an explicit adapter.
12. If the error occurred during lookup, distinguish `NoSuchMethodException`/`IllegalAccessException`.
13. After fixing, run demos/unit tests covering both success and failure cases.

### 13.1. A quick debugging example

```text
Handle.type(): (String,int,int)String
Call site:     (CharSequence,int,int)String
Invoker:       invokeExact
Error:         WrongMethodTypeException

Solution 1: use a static String receiver, then invokeExact.
Solution 2: use invoke if runtime cast checks are genuinely acceptable.
Solution 3: create an asType adapter with the desired type,
            then invokeExact matching the adapter's descriptor.
```

Solution 1 fits when code already knows the receiver is `String`. Solution 2 introduces the possibility of runtime `ClassCastException` if the receiver is not a `String`. Solution 3 is useful inside a framework with a standardized API signature.

### 13.2. Do not infer types from printed values

`Integer.valueOf(3)` and primitive `3` both print as `3`, yet their static types differ. An `int 7` and `long 7L` also print identically; that **does not** make their descriptors equal. Inspect source static types and casts.

### 13.3. Check ClassLoaders

Reference types in `MethodType` are `Class<?>` objects. Two classes with the same name loaded by different class loaders are **two distinct types**. When debugging plugin/framework runtimes, do not compare only class name strings; real type matching uses resolved `Class` identity.

## 14. Thread Safety and Performance

`MethodHandle` is **immutable**, so a constructed handle object can be shared. Yet a handle can invoke a target that mutates an unsynchronized `HashMap` or a stateful receiver. **An immutable MethodHandle does not make its target method thread-safe.**

On performance:

- `invokeExact` invokes with an exact descriptor.
- `invoke` with an exact descriptor behaves like `invokeExact`.
- `invoke` with a differing descriptor may require adaptation; the JVM may optimize it.
- `asType` creates a typed adapter for reuse across multiple call sites where appropriate.
- `invokeWithArguments` is convenient for dynamic use, though it can incur boxing/array/adapter overhead.
- Speed depends on JIT, stable call sites, method inlining, target complexity, and workload.

**Never** claim `invokeExact` is faster than `invoke` by a fixed percentage. If you genuinely need benchmarks, use JMH and compare direct Java calls, exact calls, matching `invoke`, adapted `invoke`, cached `asType` exact calls, and `invokeWithArguments`; avoid measuring lookup/initialization inside the loop if invocation is the target.

### 14.1. Example of an unfair measurement

If the `invokeExact` loop reuses a cached `MethodHandle` while the `invoke` loop performs a fresh lookup on every iteration, the benchmark mainly measures lookup and allocation. Likewise, if only one variant boxes values and results are not consumed, the benchmark is not measuring the same work.

### 14.2. Choose APIs for clarity first

For code with fixed types and performance needs, `invokeExact` expresses a strict contract. For framework inputs needing valid conversions, `invoke` is practical. For array arguments and dynamic arity, consider `invokeWithArguments`. For ordinary public Java methods known at compile time, direct Java calls are usually easier to read and maintain; not every method call needs `MethodHandle`.

## 15. Common Pitfalls

**1.** "invokeExact only checks arguments." — False: it checks return type too.

**2.** "I can call an `int` target with `invokeExact` and cast the result to `long`." — False: the cast sets the return descriptor, causing a mismatch.

**3.** "Assigning an exact result from a `String` target to `Object` upcasts automatically." — False when the call-site return type becomes `Object`.

**4.** "Discarding the result of `invokeExact` on an `int`-returning target is valid." — False: statement context uses `void`.

**5.** "invokeExact unboxes `Integer` automatically." — False: static argument descriptor must be `int`.

**6.** "invokeExact casts an `Object` receiver to `String` automatically." — False: exact `String` is required.

**7.** "invoke performs any conversion automatically." — False: only `asType`-compatible conversions.

**8.** "invoke narrows `long` to `int` automatically." — False: narrowing is not allowed by implicit adaptation.

**9.** "invoke parses numeric strings automatically." — False: no parsing occurs.

**10.** "Wrong arity will be padded by `invoke`." — False for fixed-arity handles.

**11.** "WrongMethodTypeException and ClassCastException are the same." — False: inability to build an adapter differs from a constructed adapter failing on a runtime value.

**12.** "Unboxing null always yields 0." — False: throws `NullPointerException`.

**13.** "If target throws ArithmeticException, `invoke` turns it into WrongMethodTypeException." — False: the target exception propagates.

**14.** "MethodType.methodType(int,int,int) means three `int` parameters." — False: return type comes first.

**15.** "findVirtual type includes only declared args in the resulting handle." — False: the resulting handle includes the receiver.

**16.** "bindTo preserves the original type." — False: it removes the leading reference argument.

**17.** "asType mutates the original handle in place." — False: it returns a new handle.

**18.** "invokeExact on an adapted handle still matches the original type." — False: it must match `adapter.type()`.

**19.** "explicitCastArguments is identical to asType." — False: it supports different explicit conversions.

**20.** "Long narrowing never loses data." — False: input ranges must be validated.

**21.** "invokeWithArguments is identical to reflection's Method.invoke." — False: different APIs and semantics.

**22.** "Using reflection to invoke the placeholder MethodHandle.invokeExact executes a normal exact invocation." — False per Javadoc.

**23.** "No need to cast `null` when the exact reference type is obvious." — Error-prone: static descriptor for an uncast `null` literal can be `Void`.

**24.** "If an exact handle works at one call site, it works at every call site." — False: each call site has its own descriptor.

**25.** "An immutable MethodHandle implies a thread-safe target method." — False: target state may be mutable.

**26.** "Lookup.findStatic throws WrongMethodTypeException for a missing method." — False: lookup errors are separate.

**27.** "MethodHandle bypasses access/module restrictions." — False: Lookup obeys access controls.

**28.** "All handles have variable arity." — False: most have fixed arity.

**29.** "invokeWithArguments never fails on type errors." — False: conversions and arity are still checked.

**30.** "invokeExact is always N times faster." — There is no universal factor N; benchmark properly.

**31.** "Looking at runtime class alone tells you the exact signature." — False: static types/casts at the call site matter.

**32.** "A constructor handle must return void because constructors declare no return type." — False: inspect actual `handle.type()`.

**33.** "Call-site return Object works with invokeExact for any reference." — False: return types must match.

**34.** "MethodHandle.type() is unaffected by combinators." — False: adapted handles can have new types.

**35.** "Catching Throwable and returning null fixes typing bugs." — False: it hides critical runtime failures from the target.

## 16. Code Review Checklist

- [ ] Inspected `handle.type()`?
- [ ] Distinguished lookup `MethodType` from resulting handle `MethodType`?
- [ ] Supplied the right argument count for arity?
- [ ] For virtual methods, passed the receiver with the exact type?
- [ ] For static methods, avoided adding an extra receiver?
- [ ] For bound handles, used the post-`bindTo` type?
- [ ] Exact arguments have matching static types, not merely runtime types?
- [ ] Exact return value has a matching direct cast?
- [ ] Aware that uncast call-site expressions often have return type `Object`?
- [ ] If discarding result, does the handle genuinely return `void` for an exact statement?
- [ ] Exact `null` arguments are cast to the right reference type when needed?
- [ ] When using `invoke`, conversions are `asType`-compatible?
- [ ] Not expecting implicit primitive narrowing from `invoke`?
- [ ] Not expecting `invoke` to parse `String` to `int`?
- [ ] Distinguished `WrongMethodTypeException`, `ClassCastException`, and `NPE`?
- [ ] Handled exceptions thrown by the target itself?
- [ ] If frequent adaptation is needed, considered `asType` at initialization?
- [ ] If narrowing is needed, validated value ranges before `explicitCastArguments`?
- [ ] Aware that `asType` does not mutate the original `MethodHandle`?
- [ ] For `Object` arguments, evaluated `invokeWithArguments` vs explicit adapters?
- [ ] Distinguished `invokeWithArguments` from core reflection?
- [ ] Respected `Lookup` access/module boundaries without arbitrary bypasses?
- [ ] If target holds mutable state, ensured thread safety separately?
- [ ] Tested exact success as well as exact return/argument mismatches?
- [ ] Tested `invoke` widening/unboxing and casting failures?
- [ ] Tested virtual receivers and bound receivers?
- [ ] Run Java 17+ demos and verified exact output?
- [ ] Separated lookup creation from invocation when benchmarking?
- [ ] Avoided claiming unmeasured speedups?
- [ ] Avoided legacy APIs or assumptions about JDK implementation internals?

## 17. Self-Check Questions

**1.** What is a MethodHandle? — A typed reference to an executable behavior.

**2.** What does MethodType contain? — A return type and an ordered list of parameter types.

**3.** What does `MethodType.methodType(int.class,int.class,int.class)` mean? — Returns `int`, takes two `int` parameters.

**4.** What does `invokeExact` require? — Call-site descriptor matching `MethodHandle.type()` completely.

**5.** How does `invoke` behave when descriptors match? — Just like `invokeExact`.

**6.** How does `invoke` behave when descriptors differ? — Attempts adaptation equivalent to `asType`.

**7.** Calling `invokeExact` expecting `long` when handle returns `int`? — `WrongMethodTypeException`.

**8.** Calling `invoke` expecting `long` when handle returns `int`? — Can widen `int→long`.

**9.** Calling `invokeExact` with `Integer` when handle expects `int`? — `WrongMethodTypeException`.

**10.** Calling `invoke` with `Integer` when handle expects `int`? — Can unbox.

**11.** Calling `invoke` with `long` when handle expects `int`? — Implicit narrowing is rejected.

**12.** Calling `invoke` with an `Object` holding `String` when target expects `int`? — `ClassCastException` when runtime cast/unboxing fails.

**13.** Unboxing `null` to a primitive causes what? — `NullPointerException`.

**14.** Why can assigning an `invokeExact` result to `Object` fail? — The `Object` return descriptor differs from the handle's return type.

**15.** Why can an `invokeExact` statement fail when target returns `int`? — Call-site `void` return mismatch.

**16.** How does `findVirtual` differ from `findStatic`? — The receiver appears in the virtual handle's type.

**17.** What is the virtual handle type for `String.substring(int,int)`? — `(String,int,int)String`.

**18.** What does `bindTo` on a receiver do? — Fixes the reference receiver, reducing arity.

**19.** Does `asType` mutate the original handle? — No, it creates a new adapter.

**20.** How is an `(int,int)long` adapter invoked with `invokeExact`? — Cast the return to `long` with two `int` args.

**21.** What is `explicitCastArguments` for? — Creating an adapter with explicit conversions, potentially narrowing.

**22.** What is the risk of narrowing? — Loss of bits or value truncation.

**23.** What does `insertArguments` change? — Fixes specific arguments, changing the handle's type.

**24.** Which input forms suit `invokeWithArguments`? — `Object[]` or runtime argument lists.

**25.** Is `invokeWithArguments` identical to reflection `Method.invoke`? — No.

**26.** Where does `WrongMethodTypeException` come from? — Exact mismatch or failed `asType` adaptation.

**27.** What happens if the target throws `ArithmeticException`? — That exception propagates.

**28.** Why does `main` in demos declare `throws Throwable`? — Invokers declare `throws Throwable`.

**29.** What error typically signals insufficient Lookup privilege? — `IllegalAccessException`.

**30.** What error signals a signature not found during lookup? — `NoSuchMethodException`.

**31.** Does an immutable `MethodHandle` guarantee the target is thread-safe? — No.

**32.** Can `invokeExact` pass uncast `null` for a clear reference type? — Cast it to the target reference type to produce the right static descriptor.

**33.** Is `invokeExact` always faster than `invoke`? — There is no quantitative guarantee.

**34.** When to use `invokeExact`? — When signatures are fixed and the entire call-site type can be matched strictly.

**35.** When to use `invoke`? — When valid `asType` conversions or dynamic call sites are needed.

**36.** First step when diagnosing a WMT error? — Inspect `mh.type()`, then check argument/return static types and receiver.

**37.** Does a constructor handle always return `void`? — No, inspect the handle's `type()` after lookup.

**38.** Can combinators change `MethodType`? — Yes.

**39.** Can reflective `invoke` of the placeholder `MethodHandle.invokeExact` replace an actual invocation? — No.

**40.** Most important rule? — `invokeExact` **matches strictly**; `invoke` **adapts if `asType`-compatible**.

## 18. Official Java SE 17 Documentation

- [MethodHandle — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandle.html): signature polymorphism, `invokeExact`, `invoke`, `invokeWithArguments`, `asType`, and runtime errors.
- [MethodType — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodType.html): describing return/parameter types and factories for method descriptors.
- [MethodHandles — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html): lookup, `insertArguments`, `explicitCastArguments`, invokers, and combinators.
- [MethodHandles.Lookup — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `findStatic`, `findVirtual`, constructor/field lookups, and access rules.
- [WrongMethodTypeException — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): type mismatch between invocation and handle.
- [JLS §15.12.3 — Java SE 17](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.12.3): compilation rules for signature-polymorphic calls.
- [JVMS §5.4.3.3 — Java SE 17](https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-5.html#jvms-5.4.3.3): symbolic method reference resolution and signature-polymorphic invokers.

**Takeaway:** `invokeExact` succeeds only if **arguments, receiver, and return type at the call site** match `MethodHandle.type()` identically. `invoke` can perform `asType`-equivalent adaptation, allowing valid boxing, unboxing, widening, and reference casts, yet **does not perform arbitrary conversions**. To use `invokeExact` with a different signature, build an `asType` adapter with the desired type and invoke `invokeExact` on that adapter; if narrowing is needed, use an explicit conversion and validate input values. When debugging errors, inspect `type()`, static types, and call-site casts rather than merely looking at printed runtime values.
