# Argument Static Types and Result Casts Determine the Descriptor of invokeExact()

> **Chapter:** MethodHandle — **module:** `JAVA_VERSION_JAVA18`. This lesson verifies a contract still applicable on Java 18 and modern JDKs: a call site of `MethodHandle.invokeExact()` carries a **symbolic type descriptor** determined by the Java compiler from the **static type of each argument expression** and the **return type inferred from casts/result usage context**. This is the key to explaining `WrongMethodTypeException` without relying on internal classes or legacy mechanisms.

The two calls below can produce different outcomes, even though the runtime value is a string in both:

```java
Object value = "hello";
String ok = (String) echo.invokeExact((String) value); // matches (String)String
String bad = (String) echo.invokeExact(value);         // (Object)String: wrong
```

`invokeExact()` does not infer parameter types from runtime classes and rewrite the descriptor. It requires the **exact** signature bound to the call site to match `MethodHandle.type()`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `MethodHandle.type()` from the descriptor of each `invokeExact` call site.
2. Explain why it is *signature-polymorphic* even though Javadoc displays `Object...`.
3. Deduce parameter types from static expression types, including `int/Integer/long`, `String/Object`, and `null`.
4. Deduce the return type from a cast placed directly on the call, an uncast expression, or a statement.
5. Explain why assigning the result to `Object` does not mean the caller asks for `String`.
6. Use `MethodType`, `javap`, and Java examples to verify descriptors and `WrongMethodTypeException`.
7. Distinguish `invokeExact`, `invoke`, and the `asType` adapter when type conversion is required.

## 2. Handle Method Type vs. Call-Site Descriptor

A `MethodHandle` is a typed execution reference. `mh.type()` returns a `MethodType` comprising the parameter type list and return type, for example:

```java
MethodType mt = MethodType.methodType(String.class, String.class);
// mt.toString() == "(String)String"
```

Corresponding bytecode descriptor:

```text
(Ljava/lang/String;)Ljava/lang/String;
```

With `invokeExact()`, the **entire type** must match:

| `mh.type()` | Call-site descriptor | Result |
|---|---|---|
| `(String)String` | `(String)String` | Matches, invokes target |
| `(String)String` | `(Object)String` | `WrongMethodTypeException` |
| `(String)String` | `(String)Object` | `WrongMethodTypeException` |
| `(String)String` | `(String)void` | `WrongMethodTypeException` |
| `(int)int` | `(Integer)int` | `WrongMethodTypeException` |
| `(long)long` | `(int)long` | `WrongMethodTypeException` |

Parameter count, order, every parameter type, **and the return type** all matter. Two reference types in an inheritance hierarchy like `String` and `Object` are still not the same type under exact comparison. Two primitives eligible for Java widening like `int` and `long` are not the same type either.

### 2.1. The Java signature `Object...` does not mean all arguments are boxed into an array

The Javadoc publishes `invokeExact(Object... args) throws Throwable`, yet this is a *signature-polymorphic* method. The Java compiler can compile calls with any valid source-level argument counts/types and emit `invokevirtual` with a **custom symbolic descriptor**. It does not use an ordinary `Object[]` signature to force every call site into one descriptor.

For example, if a handle has type `(int)int`:

```java
int answer = (int) mh.invokeExact(21); // call site: (I)I
```

The compiler does not automatically apply method-invocation conversions at the call site to force a descriptor match. Conversions like `int → long`, boxing `int → Integer`, or `Object → String` must be expressed explicitly in source or handled via a MethodHandle adapter.

## 3. Parameter Rules: Static Type, Not Runtime Class

Suppose `echo.type() == (String)String`:

| Expression Passed | Static Type at Call Site | Matches `String` Parameter? |
|---|---|---|
| `"abc"` | `String` | Yes |
| `String s = "abc"; echo.invokeExact(s)` | `String` | Yes |
| `Object o = "abc"; echo.invokeExact(o)` | `Object` | No |
| `echo.invokeExact((String) o)` | `String` | Yes, if argument cast succeeds |
| `CharSequence cs = "abc"; echo.invokeExact(cs)` | `CharSequence` | No |
| `echo.invokeExact(null)` | `java.lang.Void` (special) | No |
| `echo.invokeExact((String) null)` | `String` | Yes |

