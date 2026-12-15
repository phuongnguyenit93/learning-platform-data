# Instantiating Objects via Constructor Method Handles of a Hidden Class (Java 15+)

> **Parent topic: Hidden class definition.** Java 15 introduced the `MethodHandles.Lookup.defineHiddenClass()` API to define a class that exists solely as a runtime class and cannot be looked up via an ordinary binary name. Once you have the `Class<?>` of this class, you can still **invoke constructors and create instances** using `MethodHandles.Lookup.findConstructor()` and `MethodHandle`. This lesson uses APIs supported in modern Java, with examples runnable on Java 17+.

## Objectives

After completing this lesson, you will be able to:

1. Explain why a hidden class can still instantiate objects even though `new HiddenClass(...)` cannot be written in ordinary Java source code.
2. Create a hidden class from class-file bytes and obtain a `Lookup` capable of accessing constructors.
3. Distinguish the **constructor signature used for lookup** from the **actual type of the constructor method handle**.
4. Use `findConstructor()` to access both no-arg constructors and parameterized constructors, including `private` ones when `Lookup` has sufficient privileges.
5. Invoke constructors using `invokeWithArguments()`, `invoke()`, or `invokeExact()` after properly adapting the return type.
6. Recognize `NoSuchMethodException`, `IllegalAccessException`, `WrongMethodTypeException`, and errors related to class-file bytes or class initialization.
7. Design factories that do not depend on runtime names and do not rely on casting to the original template class.

## 1. What Is Special About a Hidden Class's Constructor?

For an ordinary class `Widget`, Java code can write `new Widget("x")` because the compiler can embed class and constructor references in bytecode. With a **hidden class**, the class is created at runtime from bytes; it **has no valid binary name** for ordinary Java code or `Class.forName()` to look up by name.

However, after calling:

~~~java
// Illustrative code snippet inside a method, not a standalone program.
MethodHandles.Lookup hiddenLookup =
    MethodHandles.lookup().defineHiddenClass(classBytes, false);

Class<?> hiddenType = hiddenLookup.lookupClass();
~~~

`hiddenType` is a real `Class<?>` object representing the defined hidden class. It can have constructors, fields, and methods, and instantiate objects like many other runtime classes. The difference is that we **access it through a capability** (`Lookup`/`MethodHandle`), rather than naming a nonexistent binary name.

**Nature of a constructor method handle:** A `MethodHandle` produced by `findConstructor()` represents the combined operation **allocate object + invoke constructor**. When invoking the handle, it returns a reference to the new instance. You **do not need** to allocate the instance separately first and then "re-invoke" the constructor.

### 1.1. Operation Diagram

~~~text
.class bytes in the same package as the lookup class
                     |
                     v
MethodHandles.lookup()
  .defineHiddenClass(bytes, initialize)
                     |
                     v
Lookup on hidden class ----- lookupClass() ----> Class<?> hiddenType
          |
          | findConstructor(hiddenType, MethodType(void.class, ...))
          v
MethodHandle constructor factory
  type() = (... parameters ...) -> hiddenType
          |
          | invokeWithArguments / invoke / asType + invokeExact
          v
Object instance ----> hiddenType.isInstance(instance) == true
          |
          | method handle to instance method, appropriate reflection, ...
          v
Result of object behavior
~~~

## 2. Participating APIs

| Component | Role | What to remember |
| --- | --- | --- |
| `MethodHandles.lookup()` | Creates a `Lookup` with privileges of the **calling class** | It is a privileged capability; do not distribute indiscriminately |
| `Lookup.defineHiddenClass(bytes, initialize, options...)` | Defines a hidden class from class-file bytes | Requires a full-privilege lookup and bytes in the right runtime package |
| `hiddenLookup.lookupClass()` | Gets the `Class<?>` object of the new hidden class | No binary name needed |
| `hiddenType.isHidden()` | Checks whether this is a hidden class | Use the API instead of parsing name suffixes |
| `hiddenLookup.findConstructor(hiddenType, ctorSignature)` | Creates a method handle to instantiate objects | `ctorSignature` has **return type = void.class** |
| `MethodHandle.type()` | Reports the signature **of the found handle** | Return type here is **hiddenType**, not `void` |
| `handle.invokeWithArguments(args...)` | Invokes flexibly from an argument list | Returns `Object`, performs type adaptation |
| `handle.invoke(args...)` | Invokes according to call-site types, permitting certain `asType` conversions | Differs from `invokeExact` |
| `handle.invokeExact(args...)` | Invokes with a **call-site type matching `handle.type()` exactly** | Hidden return type requires an adapter if it cannot be named directly in Java source |
| `handle.asType(methodType(...))` | Creates an adapter with the desired signature | Allows adapting a hidden return type to `Object` |

