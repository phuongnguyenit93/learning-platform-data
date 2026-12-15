# `invokeExact()`: The Call-Site Signature Must Match `MethodType` Exactly

## 1. Why Is `invokeExact()` Unlike an Ordinary Method Call?

In Java, an ordinary method call is checked by the compiler against a known signature. For instance, calling `twice(21)` on a method taking `int` and returning `int` has its parameter and result types fixed by `twice`'s declaration.

With `java.lang.invoke.MethodHandle`, we have an object representing an invocable dynamic behavior. Every handle carries an immutable type described by `MethodType`, consisting of the **order and types of all parameters, plus the return type**. `invokeExact()` requires the signature at the exact *call site* to **match `handle.type()` completely**.

For example, a handle with type:

```text
(int)int
```

accepts only an `invokeExact` call with **one `int` argument** and an **`int` result**. A call with an `Integer` or `long` argument, or expecting an `Object` result, constitutes a different signature. Java does not perform automatic boxing, unboxing, or widening inside `invokeExact` to bridge that difference.

This rule is a current Java SE contract, not a new feature invented in Java 18. Method Handles were introduced in Java 7; Core Reflection implementation changes since Java 18 did not remove `invokeExact`'s exact-matching rule. In module **JAVA_VERSION_JAVA18** and chapter **MethodHandle**, we verify this still-relevant contract on modern JDKs, avoiding reliance on old implementation details or legacy mechanisms.

### After This Lesson, You Will Be Able To

1. Read a `MethodType` and identify parameter types and return type accurately.
2. Explain the *signature polymorphism* mechanism of `invokeExact`.
3. Place result casts in the right spot to produce a call-site descriptor matching the handle.
4. Diagnose `WrongMethodTypeException` when parameters, receiver, or return type mismatch.
5. Distinguish `invokeExact`, `invoke`, `invokeWithArguments`, and the `asType` adapter.
6. Use `findStatic`, `findVirtual`, and `bindTo` with accurate receiver types.
7. Test handles returning primitives, references, `void`, and exceptions propagated from targets.

## 2. What Does `MethodType` Contain?

`java.lang.invoke.MethodType` represents a signature comprising a return type and an ordered sequence of parameter types:

```java
MethodType t1 = MethodType.methodType(int.class, int.class);
// (int)int

MethodType t2 = MethodType.methodType(
        String.class, String.class, int.class);
// (String,int)String

MethodType t3 = MethodType.methodType(void.class);
// ()void
```

`MethodType.methodType(returnType, parameterTypes...)` places the **return type first** in the factory call, even though `toString()` displays parameters first and the return type at the end.

| `MethodType` | Parameter Count | Parameter Types | Return Type |
| --- | ---: | --- | --- |
| `(int)int` | 1 | `int` | `int` |
| `(String,int)String` | 2 | `String`, `int` | `String` |
| `()void` | 0 | None | `void` |
| `(Greeter,String)String` | 2 | `Greeter`, `String` | `String` |
| `(Integer)Object` | 1 | `Integer` | `Object` |

Metadata inspection example:

```java
MethodType type = MethodType.methodType(int.class, int.class);

System.out.println(type.returnType() == int.class);    // true
System.out.println(type.parameterCount() == 1);        // true
System.out.println(type.parameterType(0) == int.class); // true
System.out.println(type);                              // (int)int
```

`MethodType` is immutable. If you need a different signature, create a new `MethodType` or use factories/transformers such as `changeReturnType` or `changeParameterType`. Reassigning a `MethodType` variable does not alter the `type()` of an existing handle.

When working with handles, keep two things distinct:

- `handle.type()`: the **actual signature of the handle**, fixed when the handle is created or transformed.
- **Call-site descriptor**: the signature the compiler writes into bytecode for that **specific `invokeExact` call**.

`invokeExact` succeeds only if both signatures have the same arity, identical parameter types at each position, and identical return type. Compare `MethodType` instances using `equals`, rather than comparing printed strings.

