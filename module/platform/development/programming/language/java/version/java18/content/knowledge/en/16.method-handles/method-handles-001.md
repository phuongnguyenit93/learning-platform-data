# MethodHandle as a Typed Execution Reference and Its Relationship with Core Reflection Since Java 18

## 1. Objectives and Context

In the **MethodHandle** chapter of the `JAVA_VERSION_JAVA18` module, we explore a way to represent dynamic execution operations with an **explicit invocation type**: `java.lang.invoke.MethodHandle`. This knowledge continues to apply on modern JDKs whenever an application needs to invoke methods, access members, or build call dispatchers based on runtime data types.

After this lesson, you will be able to:

- Explain how a `MethodHandle` represents **an invocable operation** and why every handle is associated with a `MethodType`.
- Create handles using `MethodHandles.Lookup` for `static` methods, instance methods, and getters; distinguish between the method type used during lookup and the resulting handle's type after lookup.
- Compare `invokeExact`, `invoke`, `asType`, and `bindTo` through standalone runnable examples.
- Distinguish access checks when **acquiring a handle** from **type mismatch errors when invoking a handle**.
- Understand accurately the relationship between `MethodHandle` and core reflection reimplemented in Java 18 (JEP 416).

**Historical clarification:** `MethodHandle` has existed since Java 7. **Java 18 did not introduce this API for the first time**; JEP 416 in Java 18 reimplemented parts of core reflection on top of method handles and variable handles. This lesson uses only supported public APIs, avoiding internal access techniques or assumptions about JDK implementation details.

## 2. Concept: A Typed Execution Reference

A `MethodHandle` is an invocable object that directly represents an underlying operation such as invoking a method, instantiating an object, or reading/writing a field, depending on how the handle was obtained. Do not think of it merely as a string method name: the handle already carries the **target operation** along with parameter and return types.

Three concepts commonly appear together:

| Component | Role |
| --- | --- |
| `MethodHandle` | An object representing an executable operation; invoked via `invokeExact`/`invoke` or combinator methods. |
| `MethodType` | Describes the return type and parameter type list of a handle, for example `(int,int)int` or `(Counter,int)int`. |
| `MethodHandles.Lookup` | An object used to find or create handles within the **access privileges of the class that created the lookup**. |

Suppose we have the method:

```java
public static int add(int left, int right) {
    return left + right;
}
```

To look up that method, you can use:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodType signature = MethodType.methodType(
        int.class, int.class, int.class);

MethodHandle handle = lookup.findStatic(
        Example.class, "add", signature);
```

Here `Example` is the name of the class containing `add` in this illustrative scenario. `MethodType.methodType(int.class, int.class, int.class)` means **returns `int`, takes two `int` parameters**; the first argument to `methodType` is always the **return type**, not the receiver.

With `handle.type()`, we can inspect the handle's invocation contract:

```text
(int,int)int
```

`MethodType` describes **JVM types**, carrying neither variable names `left`/`right`, nor the method name `add`, nor generic information like `List<String>`. A handle can have adapters applied to it, producing a new handle with a different type while still targeting the underlying operation.

## 3. From `Lookup` to Handle: Static, Instance, and Field

### 3.1. Looking up a `static` method

```java
MethodHandle add = MethodHandles.lookup().findStatic(
        Example.class,
        "add",
        MethodType.methodType(int.class, int.class, int.class));
```

Because `add` is `static`, the handle's type is `(int,int)int`. Invoking the handle does not require an `Example` instance as a receiver.

### 3.2. Looking up an instance method

Suppose the `Counter` class has:

```java
int increase(int amount) {
    return amount;
}
```

Looking up the handle:

```java
MethodHandle increase = MethodHandles.lookup().findVirtual(
        Counter.class,
        "increase",
        MethodType.methodType(int.class, int.class));
```

The `MethodType` passed to `findVirtual` describes the **declared parameters of the method and its return type**, without the receiver. However, the **returned handle's type** includes the receiver in the first position:

```text
(Counter,int)int
```

Therefore, the corresponding call has the form `increase.invokeExact(counter, 5)`, where `counter` is an instance of `Counter`.

### 3.3. Accessing a field via a handle

The factory methods `findGetter`, `findSetter`, `findStaticGetter`, and `findStaticSetter` create handles for field read/write operations, with signatures reflecting the receiver and field type.

For example:

```java
MethodHandle getter = lookup.findGetter(
        Counter.class, "value", int.class);