### 2.1. Why Must Looking Up a Constructor Use `void.class`?

Suppose a hidden class has a constructor declared in the class file equivalent to:

~~~java
private Blueprint(String word, int count) { ... }
~~~

You look it up using the signature of a **JVM constructor**:

~~~java
MethodType.methodType(void.class, String.class, int.class)
~~~

Constructors in bytecode have the special name `<init>` and a descriptor with **return type `V` (void)**. Hence `Lookup.findConstructor(refc, type)` requires `type.returnType() == void.class`.

However, the **handle returned** by `findConstructor` has the type:

~~~text
(String, int) -> hiddenType
~~~

because it represents an **object-creation factory**. This is not a contradiction:

- **Type used for lookup:** `(String, int)void`.
- **Type of the resulting method handle:** `(String, int)HiddenClass`.

If you pass `MethodType.methodType(hiddenType, String.class, int.class)` as the constructor lookup argument, you have confused those two concepts.

### 2.2. Zero-Arg and Parameterized Constructors

For example, a class file has two constructors:

~~~java
private Blueprint() {
    this("ready", 1);
}

private Blueprint(String word, int count) {
    // Initialize state
}
~~~

You look them up in turn:

~~~java
// Variables hiddenLookup and hiddenType already exist.
// This is only an illustrative snippet, not a standalone Java file.
MethodHandle noArgs = hiddenLookup.findConstructor(
    hiddenType,
    MethodType.methodType(void.class)
);

MethodHandle withArgs = hiddenLookup.findConstructor(
    hiddenType,
    MethodType.methodType(void.class, String.class, int.class)
);
~~~

Constructor overloads are distinguished by the **exact** parameter type list. Do not look up constructors only by parameter count or from the `<init>` name via string concatenation.

## 3. Complete Example: Creating Instances with Constructor Method Handles

The example uses no external libraries. To have real `.class bytes` without needing a separate bytecode generator, the program compiles a normal nested class `Blueprint` and then reads its own `HiddenConstructorDemo$Blueprint.class` file as a **template**. Calling `defineHiddenClass()` creates a **new class, distinct from `Blueprint.class`**, even though it uses the same initial class-file content.

Both belong to package `demo.hidden` to satisfy the **same runtime package** constraint of `defineHiddenClass()`.

### 3.1. Preparing the File

Create:

~~~text
src/demo/hidden/HiddenConstructorDemo.java
~~~

**Complete source code — Java 17+:**

~~~java
package demo.hidden;

import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class HiddenConstructorDemo {
    static class Blueprint {
        private final String word;
        private final int count;

        private Blueprint() {
            this("ready", 1);
        }

        private Blueprint(String word, int count) {
            this.word = word;
            this.count = count;
        }

        private String render() {
            return word.repeat(count);
        }
    }

    public static void main(String[] args) throws Throwable {
        // Read class-file bytes compiled by javac.
        byte[] bytes;
        try (InputStream stream = Blueprint.class.getResourceAsStream(
                "HiddenConstructorDemo$Blueprint.class")) {
            if (stream == null) {
                throw new IllegalStateException("Missing Blueprint.class");
            }
            bytes = stream.readAllBytes();
        }

        // New class defined at runtime, with no binary name.
        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(bytes, false);
        Class<?> hiddenType = hiddenLookup.lookupClass();

        // Constructor signature in lookup returns void.class.
        MethodHandle noArgs = hiddenLookup.findConstructor(
                hiddenType, MethodType.methodType(void.class));
        MethodHandle withArgs = hiddenLookup.findConstructor(
                hiddenType, MethodType.methodType(
                        void.class, String.class, int.class));

        // Method handle for an instance method includes receiver.
        MethodHandle render = hiddenLookup.findVirtual(
                hiddenType, "render", MethodType.methodType(String.class));

        System.out.println("hidden=" + hiddenType.isHidden());
        System.out.println("noArgsReturnIsHidden=" +
                (noArgs.type().returnType() == hiddenType));
        System.out.println("withArgsParameters=" +
                withArgs.type().parameterCount());
        System.out.println("constructorTypeIsHidden=" +
                (withArgs.type().returnType() == hiddenType));

        // Convenient invocation style when return type is only known at runtime.
        Object first = noArgs.invokeWithArguments();
        Object second = withArgs.invokeWithArguments("Go", 3);

        System.out.println("first=" + (String) render.invoke(first));
        System.out.println("second=" + (String) render.invoke(second));
        System.out.println("isInstance=" + hiddenType.isInstance(second));

        // Adapter with return type Object, matching Java call site.
        MethodHandle genericFactory = withArgs.asType(
                MethodType.methodType(
                        Object.class, String.class, int.class));
        Object third = (Object) genericFactory.invokeExact("Hi", 2);
        System.out.println("exact=" + (String) render.invoke(third));

        // Cannot look up the hidden class again by runtime name.
        try {
            Class.forName(hiddenType.getName());
            System.out.println("classForName=found");
        } catch (ClassNotFoundException expected) {
            System.out.println("classForName=not-found");
        }
    }
}
~~~