With two variables holding the same object:

```java
String a = "abc";
Object b = a;
```

`a` and `b` have different static types. The compiler emits the descriptor from the **source expression**, without inspecting the object's runtime class to replace `Object` with `String`.

### 3.1. Argument cast vs. result cast

```java
String bad = (String) echo.invokeExact(b);
String good = (String) echo.invokeExact((String) b);
```

The outermost cast on the first line specifies the **`String` return type**, while the parameter type remains `Object`. On the second line, casting `b` gives the parameter static type `String`, and the outer cast gives return type `String`. The descriptor thus matches `(String)String`.

If `b` does not actually hold a string, `(String) b` can throw `ClassCastException` before the handle runs. Matching a descriptor does not bypass data contracts.

### 3.2. Primitives: no automatic widening or boxing

With a `(long)long` handle:

```java
long good = (long) longHandle.invokeExact(1L);
long bad  = (long) longHandle.invokeExact(1);
```

The literal `1L` has type `long`; the literal `1` has type `int`. `invokeExact` does not perform automatic widening like an ordinary Java method call. Likewise, an `Integer boxed` variable yields parameter type `Integer`, not `int`, unless you use `boxed.intValue()` or an `int` expression.

## 4. Return Type Rules: Cast, Expression, and Statement

Per the `MethodHandle` Javadoc, the compiler determines the **return type of the call-site descriptor** as follows:

1. If there is a **direct cast on the `invokeExact` expression**: use the cast type (including primitives, though not `void`).
2. If the call is an **expression** with no direct cast: use `Object`.
3. If the call is a standalone **expression statement**: use `void`.

Suppose `echo.type() == (String)String`:

| Written Code | Call-Site Return Type | Outcome |
|---|---|---|
| `String s = (String) echo.invokeExact("x");` | `String` | Matches |
| `Object o = (String) echo.invokeExact("x");` | `String` | Matches, widened assignment afterward |
| `Object o = echo.invokeExact("x");` | `Object` | Wrong |
| `Object o = (Object) echo.invokeExact("x");` | `Object` | Wrong |
| `echo.invokeExact("x");` | `void` | Wrong |

**Never infer the descriptor's return type from the receiving variable's type.** An `Object o` variable can normally hold a string in Java, yet `Object o = echo.invokeExact("x")` demands a handle returning **`Object`** at the call site. Since the handle returns `String`, `invokeExact` throws `WrongMethodTypeException`.

### 4.1. The closest cast to the call determines the return type

```java
Object ok = (String) echo.invokeExact("abc");
String bad = (String) (Object) echo.invokeExact("abc");
```

On the first line, the call site returns `String` and assignment to `Object` happens afterward. On the second line, the **closest cast to the call** is `(Object)`; the descriptor demands return `Object` and mismatches the handle returning `String`. The outer `(String)` cast cannot undo the mismatch that already occurred.

### 4.2. Primitive cast at call site vs. widening after the call

Suppose `twice.type() == (int)int`:

```java
int good  = (int) twice.invokeExact(5);   // (int)int: right
long also = (int) twice.invokeExact(5);   // (int)int then widened to long
long bad  = (long) twice.invokeExact(5);  // (int)long: wrong
```

The last line asks the handle to **return `long`**, rather than saying "call an `int`-returning handle and convert the result afterward."

### 4.3. Discarding the result requests type `void`

```java
twice.invokeExact(5); // call site (int)void: wrong if handle returns int
```

A standalone call is a *statement*, so the descriptor return type is `void`. Conversely, for a handle with type `(String)void`:

```java
announce.invokeExact("ready"); // right
```

You cannot write a `(void)` cast in Java. If you need to ignore the result of a value-returning handle, receive it with the proper cast and leave the variable unused, or consider an adapter with a `void` return type.

## 5. Self-Contained Lab: Testing Real Descriptors