## 3. Why Is `invokeExact()` Called *Signature-Polymorphic*?

The API shows a declaration like:

```java
public final Object invokeExact(Object... args) throws Throwable
```

Do **not** conclude from that declaration that every Java call gets signature `(Object[])Object`. `invokeExact` is a special *signature-polymorphic* method: the compiler can emit bytecode invoking it with a descriptor derived from the **static types of the argument expressions** and the **result type at the call site**.

The rules for determining the result type are crucial:

- If there is a **direct cast on the invocation expression**, the cast's type becomes the call-site return type.
- If invoked as a value-producing **expression without a direct cast**, the generated return type is `Object`, even when assigned to a specific reference variable.
- If invoked as a standalone **expression statement** discarding the result, the call-site return type is `void`.

Example for a handle with `type() == (int)int`:

```java
int a = (int) handle.invokeExact(21);     // call site (int)int

Object b = handle.invokeExact(21);        // call site (int)Object

handle.invokeExact(21);                   // call site (int)void
```

Only the **first** call matches the handle. The next two still compile under signature-polymorphic method rules, yet the JVM throws `WrongMethodTypeException` when executing them.

In particular, **do not assume** `int a = handle.invokeExact(21)` automatically selects the handle's `int` return type. With `invokeExact`, write `(int) handle.invokeExact(21)` to specify the call-site result type explicitly.

If you actually want to convert `int` to `long`, first receive `int` with an exact call site, then convert in Java:

```java
int original = (int) handle.invokeExact(21);
long widened = original; // Java widening AFTER invokeExact completes.
```

By contrast, `long wrong = (long) handle.invokeExact(21)` requests call site `(int)long`, which mismatches `(int)int`.

### Type-Checking Flowchart

```mermaid
flowchart TD
    A["Create handle via lookup or adapter"] --> B["Read handle.type()"]
    B --> C["Compiler emits invokeExact descriptor at call site"]
    C --> D{"Parameter types and return type all match?"}
    D -- "Yes" --> E["Invoke target behavior; return exact type"]
    D -- "No" --> F["WrongMethodTypeException"]
    E --> G["Handle result/exception from target"]
```

A type error at step `D` differs from an exception thrown by the target method itself in step `G`.

## 4. Runnable Program: Successes and Signature Errors