```

If `value` is an instance field of type `int`, the handle has type `(Counter)int`. This is an **executable read-operation** type, unlike the metadata object `java.lang.reflect.Field`.

Modern JDKs also provide `VarHandle` to represent variable access modes. When a problem requires field access operations with explicit memory or synchronization semantics, study `VarHandle` separately; do not assume every field operation should use `MethodHandle`.

## 4. `invokeExact`: Strict Invocation Type Checking

`invokeExact` is a **signature-polymorphic** method. The Java compiler determines the invocation type from the **argument types at the call site** and the **result type expected by the calling code**. To succeed, that type must match `MethodHandle.type()` **exactly**.

For example, given a handle with type `(int,int)int`:

```java
int sum = (int) add.invokeExact(2, 3);  // OK: (int,int)int
```

The following case does not require the same return type:

```java
long sum = (long) add.invokeExact(2, 3); // WrongMethodTypeException
```

Even though Java has widening conversion `int → long`, `invokeExact` **does not automatically adapt** the handle's return type. The call-site type in the second statement is `(int,int)long`, whereas the handle's actual type is `(int,int)int`.

Similarly, passing `Integer` where `int` is required is not an exact match in the sense of `invokeExact`. Use the exact primitive or explicitly adapt the handle when type changes are needed.

Remember that the **return type** is also checked: calling `add.invokeExact(2, 3);` as a standalone statement discarding the result requests a `void` return type, so it is invalid for a handle returning `int`.

## 5. `invoke`, `asType`, and `bindTo`: Controlled Adaptation

### 5.1. `invoke` adapts the invocation type

`invoke` is also signature-polymorphic, but it can apply conversions permitted by `MethodHandle.asType`. For example, with `add` having type `(int,int)int`:

```java
long result = (long) add.invoke(2, 3); // 5L
```

Here the call site expects `(int,int)long`; widening the result `int → long` can be performed according to adaptation rules. Do not treat `invoke` as "try any type" or assume it can automatically parse a string `"3"` into an `int`. Unsupported conversions can result in `WrongMethodTypeException` or runtime type errors, depending on the case.

### 5.2. `asType` returns an adapted handle

To explicitly specify the desired type, use `asType`:

```java
MethodHandle asLong = add.asType(
        MethodType.methodType(long.class, int.class, int.class));

System.out.println(asLong.type()); // (int,int)long
long result = (long) asLong.invokeExact(4, 5); // 9
```

`asType` **does not mutate the original `add` object**. It returns a different handle that performs the adaptation upon invocation. If no valid conversion exists between the types, creating the adapted handle may throw `WrongMethodTypeException`. A type-valid conversion can still lose precision, such as converting large integer values to floating-point numbers.

### 5.3. `bindTo` pre-binds the first reference argument

If `increase` has type `(Counter,int)int`, you can fix the receiver:

```java
Counter counter = new Counter(10);
MethodHandle bound = increase.bindTo(counter);
System.out.println(bound.type()); // (int)int
int value = (int) bound.invokeExact(5);
```

`bindTo` takes a **reference argument** matching the handle's first parameter. In the example, `Counter` is a reference type, so this is valid. After binding, the caller no longer passes the receiver. For more complex compositions, `MethodHandles` provides additional combinators such as `insertArguments`, `filterArguments`, `guardWithTest`, and `permuteArguments`; learn those after mastering the basic type rules.

## 6. Complete Runnable Example: `MethodHandleIntro.java`

The following example uses only the standard library and syntax supported on JDK 18+.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.lang.reflect.Method;

public final class MethodHandleIntro {

    public static int add(int a, int b) {
        return a + b;
    }

    static final class Counter {
        private int value;

        Counter(int initial) {
            this.value = initial;
        }

        int increase(int amount) {
            value += amount;
            return value;
        }
    }

    public static void main(String[] args) throws Throwable {
        System.out.println("JDK: " + Runtime.version());

        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodType addType =
                MethodType.methodType(int.class, int.class, int.class);

        // Static handle: (int,int)int
        MethodHandle add = lookup.findStatic(
                MethodHandleIntro.class, "add", addType);

        System.out.println("add type: " + add.type());
        int exact = (int) add.invokeExact(2, 3);
        System.out.println("invokeExact: " + exact); // 5

        long adaptedCall = (long) add.invoke(2, 3);
        System.out.println("invoke adapted return: " + adaptedCall); // 5

        MethodHandle longResult = add.asType(
                MethodType.methodType(long.class, int.class, int.class));
        long explicitAdaptation = (long) longResult.invokeExact(4, 5);
        System.out.println("asType result: " + explicitAdaptation); // 9

        try {
            long wrong = (long) add.invokeExact(2, 3);
            throw new AssertionError("Expected WrongMethodTypeException: "
                    + wrong);
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrong invokeExact: "
                    + expected.getClass().getSimpleName());
        }

        // Virtual handle: (Counter,int)int
        MethodHandle increase = lookup.findVirtual(
                Counter.class, "increase",
                MethodType.methodType(int.class, int.class));

        Counter counter = new Counter(10);
        System.out.println("increase type: " + increase.type());

        int next = (int) increase.invokeExact(counter, 5);
        System.out.println("increase: " + next); // 15

        MethodHandle bound = increase.bindTo(counter);
        System.out.println("bound type: " + bound.type());
        int afterBind = (int) bound.invokeExact(2);
        System.out.println("bound increase: " + afterBind); // 17

        MethodHandle getter = lookup.findGetter(
                Counter.class, "value", int.class);
        int fieldValue = (int) getter.invokeExact(counter);
        System.out.println("getter: " + fieldValue); // 17

        // Compare with the core reflection invocation style.
        Method method = MethodHandleIntro.class.getDeclaredMethod(
                "add", int.class, int.class);
        Object reflected = method.invoke(null, 2, 3);
        System.out.println("Method.invoke result class: "
                + reflected.getClass().getSimpleName()); // Integer
        System.out.println("Method.invoke value: " + reflected); // 5
    }
}
```