Create `InvokeExactDescriptorLab.java` and run it with JDK 18 or later. The program catches mismatches intentionally so it can continue testing all scenarios.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class InvokeExactDescriptorLab {

    public static int twice(int value) {
        return value * 2;
    }

    public static String echo(String value) {
        return value == null ? "<null>" : value;
    }

    public static long next(long value) {
        return value + 1L;
    }

    public static void announce(String value) {
        System.out.println("ANNOUNCE: " + value);
    }

    @FunctionalInterface
    interface CheckedCall {
        void run() throws Throwable;
    }

    private static void expectWrong(String label, CheckedCall call)
            throws Throwable {
        try {
            call.run();
        } catch (WrongMethodTypeException expected) {
            System.out.println("WRONG: " + label);
            return;
        }
        throw new AssertionError(
                "Expected WrongMethodTypeException: " + label);
    }

    public static void main(String[] args) throws Throwable {
        var lookup = MethodHandles.lookup();

        MethodHandle twiceHandle = lookup.findStatic(
                InvokeExactDescriptorLab.class,
                "twice", MethodType.methodType(int.class, int.class));

        MethodHandle echoHandle = lookup.findStatic(
                InvokeExactDescriptorLab.class,
                "echo", MethodType.methodType(String.class, String.class));

        MethodHandle nextHandle = lookup.findStatic(
                InvokeExactDescriptorLab.class,
                "next", MethodType.methodType(long.class, long.class));

        MethodHandle announceHandle = lookup.findStatic(
                InvokeExactDescriptorLab.class,
                "announce", MethodType.methodType(void.class, String.class));

        MethodHandle substring = lookup.findVirtual(
                String.class, "substring",
                MethodType.methodType(String.class, int.class));

        System.out.println("twice.type() = " + twiceHandle.type());
        System.out.println("echo.type() = " + echoHandle.type());
        System.out.println("twice descriptor = " +
                twiceHandle.type().toMethodDescriptorString());

        // A. Both argument type and return type match: (int)int.
        int answer = (int) twiceHandle.invokeExact(21);
        System.out.println("twice(21) = " + answer);

        // B. Integer is not int in the descriptor.
        Integer boxed = 21;
        expectWrong("Integer argument", () -> {
            int ignored = (int) twiceHandle.invokeExact(boxed);
        });
        int unboxed = (int) twiceHandle.invokeExact(boxed.intValue());
        System.out.println("unboxed = " + unboxed);

        // C. Object or long return type differs from int.
        expectWrong("Object result", () -> {
            Object ignored = twiceHandle.invokeExact(21);
        });
        expectWrong("long result", () -> {
            long ignored = (long) twiceHandle.invokeExact(21);
        });
        long afterWidening = (int) twiceHandle.invokeExact(21);
        System.out.println("afterWidening = " + afterWidening);

        // D. Standalone call requests void return.
        expectWrong("statement when target returns int", () -> {
            twiceHandle.invokeExact(21);
        });

        // E. Static type of reference parameter.
        Object text = "hello";
        expectWrong("Object argument instead of String", () -> {
            String ignored = (String) echoHandle.invokeExact(text);
        });
        String correct = (String) echoHandle.invokeExact((String) text);
        System.out.println("echo = " + correct);

        // F. Uncast result => Object; cast String => String.
        expectWrong("missing result cast", () -> {
            Object ignored = echoHandle.invokeExact("ok");
        });
        Object widenedObject = (String) echoHandle.invokeExact("ok");
        System.out.println("widenedObject = " + widenedObject);

        expectWrong("closest cast to call is Object", () -> {
            String ignored = (String) (Object)
                    echoHandle.invokeExact("ok");
        });

        // G. Uncast null literal has Void descriptor.
        expectWrong("uncast null", () -> {
            String ignored = (String) echoHandle.invokeExact(null);
        });
        String nullValue = (String)
                echoHandle.invokeExact((String) null);
        System.out.println("castNull = " + nullValue);

        // H. No automatic int -> long widening.
        expectWrong("int argument instead of long", () -> {
            long ignored = (long) nextHandle.invokeExact(10);
        });
        long next = (long) nextHandle.invokeExact(10L);
        System.out.println("next = " + next);

        // I. void-returning handle requires statement form.
        announceHandle.invokeExact("ready");
        expectWrong("Object result when handle returns void", () -> {
            Object ignored = announceHandle.invokeExact("ready");
        });

        // J. findVirtual prepends receiver as the first parameter.
        String suffix = (String) substring.invokeExact("abcdef", 2);
        System.out.println("suffix = " + suffix);

        CharSequence receiver = "abcdef";
        expectWrong("CharSequence receiver instead of String", () -> {
            String ignored = (String)
                    substring.invokeExact(receiver, 2);
        });
        String fixedReceiver = (String)
                substring.invokeExact((String) receiver, 2);
        System.out.println("fixedReceiver = " + fixedReceiver);
    }
}
```

Run using Java source-file mode:

```text
java InvokeExactDescriptorLab.java
```

Abridged output:

```text
twice.type() = (int)int
echo.type() = (String)String
twice descriptor = (I)I
twice(21) = 42
WRONG: Integer argument
unboxed = 42
WRONG: Object result
WRONG: long result
afterWidening = 42
WRONG: statement when target returns int
WRONG: Object argument instead of String
echo = hello
WRONG: missing result cast
widenedObject = ok
WRONG: closest cast to call is Object
WRONG: uncast null
castNull = <null>
WRONG: int argument instead of long
next = 11
ANNOUNCE: ready
WRONG: Object result when handle returns void
suffix = cdef
WRONG: CharSequence receiver instead of String
fixedReceiver = cdef
```

The `WRONG:` lines are the expected output of `expectWrong`; they are not random environmental failures. Every case shows a call-site type mismatching `MethodHandle.type()`.

## 6. Reading Each Mismatch Pair Accurately

### 6.1. Parameter mismatch

```java
Object input = "abc";

