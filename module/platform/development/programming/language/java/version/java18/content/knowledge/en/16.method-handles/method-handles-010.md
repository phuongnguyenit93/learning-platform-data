# Primitives, Wrappers, and Object: Recognizing Differences Despite Identical-Looking Values

> **Scope:** This lesson belongs to the **MethodHandle** chapter of the `JAVA_VERSION_JAVA18` module. Java 18 (JEP 416) changed how core reflection is implemented using method handles, yet this lesson uses public `java.lang.invoke.MethodHandle`, `MethodType`, and `MethodHandles` APIs that remain valid on modern JDKs. The goal is to accurately read **primitive**, **wrapper**, and **`Object`** types in handle signatures, distinguish `invokeExact` from `invoke`/`asType`, and diagnose errors when runtime data looks alike yet call-site types are incompatible. No internal APIs, workarounds, or legacy techniques are used.

## 1. The Same Value 42 Does Not Mean the Same Type

These three Java snippets can all print `42`:

~~~java
int raw = 42;
Integer boxed = Integer.valueOf(42);
Object erased = Integer.valueOf(42);

System.out.println(raw);    // 42
System.out.println(boxed);  // 42
System.out.println(erased); // 42
~~~

Yet they have different **compile-time types**:

| Variable | Static Type | Runtime Value | Key Difference |
|---|---|---|---|
| `raw` | `int` | Primitive 42 | Not an object; cannot hold `null`. |
| `boxed` | `Integer` | Wrapper holding 42 | A reference; may be `null`. |
| `erased` | `Object` | Actually references `Integer(42)` | Static type does not guarantee the object is an `Integer`. |

Assignments may rely on Java's automatic boxing/unboxing or reference widening, yet **`MethodHandle.invokeExact` never applies those conversions to fix a call-site signature**.

~~~text
Displayed value:           42            42                42
Compile-time type:         int           Integer           Object
Corresponding MethodType:  (int)int      (Integer)Integer   (Object)Object
                                 \          |                /
                                Equal data values do not mean
                                equal JVM signatures.
~~~

Always separate three things: the **value**, the **static type of the expression at the call site**, and the **`MethodType` of the target handle**.

## 2. MethodType Is the Contract of MethodHandle

Every `MethodHandle` has a `MethodType` specifying its **return type** and **ordered list of parameter types**.

~~~java
import java.lang.invoke.MethodType;

MethodType primitive =
        MethodType.methodType(int.class, int.class);
MethodType wrapper =
        MethodType.methodType(Integer.class, Integer.class);
MethodType generic =
        MethodType.methodType(Object.class, Object.class);
~~~

The **first** argument of `MethodType.methodType` is the **return type**, followed by **parameter types**. The three descriptors above are represented respectively as:

~~~text
(int)int
(Integer)Integer
(Object)Object
~~~

Comparison table:

| `MethodType` | Parameter | Return Type | Has Primitive? |
|---|---|---|---|
| `(int)int` | `int` | `int` | Yes |
| `(Integer)Integer` | `Integer` | `Integer` | No |
| `(Object)Object` | `Object` | `Object` | No |
| `(int)Object` | `int` | `Object` | Yes |

`MethodType.equals` compares both the return type and **every parameter type**, not data values.

~~~java
System.out.println(primitive.equals(wrapper)); // false
System.out.println(wrapper.equals(generic));   // false
System.out.println(primitive.equals(generic)); // false
~~~

**Note:** The return type is also part of the descriptor. `(int)int` and `(int)Object` are **different** even though both accept an `int`.

### wrap(), unwrap(), and generic() Only Create New MethodType Objects

`MethodType` provides helper methods:

~~~java
MethodType p = MethodType.methodType(int.class, int.class);

System.out.println(p.wrap());     // (Integer)Integer
System.out.println(p.generic());  // (Object)Object
System.out.println(p.wrap().unwrap().equals(p)); // true
~~~

- `wrap()` replaces primitives with their corresponding wrappers.
- `unwrap()` converts wrappers back to primitives.
- `generic()` replaces parameter and return types with `Object`.
- These operations **only construct/transform `MethodType` objects**; they do not modify any existing handle.

To give a handle a different type, use an adapter like `asType(...)` while adhering to the API's conversion rules.

## 3. Creating Three Corresponding Handles via MethodHandles.identity

`MethodHandles.identity(type)` creates a handle taking one argument of `type` and returning that same value.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;