### 3.2. Compiling and Running

Run from the directory containing `src`:

~~~bash
javac -encoding UTF-8 -d out src/demo/hidden/HiddenConstructorDemo.java
java -cp out demo.hidden.HiddenConstructorDemo
~~~

`javac` produces **two class files**:

~~~text
out/demo/hidden/HiddenConstructorDemo.class
out/demo/hidden/HiddenConstructorDemo$Blueprint.class
~~~

The second file must be on the classpath because `getResourceAsStream()` uses it as the byte source. Do not try to create a `.class` file by saving Java source under a `.class` extension.

**Deterministic stdout output** (verified when run with JDK 24):

~~~text
hidden=true
noArgsReturnIsHidden=true
withArgsParameters=2
constructorTypeIsHidden=true
first=ready
second=GoGoGo
isInstance=true
exact=HiHi
classForName=not-found
~~~

### 3.3. Analyzing the Example

**Step 1 — Obtaining bytes.** `Blueprint.class.getResourceAsStream(...)` reads compiler-produced class-file bytes, not a text file. `readAllBytes()` is appropriate for small streams in the example; in real applications, validate the byte source and enforce size limits.

**Step 2 — Defining the hidden class.** `MethodHandles.lookup()` called in `HiddenConstructorDemo` has that class's full privilege access. `defineHiddenClass(bytes, false)` defines the hidden class and returns a new `Lookup` whose `lookupClass()` is the newly created hidden class. `false` means **do not require immediate class initialization during define**; initialization can occur when an operation requiring initialization happens (such as creating an instance via a constructor).

**Step 3 — Looking up private constructors.** `hiddenLookup.findConstructor(...)` succeeds even though `Blueprint` declared the constructors as `private`, because `hiddenLookup` has privileges on the defined hidden class. No `setAccessible(true)` is needed, no guessing VM-generated names, no calling `Class.forName()`.

**Step 4 — Inspecting handle signatures.** `noArgs.type().returnType() == hiddenType` and `withArgs.type().returnType() == hiddenType`. Every constructor handle is an object-creation factory; in the handle's type there is no receiver parameter. For `withArgs`, `parameterCount() == 2`.

**Step 5 — Creating instances.** `invokeWithArguments()` returns `Object`, allowing the program to continue working when the hidden class name cannot be written in source. The results `first=ready` and `second=GoGoGo` prove the respective constructors executed and produced independent state.

**Step 6 — Invoking an instance method.** `findVirtual(hiddenType, "render", methodType(String.class))` retrieves the handle for `render()`. An instance method handle includes the receiver as its first parameter, so `render.invoke(first)` requires a valid instance. The method here is `private`; the lookup on the hidden class has access privileges.

**Step 7 — Calling `invokeExact()`.** Since `withArgs`'s actual return type is the hidden class that cannot be named in Java code, `withArgs.asType(methodType(Object.class, String.class, int.class))` creates an adapter returning `Object`. Then `(Object) genericFactory.invokeExact("Hi", 2)` matches the signature `(String, int)Object` exactly.

**Step 8 — Not looking up by name.** `Class.forName(hiddenType.getName())` cannot find the hidden class; it is not part of ordinary class lookup by binary name. You must keep the `Class<?>`, `Lookup`, or constructor `MethodHandle` you received.