Run from the directory containing the file:

```shell
java -version
javac -version
javac -encoding UTF-8 MethodHandleIntro.java
java MethodHandleIntro
```

Key output lines to observe (the JDK version depends on your machine):

```text
add type: (int,int)int
invokeExact: 5
invoke adapted return: 5
asType result: 9
wrong invokeExact: WrongMethodTypeException
increase type: (MethodHandleIntro$Counter,int)int
increase: 15
bound type: (int)int
bound increase: 17
getter: 17
Method.invoke result class: Integer
Method.invoke value: 5
```

The displayed name of `Counter` inside `MethodType.toString()` may use its binary name form (`MethodHandleIntro$Counter`). Tests should assert **parameter counts/types, return type, and results** rather than relying on a hardcoded formatted class-name string.

**Why can `Lookup` read `private int value`?** `Counter` is a nested class inside `MethodHandleIntro`; they are **nestmates**, so a lookup created in the enclosing class has appropriate access privileges for private members of the nested class. This case does not demonstrate crossing module boundaries.

## 7. Access Privileges: `Lookup` Is Not a Protection Bypass Switch

`MethodHandles.lookup()` creates a `Lookup` carrying access privileges appropriate to the caller class. When calling `findStatic`, `findVirtual`, `findGetter`, or `findConstructor`, the JVM checks the lookup's access rights to the target member.

- If the method or field does not exist with the requested name/signature, the lookup operation may throw `NoSuchMethodException` or `NoSuchFieldException`.
- If the lookup lacks access permission for the target, the lookup operation may throw `IllegalAccessException`.
- If the handle is found but the call site mismatches its type, `invokeExact` may throw `WrongMethodTypeException`.
- If the target operation itself throws an exception, invoking through the handle propagates that exception to the caller; calling code must handle it appropriately.

With named modules, **`exports` and `opens` serve different roles**:

| Scenario | API to Consider | Typical Conditions |
| --- | --- | --- |
| Invoking a `public` member of a `public` class in an exported package | `MethodHandles.lookup().findVirtual(...)` or `publicLookup()` when appropriate | The class/field/method must actually be publicly accessible and the package exported to the caller. |
| Finding a private member of a class in the **same module**, when the lookup has sufficient privileges | `lookup` or `privateLookupIn` when appropriate | Still governed by the caller class's access rights; does not mean every class in the same module can directly read private members. |
| Deep access into a package in **another module** | `MethodHandles.privateLookupIn(Target.class, lookup)` | The target package must be **opened** to the caller module and the source lookup needs appropriate privileges. |
| Package in another module not exported/opened in the right scope | No valid handle lookup exists to arbitrarily bypass protection | Requires a public API or intentional module descriptor configuration. |