MethodHandle primitive = MethodHandles.identity(int.class);
MethodHandle wrapper = MethodHandles.identity(Integer.class);
MethodHandle generic = MethodHandles.identity(Object.class);

System.out.println(primitive.type()); // (int)int
System.out.println(wrapper.type());   // (Integer)Integer
System.out.println(generic.type());   // (Object)Object
~~~

`identity(int.class)` is not "identical" to `identity(Integer.class)` at the MethodHandle level. Both can return a value printing `42`, yet one handle carries primitive `int` while the other carries reference `Integer`.

In real applications, similar signatures come from `MethodHandles.Lookup.findStatic`, `findVirtual`, or `unreflect`. Because `identity` does not depend on application methods, it is ideal for isolating and verifying type conversion behavior.

## 4. invokeExact: The Call-Site Signature Must Match Completely

Per the Javadoc, `invokeExact` is a **signature-polymorphic** method. The JVM matches the descriptor compiled at the call site against `MethodHandle.type()`:

- Parameter types and count must match.
- **Return type** must also match.
- There is no automatic boxing, unboxing, or reference casting to fix a mismatched descriptor.
- Any descriptor mismatch throws `WrongMethodTypeException` before the target behavior runs.

**Valid** calls:

~~~java
MethodHandle p = MethodHandles.identity(int.class);
MethodHandle w = MethodHandles.identity(Integer.class);
MethodHandle o = MethodHandles.identity(Object.class);

int n = (int) p.invokeExact(42);

Integer boxed = (Integer)
        w.invokeExact(Integer.valueOf(42));

Object ref = (Object)
        o.invokeExact((Object) Integer.valueOf(42));
~~~

On the third line, the runtime object may be an `Integer`, yet the call statically casts it to `Object` to match `(Object)Object`.

**Mismatched** calls:

~~~java
// Handle (int)int; call site is (Integer)Integer:
Integer wrongArg = (Integer)
        p.invokeExact(Integer.valueOf(42));

// Handle (int)int; call site is (int)Object:
Object wrongReturn = (Object)
        p.invokeExact(42);

// Runtime value is Integer, but variable has static type Object.
// Handle expects int, call site is (Object)int:
Object value = Integer.valueOf(42);
int wrongStaticType = (int) p.invokeExact(value);
~~~

All three cases produce `WrongMethodTypeException`. This is a **signature** error, not because the number `42` is mathematically invalid.

### Return Type Depends on the Call Context

Because `invokeExact` is signature-polymorphic, the type on the **left side**, a cast directly on the expression, or the usage context affects the descriptor emitted into bytecode by the compiler.

~~~java
// Right: caller expects int.
int answer = (int) p.invokeExact(42);

// Wrong: caller expects Object, target returns int.
Object answerAsObject = (Object) p.invokeExact(42);
~~~

`(Object)` in the failing example does not mean "box the `int` result" under `invokeExact`'s semantics; it makes the call site request return type `Object`, mismatching `(int)int`.

Similarly, discarding the result altogether:

~~~java
p.invokeExact(42); // Call site is treated as returning void; mismatches (int)int.
~~~

**Tip when reading stack traces:** inspect `handle.type()` and the static types on the `invokeExact` line, including the return type. Do not check only the runtime class of the object holding the value.

## 5. invoke: Permits Conversions Like asType When Valid

`MethodHandle.invoke` is also signature-polymorphic, yet more flexible than `invokeExact`. If the call-site descriptor differs from `handle.type()`, the JVM can adapt it **as if** applying `handle.asType(callSiteType)` and invoking with the exact type.

For example, a `(int)int` handle can be invoked in these ways:

~~~java
MethodHandle primitive = MethodHandles.identity(int.class);

// (int)int: direct match.
int direct = (int) primitive.invoke(42);

// (Integer)Integer: unboxes argument, boxes return value.
Integer boxed = (Integer)
        primitive.invoke(Integer.valueOf(42));

// (Object)Object: casts/unboxes input object;
// boxes output int to Integer then views as Object.
Object generic = (Object)
        primitive.invoke((Object) Integer.valueOf(42));
~~~

All three can produce `42`, yet their conversion paths differ.

| `invoke` Call Site | Original Handle | Required Conversions |
|---|---|---|
| `(int)int` | `(int)int` | No adapter needed. |
| `(Integer)Integer` | `(int)int` | `Integer → int` (unbox); `int → Integer` (box). |
| `(Object)Object` with runtime `Integer` | `(int)int` | `Object → int` (cast/unbox); `int → Integer → Object`. |