// Call site (Object)String: WrongMethodTypeException.
String wrong = (String) echoHandle.invokeExact(input);

// Call site (String)String: right.
String correct = (String) echoHandle.invokeExact((String) input);
```

Casting the **result** does not fix the **argument** type. For an `Integer` passed to a handle taking `int`, call `boxed.intValue()` when a primitive is needed. For `long`, use the `10L` literal or cast the argument to `long`.

### 6.2. Result mismatch

```java
// Assume echoHandle.type() == (String)String.
Object wrong = echoHandle.invokeExact("x");          // return Object
Object ok = (String) echoHandle.invokeExact("x");    // return String

// Closest cast is Object, so still WRONG:
String wrongNested =
        (String) (Object) echoHandle.invokeExact("x");
```

These `wrong` lines are independent examples designed to throw exceptions; do not run them sequentially without catching errors.

### 6.3. Mismatch from discarding the result

```java
// Assume twiceHandle.type() == (int)int.
twiceHandle.invokeExact(7);                // (I)V: WRONG
int result = (int) twiceHandle.invokeExact(7); // (I)I: right
```

If the target method returns `void`, the statement-form call is the exact one.

### 6.4. Null literal as a special case

The `MethodHandle` Javadoc states that an uncast `null` argument is symbolized with type `java.lang.Void` in the descriptor. `Void` here is not an actual object being passed.

```java
// Assume echoHandle.type() == (String)String.
String wrong = (String) echoHandle.invokeExact(null);
String correct = (String) echoHandle.invokeExact((String) null);
```

The cast only fixes the descriptor. The target may still reject `null` with `NullPointerException` or handle it validly depending on its contract.

## 7. The Receiver of `findVirtual` Is Also a Statically Typed Parameter

When creating a handle for an instance method, the receiver sits in `MethodHandle.type()` as the first parameter.

```java
MethodHandle substring = MethodHandles.lookup().findVirtual(
        String.class, "substring",
        MethodType.methodType(String.class, int.class));
```

Its actual type is:

```text
(String,int)String
```

not `(int)String` as the source signature `String.substring(int)` might lead you to assume.

```java
String result = (String) substring.invokeExact("abcdef", 2);

