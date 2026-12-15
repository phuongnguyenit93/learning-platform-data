# invoke(): Type Conversion Under asType Rules When the Call Signature Does Not Match

## 1. Context and Learning Objectives

In Java 18 and modern JDKs, `java.lang.invoke.MethodHandle` is a strongly typed execution reference to a method, constructor, field, or transformed operation. Every handle has a defined signature described by `MethodType`: an ordered list of parameter types and a return type.

When invoking a handle, there are two key APIs:

- `invokeExact(...)` requires the signature at the call site to **match `handle.type()` exactly**.
- `invoke(...)` accepts certain non-matching signatures, provided they can be converted under `MethodHandle.asType(MethodType)` rules.

The short snippets in this lesson use the illustrative `MathOps` class below (which can be saved as `MathOps.java`):

```java
public final class MathOps {
    private MathOps() {
    }

    public static long add(long a, long b) {
        return a + b;
    }

    public static long doubleIt(long value) {
        return value * 2;
    }

    public static int acceptByte(byte value) {
        return value;
    }

    public static String describe(Number value) {
        return value.getClass().getSimpleName();
    }

    public static long constant() {
        return 42L;
    }

    public static void mark(long value) {
        System.out.println("mark: " + value);
    }

    public static String greeting(String name) {
        return "Hello " + name;
    }
}
```

The handle call snippets below assume imports for `java.lang.invoke.MethodHandle`, `MethodHandles`, and `MethodType`, placed in a method declaring `throws Throwable` or catching the corresponding exceptions. To run a complete standalone example, see the program in Section 17.

Example creating a handle representing `long add(long, long)`:

```java
MethodHandle add = MethodHandles.lookup().findStatic(
    MathOps.class,
    "add",
    MethodType.methodType(long.class, long.class, long.class)
);
```

The handle has type:

```text
(long,long)long
```

Both of the following calls succeed:

```java
long exact = (long) add.invokeExact(2L, 3L);
long adapted = (long) add.invoke(2, 3);
```

On the second line, the two arguments are `int`, while the target accepts `long`. `invoke` accepts widening from `int` to `long` under `asType`-equivalent rules; `invokeExact` does not.

**Goal of this lesson:** identify the types of handles and call sites accurately, know the conversion directions for arguments and return values, predict when `WrongMethodTypeException`, `ClassCastException`, or `NullPointerException` occurs, and write verifiable calls on modern JDKs.

> Scope: these contracts are current Java SE APIs, not tricks based on legacy implementations. Java 18 is associated with modernizing Core Reflection via JEP 416, yet MethodHandle's `invoke`/`asType` rules are their own contract in `java.lang.invoke`; do not conflate the two APIs.

## 2. MethodType Is the Handle's Runtime Signature

A `MethodType` consists of:

- Return type, which may be `void.class`.
- Ordered list of parameter types.
- Number of parameters (arity).

Creating and reading a signature:

```java
import java.lang.invoke.MethodType;

MethodType type = MethodType.methodType(
    long.class,
    long.class,
    long.class
);

System.out.println(type);                  // (long,long)long
System.out.println(type.parameterCount()); // 2
System.out.println(type.parameterType(0)); // long
System.out.println(type.returnType());     // long
```

A handle obtained via `findStatic` has parameters matching the target static method. With `findVirtual`, the handle also has the **receiver in the first parameter slot**.

Example:

```java
MethodHandle substring = MethodHandles.lookup().findVirtual(
    String.class,
    "substring",
    MethodType.methodType(String.class, int.class)
);

System.out.println(substring.type());
// (String,int)String
```

The source method `String.substring(int)` declares only one `int` parameter; yet the handle also needs the `String` receiver and therefore has arity 2.

Before diagnosing `WrongMethodTypeException`, print `handle.type()`. Guessing the signature from the method name or call expression alone is usually not enough.

## 3. How Is the Call-Site Signature Determined?

`invoke` and `invokeExact` are **signature-polymorphic methods**. The Java syntax looks like `Object...` varargs, yet bytecode does not pack every argument into an `Object[]` array and unbox them as `java.lang.reflect.Method.invoke` does.

Per the MethodHandle specification, the compiler writes a **symbolic type descriptor** into bytecode reflecting:

1. The static type of each argument expression at the call site.
2. The return type requested by the call site.

For a handle of type `(long,long)long`:

```java
long a = (long) add.invokeExact(2L, 3L);
long b = (long) add.invoke(2, 3);
Object c = (Object) add.invoke(2, 3);
add.invoke(2, 3);
```