Adaptation capability **does not mean accepting arbitrary values**:

~~~java
Object wrong = (Object) "42";

// Does not automatically parse "42" into int:
Object failed = (Object) primitive.invoke(wrong);
~~~

In this example, static type `Object` allows creating the `(Object)Object` adapter, yet the runtime value is a `String`, not an eligible numeric wrapper. Attempting to unbox fails with `ClassCastException`.

With `null`:

~~~java
Object missing = null;
Object failed = (Object) primitive.invoke(missing);
// NullPointerException when adapter attempts to unbox to int.
~~~

If no valid **type-level** conversion exists, `invoke` or `asType` fails with `WrongMethodTypeException`. If an adapter can be built yet the **runtime value** is unusable, the error is typically `ClassCastException` or `NullPointerException`.

## 6. asType: Creates a Differently Typed View Without Mutating the Original Handle

You can create an adapter explicitly:

~~~java
MethodHandle primitive = MethodHandles.identity(int.class);

MethodType boxedType =
        MethodType.methodType(Integer.class, Integer.class);

MethodHandle boxedView = primitive.asType(boxedType);

System.out.println(primitive.type()); // (int)int
System.out.println(boxedView.type()); // (Integer)Integer

Integer result = (Integer)
        boxedView.invokeExact(Integer.valueOf(42));
~~~

Here:

1. `primitive` still has type `(int)int` and is unmodified.
2. `boxedView` exposes type `(Integer)Integer`.
3. When calling `boxedView.invokeExact` with `Integer`, the descriptor matches the **adapter**.
4. The adapter unboxes before calling the original handle and boxes on return.

You can also create a generic adapter:

~~~java
MethodType objectType =
        MethodType.methodType(Object.class, Object.class);

MethodHandle objectView = primitive.asType(objectType);

Object result = (Object) objectView.invokeExact(
        (Object) Integer.valueOf(42));
~~~

This adapter accepts a `(Object)Object` call site, yet **does not guarantee all runtime objects are valid**:

| Value Passed to `objectView` | Outcome |
|---|---|
| `Integer.valueOf(42)` | Unboxes to `int`, returns `Integer` as `Object`. |
| A wrapper that can unbox and widen appropriately | May be accepted per `asType` contract. |
| `"42"` | `ClassCastException`, since `String` is not a wrapper unboxable to `int`. |
| `null` | `NullPointerException` when unboxing to `int`. |

### asType Does Not Allow All Numeric Conversions

`asType` obeys valid primitive widening and boxing/unboxing conversions; it does **not** perform arbitrary narrowing or string parsing.

~~~java
MethodHandle primitive = MethodHandles.identity(int.class);

// Adapter needs to take long and convert long -> int: narrowing,
// not permitted automatically by asType.
primitive.asType(MethodType.methodType(int.class, long.class));
// WrongMethodTypeException.
~~~

If you truly need explicit conversions with different semantics, see `MethodHandles.explicitCastArguments` or construct a dedicated adapter that handles data conversion explicitly, with overflow/narrowing tests. Never assume hazardous type conversions are free or lossless.

## 7. A Complete Java 18+ Verification Program