CharSequence receiver = "abcdef";
String wrong = (String) substring.invokeExact(receiver, 2);
String fixed = (String) substring.invokeExact((String) receiver, 2);
```

`wrong` requests call site `(CharSequence,int)String` and mismatches; `fixed` produces `(String,int)String`. Using `bindTo`, you can create a new handle with the receiver pre-bound; the new handle's `type()` will no longer contain the leading receiver parameter. Re-check `type()` after every adapter step.

## 8. How Do `invokeExact()`, `invoke()`, and `asType()` Differ?

| API | Rule | When to Choose |
|---|---|---|
| `mh.invokeExact(args)` | Call-site descriptor must equal `mh.type()` | Code already knows the exact signature |
| `mh.invoke(args)` | On mismatch, can adapt as if calling `mh.asType(callSiteType)` | When valid conversions are needed |
| `mh.asType(newType)` | Creates a **new** handle of type `newType` with conversions | When normalizing signatures at an adapter boundary |
| `mh.invokeWithArguments(...)` | Accepts dynamic arguments, typically via `Object`/list | Tools or frameworks genuinely needing dynamic invocation |

`invoke()` does not perform **every** conceivable conversion. If `asType` cannot adapt the signature, invocation can throw `WrongMethodTypeException`; a runtime cast or unboxing step can also fail under its contract.

### 8.1. Adapter example converting `Integer → int` and `int → long`

Suppose `twiceHandle.type() == (int)int`:

```java
MethodHandle adapted = twiceHandle.asType(
        MethodType.methodType(long.class, Integer.class));

System.out.println(adapted.type()); // (Integer)long

Integer boxed = 20;
long answer = (long) adapted.invokeExact(boxed); // 40
```

`asType` creates an adapter handle converting from `(int)int` to `(Integer)long`: unboxing the parameter and widening the result under supported rules. **`adapted.invokeExact` is still exact** because the call site matches the *adapter*'s type, not because `invokeExact` converts anything itself.

A conceptually equivalent inexact call:

```java
Integer boxed = 20;
long answer = (long) twiceHandle.invoke(boxed);
```

`invoke` requests call-site type `(Integer)long`, then adapts to `(int)int`. Do not replace `invokeExact` with `invoke` merely to hide a design mistake when an interface already mandates a fixed signature.

## 9. Proving Descriptors in Bytecode Using `javap`

The compiler emits a dedicated `invokevirtual` with a concrete symbolic descriptor at each call site. Use a small class to inspect it instead of guessing from stack traces.

Create `DescriptorBytecode.java`:

```java
import java.lang.invoke.MethodHandle;

public class DescriptorBytecode {
    public static int exactInt(MethodHandle handle) throws Throwable {
        return (int) handle.invokeExact(10);
    }

    public static Object exactObject(MethodHandle handle) throws Throwable {
        return (Object) handle.invokeExact(10);
    }