Conceptually, the call-site descriptors are:

| Statement | Argument Types at Call Site | Requested Return Type |
| --- | --- | --- |
| `(long) add.invokeExact(2L, 3L)` | `(long,long)` | `long` |
| `(long) add.invoke(2, 3)` | `(int,int)` | `long` |
| `(Object) add.invoke(2, 3)` | `(int,int)` | `Object` |
| `add.invoke(2, 3);` | `(int,int)` | `void` |

Very important points:

- A cast **directly on the invoke expression** sets the call site's return type.
- If the result is used as an expression without an appropriate cast, the call-site return type is `Object`.
- If the call is solely a statement, the call-site return type is `void`.
- The compiler does not perform Java method invocation conversions on arguments for signature-polymorphic invokers; adaptation rules belong to the handle and `asType`.

Therefore, when writing `invokeExact`, pay attention to **both arguments and return type**. Getting the numeric values right is not enough.

## 4. invokeExact: Exact Match, No Conversions

`invokeExact` requires:

```text
call-site MethodType == handle.type()
```

There is no widening, boxing, unboxing, or reference cast to repair the signature at the call site.

Example:

```java
long ok = (long) add.invokeExact(2L, 3L); // OK

long failed = (long) add.invokeExact(2, 3);
// WrongMethodTypeException: (int,int)long != (long,long)long
```

And another subtle bug:

```java
Object failedReturn = (Object) add.invokeExact(2L, 3L);
// WrongMethodTypeException: (long,long)Object != (long,long)long
```

Even though a `long` can box to `Long` in ordinary Java, `invokeExact` does not box the result to match an `Object` descriptor.

The proper way is to keep the descriptor exact and let Java convert the value **after the call**:

```java
long primitive = (long) add.invokeExact(2L, 3L);
Object boxedByJava = primitive;
```

Or use `invoke` if call-site adaptation is genuinely desired:

```java
Object boxedByAdapter = (Object) add.invoke(2L, 3L);
```

## 5. invoke: Equivalent to asType Followed by invokeExact

By API specification, when the call-site descriptor already matches `handle.type()`, `invoke` behaves like `invokeExact`.

When it does not match, the behavior semantically corresponds to:

```java
MethodType wantedType = /* descriptor at call site */;

MethodHandle adapted = original.asType(wantedType);
Object result = /* call invokeExact on adapted per wantedType */;
```

This is an explanatory model, not syntax you must write literally. The JVM **is not required to allocate** an adapter object on each `invoke` call; it can optimize conversions directly.

For:

```java
long result = (long) add.invoke(2, 3);
```

read it as:

```text
Original handle:
    (long,long)long

Call site needs:
    (int,int)long

asType creates/models adapter:
    (int,int)long
         |
         +-- int -> long for argument 1
         +-- int -> long for argument 2
         +-- invoke original handle (long,long)long
         +-- preserve long result
```

Written explicitly:

```java
MethodType desired = MethodType.methodType(
    long.class, int.class, int.class
);

MethodHandle adapted = add.asType(desired);

long result = (long) adapted.invokeExact(2, 3);
```

The result is equivalent in argument and return conversion to `(long) add.invoke(2, 3)`.

**Do not misunderstand:** `asType` alters the handle's *type interface*; it does not search for another same-named overload, alter the target method's definition, or suppress exceptions from the target method.

## 6. Conversion Direction: Arguments and Return Value Go in Opposite Directions

The `MethodHandle.asType` documentation defines two conversion directions:

- **Arguments:** from the type supplied by the caller (**new type**) to the type accepted by the target (**old type**).
- **Return value:** from the type returned by the target (**old type**) to the type expected by the caller (**new type**).

Diagram:

```text
Call site                  asType Adapter                 Target
  int arg  ---------------------> long arg -------------------->
  int arg  ---------------------> long arg -------------------->
          <----- Object / Long <--- long result <---------------
```

For example, if the caller wants `Object`:

```java
Object value = (Object) add.invoke(2, 3);
System.out.println(value.getClass()); // class java.lang.Long
```

The two arguments go **int → long**. The return value goes **long → Long → Object**.

This is why you must check both `parameterTypes` and `returnType` when calling `asType`. An adapter can be valid for arguments yet invalid for the return value.

## 7. The asType Conversion Matrix

The JDK specification classifies each component by source type `T0` and target type `T1`, following the exact directions above.