Suppose a module `library` has the declaration:

```java
module library {
    exports lib.api;
    opens lib.internal to tool;
}
```

Module `tool` has `requires library;`, and can use `privateLookupIn` on classes in `lib.internal` when the required access conditions are satisfied. `opens lib.internal to tool` grants deep reflection capability to module `tool`; it does **not** make `lib.internal` a package from which public APIs can be imported by `tool`. Do not add broad module-opening flags just to make an example run.

A successfully acquired handle carries the capability to invoke its target within the privileges granted at creation time. Passing a handle to other code may grant execution capability for that operation; therefore avoid inadvertently leaking handles to sensitive members in library or plugin designs.

## 8. Comparing `MethodHandle` with `Method.invoke`

Both are dynamic invocation mechanisms, but the two APIs have different goals and contracts:

| Criterion | `MethodHandle` | `java.lang.reflect.Method` |
| --- | --- | --- |
| Primary representation | An executable operation typed by `MethodType`. | Method metadata: name, modifiers, parameters, annotations, etc. |
| Acquisition | `MethodHandles.Lookup` and appropriate factory methods. | `Class.getMethod`/`getDeclaredMethod` and reflection APIs. |
| Invocation typing | `invokeExact` requires an exact match; `invoke` permits rule-based adaptation. | `invoke(Object, Object...)` takes arguments as `Object`/`Object[]`; performs checks and conversions per the reflection contract. |
| Primitive result | Can return primitives directly according to `MethodType`. | Primitive results are boxed when returned as `Object`. |
| Exceptions from target code | Propagated directly through the handle call. | Wrapped inside `InvocationTargetException`. |
| Member access | `Lookup` privileges are checked when creating the handle. | Privileges are evaluated under the reflection contract and `AccessibleObject` configuration. |
| Composition operations | `asType`, `bindTo`, and combinators build invocation pipelines. | Primarily provides metadata and a direct reflective invocation interface. |

Example distinguishing exception behavior:

```java
public static void fail() {
    throw new IllegalStateException("boom");
}
```

If a handle for `fail` is found and invoked with the right type, `IllegalStateException` is propagated directly. With `Method.invoke`, the target method's `IllegalStateException` is placed inside `InvocationTargetException.getCause()`. This affects how error handling is designed when building frameworks.

Do not assume `MethodHandle` is always faster than reflection in every measurement. Performance depends on call-site stability, JIT optimizations, handle kind, conversion overhead, warmup conditions, and benchmarking methodology. On modern JDKs, core reflection and method handles even share parts of their internal machinery.

## 9. Exact Relationship with Java 18 and JEP 416

**JEP 416 — Reimplement Core Reflection with Method Handles** is an implementation change in Java 18. It makes `java.lang.reflect` internals inside the JDK rely on `java.lang.invoke` facilities: method handles for method and constructor invocations, and variable handles for field access.

This carries important conceptual implications:

1. **The reflection API is not replaced by a new API.** Users still have `Method.invoke`, `Constructor.newInstance`, and `Field.get`/`set` with their public contracts.
2. **`MethodHandle` was not created by Java 18.** JEP 416 changed core reflection's implementation to leverage existing infrastructure.
3. **Do not infer public contracts from implementation details.** Using handles internally does not give `Method.invoke` the same return typing or exception wrapping behavior as `invokeExact`.
4. **Verify on the actual JDK you use.** Measuring performance or behavior on one runtime does not represent every JDK; check `java -version`, inspect module configuration, and write tests against public contracts.

High-level relationship diagram:

```text
Your application
   |                                   |
   v                                   v
java.lang.reflect                    java.lang.invoke
Method / Constructor / Field          MethodHandle / VarHandle
   |                                   ^
   |  JEP 416 (Java 18): reimplemented |
   +-----------------------------------+
                     |
                     v
          JVM/JDK execution mechanism
```

The diagram illustrates the architectural idea, not fixed details of the entire JVM optimization pipeline.

