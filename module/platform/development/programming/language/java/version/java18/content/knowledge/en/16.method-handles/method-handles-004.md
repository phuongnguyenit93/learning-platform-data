# MethodHandles.lookup() and findStatic(): Creating a Handle to a Static Method with a Specific Signature

> **Chapter:** MethodHandle  
> **Applies to:** Java 18 and later, and modern JDKs supporting `java.lang.invoke.MethodHandles`, `MethodHandle`, `MethodType`. These APIs existed prior to Java 18 and remain useful; this lesson does not treat them as new features introduced in Java 18.

## 1. The Problem: Invoking a Static Method Known Only at Runtime

Suppose a library needs to invoke the `twice(long)` method of a configured class. The library knows the **owning class, method name, return type, and parameter types**, and wants to create a reusable object representing that call.

The `java.lang.invoke` API lets you represent that invocation as a `MethodHandle`. A handle holds the bound target invocation capability, while `MethodType` describes the exact call signature. To locate a **static method**, the basic entry point is:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodType type = MethodType.methodType(long.class, long.class);
MethodHandle handle = lookup.findStatic(
        Calculator.class, "twice", type);
```

This answers three independent questions:

1. **Who is allowed to look it up?** The `Lookup` object carries access privileges tied to the class where `MethodHandles.lookup()` is called.
2. **Which method is looked up?** `findStatic` takes the declaring/target class, method name, and a `MethodType`.
3. **With what signature is it invoked?** `MethodHandle.type()` tells you the handle's method type; `invokeExact` requires the call-site signature to match exactly.

This lesson focuses on static invocations. For instance methods, constructors, or fields, use other lookup APIs such as `findVirtual`, `findConstructor`, `findGetter`, or `findStaticGetter` depending on the member kind. Do not use `findStatic` to look up constructors or fields.

## 2. From Java Declarations to `MethodType`

Consider these declarations:

```java
public static long twice(long value) {
    return value * 2;
}

public static String label(int value) {
    return "number=" + value;
}