| Source Type → Target Type | Rule | Example |
| --- | --- | --- |
| Primitive → same primitive | Unchanged. | `int → int`. |
| Primitive → different primitive | **Widening only** per method invocation conversion. | `int → long` valid; `long → int` rejected. |
| Primitive → reference | Boxing, then reference widening if valid. | `int → Integer → Number` valid. |
| Reference → primitive | Unboxing, optionally followed by primitive widening. | `Integer → int → long` valid. |
| Reference → reference | Reference cast to target type, checked at runtime if needed. | `Object → String` may succeed or throw `ClassCastException`. |
| Return value → `void` | Discard return value. | A function returning `long` can be called as a statement. |
| `void` → reference return | Produce `null` result. | A `void` function when caller asks for `Object`. |
| `void` → primitive return | Produce default primitive (zero) value. | Caller asking for `int` receives `0`. |

**There is no implicit primitive narrowing in `asType`.** For example `int → byte`, `long → int`, `double → float` are rejected even when the value fits in range.

For primitive to reference, do not assume "widen primitive then box." For example, `int → Long` is not resolved by `asType` as `int → long → Long`; if you need a `Long`, create the right wrapper before calling or convert explicitly in the caller.

For reference to primitive, whether an adapter can be built depends on *whether a compatible wrapper exists*, not on the value of a concrete object at adapter-creation time. A call may construct an adapter cleanly and still fail when the runtime object is incompatible.

## 8. Primitive Widening: Supported, Yet Never Automatic Narrowing

Suppose:

```java
public static long doubleIt(long value) {
    return value * 2;
}
```

Create handle:

```java
MethodHandle twice = MethodHandles.lookup().findStatic(
    MathOps.class,
    "doubleIt",
    MethodType.methodType(long.class, long.class)
);
```

Invocations:

```java
long a = (long) twice.invoke(4);        // int -> long, OK.
long b = (long) twice.invoke((short) 4); // short -> long, OK.
long c = (long) twice.invoke(4L);       // exact match.
```

If a handle accepts `byte`:

```java
public static int acceptByte(byte value) {
    return value;
}
```

then:

```java
MethodHandle bytes = MethodHandles.lookup().findStatic(
    MathOps.class,
    "acceptByte",
    MethodType.methodType(int.class, byte.class)
);

int fail = (int) bytes.invoke(7);
// WrongMethodTypeException: call site int, target byte.
```

The fact that `7` fits within `byte` range does not change the rule. The integer literal in that expression has type `int`; assignment-context constant narrowing does not apply.

To pass validly:

```java
int ok = (int) bytes.invoke((byte) 7);
// Or:
byte input = 7;
int alsoOk = (int) bytes.invokeExact(input);
```

If the input is an unknown `int`, range-check it and cast explicitly:

```java
static byte checkedByte(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        throw new IllegalArgumentException("Out of byte range");
    }
    return (byte) value;
}
```

`MethodHandles.explicitCastArguments` is another adapter with broader casting rules, including primitive narrowing conversions; **do not equate** it with `asType`. For business-meaningful inputs, validate ranges and rounding rules before narrowing.

## 9. Boxing and Unboxing: Static Type vs. Runtime Object

### 9.1. Primitive to reference

A handle with a `Number` parameter can accept an `int` via `invoke`:

```java
public static String describe(Number number) {
    return number.getClass().getSimpleName();
}
```

```java
MethodHandle describe = MethodHandles.lookup().findStatic(
    MathOps.class,
    "describe",
    MethodType.methodType(String.class, Number.class)
);

String result = (String) describe.invoke(5);
// "Integer": int is boxed to Integer, then widened to Number.
```

Changing the target parameter to `Long` behaves differently: an `int` argument is not automatically widened to `long` and boxed to `Long` by `asType`.

### 9.2. Reference to primitive

Consider `doubleIt`'s `(long)long` handle:

```java
Object boxedInt = Integer.valueOf(5);
long ok = (long) twice.invoke(boxedInt);
// Object holds Integer -> unbox int -> widen long -> 10.
```

Even though the expression's static type is `Object`, the adapter succeeds because at runtime it holds a compatible wrapper.

If the actual object is incompatible:

```java
Object bad = "5";
long result = (long) twice.invoke(bad);
// ClassCastException: cannot unbox String to primitive long.
```

If the object is null:

```java
Object missing = null;
long result = (long) twice.invoke(missing);
// NullPointerException when unboxing.
```

These failures differ from `WrongMethodTypeException`: signature `(Object)long` **can** adapt to `(long)long`, yet the concrete runtime value fails conversion.

### 9.3. Wrapper reference types do not allow arbitrary primitive widening