Save `PrimitiveWrapperObjectDemo.java`. The example **needs no external libraries, DNS, or preview features**; types and values are chosen to isolate each rule.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class PrimitiveWrapperObjectDemo {

    @FunctionalInterface
    private interface ThrowingAction {
        void run() throws Throwable;
    }

    private static void expect(
            String label,
            Class<? extends Throwable> expected,
            ThrowingAction action) throws Throwable {
        try {
            action.run();
            throw new AssertionError(
                    "Expected " + expected.getSimpleName()
                    + " for " + label);
        } catch (Throwable failure) {
            if (!expected.isInstance(failure)) {
                throw new AssertionError(
                        "Unexpected error for " + label, failure);
            }
            System.out.println(label + ": "
                    + failure.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle p = MethodHandles.identity(int.class);
        MethodHandle w = MethodHandles.identity(Integer.class);
        MethodHandle o = MethodHandles.identity(Object.class);

        System.out.println("TYPES: " + p.type()
                + " | " + w.type() + " | " + o.type());

        MethodType pType = MethodType.methodType(int.class, int.class);
        MethodType wType =
                MethodType.methodType(Integer.class, Integer.class);
        MethodType oType =
                MethodType.methodType(Object.class, Object.class);

        if (!p.type().equals(pType)
                || !w.type().equals(wType)
                || !o.type().equals(oType)
                || pType.equals(wType)
                || wType.equals(oType)) {
            throw new AssertionError("MethodType contract mismatch");
        }

        // invokeExact: must match both parameter and return.
        int exactInt = (int) p.invokeExact(42);
        Integer exactWrapper =
                (Integer) w.invokeExact(Integer.valueOf(42));
        Object exactObject =
                (Object) o.invokeExact((Object) Integer.valueOf(42));

        System.out.println("EXACT_INT=" + exactInt);
        System.out.println("EXACT_INTEGER=" + exactWrapper);
        System.out.println("EXACT_OBJECT=" + exactObject);

        // Wrapper can be null since it is not primitive.
        Integer nullable = (Integer) w.invokeExact((Integer) null);
        System.out.println("EXACT_NULL_WRAPPER=" + nullable);

        // invoke: adapts when valid boxing/unboxing exists.
        Integer inexactWrapper =
                (Integer) p.invoke(Integer.valueOf(42));
        Object inexactObject =
                (Object) p.invoke((Object) Integer.valueOf(42));

        System.out.println("INVOKE_INTEGER=" + inexactWrapper);
        System.out.println("INVOKE_OBJECT=" + inexactObject);

        // Explicit adapter: original handle keeps type (int)int.
        MethodHandle boxedView = p.asType(wType);
        MethodHandle objectView = p.asType(oType);

        Integer fromBoxedAdapter =
                (Integer) boxedView.invokeExact(Integer.valueOf(42));
        Object fromObjectAdapter =
                (Object) objectView.invokeExact((Object) Integer.valueOf(42));

        System.out.println("ADAPTED_INTEGER=" + fromBoxedAdapter);
        System.out.println("ADAPTED_OBJECT=" + fromObjectAdapter);

        // invokeWithArguments takes Object and boxes primitive return.
        Object viaArguments = p.invokeWithArguments(Integer.valueOf(42));
        System.out.println("WITH_ARGUMENTS=" + viaArguments);

        // Wrong argument descriptor: (Integer)Integer != (int)int.
        expect("WRONG_EXACT_ARGUMENT",
                WrongMethodTypeException.class,
                () -> {
                    Integer unused =
                            (Integer) p.invokeExact(Integer.valueOf(42));
                });

        // Wrong return descriptor: (int)Object != (int)int.
        expect("WRONG_EXACT_RETURN",
                WrongMethodTypeException.class,
                () -> {
                    Object unused = (Object) p.invokeExact(42);
                });

        // Static type Object differs from int, even though runtime is Integer.
        expect("WRONG_STATIC_TYPE",
                WrongMethodTypeException.class,
                () -> {
                    Object value = Integer.valueOf(42);
                    int unused = (int) p.invokeExact(value);
                });

        // Adapter exists, yet runtime object cannot unbox.
        expect("RUNTIME_WRONG_WRAPPER",
                ClassCastException.class,
                () -> {
                    Object unused =
                            (Object) objectView.invokeExact((Object) "42");
                });

        // Adapter exists, yet unboxing null -> NPE.
        expect("RUNTIME_NULL_UNBOX",
                NullPointerException.class,
                () -> {
                    Object unused =
                            (Object) objectView.invokeExact((Object) null);
                });

        // asType does not perform primitive narrowing long -> int.
        expect("NARROWING_NOT_ALLOWED",
                WrongMethodTypeException.class,
                () -> {
                    p.asType(MethodType.methodType(int.class, long.class));
                });
    }
}
~~~

Compile and run with JDK 18+:

~~~shell
javac PrimitiveWrapperObjectDemo.java
java PrimitiveWrapperObjectDemo
~~~

Expected output:

~~~text
TYPES: (int)int | (Integer)Integer | (Object)Object
EXACT_INT=42
EXACT_INTEGER=42
EXACT_OBJECT=42
EXACT_NULL_WRAPPER=null
INVOKE_INTEGER=42
INVOKE_OBJECT=42
ADAPTED_INTEGER=42
ADAPTED_OBJECT=42
WITH_ARGUMENTS=42
WRONG_EXACT_ARGUMENT: WrongMethodTypeException
WRONG_EXACT_RETURN: WrongMethodTypeException
WRONG_STATIC_TYPE: WrongMethodTypeException
RUNTIME_WRONG_WRAPPER: ClassCastException
RUNTIME_NULL_UNBOX: NullPointerException
NARROWING_NOT_ALLOWED: WrongMethodTypeException
~~~

**Significance of the example:** each line involves the number `42`, yet `MethodHandle.type()` and the call-site types govern which invocations are accepted. The failure cases separate **descriptor** errors from **runtime value** errors.

In the `expect` helper, `catch (Throwable)` is used purely for **verification** to observe the exact error from `MethodHandle`. Application code should catch expected exceptions under a specific policy rather than catching `Throwable` broadly and ignoring JVM `Error`s.

## 8. Identifying Errors by Stage Instead of Looking at Values

| Observation | Failure Layer | What to Inspect |
|---|---|---|
| `WrongMethodTypeException` on `invokeExact` | Call-site descriptor does not match `handle.type()`. | Static types of arguments **and return**; parameter count and order. |
| `WrongMethodTypeException` on `invoke`/`asType` | Cannot construct a valid type-level adapter. | Source/target type pair; is an unsupported narrowing conversion required? |
| `ClassCastException` converting from `Object` | Adapter was constructed, yet runtime object cannot cast/unbox. | What is the actual object type? `String` is not `Integer`. |
| `NullPointerException` when unboxing | Reference argument is `null` while target needs primitive. | Nullable data boundary; validate before calling. |
| Result is `Integer` even though handle returns `int` | Invocation mode or adapter boxed the return value. | `invoke`, `asType`, `invokeWithArguments`. |
| `(Object)Object` handle accepts `Integer` normally | `Object` is a reference supertype; target returns the reference itself. | Do not confuse accepting an object with performing `int` arithmetic. |

A practical debugging tip:

~~~java
System.out.println("Target type: " + handle.type());
System.out.println("Argument runtime class: "
        + (arg == null ? "null" : arg.getClass().getName()));
~~~

To know the **call-site static type**, inspect the source code and casts on the `invokeExact`/`invoke` expression, or bytecode descriptors for deeper investigation. `arg.getClass()` tells you only the runtime type; it does not override the compile-time type written into the call site by the compiler.

## 9. Boxing, Null, and Data from Collections/JSON

In real applications, data from a `Map<String, Object>`, collection, or JSON parser often enters an API as `Object`:

~~~java
Object input = payload.get("quantity"); // Could be Integer, Long, String, null...
~~~

If the target handle requires `int`, establish a **data normalization boundary**:

~~~java
static int requireInt(Object value) {
    if (!(value instanceof Integer number)) {
        throw new IllegalArgumentException(
                "quantity must be an Integer");
    }
    return number.intValue();
}

// Target type (int)int, exact call.
int quantity = requireInt(input);
int normalized = (int) intHandle.invokeExact(quantity);
~~~

This is a sound choice when the application contract strictly expects **an `Integer`**. If other `Number` types should be accepted, explicitly define conversion, overflow/narrowing, and rounding rules. Do not depend on `asType` to parse strings, validate ranges, or coerce whatever types a JSON parser emits.

With a `(Integer)Integer` handle, `null` can pass through or be handled by the target method depending on its contract. With a `(int)int` handle, `null` must be handled **before unboxing**; there is no `null` primitive `int`.

## 10. Do Not Confuse MethodHandle with Reflection's Method.invoke

`java.lang.reflect.Method.invoke` and `MethodHandle.invokeExact/invoke` **do not share the same invocation contract**:

| Characteristic | `Method.invoke` | `MethodHandle.invokeExact` | `MethodHandle.invoke` |
|---|---|---|---|
| Argument types in API | `Object...` | Actual call-site descriptor | Actual call-site descriptor |
| Descriptor matching | Per reflection contract | Must **match `MethodType` strictly** | Can adapt like `asType` |
| Boxing/unboxing | Per reflection invocation rules | **Never fixes mismatches** | Converts when valid |
| Target-thrown errors | Usually wrapped in `InvocationTargetException` | Target `Throwable` propagates unwrapped by reflection | Same as handle, unwrapped |
| Signature mismatch error | May throw `IllegalArgumentException` | `WrongMethodTypeException` | `WrongMethodTypeException` if unadaptable |

JEP 416 reimplemented core reflection with method handles, yet **did not erase public API differences**. Do not infer that `Method.invoke` from Java 18 onward behaves like `invokeExact` simply because the JVM uses method handles internally.

## 11. Common Mistakes

| Mistake | Why It Is Wrong | How to Handle |
|---|---|---|
| "Both print 42 so their types are the same." | `int`, `Integer`, and `Object` have different descriptors. | Print `handle.type()` and inspect static types. |
| Calling `invokeExact` with an `Object` variable for an `int` target. | Call site is `(Object)...`, mismatching `(int)...`. | Normalize and cast beforehand, or use an adapter. |
| Checking only parameter types. | Return type is also part of `MethodType`. | Check the cast/usage context of the return value too. |
| Assuming `(Object) p.invokeExact(42)` boxes the result. | Call site requests `Object`, yet handle returns `int`. | Use `invoke` or `asType` when boxing is needed. |
| Using `asType` to parse `"42"`. | Adapters do not parse strings. | Parse/validate data in the application layer. |
| Assuming a generic adapter accepts any object. | Runtime unboxing can fail. | Validate `getClass()` and null. |
| Assuming wrapper `Integer` cannot be null. | Wrappers are reference types. | Check for null before converting to primitive. |
| Mistaking `wrap()` as mutating the handle. | `MethodType.wrap()` only returns another `MethodType`. | Create an adapter via `handle.asType(...)`. |
| Treating every mismatch as `WrongMethodTypeException`. | An adapter can succeed at creation, then throw CCE/NPE at runtime. | Distinguish type adaptation from value conversion. |
| Expecting `asType` to do primitive narrowing. | `asType` forbids arbitrary narrowing conversions. | Perform explicit conversion with range tests. |

## 12. Verification Checklist on Your Target JDK

- [ ] Print `handle.type()` for every target.
- [ ] Verify `MethodType.methodType`: return type **comes before** parameter types.
- [ ] Test `invokeExact` with `int`, `Integer`, and `Object` matching exact descriptors.
- [ ] Create cases that mismatch only **argument type** and only **return type**.
- [ ] Test `invoke` to observe boxing/unboxing when `asType` is valid.
- [ ] Create `asType((Integer)Integer)` and `asType((Object)Object)` from a `(int)int` handle.
- [ ] Test `Object` holding `Integer`, `String`, and `null`.
- [ ] Distinguish `WrongMethodTypeException`, `ClassCastException`, and `NullPointerException`.
- [ ] Test `invokeWithArguments` to observe primitive return boxing.
- [ ] Do not judge correctness by printed `42`; verify both types and exceptions.
- [ ] Record JDK/version in reports when comparing behavior or performance.

## 13. Self-Assessment Questions

1. How are `int raw = 42`, `Integer boxed = 42`, and `Object value = 42` alike, and how do they differ?
2. Why does `MethodType.methodType(int.class, int.class)` not equal `MethodType.methodType(Integer.class, Integer.class)`?
3. Given a `(int)int` handle, why does `Integer result = (Integer) handle.invokeExact(Integer.valueOf(42))` throw `WrongMethodTypeException`?
4. Why is the return type of an `invokeExact` expression just as important as the parameter types?
5. How can `invoke` accept an `Integer` for a handle expecting `int`?
6. If a handle has been adapted with `asType((Object)Object)`, why can passing `"42"` still throw `ClassCastException`?
7. Why is `null` valid for a `(Integer)Integer` handle, yet fails when an adapter must unbox it to `int`?
8. Does `MethodType.wrap()` automatically change a `(int)int` handle into `(Integer)Integer`?
9. How does `invokeWithArguments` return a primitive result?
10. Why should you not infer the contract of `Method.invoke` from JEP 416's internal implementation?

**Takeaway:** A `MethodHandle` is invoked by **descriptor**, not by "values that look alike." `invokeExact` enforces an exact `MethodType` match (including return type); `invoke` can adapt like `asType`; adapters convert only within permitted rules and can still fail when runtime objects are incompatible. `int`, `Integer`, and `Object` are three distinct types even when all represent or hold the value 42.

## Official References

- [Java SE 26: `MethodHandle` – `invokeExact`, `invoke`, `invokeWithArguments`, `asType`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [Java SE 26: `MethodType` – descriptors, primitive/wrapper, `wrap()`, and `generic()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodType.html).
- [Java SE 26: `MethodHandles` – `identity` and adapters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html).
- [Java SE 26: `WrongMethodTypeException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html).
- [OpenJDK JEP 416 – Reimplement Core Reflection with Method Handles (Java 18)](https://openjdk.org/jeps/416).
