# publicLookup() and lookup() in Libraries: The Lookup-Creating Class Determines Access Scope

> **Chapter:** Lookup and Adapters  
> **Scope:** `java.lang.invoke.MethodHandles`, `MethodHandles.Lookup`, `MethodHandle`, and `MethodType` on Java 18 and modern JDKs. These are supported public APIs; this lesson does not treat them as brand-new features introduced only in Java 18.

## 1. Scenario: A Library Looks Up a Method on Behalf of an Application

Suppose application `demo.app.App` calls library `demo.lib.HandleLibrary` to look up a `static` method using `MethodHandles.Lookup.findStatic(...)`. The application has a `private static` method it wants to use internally. The library also has a private method of its own.

The key question: **if the library calls `MethodHandles.lookup()` inside a library method, whose privileges does the newly created `Lookup` carry?** The answer is **the class that actually executes the `MethodHandles.lookup()` call**, which here is `HandleLibrary`. Calling into the library from `App` does not make `lookup()` automatically become `App`'s lookup.

Conversely, `MethodHandles.publicLookup()` provides a lookup with public access rights, suitable for finding public members broadly accessible under Java and JPMS rules. It holds neither `App`'s nor `HandleLibrary`'s private privileges.

Three scenarios must be kept distinct:

| How `Lookup` Is Obtained | Class/Scope Determining Privileges | Practical Consequence |
| --- | --- | --- |
| `MethodHandles.lookup()` written in `App` | `App`, with privileges granted by the JVM under access rules | Can look up private members of `App` itself when signatures match |
| `MethodHandles.lookup()` written in `HandleLibrary` | `HandleLibrary`, **not** the class that just called the library | Cannot automatically look up private members of top-level class `App` |
| `MethodHandles.publicLookup()` | Public access independent of the caller's private privileges | Finds public members of public classes in appropriately exported packages; cannot be used for private members |

**Lesson Objectives:** predict and verify the privileges of each lookup; distinguish member-not-found errors from insufficient-privilege errors; know when to use public APIs, when to pass an explicit lookup, and why privileged lookups must be protected.

## 2. `Lookup` Is More Than a Name-Lookup Utility

A `MethodHandles.Lookup` object represents a **lookup context and access capability** determined by the JVM. When calling:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle handle = lookup.findStatic(
        SomeClass.class,
        "methodName",
        MethodType.methodType(String.class));
```

`findStatic` verifies the target class, name, method signature, and the lookup's privileges. If successful, the result is a `MethodHandle` bound to the corresponding method. For a `static` method with no arguments, `MethodType.methodType(String.class)` means `()String`.

### 2.1. `lookup()` Is Sensitive to the Direct Calling Class

In the expression `MethodHandles.lookup()`, the call site is located in **the exact class containing the expression**. There is no rule of "inheriting privileges" along the call stack:

```text
App.main()
  |
  +--> MethodHandles.lookup()
  |      Lookup.lookupClass() = App
  |
  +--> HandleLibrary.findWithLibraryLookup(...)
         |
         +--> MethodHandles.lookup()
                Lookup.lookupClass() = HandleLibrary
```

`lookup.lookupClass()` lets you observe the class serving as the lookup base. However, **knowing only the lookup class does not fully describe its privileges**: a lookup also has access modes and restrictions caused by modules or by transforming a lookup via `in(...)` or `privateLookupIn(...)`. Do not compare class names alone to deduce full privileges.

### 2.2. `publicLookup()` Has Only Public Scope

```java
MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
```

`publicLookup()` is useful when a library needs to discover a **public** entry point without requiring callers to hand over a privileged lookup. In a JPMS environment, a public class/member must also belong to a package that is **unconditionally exported** for `publicLookup()` to access it under the contract. An `exports pkg to some.module` grants access only to the named module; it is not equivalent to the package being accessible to the public lookup from everywhere.

This is especially important for plugin APIs: a public method in a class whose package is not exported does not automatically become accessible just because its modifier says `public`.

### 2.3. Errors at Lookup Time Differ From Errors at Invocation Time

| Phase | Example | Expected Outcome |
| --- | --- | --- |
| Lookup by name/signature | `findStatic` with wrong `MethodType` or no matching method | `NoSuchMethodException` |
| Permission check | Looking up a private method of another top-level class using an under-privileged lookup | `IllegalAccessException` |
| Handle invocation | `invokeExact` whose call-site type does not match `handle.type()` | `WrongMethodTypeException` |
| Target method body | Method is invoked and throws an exception itself | Target method's exception is propagated per the `MethodHandle` contract, without wrapping in `InvocationTargetException` like `Method.invoke` |

Do not treat all four cases as if they were method-lookup failures. A library should report enough error detail to distinguish a missing method, missing permissions, and an invocation-time signature mismatch.

## 3. Hands-On With Two Packages: App and Library

Create two Java files in the following layout:

```text
lookup-demo/
  src/
    demo/
      app/
        App.java
      lib/
        HandleLibrary.java