## 10. Common Pitfalls and How to Diagnose Them

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `WrongMethodTypeException` at `invokeExact` | Argument types or **result type at the call site** do not match `handle.type()`. | Print `handle.type()`; check the result cast, primitive/reference types, and receiver. |
| `WrongMethodTypeException` on `asType` | No supported conversion exists between the original type and the new type. | Compare each parameter, the return type, and `asType` rules. |
| `ClassCastException` on `invoke` | A reference conversion exists at the type level, but the runtime value is incompatible. | Check the actual object type and the requested conversion. |
| `NoSuchMethodException` from `findStatic`/`findVirtual` | Wrong name, wrong `MethodType`, or mixing up static and instance. | Inspect the actual signature; remember not to include the receiver in the `methodType` passed to `findVirtual`. |
| `IllegalAccessException` during handle lookup | `Lookup` lacks permission for the member/module. | Check the class that created the lookup, visibility, `exports`, `opens`, and JPMS setup. |
| `ClassCastException` after `Method.invoke` | Primitive result was boxed into a wrapper and cast to the wrong wrapper type. | Check the field/method return type and actual wrapper type. |
| Handle has a bound receiver, yet caller still passes receiver | `bindTo` already removed the first parameter from the handle's type. | Print `bound.type()` again after binding. |

Additional note: `MethodHandle.invokeExact` and `invoke` are declared to throw `Throwable`. In pedagogical examples, `main(...) throws Throwable` keeps the code concise. In real applications, catch or declare exceptions appropriate to the target operation instead of masking programming errors when using handles.

## 11. Practice Exercises

1. Run `MethodHandleIntro.java` on your current JDK, recording `java -version`, `add.type()`, `increase.type()`, and `bound.type()`.
2. Change `int exact = (int) add.invokeExact(2, 3);` to `long exact = (long) add.invokeExact(2, 3);`, and re-run to confirm `WrongMethodTypeException`. Explain why `int → long` works with `invoke` but is not applied automatically with `invokeExact`.
3. Create a getter handle for `Counter.value` and a setter handle with `findSetter`, write the value `42`, and read it back. Predict the setter's `(Counter,int)void` signature before calling it.
4. Use `MethodHandles.lookup().findStatic` to look up a nonexistent method or wrong signature. Contrast `NoSuchMethodException` at lookup time with `WrongMethodTypeException` at invocation time.
5. Write a method that executes `throw new IllegalStateException("boom")`, invoke it via `MethodHandle` and `Method.invoke`, and compare the exception form observed by the caller.
6. Explain why using `MethodHandle` in application code does not require Java 18, yet when studying **how the JDK implements core reflection**, Java 18/JEP 416 is a key milestone.

### Self-Check

**Question 1.** Is `MethodHandle` simply a renamed `Method`?

**Answer:** No. `MethodHandle` is an execution reference with a specific invocation type; `Method` is reflection metadata with an `invoke(Object, Object...)` interface. Their return, conversion, and exception contracts differ.

**Question 2.** For `findVirtual(Counter.class, "increase", methodType(int.class, int.class))`, what is the resulting handle's type?

**Answer:** `(Counter,int)int`. The receiver `Counter` is prepended before the declared `int` parameter.

**Question 3.** Does `invokeExact` automatically widen an `int` result type to `long`?

**Answer:** No. The call must match `handle.type()` exactly. You can use `invoke` when the adaptation is valid, or create a new handle via `asType`.

**Question 4.** Did Java 18 introduce `MethodHandle` for the first time?

**Answer:** No. The API dates back to Java 7; JEP 416 in Java 18 changed the implementation of core reflection to rely on method handles and variable handles.

**Question 5.** Can `Lookup` be used to read a private field of any named module?

**Answer:** No. A lookup carries the caller's privileges; cross-module deep access also depends on `opens` and the conditions of `privateLookupIn`. Do not use method handles to bypass access control.

## 12. References

- OpenJDK JEP 416 — *Reimplement Core Reflection with Method Handles*: https://openjdk.org/jeps/416
- Java SE API — `MethodHandle`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html
- Java SE API — `MethodHandles.Lookup`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html
- Java SE API — `MethodType`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html
- Java SE API — `java.lang.reflect.Method`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html

The Java SE 25 links illustrate the API documentation of a modern JDK. When running and verifying examples, cross-check against the **Javadoc for the exact JDK version you are using**, especially when evaluating performance, module access rules, or exception details.