A subtle case:

```java
Long boxedLong = Long.valueOf(5);
int result = (int) bytes.invoke(boxedLong);
```

`bytes` expects `byte`. Converting from reference `Long` to primitive `byte` has no valid unbox-then-widen path. Therefore no adapter can be formed, and the call throws `WrongMethodTypeException`.

If the static type is `Object`, `asType` allows for the possibility that the object holds a `Byte`, yet with a runtime `Long`, conversion throws `ClassCastException`.

## 10. Reference Casts: A Valid Adapter Does Not Guarantee Valid Data

Consider virtual method `String.substring(int)`:

```java
MethodHandle substring = MethodHandles.lookup().findVirtual(
    String.class,
    "substring",
    MethodType.methodType(String.class, int.class)
);
// (String,int)String
```

Invoke with a receiver of static type `Object`:

```java
Object validReceiver = "MethodHandle";
String result = (String) substring.invoke(validReceiver, 6);
// "Handle"
```

The call site needs type `(Object,int)String`. Under `asType`, reference `Object` can be cast to `String` if the actual object has the right type.

However:

```java
Object invalidReceiver = new StringBuilder("MethodHandle");
String result = (String) substring.invoke(invalidReceiver, 6);
// ClassCastException when casting receiver to String.
```

The specification allows building an adapter between any two reference types even if they share no direct inheritance relationship, because a `null` value can theoretically cast to any reference type. **Reference casts are still checked against actual values at invocation time.**

If a reference casts to `null` and the target is an instance method, calling the method on null produces `NullPointerException` from dispatch; do not confuse it with a call-site signature mismatch.

## 11. Return Value Adaptation: Boxing, Unboxing, Discarding, and void

Suppose the target returns `long`:

```java
public static long constant() {
    return 42L;
}
```

Handle has type `()long`:

```java
MethodHandle constant = MethodHandles.lookup().findStatic(
    MathOps.class,
    "constant",
    MethodType.methodType(long.class)
);
```

### 11.1. Keeping the return type unchanged

```java
long value = (long) constant.invokeExact(); // 42.
```

### 11.2. Boxing the result to a reference

```java
Object boxed = (Object) constant.invoke();
// Long(42), then viewed as Object.
```

The conversion here is **target long → boxed Long → Object**, not the caller casting an `Object` returned from generic reflection.

### 11.3. Discarding the return value

```java
constant.invoke(); // statement call site has return type void.
```

The target still executes, yet the `long` result is discarded via adaptation.

### 11.4. No automatic return narrowing

```java
int fail = (int) constant.invoke();
// WrongMethodTypeException: target returns long, caller requests int.
```

Because `long → int` is primitive narrowing, `asType` forbids it.

Explicit approach when range checking is needed:

```java
long result = (long) constant.invokeExact();
int value = Math.toIntExact(result);
```

### 11.5. Target is void, yet caller requests a result

With:

```java
public static void mark(long value) {
    System.out.println("mark: " + value);
}
```

The handle has type `(long)void`. The following calls are meaningful:

```java
markHandle.invoke(5L);                       // void -> void.
Object marker = (Object) markHandle.invoke(5L); // null.
int zero = (int) markHandle.invoke(5L);          // 0.
```

The `asType` specification defines that when the target returns `void`, the adapter supplies `null` for reference return types or the zero value for primitive return types requested by the caller.

This is behavior of the MethodHandle adapter; it does **not** mean the target method actually returns `0` or `null` in Java source.

## 12. When Does WrongMethodTypeException Occur?

`WrongMethodTypeException` reflects that the handle's and call site's type descriptors do not match, or that an `asType` adapter cannot be built.

Typical scenarios:

| Scenario | Example | Outcome |
| --- | --- | --- |
| `invokeExact` with wrong parameter type | Target takes `long`, caller passes `int`. | `WrongMethodTypeException`. |
| `invokeExact` with wrong return type | Target returns `long`, caller asks for `Object`. | `WrongMethodTypeException`. |
| `invoke` requires primitive narrowing | `int → byte`. | `WrongMethodTypeException`. |
| `invoke` requires return narrowing | `long → int`. | `WrongMethodTypeException`. |
| `invoke` has wrong argument count for fixed-arity target | Target takes two arguments, caller passes one. | `WrongMethodTypeException`. |
| `asType` requests different arity on fixed-arity target | `(long,long)long → (int)long`. | `WrongMethodTypeException`. |
| `asType` requests impossible reference-to-primitive | `Long → byte`. | `WrongMethodTypeException`. |