```

The example runs on the classpath (unnamed module) to focus on **the class that creates the Lookup**. Later sections examine additional constraints when running on the module path.

### 3.1. Library Code: `src/demo/lib/HandleLibrary.java`

```java
package demo.lib;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class HandleLibrary {
    private HandleLibrary() {
    }

    private static String internalValue() {
        return "library-only";
    }

    // Lookup created in the library class: lookupClass is HandleLibrary.
    public static Class<?> libraryLookupClass() {
        return MethodHandles.lookup().lookupClass();
    }

    // Looks up using the library's privileges, regardless of who called this method.
    public static MethodHandle findWithLibraryLookup(
            Class<?> owner, String name, MethodType type)
            throws NoSuchMethodException, IllegalAccessException {
        return MethodHandles.lookup().findStatic(owner, name, type);
    }

    // The library itself can find its own class's private method.
    public static String readOwnPrivate() throws Throwable {
        MethodHandle method = MethodHandles.lookup().findStatic(
                HandleLibrary.class,
                "internalValue",
                MethodType.methodType(String.class));
        return (String) method.invokeExact();
    }

    // Only for examples where caller and library trust each other.
    // The library uses the exact Lookup passed in by the caller.
    public static MethodHandle findWithSuppliedLookup(
            MethodHandles.Lookup supplied,
            Class<?> owner, String name, MethodType type)
            throws NoSuchMethodException, IllegalAccessException {
        return supplied.findStatic(owner, name, type);
    }
}
```

`findWithLibraryLookup` calls `MethodHandles.lookup()` directly inside `HandleLibrary`; its privileges **do not change** when `App`, another framework, or a unit test calls it. Conversely, `findWithSuppliedLookup` uses the lookup object received as a parameter, so its permission scope depends on what the caller deliberately passes in.

### 3.2. Application Code: `src/demo/app/App.java`

```java
package demo.app;