public static String label(String value) {
    return "text=" + value;
}
```

Signatures must be specified in the **order: return type first, parameter types after**:

| Source Method | Exact `MethodType` |
| --- | --- |
| `static long twice(long)` | `MethodType.methodType(long.class, long.class)` |
| `static String label(int)` | `MethodType.methodType(String.class, int.class)` |
| `static String label(String)` | `MethodType.methodType(String.class, String.class)` |
| `static void reset()` | `MethodType.methodType(void.class)` |
| `static int sum(int, int)` | `MethodType.methodType(int.class, int.class, int.class)` |
| `static String join(String...)` | `MethodType.methodType(String.class, String[].class)` |

`MethodType.methodType(returnType, parameterTypes...)` **does not take a method name**; it represents only the invocation type. `void.class` describes a `void` return type. Primitive types like `int.class` differ from wrapper classes like `Integer.class`; `String...` is declared in bytecode as a single `String[]` array parameter.

**`findStatic` requires the return type and parameter types to match the target method's signature.** You cannot look up `twice(long)` using `MethodType.methodType(long.class, int.class)` expecting the lookup step to convert `int` to `long`. Type conversion when calling via `invoke` is separate from method resolution at lookup time.

## 3. The Role of `MethodHandles.lookup()`

`MethodHandles.lookup()` creates a `MethodHandles.Lookup` bound to the **actual caller class of `lookup()`**. Lookup enforces Java and module access rules when creating handles. For example:

- A `public static` method in a class accessible to the lookup can be found with `findStatic` using the exact signature.
- A `private static` method of **the same class that created `Lookup`** can be found by a lookup with corresponding private access.
- A `Lookup` created in class A does not automatically gain access to private methods of top-level class B simply because both classes reside in the same `.java` file or the same package.
- With named modules, `public` does not mean every module can call it: whether a class/package is accessible also depends on module relationships, `exports`, and the lookup's privileges.

Do not treat `Lookup` as a tool to bypass encapsulation. If a system needs controlled deep access across modules, design clear public APIs and module declarations; `MethodHandles.privateLookupIn(...)` is a public API for appropriate scenarios, yet it remains subject to access and module checks rather than bypassing boundaries.

```text
Where MethodHandles.lookup() is called
            |
            v
     Lookup (caller's privileges)
            |
            v
findStatic(owner, name, MethodType)
            |
          checks
    - does method exist?
    - is it static with matching signature?
    - does caller have access?
            |
            v
   Bound MethodHandle
            |
            v
  invokeExact(...) / invoke(...)
```

Security note: a successfully created handle represents the capability to invoke the corresponding method; therefore avoid inadvertently exposing high-privilege `Lookup` objects or sensitive handles to untrusted code. Access checking during handle creation is distinct from call-site type checking during execution.

## 4. Complete Example: Static Method Lookup and Signature Verification

Create a single file `StaticHandleDemo.java` below. The example uses a main class and a separate top-level class to test private access without confusion from nestmate access privileges.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class StaticHandleDemo {
    public static long twice(long value) {
        return value * 2;
    }

    public static String label(int value) {
        return "number=" + value;
    }

    public static String label(String value) {
        return "text=" + value;
    }

    private static String privateTag(int value) {
        return "tag-" + value;
    }

    public static long fail(long value) {
        throw new IllegalArgumentException("target-" + value);
    }

    @FunctionalInterface
    interface ThrowingAction {
        void run() throws Throwable;
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectFailure(
            Class<? extends Throwable> expected, ThrowingAction action)
            throws Throwable {
        Throwable actual = null;
        try {
            action.run();
        } catch (Throwable error) {
            actual = error;
        }
        if (actual == null || !expected.isInstance(actual)) {
            String observed = actual == null
                    ? "no exception" : actual.getClass().getName();
            throw new AssertionError(
                    "expected=" + expected.getName()
                    + ", observed=" + observed, actual);
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        // 1. Find static method with exact (long)long type.
        MethodType twiceType = MethodType.methodType(
                long.class, long.class);
        MethodHandle twiceHandle = lookup.findStatic(
                StaticHandleDemo.class, "twice", twiceType);
        check(twiceHandle.type().equals(twiceType),
                "handle.type must match twiceType");

        long result = (long) twiceHandle.invokeExact(21L);
        check(result == 42L, "twice result");

        // 2. Distinguish two overloads using MethodType.
        MethodHandle labelInt = lookup.findStatic(
                StaticHandleDemo.class, "label",
                MethodType.methodType(String.class, int.class));
        MethodHandle labelString = lookup.findStatic(
                StaticHandleDemo.class, "label",
                MethodType.methodType(String.class, String.class));

        String fromInt = (String) labelInt.invokeExact(7);
        String fromString = (String) labelString.invokeExact("hi");
        check(fromInt.equals("number=7"), "int overload");
        check(fromString.equals("text=hi"), "String overload");

        // 3. Lookup created in this class can find its private static method.
        MethodHandle privateHandle = lookup.findStatic(
                StaticHandleDemo.class, "privateTag",
                MethodType.methodType(String.class, int.class));
        String tag = (String) privateHandle.invokeExact(5);
        check(tag.equals("tag-5"), "own private static method");

        // 4. Public static method of another top-level class in the package.
        MethodHandle ping = lookup.findStatic(
                HelperMethods.class, "ping",
                MethodType.methodType(String.class));
        String pong = (String) ping.invokeExact();
        check(pong.equals("pong"), "helper method");

        // 5. invoke can adapt int -> long; invokeExact cannot.
        long adapted = (long) twiceHandle.invoke(21);
        check(adapted == 42L, "adapted invocation");

        expectFailure(NoSuchMethodException.class, () ->
                lookup.findStatic(
                        StaticHandleDemo.class, "twice",
                        MethodType.methodType(long.class, int.class)));

        expectFailure(IllegalAccessException.class, () ->
                lookup.findStatic(
                        HelperMethods.class, "hidden",
                        MethodType.methodType(String.class)));

        expectFailure(WrongMethodTypeException.class, () -> {
            long unused = (long) twiceHandle.invokeExact(21);
        });

        MethodHandle failing = lookup.findStatic(
                StaticHandleDemo.class, "fail",
                MethodType.methodType(long.class, long.class));
        expectFailure(IllegalArgumentException.class, () -> {
            long unused = (long) failing.invokeExact(1L);
        });

        System.out.println("PASS: lookup, findStatic, invokeExact, invoke");
        System.out.println("PASS: wrong signature, access, call-site type, target exception");
        System.out.println("java=" + Runtime.version());
    }
}

// This is a separate top-level class, not a nestmate of the main class.
class HelperMethods {
    public static String ping() {
        return "pong";
    }

    private static String hidden() {
        return "secret";
    }
}
```

### 4.1. Compiling and Running

Run from the directory containing `StaticHandleDemo.java` with JDK 18 or later:

```bash
javac StaticHandleDemo.java
java StaticHandleDemo
```

In this example, both classes are in the **unnamed package/module**, yet they are still two distinct top-level classes. `lookup()` is called inside `StaticHandleDemo.main`, so it has access to `StaticHandleDemo.privateTag`, but does not have access to `HelperMethods.hidden`.

**Expected** output if all verification cases pass (actual Java version will differ):

```text
PASS: lookup, findStatic, invokeExact, invoke
PASS: wrong signature, access, call-site type, target exception
java=<actual-JDK-version>
```

This is sample reference output, not a compile/run log captured in this document. If any condition fails, the program throws `AssertionError` instead of printing all three `PASS` lines.

### 4.2. Why Does `invokeExact` Require a Return-Type Cast?

`invokeExact` is a *signature-polymorphic* method: the call-site signature is formed from the **compile-time types** of the arguments and the result type required by the expression. In the example:

```java
long value = (long) twiceHandle.invokeExact(21L);
```

The call site has type `(long)long`, matching `twiceHandle.type()`. If you accidentally pass `21` (type `int`) instead of `21L` (type `long`), the call site becomes `(int)long`, and `invokeExact` does not automatically convert it to `(long)long`: `WrongMethodTypeException` is thrown.

Even when the arguments are right, the **call-site result type** must also match. For example, writing `twiceHandle.invokeExact(21L);` as a standalone expression statement gives the call site a `void` result; it does not match a handle returning `long`. Therefore declare a result variable or cast the return explicitly, especially when reading a handle from dynamic configuration.

Conversely:

```java
long value = (long) twiceHandle.invoke(21);
```

`invoke` can perform certain permitted type conversions according to `MethodHandle.asType` rules (here `int` to `long`). Adaptation capability does not mean every type is valid: incompatible conversions or unsatisfied signatures still fail. When you want to catch signature mismatches early and avoid implicit conversions, `invokeExact` is the more controllable choice.

## 5. Three Error Categories to Distinguish

| Stage | Example | Error Type to Recognize | Meaning |
| --- | --- | --- | --- |
| **Lookup** | `findStatic` with nonexistent name or wrong `MethodType` | `NoSuchMethodException` | No static method matching the descriptor was found |
| **Access check** | Lookup in class A looking up private method of top-level class B | `IllegalAccessException` | Member may exist, but the lookup lacks permission |
| **Handle invocation** | `(long)long` handle, `invokeExact` at `(int)long` call site | `WrongMethodTypeException` | Call-site signature is incompatible with the handle |
| **Target method body** | Method was invoked and threw `IllegalArgumentException` | Target exception propagated directly | Error originates from the method's own logic |

In `MethodHandle` invocations, exceptions thrown by the target method are propagated under the method handles contract; **they are not wrapped in `InvocationTargetException` like `Method.invoke`**. Consequently, error classification logic must be updated intentionally when migrating from reflection to method handles.

Calling `findStatic` on an instance method will likewise not produce a valid instance invocation. To invoke an instance method, use `findVirtual` (or another appropriate API) and handle the receiver in `MethodType`/handle signature according to the corresponding rules.

## 6. How `findStatic` Differs from `findVirtual` and `findConstructor`

| Lookup Method | Target to Find | Characteristics of Returned Handle |
| --- | --- | --- |
| `lookup.findStatic(C.class, "m", type)` | Static method `C.m` | No receiver parameter |
| `lookup.findVirtual(C.class, "m", type)` | Virtual instance method | Typically has a receiver of type `C` at the front of the handle's parameter list |
| `lookup.findConstructor(C.class, constructorType)` | Constructor of `C` | Handle result is an instance of `C`; constructor lookup type specifies `void` return |
| `lookup.findStaticGetter(C.class, "f", FieldType.class)` | Static field | Handle reads a field, not a method invocation |

Example illustrating differences in type shape:

```java
// Static: public static int plus(int a, int b)
MethodType staticType = MethodType.methodType(
        int.class, int.class, int.class);
// findStatic(...).type() is typically (int,int)int.

// Instance: public int plus(int value)
MethodType virtualType = MethodType.methodType(int.class, int.class);
// findVirtual(C.class, "plus", virtualType).type() has
// the receiver parameter first, of the form (C,int)int.
```

Here `C` stands for an example class, not a complete Java declaration. The point is to see that the **target method's lookup type** and the **handle's type after lookup** can differ for instance methods due to the receiver; with `findStatic`, no receiver is added.

## 7. Module Privileges and API Design

In JPMS applications, a lookup in module A can only find members of module B when Java and module access rules permit it. A public method of a public class in a package that module B `exports` to A is a typical case.

Example module providing a public API:

```java
module example.provider {
    exports example.provider.api;
}
```

The calling module can declare a read relationship:

```java
module example.client {
    requires example.provider;
}
```

In a real implementation, `example.provider.api` must contain the public class and method that the client looks up with `findStatic`, and the client must recognize the exact `MethodType`. These declarations are module-path examples; the actual class and module contents must be present at compile time.

For private members of another module, **do not** expect the client's `lookup()` to automatically have access. You may need to design a public API, a factory provided by the owning module, or `privateLookupIn` where module/package conditions permit; `opens` does not mean bypassing all access checks. When distributing handles to external parties, exercise caution because a handle represents the privilege to invoke the bound member.

## 8. Using Handles Safely and Effectively

### 8.1. Caching a handle after lookup

If the same static method is invoked repeatedly with the same signature, storing the resolved `MethodHandle` usually avoids repeated lookups:

```java
private static final MethodHandle TWICE;

static {
    try {
        TWICE = MethodHandles.lookup().findStatic(
                StaticHandleDemo.class, "twice",
                MethodType.methodType(long.class, long.class));
    } catch (NoSuchMethodException | IllegalAccessException e) {
        throw new ExceptionInInitializerError(e);
    }
}
```

This snippet illustrates caching metadata **in a class with the appropriate method access**; when copying it to another class, update the owning class and verify access privileges. Do not infer that `static final` always speeds up every workload by a fixed amount. The JIT, metadata storage, and call-target distribution determine real-world performance; use proper benchmarks to evaluate.

### 8.2. Do not break contracts when switching APIs

- Define signatures in one clear place; verify `handle.type()` when mapping dynamic metadata to handles.
- For overloads, use the exact `MethodType` rather than guessing from the method name. A wrong return type is also a wrong signature during lookup.
- Share `Lookup`/handles only with components authorized to use that capability; a handle is an invocation capability, not just a method name.
- Distinguish lookup exceptions, access failures, call-site type mismatches, and exceptions thrown by the target method.
- When migrating from `Method.invoke` to handles, re-verify boxing, widening, varargs, return values, and exception propagation behavior. The two APIs are not drop-in equivalents.
- Avoid internal `jdk.internal.*` or `sun.*` APIs or tricks to open JDK packages; focus on supported public `java.lang.invoke` APIs.

## 9. Verification Matrix for Project Adoption

| ID | Input | Expected Outcome |
| --- | --- | --- |
| H01 | `findStatic` with exact class, name, `(long)long` | Returns handle whose `handle.type()` equals the declared type |
| H02 | `invokeExact(21L)` with result cast to `long` | Returns `42L` |
| H03 | Two overloads `label(int)` and `label(String)` | Two handles with distinct types, each producing the right result |
| H04 | `findStatic` with `int` parameter when method takes `long` | `NoSuchMethodException` |
| H05 | Looking up private static of the class that created the lookup | Succeeds if the lookup has corresponding privileges |
| H06 | Looking up private static of another top-level class with insufficient lookup | `IllegalAccessException` |
| H07 | `invokeExact(21)` (`int` type) on a `(long)long` handle | `WrongMethodTypeException` |
| H08 | `invoke(21)` on a `(long)long` handle | Returns `42L` via permitted adaptation |
| H09 | Target static method throws `IllegalArgumentException` | Exception propagates directly, not wrapped in `InvocationTargetException` |

When running on the target JDK, record the JDK version, commands, module/classpath, PASS/FAIL status, and exception type for each case. Do not rely on error message strings or internal stack traces as stable assertions, as they can vary across runtimes.

## 10. Self-Check Questions

1. Why can `MethodType.methodType(long.class, int.class)` not find `static long twice(long)` even though `int` can widen to `long` upon invocation?
2. Which class determines the privileges of `MethodHandles.lookup()`? What happens if a helper library calls `lookup()` on behalf of application code?
3. Given two overloads with the same name, which parameter distinguishes them in `findStatic`?
4. Why does `long result = (long) handle.invokeExact(21L)` differ from `handle.invokeExact(21L);`?
5. Why can `handle.invoke(21)` succeed in a case where `handle.invokeExact(21)` fails?
6. When a target method throws `IllegalArgumentException`, how does the exception surfaced via `MethodHandle` differ from `Method.invoke`?
7. If you must call a private static method in another named module, what access privileges and module design must be considered?

**Takeaway:** With `findStatic`, the triple **owning class + method name + exact `MethodType`** identifies the lookup target; `MethodHandles.lookup()` determines lookup access privileges; `invokeExact` checks types at the call site. These are public contracts that remain valid on modern JDKs. Consult the Javadoc for `MethodHandles.Lookup.findStatic`, `MethodType`, and `MethodHandle.invokeExact`/`invoke` for the exact JDK version you use.