**Why not cast to `Blueprint`?** The new hidden class differs from `Blueprint.class` even though it was defined from its bytes. Do not assume you can write `Blueprint x = (Blueprint) instance`; in the example, using `Object`, `hiddenType.isInstance()`, and method handles matches the true runtime semantics.

## 4. Choosing How to Invoke the Handle: `invokeWithArguments`, `invoke`, `invokeExact`

Once looked up, a constructor handle has a specific `MethodType`. Choose the invocation style based on how well types are known at the call site.

### 4.1. `invokeWithArguments(...)`

~~~java
// Illustrative code snippet; variables were declared in the full example.
Object obj = withArgs.invokeWithArguments("Go", 3);
~~~

- Accepts a dynamic list of values and returns `Object`.
- Performs type adaptation, potentially including boxing/unboxing or cast checks as needed.
- Convenient when classes/parameter types are known only at runtime.
- If the argument count or types cannot be converted, `WrongMethodTypeException`, `ClassCastException`, or a corresponding error may occur.
- Do not assume it has the same overhead and type-checking characteristics as `invokeExact` when called in a high-performance loop; benchmark if this is a hot path.

### 4.2. `invoke(...)`

~~~java
// Illustrative code snippet, not a standalone class.
Object obj = (Object) withArgs.invoke("Go", 3);
~~~

- The call site may have desired types slightly different from `handle.type()`.
- The JVM can apply conversions equivalent to `asType()` when valid.
- In the example, it can adapt the return type from the hidden class to `Object`.

This does not mean `invoke()` performs arbitrary casts. Invalid conversions still fail.

### 4.3. `invokeExact(...)`

~~~java
// Illustrative snippet assuming adapter genericFactory already exists.
Object obj = (Object) genericFactory.invokeExact("Go", 3);
~~~

- Parameter types **and return type at the call site** must match `MethodHandle.type()` **exactly**.
- The raw constructor handle returns the hidden type, not `Object`; casting the result to `Object` at the call site **is not enough** to turn it into a valid exact call.
- An `asType(MethodType.methodType(Object.class, ...))` adapter is needed before calling `invokeExact()` if you want a signature with `Object` as the return type.
- Passing `Integer` instead of `int` at an exact call site expecting primitive `int` can cause `WrongMethodTypeException`, even though `invoke()` or `invokeWithArguments()` could perform valid unboxing.

**How to remember:** `invokeWithArguments` for dynamic data; `invoke` with rule-based type adaptation; `invokeExact` requiring exact type matching.

### 4.4. Do Not Confuse Constructor Types with Instance Method Types

| Handle | Parameter part of `MethodHandle.type()` | Return type |
| --- | --- | --- |
| `findConstructor(hiddenType, methodType(void.class))` | No parameters | `hiddenType` |
| `findConstructor(hiddenType, methodType(void.class, String.class, int.class))` | `String, int` | `hiddenType` |
| `findVirtual(hiddenType, "render", methodType(String.class))` | `hiddenType` (receiver) | `String` |

A constructor has no receiver because it **creates a new** object. `findVirtual` has a receiver because it **calls a method on an existing instance**.

## 5. Intentional Error Example: Wrong Method Type and Nonexistent Constructor

Even a sufficiently privileged `Lookup` cannot find a constructor with a nonexistent signature. Even a valid method handle cannot be invoked with `invokeExact()` using a wrong call-site type.

**File `src/demo/hidden/HiddenConstructorErrors.java`, standalone, Java 17+:**

~~~java
package demo.hidden;