Exact exception messages may vary by JDK; rely on the **exception class** and `MethodType`, not on error message text.

## 13. Distinguishing WrongMethodTypeException, ClassCastException, and NullPointerException

These are three distinct failure classes:

| Error Class | Interpretation | Example |
| --- | --- | --- |
| `WrongMethodTypeException` | Cannot match/adapt **static signatures**. | Caller `int`, target `byte`. |
| `ClassCastException` | Adapter is structurally valid, yet **actual object** cannot cast/unbox. | Static caller `Object` holding `StringBuilder`, target needs `String`. |
| `NullPointerException` | Attempting to unbox null or invoke instance target with null receiver. | Static caller `Object` holding null, target needs `long`. |

An effective debugging approach:

1. Print `handle.type()` to see the target's actual signature.
2. Note the static types of expressions at the call site.
3. Note the return type requested by the cast on `invoke`.
4. Check parameter count.
5. Evaluate convertibility against the `asType` table.
6. If adaptation is structurally possible, check runtime class and nullness of objects.

Avoid collapsing all errors into a single `catch (Exception)` branch and attributing them to the same cause.

## 14. Wrong Argument Count and the Varargs Collector Exception

For a **fixed-arity handle**, `asType` converts arguments position by position without adding or dropping slots.

Suppose the target is:

```text
(long,long)long
```

then:

```java
long wrong = (long) add.invoke(1L);
// WrongMethodTypeException: target requires two parameters.
```

Similarly:

```java
add.asType(MethodType.methodType(long.class, int.class));
// WrongMethodTypeException: requests arity 1 instead of 2.
```

However, `MethodHandle` has the concept of a **variable-arity collector**. A collector handle can gather trailing arguments into an array, and `invoke`/`asType` have special rules for this mode.

Therefore, when checking arity:

```java
System.out.println(handle.isVarargsCollector());
System.out.println(handle.type().parameterCount());
```

If you need a fixed-arity handle to compare conversions position by position, use:

```java
MethodHandle fixed = handle.asFixedArity();
```

Do not infer that every `invoke` call automatically packs arguments into an array simply because the Javadoc signature `invoke(Object...)` looks like ordinary varargs. Behavior depends on the handle's kind/state, not just syntax.

## 15. Using Explicit asType and invokeExact After Adaptation

If a repeated call path always uses the same descriptor differing from the original target, you can construct the adapter once:

```java
MethodType callerType = MethodType.methodType(
    Object.class,
    int.class,
    int.class
);

MethodHandle adapted = add.asType(callerType);

System.out.println(adapted.type()); // (int,int)Object

Object result = (Object) adapted.invokeExact(4, 5);
System.out.println(result);             // 9
System.out.println(result.getClass());  // class java.lang.Long
```

Flow:

```text
Original handle: (long,long)long
        |
        | asType((int,int)Object)
        v
Adapter handle:  (int,int)Object
        |
        | invokeExact(4, 5)
        v
int -> long, int -> long
        |
        v
target add(long,long) -> long
        |
        v
long -> Long -> Object
```

Advantages of the explicit style:

- The adapter signature is named and easy to verify.
- Once adapted, the `invokeExact` call site has an explicit descriptor.
- The adapter can be cached if the workload repeatedly uses the same type.

There is no guarantee that explicit `asType` is always faster than `invoke`. The JVM can optimize adaptations directly inside `invoke`; if performance matters, measure on your current JDK using JMH without ignoring warmup/JIT effects.

Note: `asType` creates or returns a handle whose `type()` equals `newType`; if the types already match, the API may return the original handle itself. It never mutates the original handle's `type()` in place.

## 16. Failure Case: asType Succeeds Yet invoke Still Fails

Example with a method accepting `String`:

```java
public static String greeting(String name) {
    return "Hello " + name;
}
```

Obtain a `(String)String` handle:

```java
MethodHandle greet = MethodHandles.lookup().findStatic(
    MathOps.class,
    "greeting",
    MethodType.methodType(String.class, String.class)
);
```

Adapter:

```java
MethodHandle objectInput = greet.asType(
    MethodType.methodType(String.class, Object.class)
);
```

This adapter is valid: at runtime, it casts the `Object` argument to `String`.

```java
String ok = (String) objectInput.invokeExact((Object) "Java");
// "Hello Java"
```

However:

```java
Object value = new StringBuilder("Java");
String failed = (String) objectInput.invokeExact(value);
// ClassCastException inside the adapter.
```

Distinction:

- `asType(...)` returns the adapter successfully.
- At execution time, the concrete value determines whether the reference cast succeeds.
- If the cast fails, it throws `ClassCastException`, **not** `WrongMethodTypeException`, because the adapter's descriptor was completely valid.

## 17. Complete Java Example: Checking Results and Errors

Save as `MethodHandleInvokeAsTypeDemo.java`:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class MethodHandleInvokeAsTypeDemo {
    public static final class Targets {
        public static long add(long a, long b) {
            return a + b;
        }

        public static byte acceptByte(byte value) {
            return value;
        }

        public static String greet(String name) {
            return "Hi " + name;
        }

        public static void mark(long value) {
            System.out.println("mark=" + value);
        }

        public static int fail(int value) {
            throw new IllegalStateException("target failure " + value);
        }
    }

    @FunctionalInterface
    interface CheckedCall {
        Object run() throws Throwable;
    }

    static void attempt(String label, CheckedCall call) {
        try {
            Object result = call.run();
            System.out.println(label + " -> " + result);
        } catch (Throwable failure) {
            System.out.println(
                label + " -> " + failure.getClass().getSimpleName()
            );
        }
    }

    public static void main(String[] args) throws Throwable {
        var lookup = MethodHandles.lookup();

        MethodHandle add = lookup.findStatic(
            Targets.class,
            "add",
            MethodType.methodType(long.class, long.class, long.class)
        );

        MethodHandle acceptByte = lookup.findStatic(
            Targets.class,
            "acceptByte",
            MethodType.methodType(byte.class, byte.class)
        );

        MethodHandle greet = lookup.findStatic(
            Targets.class,
            "greet",
            MethodType.methodType(String.class, String.class)
        );

        MethodHandle mark = lookup.findStatic(
            Targets.class,
            "mark",
            MethodType.methodType(void.class, long.class)
        );

        MethodHandle fail = lookup.findStatic(
            Targets.class,
            "fail",
            MethodType.methodType(int.class, int.class)
        );

        System.out.println("target type = " + add.type());

        attempt("exact", () -> (long) add.invokeExact(2L, 3L));

        attempt("int widened", () -> (long) add.invoke(2, 3));

        attempt("return boxed", () -> (Object) add.invoke(2, 3));

        attempt("Object unboxed", () -> {
            Object value = Integer.valueOf(5);
            return (long) add.invoke(value, 2L);
        });

        attempt("narrowing int -> byte", () ->
            (byte) acceptByte.invoke(7));

        attempt("correct byte", () ->
            (byte) acceptByte.invoke((byte) 7));

        attempt("invokeExact wrong args", () ->
            (long) add.invokeExact(2, 3));

        attempt("invokeExact wrong return", () ->
            (Object) add.invokeExact(2L, 3L));

        attempt("wrong arity", () ->
            (long) add.invoke(1L));

        attempt("wrong return narrowing", () ->
            (int) add.invoke(1L, 2L));

        attempt("reference cast failure", () -> {
            Object input = new StringBuilder("Java");
            return (String) greet.invoke(input);
        });

        attempt("unboxing null", () -> {
            Object input = null;
            return (long) add.invoke(input, 2L);
        });

        attempt("void to int", () -> (int) mark.invoke(5));

        attempt("void to Object", () -> (Object) mark.invoke(6L));

        attempt("target exception", () -> (int) fail.invoke(1));

        MethodHandle adapted = add.asType(
            MethodType.methodType(
                Object.class, int.class, int.class
            )
        );

        attempt("adapted invokeExact", () ->
            (Object) adapted.invokeExact(4, 5));

        attempt("explicit asType arity mismatch", () ->
            add.asType(MethodType.methodType(long.class, int.class)));

        // This is deliberately an inexact invocation type mismatch:
        try {
            long ignored = (long) add.invokeExact(2, 3);
            System.out.println(ignored);
        } catch (WrongMethodTypeException ex) {
            System.out.println("Caught WrongMethodTypeException");
        }
    }
}
```

Compile and run on a current JDK:

```sh
javac MethodHandleInvokeAsTypeDemo.java
java MethodHandleInvokeAsTypeDemo
```

Results to observe:

| Label | Expected Output |
| --- | --- |
| `exact` | `5`. |
| `int widened` | `5`. |
| `return boxed` | `5` as a `Long` viewed as `Object`. |
| `Object unboxed` | `7`. |
| `narrowing int -> byte` | `WrongMethodTypeException`. |
| `correct byte` | `7`. |
| `invokeExact wrong args` | `WrongMethodTypeException`. |
| `invokeExact wrong return` | `WrongMethodTypeException`. |
| `wrong arity` | `WrongMethodTypeException`. |
| `wrong return narrowing` | `WrongMethodTypeException`. |
| `reference cast failure` | `ClassCastException`. |
| `unboxing null` | `NullPointerException`. |
| `void to int` | Prints `mark=5`, then result `0`. |
| `void to Object` | Prints `mark=6`, then result `null`. |
| `target exception` | `IllegalStateException` propagated directly. |
| `adapted invokeExact` | `9` as a `Long`. |
| `explicit asType arity mismatch` | `WrongMethodTypeException`. |

The example illustrates outcomes per the API contract; overall output also includes the printed lines from `mark` and the final caught-exception message.

### 17.1. Why is the target exception not wrapped?

In the example, `Targets.fail` throws `IllegalStateException`. The handle invocation propagates that error directly.

This differs from `java.lang.reflect.Method.invoke`, which wraps exceptions from the target method in `InvocationTargetException`. With `MethodHandle.invoke`, the API declares `throws Throwable`, and target exceptions are not automatically converted into `InvocationTargetException`.

## 18. Distinguishing invoke from invokeWithArguments

In addition to `invoke`, there is `invokeWithArguments`:

```java
Object value = add.invokeWithArguments(2, 3);
```

`invokeWithArguments` takes arguments as a list of `Object` and has its own argument-list handling rules; the return value is also represented as `Object`.

Key differences:

| API | How Call Type Is Determined | Purpose |
| --- | --- | --- |
| `invokeExact` | Compile-time call-site descriptor must match completely. | Invoking with exact types. |
| `invoke` | Compile-time descriptor; applies `asType`-equivalent conversions. | Invoking with type-controlled adaptation. |
| `invokeWithArguments` | Object argument list, count determined at runtime. | Flexible calls when data arrives as a collection/array. |

`invokeWithArguments` is not always better simply because it avoids source-code casts; it incurs overhead and has its own varargs/boxing rules. For hot paths with clear signatures, prefer APIs expressing the full type contract and measure before optimizing.

## 19. Comparison with Core Reflection and JEP 416

Java has two API branches that are often conflated:

| Criterion | `MethodHandle.invoke` | `Method.invoke` |
| --- | --- | --- |
| Runtime signature | `MethodType`, including return type. | `Method` chosen by formal declaration. |
| Argument passing | Signature-polymorphic call site. | `Object...` array. |
| Conversions | Per `asType` contract. | Reflection invocation conversions per reflection API. |
| Call-site return type | Can request `long`, `Object`, `void` via descriptor. | `Method.invoke` returns `Object`; primitives are boxed. |
| Unadaptable signature error | `WrongMethodTypeException`. | Typically `IllegalArgumentException` if arg count/types wrong. |
| Exception thrown by target | Target `Throwable` propagates out. | Wrapped in `InvocationTargetException`. |
| Access checks | When creating handle via `Lookup`. | Per reflection rules at call time. |

JEP 416 from Java 18 uses method handles as the implementation foundation for Core Reflection, yet that does not mean `Method.invoke` and `MethodHandle.invoke` share an interface or exception set. Both public APIs retain their own contracts.

## 20. Practical Error Diagnostics

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| `invokeExact` fails despite right number | Static type `int` differs from `long`. | Print `handle.type()`, use `2L` literal or `long` variable. |
| `invokeExact` fails when assigning result to `Object` | Call site requests `Object` while target returns `long`. | Call with `(long)` cast then let Java box outside, or use `invoke`. |
| `invoke` fails with `7` for `byte` | Requires narrowing `int → byte`. | Range-check and explicitly cast to `byte`. |
| `invoke` fails when caller requests `int` from `long` target | Return narrowing is disallowed. | Receive `long`, then use `Math.toIntExact` if appropriate. |
| `ClassCastException` even though `asType` succeeded | Adapter permits reference cast, yet runtime object has wrong class. | Print `arg.getClass()` and check expected type. |
| `NullPointerException` when passing `Object` | Runtime object is null while target needs primitive or instance receiver. | Check for null before calling. |
| `WrongMethodTypeException` when passing too few args | Fixed-arity handle does not alter parameter count. | Check `type().parameterCount()`, `isVarargsCollector()`. |
| `void` result becomes `0` or `null` | `asType` return adaptation. | Check target `type().returnType()` and caller type. |
| Target exception has no `InvocationTargetException` | This is MethodHandle, not Core Reflection. | Catch target's actual exception class, or handle `Throwable` per contract. |
| New adapter builds yet errors still occur | Cast/unboxing can only inspect objects at runtime. | Distinguish ability to create adapter from ability to convert runtime values. |
| Lookup error before invoke | Method not found, wrong MethodType, or missing permission. | Check `Lookup.findStatic/findVirtual` and class access. |
| Wanting to invoke a different overload by name | `asType` does not perform overload resolution. | Select the right handle at lookup time; adapt afterward. |

## 21. Safe Implementation Rules

1. **Check `handle.type()` first.** Do not guess types from method source alone.
2. **Write return casts intentionally.** Avoid letting the call site silently become `Object` or `void`.
3. **Use `invokeExact` for strict type checking.** Do not expect it to widen or box.
4. **Use `invoke` for `asType`-equivalent conversion.** Only conversions allowed by the specification will succeed.
5. **Do not expect automatic primitive narrowing.** Range-check and cast explicitly; if using `explicitCastArguments`, understand its distinct semantics.
6. **Separate descriptor errors from runtime object errors.** `WrongMethodTypeException` differs from `ClassCastException`/`NullPointerException`.
7. **Distinguish a virtual handle's receiver from a static handle.** `findVirtual` prepends the receiver as the first parameter.
8. **For varargs collectors, check `isVarargsCollector()`.** Use `asFixedArity()` when checking fixed-position conversions.
9. **Never treat adapters as a way to bypass access privileges.** `Lookup` must already have permission to create the handle.
10. **Do not ignore target exceptions.** MethodHandle does not wrap them in `InvocationTargetException`.
11. **Optimize only after measuring.** When adapting a fixed type repeatedly, you can cache the adapter, yet performance gains must be measured on real workloads.

## 22. Self-Check Exercises

1. Create a handle for `long add(long,long)`, print `type()`, and explain its arity.
2. Compare `(long) add.invokeExact(2L,3L)` with `(long) add.invoke(2,3)`.
3. Call `(Object) add.invoke(2L,3L)` and inspect the runtime class of the result.
4. Try `(Object) add.invokeExact(2L,3L)`; explain why the return descriptor makes the call fail.
5. Call a `byte`-accepting handle with literal `7`; distinguish primitive narrowing from integer constant assignment.
6. Create an `Object` holding an `Integer` and invoke a `long`-accepting handle; explain the unbox/widen steps.
7. Replace the `Object`'s value with `String` and with `null`; compare `ClassCastException` and `NullPointerException`.
8. Invoke a virtual handle for `String.substring` with valid and invalid statically typed `Object` receivers.
9. Use `asType` to create a `(int,int)Object` adapter from `(long,long)long`, then call `invokeExact`.
10. Try an `asType` with the wrong parameter count and an `asType` requiring return narrowing.
11. Create a handle to a `void`-returning method and request `Object` and `int` return types at two call sites. Explain the `null` and `0` results.
12. Write a target method that throws `IllegalStateException`. Verify MethodHandle propagates the exception without `InvocationTargetException`.
13. Use `isVarargsCollector()` and `asFixedArity()` to distinguish fixed-arity from variable-arity handles.
14. Compare `invoke` with `invokeWithArguments` when receiving data from a collection.
15. Build a table of succeeding and failing cases on the current JDK, recording `handle.type()`, call-site descriptor, and exception.

**Completion criterion:** You accurately describe the `invoke → asType-equivalent adaptation → invokeExact` flow, understand both argument and return conversions, predict `WrongMethodTypeException` when descriptors cannot adapt, distinguish runtime conversion failures, and can self-verify examples on modern JDKs.

## 23. References

- [Oracle Java SE 27 — MethodHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html): complete specification for `invoke`, `invokeExact`, `asType`, signature polymorphism, argument/return conversions, and exceptions.
- [Oracle Java SE 27 — MethodType API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodType.html): description of `MethodType`, arity, parameter list, and return type.
- [Oracle Java SE 27 — WrongMethodTypeException](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): error when call-site signature mismatches handle or adapter cannot be constructed.
- [Oracle Java SE 27 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): looking up static/virtual handles and access checks at handle creation.
- [Oracle Java SE 27 — MethodHandles API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html): combinators, including `explicitCastArguments` for comparison with `asType`.
- [Oracle Java SE 27 — JLS 5.3 Method Invocation Contexts](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-5.html#jls-5.3): primitive widening, boxing, unboxing, and method invocation conversions in the Java language.
- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Java 18 context regarding Core Reflection implementation, which does not replace the MethodHandle API contract.