    public static void exactVoid(MethodHandle handle) throws Throwable {
        handle.invokeExact(10);
    }
}
```

Compile and inspect bytecode:

```text
javac DescriptorBytecode.java
javap -c -v DescriptorBytecode
```

Locate `java/lang/invoke/MethodHandle.invokeExact` and read the `invokevirtual` descriptor:

| Method | Call-Site Descriptor |
|---|---|
| `exactInt` | `(I)I` |
| `exactObject` | `(I)Ljava/lang/Object;` |
| `exactVoid` | `(I)V` |

All three methods **compile** because `invokeExact` is signature-polymorphic. Yet if a caller passes a `(int)int` handle, only `exactInt` matches. Running the others causes the JVM to throw `WrongMethodTypeException`.

Constant pool indices and bytecode offsets may vary across compilers and JDK builds; rely only on the descriptor, never hardcode bytecode offsets.

## 10. Distinguishing Mismatches from Target Method Errors

| Error | Context | How to Handle |
|---|---|---|
| `WrongMethodTypeException` | Call-site descriptor mismatches `mh.type()` | Check static types and result cast |
| `ClassCastException` in argument cast | Runtime value cannot be converted to cast type | Validate inputs at boundary before calling |
| `NullPointerException` from target | Target rejects null despite exact call site | Check target's business contract |
| `Throwable` from target | Target method ran and threw an error | Preserve original exception; `invokeExact` does not wrap in `InvocationTargetException` like Core Reflection |
| `IllegalAccessException` from `Lookup.findStatic`/`findVirtual` | Insufficient permission to create handle | Check member visibility, lookup context, and JPMS |
| Mismatch when using `invoke()` | `asType` cannot adapt the call-site type | Use supported conversions/adapters |

`invokeExact` and `invoke` declare `throws Throwable`. The calling method must declare `throws Throwable` or catch and handle `Throwable` per contract. Never catch and swallow `WrongMethodTypeException` to try random casts, as the bug usually lies in signature design.

For diagnostics, log `handle.type()`, the source line at the call site, and when needed `javap -c -v`. Do not infer static types solely from `arg.getClass()`.

## 11. Debugging Checklist for Real Projects

1. **Print the handle type:** `mh.type()` and `mh.type().toMethodDescriptorString()`.
2. **Count parameters:** count and order must match; remember the receiver for `findVirtual`.
3. **Read static type of every argument:** distinguish `Object/String`, `Integer/int`, `int/long`, and literal `null`.
4. **Check casts on each argument:** does the cast produce the right expression type? Could it throw `ClassCastException` before invocation?
5. **Check the return:** which cast is closest to `invokeExact`? If uncast, is it an expression (`Object`) or statement (`void`)?
6. **Compare the full descriptor:** both parameter list and return type must match `mh.type()`.
7. **Choose adapters intentionally:** if conversion is truly needed, consider `asType` or `invoke` rather than ad-hoc casting.
8. **Write positive/negative test pairs:** one matching call site and intentional mismatch variants.
9. **Inspect bytecode when needed:** `javap -c -v` confirms the descriptor emitted by the compiler.
10. **Do not rely on implementation internals:** the `MethodHandle` contract remains stable on modern JDKs; debug using public APIs, not internal classes or stack frames.

In applications processing dynamic arguments from maps or framework contexts, encapsulate handle invocation in a small adapter that validates types and applies intentional conversions. Do not scatter `invokeExact` calls with `Object` variables everywhere and trial-and-error cast until errors disappear.

## 12. Self-Check Exercises

1. Which types does `MethodHandle.type()` describe?
2. Why does `Object x = "abc"` emit a different descriptor than `String x = "abc"`?
3. For a `(String)String` handle, what is the return descriptor of `Object x = h.invokeExact("x")`?
4. Why can `Object x = (String) h.invokeExact("x")` run, whereas `Object x = (Object) h.invokeExact("x")` fails?
5. In `(String) (Object) h.invokeExact("x")`, which cast determines the descriptor?
6. For a `(int)int` handle, why is `long x = (int) h.invokeExact(1)` valid while `long x = (long) h.invokeExact(1)` fails?
7. For a `(String)void` handle, how does a statement call differ from using it as an expression?
8. For a `(long)long` handle, how do literals `1` and `1L` differ at the call site?
9. Why does an uncast `null` have descriptor type `Void`, and how do you pass a `String`-typed null?
10. How does `findVirtual` alter the handle's first parameter relative to the source method signature?
11. How does `invokeExact` differ from `invoke` in type matching and conversions?
12. Why does `asType` not make `invokeExact` inexact?
13. How do you use `javap` to verify whether a call site emits `(I)I` or `(I)V`?
14. Why does `WrongMethodTypeException` usually occur before the target method executes?

**Completion criterion:** You can inspect any `invokeExact()` call, deduce its symbolic descriptor from static types and casts, compare it against `mh.type()`, explain `WrongMethodTypeException`, and pick an intentional fix.

## 13. Authoritative References

- [MethodHandle — Java SE 18 API](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/invoke/MethodHandle.html): *Method handle compilation* section, signature polymorphism, and descriptors.
- [MethodHandle — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html): static type rules, cast/`Object`/`void`, `null` handling, and `WrongMethodTypeException`.
- [MethodType — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodType.html): immutable method type and descriptor strings.
- [MethodHandles.Lookup — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `findStatic`, `findVirtual`, and access checks when creating handles.
- [WrongMethodTypeException — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): error for incompatible method type invocation.
- [Java Virtual Machine Specification, Section 4.3.3 — Method Descriptors](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html#jvms-4.3.3): syntax of descriptors `(I)I`, `(Ljava/lang/String;)Ljava/lang/String;`, and `V`.
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Java 18 context and distinguishing Core Reflection's implementation from MethodHandle's own contract.