Create `InvokeExactDemo.java`. The example self-checks using `AssertionError` so it does not depend on the `-ea` flag.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class InvokeExactDemo {
    private static int executions;
    private static int touches;

    private InvokeExactDemo() {
    }

    public static int twice(int value) {
        executions++;
        return value * 2;
    }

    public static void touch() {
        touches++;
    }

    public static final class Greeter {
        private final String prefix;

        public Greeter(String prefix) {
            this.prefix = prefix;
        }

        public String say(String name) {
            return prefix + name;
        }
    }

    @FunctionalInterface
    private interface ThrowingAction {
        void run() throws Throwable;
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectWrongType(
            String scenario, ThrowingAction action) throws Throwable {
        try {
            action.run();
            throw new AssertionError("Missing WrongMethodTypeException: " + scenario);
        } catch (WrongMethodTypeException expected) {
            System.out.println("WRONG TYPE: " + scenario);
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle twiceHandle = lookup.findStatic(
                InvokeExactDemo.class,
                "twice",
                MethodType.methodType(int.class, int.class)
        );
        check(twiceHandle.type().equals(
                MethodType.methodType(int.class, int.class)),
                "Wrong MethodType for twice");
        System.out.println("twice.type=" + twiceHandle.type());

        // Matching call site: (int)int.
        int doubled = (int) twiceHandle.invokeExact(21);
        check(doubled == 42, "Wrong result");
        check(executions == 1, "Target must run once");
        System.out.println("exact=" + doubled);

        // Call-site return type is Object instead of int.
        expectWrongType("return Object", () -> {
            Object ignored = twiceHandle.invokeExact(21);
            System.out.println(ignored);
        });

        // Argument is Integer instead of int.
        expectWrongType("argument Integer", () -> {
            int ignored = (int) twiceHandle.invokeExact(Integer.valueOf(21));
            System.out.println(ignored);
        });

        // Expecting long instead of int.
        expectWrongType("return long", () -> {
            long ignored = (long) twiceHandle.invokeExact(21);
            System.out.println(ignored);
        });

        // Statement-form call has void return type at the call site.
        expectWrongType("discarded int result", () -> {
            twiceHandle.invokeExact(21);
        });

        check(executions == 1,
                "No mismatched call may execute the target");

        // invoke can adapt boxing/unboxing and return type.
        Object flexible = twiceHandle.invoke(Integer.valueOf(21));
        check(flexible instanceof Integer && flexible.equals(42),
                "invoke did not return expected result");
        System.out.println("invoke=" + flexible);

        // asType creates a new handle of type (Integer)Object.
        MethodHandle adapted = twiceHandle.asType(
                MethodType.methodType(Object.class, Integer.class)
        );
        check(adapted.type().equals(
                MethodType.methodType(Object.class, Integer.class)),
                "Wrong adapted handle type");
        Object adaptedValue = adapted.invokeExact(Integer.valueOf(21));
        check(adaptedValue.equals(42), "Wrong asType result");
        System.out.println("adapted=" + adaptedValue);

        // Instance handle includes receiver in MethodType.
        MethodHandle say = lookup.findVirtual(
                Greeter.class,
                "say",
                MethodType.methodType(String.class, String.class)
        );
        check(say.type().equals(MethodType.methodType(
                String.class, Greeter.class, String.class)),
                "Wrong receiver type");

        Greeter greeter = new Greeter("Hello, ");
        String greeting = (String) say.invokeExact(greeter, "Ada");
        check("Hello, Ada".equals(greeting), "Wrong instance result");
        System.out.println("virtual=" + greeting);

        Object receiverAsObject = greeter;
        expectWrongType("receiver Object", () -> {
            String ignored = (String) say.invokeExact(receiverAsObject, "Ada");
            System.out.println(ignored);
        });

        MethodHandle boundSay = say.bindTo(greeter);
        check(boundSay.type().equals(
                MethodType.methodType(String.class, String.class)),
                "bindTo must drop receiver parameter");
        String boundGreeting = (String) boundSay.invokeExact("Ada");
        check("Hello, Ada".equals(boundGreeting), "Wrong bindTo result");
        System.out.println("bound=" + boundGreeting);

        // With ()void handle, invokeExact statement has no cast.
        MethodHandle touchHandle = lookup.findStatic(
                InvokeExactDemo.class,
                "touch",
                MethodType.methodType(void.class)
        );
        touchHandle.invokeExact();
        check(touches == 1, "void method has not run");
        System.out.println("void touched=" + touches);

        // If Object is expected at call site, ()Object mismatches ()void.
        expectWrongType("void as Object", () -> {
            Object ignored = touchHandle.invokeExact();
            System.out.println(ignored);
        });
        check(touches == 1, "Mismatched call must not run");
    }
}
```

Run from the directory containing the file:

```bash
javac -encoding UTF-8 InvokeExactDemo.java
java InvokeExactDemo
```

Expected output (lines depend on fixed data in the example):

```text
twice.type=(int)int
exact=42
WRONG TYPE: return Object
WRONG TYPE: argument Integer
WRONG TYPE: return long
WRONG TYPE: discarded int result
invoke=42
adapted=42
virtual=Hello, Ada
WRONG TYPE: receiver Object
bound=Hello, Ada
void touched=1
WRONG TYPE: void as Object
```

`WrongMethodTypeException` is an invocation type-matching error, not a return value from the target. Checking `executions == 1` and `touches == 1` proves that mismatched calls **do not execute** the target method. That is why you should never catch this error and silently treat it as a `null` result.

`main` declares `throws Throwable` because `MethodHandle.invokeExact` and `invoke` have a contract allowing any `Throwable` from the target to propagate directly. Unlike `Method.invoke` in Core Reflection, a MethodHandle call does not wrap target exceptions in `InvocationTargetException` by default.

## 5. Type Mismatch Scenarios to Recognize

Suppose:

```java
MethodHandle mh = lookup.findStatic(
        InvokeExactDemo.class, "twice",
        MethodType.methodType(int.class, int.class)
);
// mh.type() == (int)int
```

| Statement | Call-Site Type | Outcome |
| --- | --- | --- |
| `int x = (int) mh.invokeExact(21);` | `(int)int` | Succeeds |
| `Object x = mh.invokeExact(21);` | `(int)Object` | `WrongMethodTypeException` |
| `Integer x = (Integer) mh.invokeExact(21);` | `(int)Integer` | `WrongMethodTypeException` |
| `long x = (long) mh.invokeExact(21);` | `(int)long` | `WrongMethodTypeException` |
| `int x = (int) mh.invokeExact(21L);` | `(long)int` | `WrongMethodTypeException` |
| `int x = (int) mh.invokeExact(Integer.valueOf(21));` | `(Integer)int` | `WrongMethodTypeException` |
| `mh.invokeExact(21);` | `(int)void` | `WrongMethodTypeException` |
| `int x = (int) mh.invokeExact((int) 21L);` | `(int)int` | Succeeds: argument cast before call |

The call-site type column is derived from the static types of the **argument expressions** and the **result cast directly on the call**. Do not use the runtime class of an `Object` or infer from the receiving variable's type in place of this information.

### 5.1. When an argument is declared as `Object`

```java
Object boxed = Integer.valueOf(21);
int value = (int) mh.invokeExact(boxed);       // (Object)int -> wrong
```

Although the object inside `boxed` is actually an `Integer`, the static type of the expression `boxed` is still `Object`. To call a `(int)int` handle:

```java
int argument = ((Integer) boxed).intValue();
int value = (int) mh.invokeExact(argument);    // (int)int -> right
```

Casting/unboxing happens in Java **before** the call; `invokeExact` does not adapt automatically.

### 5.2. Special case of uncast `null`

For signature-polymorphic calls, an uncast `null` literal argument is recorded with symbolic type `java.lang.Void` at the call site. If the handle expects `String`, cast the argument explicitly:

```java
MethodHandle identity = lookup.findStatic(
        SomeClass.class, "identity",
        MethodType.methodType(String.class, String.class)
);

String ok = (String) identity.invokeExact((String) null);
// (String)String; target may return null if permitted.

String wrong = (String) identity.invokeExact(null);
// (Void)String at call site; mismatches (String)String.
```

`SomeClass.identity(String)` in the example must exist and be accessible to `lookup`. The takeaway is that **casting the null argument itself** fixes the parameter type required by the handle. Assigning the result to `String` does not fix a parameter type mismatch.

## 6. Instance Method Handles Include Receiver in Their Signature

When using `MethodHandles.Lookup.findVirtual`, the `MethodType` passed to lookup describes the method's **return type and declared parameters**, excluding the receiver. Yet the created `MethodHandle` will have **a receiver parameter first**.

```java
MethodHandle say = MethodHandles.lookup().findVirtual(
        InvokeExactDemo.Greeter.class,
        "say",
        MethodType.methodType(String.class, String.class)
);

// say.type() == (Greeter,String)String
```

Therefore:

```java
InvokeExactDemo.Greeter greeter =
        new InvokeExactDemo.Greeter("Hello ");
String value = (String) say.invokeExact(greeter, "Java");
```

is a well-typed call site. However:

```java
Object receiver = greeter;
String value = (String) say.invokeExact(receiver, "Java");
```

requests a `(Object,String)String` handle; the fact that `receiver` is actually a `Greeter` instance does not make `invokeExact` convert it.

There are two clear solutions:

1. Cast the receiver to the exact declared class before calling: `(String) say.invokeExact((InvokeExactDemo.Greeter) receiver, "Java")`.
2. Call `say.bindTo(greeter)` to create a new handle with the receiver bound; the remaining type is `(String)String`.

`bindTo` creates a **new handle** and does not alter the original handle's `type()`. After binding a receiver, inspect the new handle's `type()` before writing the call site.

## 7. `void` and Reference Return Types Are Not the Same

A `void`-returning handle has `type()` with return type `void.class`. The matching call site is a statement that discards the result:

```java
MethodHandle touch = lookup.findStatic(
        InvokeExactDemo.class,
        "touch",
        MethodType.methodType(void.class)
);
touch.invokeExact(); // ()void -> right
```

By contrast, the statement:

```java
Object result = touch.invokeExact(); // ()Object -> wrong
```

has no mechanism to turn `void` into `null` inside `invokeExact`. This is a major difference from Core Reflection's `Method.invoke`, where a `void`-returning method is represented by returning `null` as an `Object`.

Conversely, a method declared to return `Void` (the reference class) has return type `Void.class`, **not** `void.class`:

```java
public static Void noReferenceValue() {
    return null;
}
```

A handle to this method has `type() == ()Void`. An exact call must specify result type `Void`:

```java
Void value = (Void) handleReturningVoidReference.invokeExact();
```

Do not replace this with `handleReturningVoidReference.invokeExact();` when using `invokeExact`: statement form has return type `void` and thus mismatches `()Void`.

## 8. Need Type Conversion? Choose `invoke` or `asType`

`invokeExact` is suited when the caller knows the exact `MethodType` and wants to preserve a strictly typed call contract. If inputs are wrappers, the desired return type is `Object`, or valid widening is needed, do not expect `invokeExact` to convert them automatically.

### 8.1. `invoke` attempts adaptation per `asType` rules

With a `(int)int` handle:

```java
Object result = mh.invoke(Integer.valueOf(21));
// Call-site type (Integer)Object.
// invoke can unbox Integer -> int and box int -> Object.
```

If the caller requests types that `asType` does not support, `invoke` can throw `WrongMethodTypeException`. In some cases where an adapter is created but a runtime reference cast fails, `ClassCastException` or an unboxing error can occur on invalid values. `invoke` is **not** an arbitrary coercion mechanism.

### 8.2. `asType` creates a handle with a new signature

```java
MethodHandle adapted = mh.asType(
        MethodType.methodType(Object.class, Integer.class)
);
// adapted.type() == (Integer)Object

Object result = adapted.invokeExact(Integer.valueOf(21));
```

`asType` does not modify `mh`; it yields a new handle with the appropriate adapter. Calling `invokeExact` on `adapted` is still completely **exact** because the call site now matches the *adapter*'s type, not because `invokeExact` performs conversions itself.

A conceptually parallel inexact call:

```java
Integer boxed = 20;
long answer = (long) twiceHandle.invoke(boxed);
```

`invoke` requests call-site type `(Integer)long`, then adapts to `(int)int`. Do not swap `invokeExact` for `invoke` just to mask a design error when an interface actually requires a fixed signature.

| Invocation Style | Type Requirement | When to Use |
| --- | --- | --- |
| `invokeExact` | Call-site descriptor must equal `handle.type()` | Paths with well-defined static types |
| `invoke` | Call-site descriptor must have a valid `asType` adaptation | When boxing/unboxing/widening or valid reference casts are needed |
| `asType(...).invokeExact` | Creates an adapted handle with new type, then invokes that exact type | When normalizing signatures at an adapter boundary |
| `invokeWithArguments` | Takes an `Object` array/list, invokes via general argument handling | When argument count/types are known only at runtime |

`invokeWithArguments` returns `Object` and performs conversions and boxing for flexible invocation; do not use it as evidence that `invokeExact` shares the same adaptation rules. For intensive dynamic APIs, consider performance, arity checks, and conversion error handling.

### 8.3. Do not arbitrarily mask bugs with adapters

If a client expects a method returning `String` when the actual handle returns `int`, blindly trying `asType` on every signature can hide configuration bugs. When designing a library, define an **API contract** and construct adapters only for explicitly permitted transformations. Log both the original `handle.type()` and the target adapter type when debugging.

## 9. Distinguishing `WrongMethodTypeException` from Other Errors

| Stage | Issue | Possible Error / Behavior |
| --- | --- | --- |
| Creating handle with `findStatic`/`findVirtual` | Wrong method name or declared type | `NoSuchMethodException` |
| Creating handle via `Lookup` | Insufficient access rights to member | `IllegalAccessException` |
| Calling `invokeExact` | Call-site descriptor does not match `handle.type()` | `WrongMethodTypeException` |
| Calling `invoke`/`asType` | Signature cannot be adapted | `WrongMethodTypeException` |
| Reference conversion during flexible call | Runtime object cannot cast to target type | `ClassCastException` |
| Unboxing during flexible call | `null` value where primitive is required | Likely `NullPointerException` |
| Target ran and threw an exception | Business error from target method | Target's `Throwable` propagated directly |

`WrongMethodTypeException` concerns a type mismatch **at the invocation boundary**. If the target method itself throws `IllegalArgumentException`, `IOException`, or another exception, handle it according to the target's contract instead of assuming a handle type bug.

Unlike Core Reflection `Method.invoke`, MethodHandle **does not wrap** target errors in `InvocationTargetException`. `invokeExact` declares `throws Throwable`, so code must catch, propagate, or declare `Throwable` appropriately for its context.

### Useful Debug Logging

```java
System.out.println("handle.type=" + handle.type());
System.out.println("return=" + handle.type().returnType());
System.out.println("parameters=" + handle.type().parameterList());
```

Do not log only `handle.getClass()`. Internal MethodHandle implementation classes are not a stable API and are far less informative than `handle.type()` when debugging exact signatures.

## 10. Verifying with JUnit Jupiter

In tests, alongside checking valid results, add **deliberately mismatched** cases. For example:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class InvokeExactDemoTest {
    private static MethodHandle twiceHandle()
            throws ReflectiveOperationException {
        return MethodHandles.lookup().findStatic(
                InvokeExactDemo.class,
                "twice",
                MethodType.methodType(int.class, int.class)
        );
    }

    @Test
    void exactCallReturnsPrimitive() throws Throwable {
        MethodHandle mh = twiceHandle();
        assertEquals(
                MethodType.methodType(int.class, int.class),
                mh.type()
        );

        int answer = (int) mh.invokeExact(21);
        assertEquals(42, answer);
    }

    @Test
    void objectReturnTypeIsNotExact() throws Throwable {
        MethodHandle mh = twiceHandle();

        assertThrows(WrongMethodTypeException.class, () -> {
            Object ignored = mh.invokeExact(21);
            System.out.println(ignored);
        });
    }

    @Test
    void wrapperArgumentIsNotExact() throws Throwable {
        MethodHandle mh = twiceHandle();

        assertThrows(WrongMethodTypeException.class, () -> {
            int ignored = (int) mh.invokeExact(Integer.valueOf(21));
            System.out.println(ignored);
        });
    }

    @Test
    void voidCallSiteCannotDiscardIntReturn() throws Throwable {
        MethodHandle mh = twiceHandle();

        assertThrows(WrongMethodTypeException.class, () -> {
            mh.invokeExact(21);
        });
    }

    @Test
    void adapterAllowsExactObjectResult() throws Throwable {
        MethodHandle mh = twiceHandle().asType(
                MethodType.methodType(Object.class, Integer.class)
        );

        Object value = mh.invokeExact(Integer.valueOf(21));
        assertEquals(42, value);
    }
}
```

This test assumes JUnit Jupiter API and test engine are on the classpath, and `InvokeExactDemo` from Section 4 is compiled. In Maven/Gradle, run the configured test task; the test framework handles discovery and reporting. No Java preview flags or internal APIs are needed to run these tests.

**Why still assert `mh.type()`?** Because a bug can sit in the lookup configuration itself: if the created handle has an unexpected signature, the metadata assertion detects the drift before the test invokes the method.

## 11. Misconceptions to Avoid

- **Thinking the runtime type of an argument determines the call site:** a variable declared `Object` still emits an `Object` argument type even when holding an `Integer`.
- **Thinking assignment determines the return type:** `Object o = mh.invokeExact(...)` does not read `mh.type().returnType()`.
- **Forgetting to cast an `int` result:** place `(int) mh.invokeExact(...)` directly on the invocation expression.
- **Discarding a non-`void` handle's result:** a bare statement `mh.invokeExact(...)` has call-site return `void`.
- **Confusing `void.class` with `Void.class`:** `()void` and `()Void` are two different `MethodType`s.
- **Assuming the receiver converts automatically:** `(Greeter,String)String` does not match `(Object,String)String`.
- **Using `invoke` and assuming the result reflects `invokeExact`'s contract:** `invoke` allows certain type adaptations; `invokeExact` does not.
- **Catching `WrongMethodTypeException` and returning `null`:** hides configuration diagnostics and mixes them with valid results.
- **Treating `MethodHandle.type()` as parameter types only:** return type is always part of `MethodType`.
- **Using old JDK internal workarounds:** these rules are public API; use current `java.lang.invoke` directly.

## 12. Quick Diagnostic Workflow in Applications

If an `invokeExact` line throws `WrongMethodTypeException`, proceed in order:

1. Print `handle.type()`, `returnType()`, and `parameterList()`.
2. Check the argument count and **static type** of every argument expression in source.
3. Check any cast directly on the `invokeExact` expression to determine the return type.
4. If the handle is virtual, check the first receiver parameter.
5. If the handle went through `bindTo`, `asType`, `filterArguments`, or another combinator, inspect `type()` **after transformation**, not just before.
6. For a `null` literal, add a cast to the exact reference parameter type.
7. For a `void`-returning handle, call as a statement; for value-returning handles, receive the exact type.
8. If valid conversion is genuinely needed, try `invoke` or create an intentional `asType` adapter.
9. Write a pair of tests covering a valid call path and at least one mismatched call path.

### Self-Practice Exercises

1. Create a `(long)long` handle for `static long triple(long x)`; invoke it accurately with `(long) mh.invokeExact(3L)`.
2. Pass `3` instead of `3L`; explain why the error is not fixed by automatic widening.
3. Call an `int`-returning handle as a statement; predict the error type and fix it.
4. Write a `(String)String` handle and pass a `null` literal with and without a cast; compare descriptors.
5. Create a virtual handle and invoke it with a receiver declared as `Object`; fix it by casting the receiver appropriately.
6. Use `asType` to accept `Integer` as `int` and return `Object`, then call `invokeExact` on the adapter.
7. Create a `()void` handle and a `()Void` handle; compare valid invocation statements for each.
8. Write a target that throws `IllegalStateException`; verify the exception propagates through `MethodHandle` without being wrapped.
9. Add JUnit tests verifying type metadata and results for each type.

## 13. Official References

- [MethodHandle — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): signature-polymorphic invocation, call-site descriptor, `invokeExact`, `invoke`, `asType`, `bindTo`, and `throws Throwable`.
- [MethodType — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html): representing parameter and return types, `methodType`, `returnType`, and `parameterType`.
- [MethodHandles.Lookup — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): creating handles with `findStatic`, `findVirtual`, and access control rules.
- [WrongMethodTypeException — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): error when invoking a handle with an incompatible method type.
- [Java Virtual Machine Specification, Section 6.5 (Java SE 25)](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-6.html): `invokevirtual` execution mechanics for signature-polymorphic methods.
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): historical context since Java 18; does not change `invokeExact`'s contract.

**Takeaway:** With `MethodHandle.invokeExact()`, the signature at the **exact call site** must match `handle.type()` in both **parameters** and **return type**. Casting the result directly on the call expression and the static types of arguments are the decisive details. There is no automatic boxing, unboxing, or widening in `invokeExact`; when intentional adaptation is needed, use `invoke` or `asType` and test the resulting signature.