import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class HiddenConstructorErrors {
    static class Ticket {
        private final int number;

        private Ticket(int number) {
            this.number = number;
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] bytes;
        try (InputStream in = Ticket.class.getResourceAsStream(
                "HiddenConstructorErrors$Ticket.class")) {
            if (in == null) {
                throw new IllegalStateException("Missing Ticket.class");
            }
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup targetLookup =
                MethodHandles.lookup().defineHiddenClass(bytes, false);
        Class<?> target = targetLookup.lookupClass();

        MethodHandle ctor = targetLookup.findConstructor(
                target, MethodType.methodType(void.class, int.class));
        System.out.println("constructorReturnMatches=" +
                (ctor.type().returnType() == target));

        MethodHandle general = ctor.asType(
                MethodType.methodType(Object.class, int.class));

        Object valid = (Object) general.invokeExact(7);
        System.out.println("created=" + target.isInstance(valid));

        try {
            // Call site passes Integer, whereas handle expects primitive int.
            Object invalid = (Object) general.invokeExact(
                    Integer.valueOf(7));
            System.out.println("wrongExact=accepted");
        } catch (WrongMethodTypeException expected) {
            System.out.println("wrongExact=rejected");
        }

        try {
            // Ticket only has a constructor taking one int.
            targetLookup.findConstructor(
                    target, MethodType.methodType(void.class));
            System.out.println("missingConstructor=found");
        } catch (NoSuchMethodException expected) {
            System.out.println("missingConstructor=not-found");
        }
    }
}
~~~

Compile and run from the directory containing `src`:

~~~bash
javac -encoding UTF-8 -d out src/demo/hidden/HiddenConstructorErrors.java
java -cp out demo.hidden.HiddenConstructorErrors
~~~

**Exact stdout** (verified on JDK 24):

~~~text
constructorReturnMatches=true
created=true
wrongExact=rejected
missingConstructor=not-found
~~~

Explaining the two errors:

- `general.type()` is `(int)Object`. Calling `invokeExact(Integer.valueOf(7))` emits a call-site parameter type of **`Integer`**, not `int`, so it fails with `WrongMethodTypeException`. The Java compiler accepts the special `invokeExact` syntax, while exact signature matching happens when linking/invoking the handle.
- `findConstructor(target, methodType(void.class))` asks for a no-arg constructor. `Ticket` only has `Ticket(int)`, so it throws `NoSuchMethodException`.

When an application catches these errors, handle them at the **configuration/bytes/signature validation** boundary rather than treating them as a sign to blindly probe multiple signatures.

## 6. Access Rules and Bytecode Rules

### 6.1. `Lookup` Determines Privileges, Not Class Name

`MethodHandles.Lookup` is a **capability object**: its privileges are determined by the lookup class and lookup modes. `findConstructor()` checks access when creating the handle. Once created, the handle normally does not repeat that access check on every `invoke()`.

- `MethodHandles.lookup()` returns a lookup with the **calling class's** privileges; it is not a "superuser lookup" that can access every class.
- `defineHiddenClass()` requires **full privilege access**, and the class-file bytes must describe a class belonging to the **same package** as the lookup class.
- `defineHiddenClass()` returns a lookup on the hidden class, enabling lookup of members/constructors of that new class according to the granted privileges.
- `publicLookup()` cannot replace a full-privilege lookup for **defining** a hidden class.
- Do not share a lookup with private access rights carelessly with untrusted code.

If your template class is a nested class, it may carry `NestHost` and `InnerClasses` attributes. When writing a bytecode-generation framework, ensure the bytes and nest/class relationships are consistent; do not assume merely appending a suffix to a class name produces a valid hidden class.

### 6.2. `NESTMATE` and `STRONG` Are Not Required to Invoke Constructors

`defineHiddenClass(bytes, initialize, options...)` has currently supported options:

- `ClassOption.NESTMATE` makes the hidden class a nestmate of the lookup class, useful when the hidden class's bytecode needs private access to members of the nest host under access rules.
- `ClassOption.STRONG` alters lifecycle/unloading association: the class is strongly linked to its defining loader per the API contract.
- In the **example in section 3**, `NESTMATE` is not needed merely for a constructor handle created by the **hidden class's own lookup** to access its own private constructors.

Do not add options just to "fix" `WrongMethodTypeException`: that error belongs to **method handle / call-site types**, not nest relationships.

### 6.3. `initialize` Is the Flag Controlling Class Initialization Timing

- `defineHiddenClass(bytes, true)` requests the hidden class to be **initialized** upon definition.
- `defineHiddenClass(bytes, false)` does not request initialization at that moment; the class may initialize later when an operation requiring initialization occurs.
- Invoking a constructor through a method handle is an operation requiring the class to be initialized if it is not initialized yet.

Do not read `false` as "never run the static initializer", nor as "skip the constructor". The actual constructor still runs when the handle is invoked.

## 7. Comparison with Other Object Creation Approaches

| Creation approach | Suited for | Limitation with hidden classes |
| --- | --- | --- |
| `new SomeType(...)` | Static class names known at compile time | Cannot write literal binary name of a runtime hidden class |
| `Class.forName(name)` | Classes with valid binary names that can be discovered | **Cannot** locate hidden classes by runtime name |
| `clazz.getDeclaredConstructor(...).newInstance(...)` | Reflection when `Class<?>` is already held; requires access policy | Usable within privileges, but cannot discover class identity by name; must handle access |
| `hiddenLookup.findConstructor(...).invokeWithArguments(...)` | Dynamic factories already holding lookup/hiddenType | Convenient, adapts types and returns `Object` |
| `hiddenLookup.findConstructor(...).asType(...).invokeExact(...)` | Factories with well-prepared explicit call-site types | Needs appropriate adapter, exact type match |
| `MethodHandle.invoke(...)` | Flexible constructor/method handle invocation | Only valid `asType` conversions apply, not arbitrary casts |

Reflection is not "obsolete" and still has valid use cases; the focus of this lesson is the **constructor method handle mechanism**, particularly useful in runtimes or frameworks that dynamically generate classes. `MethodHandle` does not automatically guarantee every call path is faster than reflection: handle creation cost, call count, JIT optimization, and type adaptation can all affect performance. Measure with reliable benchmarks if performance is a requirement.

## 8. Designing Practical Factories

When a framework defines a hidden class and creates many instances:

1. **Validate the source of class-file bytes.** Do not feed untrusted bytecode directly into the process assuming hidden classes are a sandbox. Hidden classes still execute real Java bytecode under the runtime's privileges.
2. **Retain the required `Lookup` or constructor `MethodHandle`.** Do not store only `hiddenType.getName()` to look it up later.
3. **Look up the constructor once** with the exact `MethodType` and reuse the handle to avoid repeated lookups.
4. **Choose the invocation API explicitly.** Low-frequency dynamic data: `invokeWithArguments`. Call site with stable known types: adapt with `asType` and use `invokeExact` where appropriate.
5. **Keep return types explicit.** When the hidden type cannot be named in source, use `Object`, an interface/supertype that the hidden class actually implements/extends, or an application-controlled wrapper.
6. **Do not match names to determine identity.** Two `defineHiddenClass()` calls from the same bytes are two distinct runtime classes. Use `Class<?>` (identity) or application-managed IDs.
7. **Manage lifecycle.** Long-lived caches holding `Class<?>`/`MethodHandle` can keep classes/instances reachable longer. Design caches intentionally rather than assuming a hidden class vanishes immediately because it lacks a public name.
8. **Check errors at the right layer.** Errors reading byte files, class format/linkage errors, lookup privilege errors, constructor signature errors, and exceptions thrown by the constructor itself are separate groups.

### 8.1. When a Shared Interface Already Exists

If you control the class file and the hidden class **actually implements an ordinarily defined interface**, code can use that interface to call methods without casting to the **hidden class name**. Model example:

~~~java
// Illustrative snippet: assuming the hidden class implements the Renderer interface.
Object instance = constructor.invokeWithArguments(args);
Renderer renderer = (Renderer) instance;
String result = renderer.render();
~~~

The snippet above is **not standalone**: `Renderer` must be a compiled interface, the hidden class must implement it, and `args` must match the constructor. Do not assume that the hidden class created from nested `Blueprint` in example 3 naturally implements any arbitrary interface.

## 9. Common Errors and How to Identify Them

| Error | Why does it happen? | Resolution |
| --- | --- | --- |
| `Class.forName(hiddenType.getName())` not found | Hidden classes have no lookupable binary name | Keep `Class<?>`/`Lookup`/`MethodHandle` |
| `NoSuchMethodException` on `findConstructor` | Constructor signature does not exist | Check parameter types and `void.class` during lookup |
| `IllegalAccessException` | Lookup lacks privileges for the member or for defining hidden classes | Use an appropriate lookup; do not rely on arbitrary bypasses |
| `WrongMethodTypeException` at `invokeExact` | Call-site type does not match `handle.type()`, including return type | Check `type()`; create an explicit `asType(...)` adapter |
| `ClassCastException` when calling/invoking | Value cannot be cast to the required type | Check instance and argument types |
| `ClassFormatError`/`VerifyError`/`LinkageError` during definition | Bytes are not a valid class file, invalid bytecode, or failed to link | Generate and validate bytes per JVM class-file spec |
| `IllegalArgumentException` in `defineHiddenClass` | Class file package is invalid, or disallowed input | Ensure same runtime package and valid class file |
| `IllegalStateException("Missing Blueprint.class")` | `.class` resource file missing from output/classpath | Compile the nested class too, retain the generated `.class` file |
| `ClassNotFoundException` when looking up by runtime name | Cannot look up hidden class by binary name | Do not treat runtime name as a cache key for class recovery |
| Using `invokeExact` directly with `Object` return type on raw handle | Handle returns `hiddenType`, not `Object` | Call `asType(methodType(Object.class, ...))` first |
| Constructor runs yet result is not a `Blueprint` | New hidden class differs from original template class | Use `Object`, a shared interface, or `hiddenType.isInstance` |
| Misreading `initialize=false` as "no init" | Initialization still occurs when needed | Distinguish define time from new object time |
| Treating hidden class as a security boundary | Hidden only restricts name-based class lookup | Do not execute untrusted bytecode as safe code |

## 10. Self-Check Exercises

**Question 1.** Why must you pass `methodType(void.class, String.class, int.class)` when looking up `Hidden(String, int)`, yet `constructorHandle.type().returnType()` is the hidden class?

**Answer:** `findConstructor` expects the JVM `<init>` constructor descriptor (returning `void`). The created handle is a factory that allocates and calls the constructor, so it returns an instance of that class.

**Question 2.** You have `Class<?> hiddenType`, but no valid binary name. How do you create an instance?

**Answer:** Use a `Lookup` with appropriate privileges, call `findConstructor(hiddenType, methodType(void.class, ...))`, then call `invokeWithArguments(...)` or adapt the handle and call `invokeExact(...)`.

**Question 3.** Why might `(Object) rawCtor.invokeExact("Hi", 2)` fail even though the constructor signature takes `String, int`?

**Answer:** The call site expects return type `Object`, whereas `rawCtor.type()` returns `hiddenType`. `invokeExact` requires matching return types as well. Use `rawCtor.asType(methodType(Object.class, String.class, int.class))` and invoke that.

**Question 4.** Does passing `Integer.valueOf(7)` to an `invokeExact` expecting `int` automatically unbox?

**Answer:** No. The call-site type is `Integer`, which does not match `int`. If automatic unboxing under `asType` rules is desired, use an invocation/adaptation API that supports conversions and verify conditions.

**Question 5.** Must two `defineHiddenClass(bytes, false)` calls with the same bytes return the same class?

**Answer:** No. They create distinct hidden classes. Each class has a different `Class<?>` and runtime identity, despite sharing the same class-file template.

**Question 6.** If the constructor is `private`, must you call `setAccessible(true)` to instantiate an object?

**Answer:** No. A `Lookup` with sufficient privileges on the hidden class can call `findConstructor()` on a private constructor and create the handle directly.

**Question 7.** You have already created the handle; when invoking the constructor, can the static initializer run if `defineHiddenClass(bytes, false)` was used?

**Answer:** Yes. The `false` flag does not request initialization during the definition step; the class is initialized later when an operation requiring initialization occurs, such as creating an instance.

## Takeaways

- `defineHiddenClass()` returns a `Lookup` on the new hidden class; call `lookupClass()` to obtain `Class<?>`.
- `findConstructor(hiddenType, MethodType.methodType(void.class, ...))` looks up the constructor; **the handle's type returns an instance**, not `void`.
- A hidden class cannot be looked up by an ordinary runtime name, yet **objects can certainly be created** via constructor method handles.
- `invokeWithArguments()` suits dynamic calls. `invokeExact()` requires **exact matching of parameters and return type**; when the return type is a hidden class that cannot be named in source, create an adapter returning `Object`.
- Access privileges are determined by **`Lookup`**; do not use class names, suffixes, or reflection tricks as substitutes for privileges.
- Two hidden classes from the same bytes are still two distinct runtime classes. Reuse handles when sensible, while managing lifecycle and byte sources deliberately.

## Official Documentation

- [Java SE 25 — MethodHandles.Lookup: defineHiddenClass and findConstructor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [Java SE 25 — MethodHandle: type, invokeExact, invoke, and invokeWithArguments](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html)
- [Java SE 25 — MethodType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html)
- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371)
- [Java Virtual Machine Specification — `<init>` and method descriptors](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html)