import demo.lib.HandleLibrary;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class App {
    private static int passed;

    private static String secret() {
        return "app-only";
    }

    public static String publicMessage() {
        return "public-message";
    }

    @FunctionalInterface
    private interface Action {
        void execute() throws Throwable;
    }

    private static void pass(String name, boolean condition) {
        if (!condition) {
            throw new AssertionError(name + ": unexpected result");
        }
        passed++;
        System.out.println("PASS " + name);
    }

    private static void expectFailure(
            String name, Class<? extends Throwable> type, Action action)
            throws Throwable {
        try {
            action.execute();
        } catch (Throwable actual) {
            if (!type.isInstance(actual)) {
                throw new AssertionError(name
                        + ": expected " + type.getName()
                        + ", got " + actual.getClass().getName(), actual);
            }
            pass(name, true);
            return;
        }
        throw new AssertionError(name + ": expected " + type.getName());
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup appLookup = MethodHandles.lookup();
        MethodHandles.Lookup publicOnly = MethodHandles.publicLookup();
        MethodType noArgsString = MethodType.methodType(String.class);

        pass("L01 app lookup class",
                appLookup.lookupClass() == App.class);
        pass("L02 library lookup class",
                HandleLibrary.libraryLookupClass() == HandleLibrary.class);

        MethodHandle publicHandle = publicOnly.findStatic(
                App.class, "publicMessage", noArgsString);
        pass("L03 public lookup calls public method",
                "public-message".equals((String) publicHandle.invokeExact()));

        MethodHandle selfPrivate = appLookup.findStatic(
                App.class, "secret", noArgsString);
        pass("L04 app lookup calls own private",
                "app-only".equals((String) selfPrivate.invokeExact()));

        expectFailure("L05 public lookup denies private",
                IllegalAccessException.class, () ->
                publicOnly.findStatic(App.class, "secret", noArgsString));

        expectFailure("L06 library lookup denies app private",
                IllegalAccessException.class, () ->
                HandleLibrary.findWithLibraryLookup(
                        App.class, "secret", noArgsString));

        expectFailure("L07 app lookup denies library private",
                IllegalAccessException.class, () ->
                appLookup.findStatic(
                        HandleLibrary.class, "internalValue", noArgsString));

        pass("L08 library lookup calls own private",
                "library-only".equals(HandleLibrary.readOwnPrivate()));

        // Intentionally passing an access capability into the library.
        MethodHandle supplied = HandleLibrary.findWithSuppliedLookup(
                appLookup, App.class, "secret", noArgsString);
        pass("L09 supplied lookup retains caller rights",
                "app-only".equals((String) supplied.invokeExact()));

        // in(...) changes the lookup class, without granting extra private access.
        MethodHandles.Lookup moved = appLookup.in(HandleLibrary.class);
        expectFailure("L10 in does not preserve app private",
                IllegalAccessException.class, () ->
                moved.findStatic(App.class, "secret", noArgsString));

        expectFailure("L11 wrong return type at lookup",
                NoSuchMethodException.class, () ->
                publicOnly.findStatic(App.class, "publicMessage",
                        MethodType.methodType(int.class)));

        expectFailure("L12 wrong invokeExact call-site type",
                WrongMethodTypeException.class, () -> {
                    int unused = (int) publicHandle.invokeExact();
                });

        System.out.printf("TOTAL=%d PASS=%d FAIL=0%n",
                passed, passed);
        System.out.println("java=" + Runtime.version());
    }
}
```

In case L10, `in(HandleLibrary.class)` changes the lookup class to a top-level class in a different package; `App`'s private access is dropped. `Lookup.in(...)` never grants additional privileges when moving to another class.

### 3.3. Compile and Run

With JDK 18 or later, from the `lookup-demo` directory, run:

```bash
javac -d out src/demo/lib/HandleLibrary.java src/demo/app/App.java
java -cp out demo.app.App
```

Paths using `/` are accepted by `javac` and `java` on common operating systems. Start a new JVM whenever you modify `.class` files, packaging layout, or module permission flags across test cases.

Example **expected** output (not a log captured at authoring time):

```text
PASS L01 app lookup class
PASS L02 library lookup class
PASS L03 public lookup calls public method
PASS L04 app lookup calls own private
PASS L05 public lookup denies private
PASS L06 library lookup denies app private
PASS L07 app lookup denies library private
PASS L08 library lookup calls own private
PASS L09 supplied lookup retains caller rights
PASS L10 in does not preserve app private
PASS L11 wrong return type at lookup
PASS L12 wrong invokeExact call-site type
TOTAL=12 PASS=12 FAIL=0
java=<JDK_VERSION>
```

Each `PASS` line corresponds to a specific behavior, including cases **expecting an exception**. If anything differs, the program stops with `AssertionError` and omits the summary line. The lesson does not hardcode runtime duration or PID values, as those only have meaning when collected from an actual JVM run.

## 4. Analyzing the Results: Who Created the Lookup and Who Provided the Privileges?

### 4.1. L01–L04: Lookup Identity and Public vs. Private

`App.main` calls `MethodHandles.lookup()`, so the lookup class is `App`. Inside `HandleLibrary.libraryLookupClass()`, `lookup()` is called in `HandleLibrary`, even though `App.main` is above it on the runtime call stack.

`publicLookup()` finds `App.publicMessage` because `App` is a public class in an accessible package in this classpath run. `appLookup` finds `App.secret` because it was created in the same class and retains private access. These are two valid paths with very different privilege scopes.

### 4.2. L05–L08: Private Access Does Not Travel Along the Call Stack

`publicLookup()` cannot access `App.secret`. Likewise, `HandleLibrary.findWithLibraryLookup(App.class, ...)` cannot use `App`'s private privileges, even though `App` itself is the caller of the library. Nor can `App` use its own lookup to access `HandleLibrary.internalValue` when the two classes are separate top-level classes.

In L08, the library calls `MethodHandles.lookup()` itself to create a handle to **its own** private method; that is an appropriate privilege. Thus the difference stems from **where the lookup is created**, not the method name or program call order.

### 4.3. L09: Passing a Lookup Is an Act of Granting a Capability

The library receives `appLookup` as an argument and calls `supplied.findStatic(...)`. When the caller intentionally hands over a lookup holding its own private privileges, the library is permitted to perform the operations that lookup allows. That is a **deliberate capability transfer**, not a mechanism by which the library grants itself more privileges.

In real applications, **hand a privileged lookup only to trusted components**. If a library only needs to invoke certain specific methods, an API accepting a selected `MethodHandle` or a callback reduces the privilege scope compared to passing the entire lookup object. Never return a privileged lookup from a public API to untrusted plugin code.

### 4.4. L10–L12: Narrowing Privileges and Two Kinds of Signature Mismatch

`lookup.in(otherClass)` creates a new lookup for the target class and may **lose privileges** compared to the original lookup. It does not become a lookup holding all privileges of `otherClass`. In L10, after switching classes, the lookup no longer holds `App`'s private access, so it cannot look up `App.secret`.

For L11, `publicMessage()` returns `String`, so requesting a method returning `int` causes `findStatic` to fail with `NoSuchMethodException`. That is a **signature lookup error**.

For L12, `publicHandle` has type `()String`, while the `invokeExact` call site expects an `int` result, throwing `WrongMethodTypeException`. That is a **call-site type error**. `invokeExact` does not convert the result type automatically because the signature at the call site must match exactly.

## 5. JPMS Boundaries: `public` and Public-to-All Are Not the Same

The example above ran on the classpath, where both classes belong to the unnamed module. When packaged as **named modules**, you must also verify `requires`, `exports`, `opens`, and the relationship between the lookup class's module and the target class's module.

For example, an unconditionally exported public API:

```java
module sample.api {
    exports sample.api;
}
```

If `sample.api` contains a public class and a public static method, `publicLookup()` can find that method when other access conditions and the signature are valid.

By contrast:

```java
module sample.api {
    exports sample.api to sample.client;
}
```

With a **qualified export**, public access is granted only to the listed module. A `Lookup` created inside `sample.client` can leverage the appropriate module privileges, whereas `publicLookup()` does not turn a qualified export into universal public export for all modules. Having a method declared `public` is not enough to bypass JPMS rules.

For private members in another module, `privateLookupIn(targetClass, callerLookup)` can be used under conditions permitted by the specification, typically involving the target package being `opens` to the calling module and the source lookup holding appropriate privileges. **`privateLookupIn` is not a way to bypass encapsulation**: if privileges are missing or the module does not open the required package, the operation can fail with `IllegalAccessException`.

Practical decision table:

| Library Need | Appropriate Approach | Conditions to Verify |
| --- | --- | --- |
| Call `public static` in an openly exported API | `MethodHandles.publicLookup().findStatic(...)` | Public class/member, appropriate package export, exact signature |
| Call `private static` of the library class itself | `MethodHandles.lookup()` in the library class | Member is within the lookup's permitted scope |
| Call `private static` of the application | Have the application call directly or explicitly supply a handle/callback; pass a lookup only when needed | Do not grant broad privileges to untrusted libraries |
| Grant access across named modules you own | Declare `opens`/`exports` explicitly; consider `privateLookupIn` where appropriate | Verify lookup privileges, module reads, and package opens per Javadoc |
| Only want to reduce privileges of a lookup | Choose `publicLookup()` or appropriate narrowing APIs (`in`, `dropLookupMode`) | Do not assume the transformed lookup retains all access modes |

## 6. Why Simply Switching to `MethodHandle` Does Not Solve Access Issues

Some developers switch from `Method.invoke` to `MethodHandle` expecting private/module restrictions to vanish. In reality, both are public APIs that respect access control rules, even though their checking mechanisms and invocation models differ:

- `Class.getDeclaredMethod(...)` can **find** a private method, but `Method.invoke(...)` may not be permitted to call it without appropriate access rights.
- `Lookup.findStatic(...)` checks permissions while looking up the method to create a `MethodHandle`; a lookup from a class without sufficient privileges can throw `IllegalAccessException`.
- Obtaining a callable handle means holding a bound **access capability**. Therefore, passing handles between components also requires considering trust boundaries.
- `MethodHandle.invokeExact` enforces the call-site signature; switching to `invoke` only changes the permitted type adaptation rules—**it never lets an under-privileged lookup magically find a private method**.

Java 18 introduced JEP 416 to reimplement core reflection on top of method handles, but that is an **internal implementation** change. It does not make `MethodHandles.lookup()` stop depending on the lookup-creating class, nor does it let `publicLookup()` call private members.

## 7. Common Mistakes When Writing Libraries With Method Handles

| Symptom | Likely Cause | How to Check / Fix |
| --- | --- | --- |
| Library cannot find caller's private method | `lookup()` was created inside the library class | Check `lookupClass()`; redesign the public API or pass an explicitly granted handle |
| `publicLookup()` fails on a `public` method | Class is not public, package is not unconditionally exported, or signature is wrong | Check owner, module/package visibility, and `MethodType` |
| `findStatic` throws `NoSuchMethodException` | Wrong name, parameter types, return type, or target method does not match descriptor | Compare exact `MethodType` and whether the member is `static` |
| `findStatic` throws `IllegalAccessException` | Member exists, but lookup lacks privileges or crosses a module boundary | Inspect lookup-creating class and module declarations; do not grant broad flags arbitrarily |
| `invokeExact` throws `WrongMethodTypeException` | Argument or return type at the call site does not match `handle.type()` | Check `handle.type()` and casts at the call site |
| `lookup.in(Target.class)` cannot open `Target`'s privates | `in` can drop privileges; it does not grant `Target`'s private access | Design an appropriate API or use `privateLookupIn` when conditions allow |
| Unit tests accidentally access private members | Test fixture is a nested class in the same nest, or tests run with different privileges than production | Use a separate top-level class and test under the same module configuration as production |

Another common mistake is building a library API that accepts arbitrary class and method names directly and uses a high-privilege lookup for every request. That design increases the set of members that can be invoked unintentionally. A library should constrain the permitted API surface, validate inputs, and operate with the smallest capability suitable for the goal.

## 8. Verification Matrix for JDK Upgrades

To compare Java 18 behavior with a newer JDK, run the example on each JVM version while keeping the source code and classpath configuration identical. When switching to the module path, record a separate module permission matrix instead of comparing two environments with different access conditions.

| ID | Case | Expected Result |
| --- | --- | --- |
| L01 | `lookup()` created in `App` | `lookupClass() == App.class` |
| L02 | `lookup()` created in `HandleLibrary` | `lookupClass() == HandleLibrary.class` |
| L03 | `publicLookup()` looks up public static in accessible public class | Found and invoked |
| L04 | `App` looks up its own private static | Succeeds |
| L05 | `publicLookup()` looks up `App`'s private static | `IllegalAccessException` |
| L06 | Lookup created in library looks up `App`'s private static | `IllegalAccessException` |
| L07 | Lookup created in `App` looks up library's private static | `IllegalAccessException` |
| L08 | Lookup created in library looks up library's own private static | Succeeds |
| L09 | Application deliberately passes its lookup to trusted library | Library uses the exact granted privileges |
| L10 | `appLookup.in(HandleLibrary.class)` looks up `App`'s private static | `IllegalAccessException` |
| L11 | `findStatic` requests wrong return type | `NoSuchMethodException` |
| L12 | `invokeExact` requests wrong result type | `WrongMethodTypeException` |

**Reporting:** record `java -version`, the compile command, the run command, stdout/stderr, and exit code. Do not rely on stack trace ordering or exception message text as pass criteria because internal details may vary across JDK releases.

## 9. Self-Check Questions

1. When `App` calls `HandleLibrary.findWithLibraryLookup(...)`, why does `MethodHandles.lookup()` in the library not receive `App`'s private privileges?
2. Can `publicLookup()` access a `public` method in a named module that only has `exports ... to sample.client`? Why or why not?
3. What is the difference between **passing a `Lookup`** and **passing a specific `MethodHandle`** to a library?
4. When does `findStatic` throw `NoSuchMethodException`, when does it throw `IllegalAccessException`, and when does `invokeExact` throw `WrongMethodTypeException`?
5. Why is `lookup.in(otherClass)` not a way to gain private access to `otherClass`?
6. If moving from the classpath to the module path causes a public lookup case to fail, how should you inspect `exports`/`opens` and module relationships?

**Key Takeaways:** The privileges of `MethodHandles.lookup()` are tied to **the class where that call is executed**. A library does not automatically inherit its caller's privileges by placing `lookup()` inside library code. `publicLookup()` is for public scope; deeper access requires the caller or owning module to provide an explicit capability or appropriate access policy. Cross-check the Javadoc for `MethodHandles.lookup`, `publicLookup`, `Lookup.lookupClass`, `Lookup.findStatic`, `Lookup.in`, and `privateLookupIn` on the actual JDK version in use.
