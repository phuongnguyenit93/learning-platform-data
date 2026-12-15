# Invoking Hidden Class Methods via Interface or MethodHandle (Java 15+)

## 1. Objective and Context

A **hidden class** is a class dynamically defined in the JVM, typically via `MethodHandles.Lookup.defineHiddenClass(byte[], boolean, ClassOption...)`. This API appeared in **Java 15** and remains supported in current Java. Hidden classes typically serve runtime-generated code: frameworks, dynamic compilers, proxy/adapter generators, or runtimes that do not want an implementation class to become a class with a **binary name that can be linked and looked up like an ordinary class**.

After defining a hidden class, a practical problem is **invoking the object's behavior**. There are two common approaches:

1. **Via a public interface/superclass:** the hidden class `implements` an interface already known to the caller, such as `Action`. The factory returns `Action`; the caller invokes `action.greet(...)` like ordinary Java.
2. **Via `MethodHandle`:** trusted code holding the `Lookup` and `Class<?>` of the hidden class can obtain handles to constructors, instance methods, or static methods, and then invoke them using `invoke`, `invokeExact`, or an adapted handle.

The two approaches are **not mutually exclusive**. The same object can be used both via an interface to expose a stable API and internally by a framework via `MethodHandle` for dynamic operations.

> **Key idea:** *Hidden* does not mean "methods cannot be invoked". It primarily restricts naming/linking to the **implementation class itself**. Type relationships with public interfaces and execution of authorized method handles continue to work.

## 2. From Defining a Hidden Class to an Instance

Basic flow:

```text
byte[] classfile
      |
      v
Lookup.defineHiddenClass(classfile, initialize)
      |
      v
Lookup of hidden class -----> lookupClass(): Class<?> hiddenType
      |                                    |
      | findConstructor                    | findVirtual / findStatic
      v                                    v
MethodHandle constructor             MethodHandle method
      |
      | invoke()
      v
Object instance
      |                   |
      | cast if implementing public interface
      v                   v
Action object       instance + MethodHandle
      |                   |
      v                   v
action.greet(...)   handle.invoke(...)/invokeExact(...)
```

Core operation example **inside a method that already has valid `byte[] bytes`**:

```java
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup().defineHiddenClass(bytes, true);
Class<?> hiddenType = hiddenLookup.lookupClass();

MethodHandle constructor = hiddenLookup.findConstructor(
        hiddenType, MethodType.methodType(void.class));
Object instance = constructor.invoke();
```

This snippet is **not standalone**, because `bytes`/imports are not declared; section 6 has the full program. Details to understand:

- `defineHiddenClass` defines a new class from classfile bytecode. The `true` parameter requests **initializing** the class during the definition step; it does not "make the class public".
- `MethodHandles.lookup()` must be called from code with **full privilege access** in the proper runtime package. The input classfile must belong to the **same package** as the lookup class; `publicLookup()` lacks sufficient privileges to define a hidden class this way.
- `lookupClass()` returns the real `Class<?>` of the hidden class. Use `hiddenType.isHidden()` to verify.
- `findConstructor(hiddenType, methodType(void.class))` finds the no-arg constructor. `void.class` in `MethodType` is the **declared return type of the constructor**, while the resulting method handle has the **hidden class instance** as its return type.
- `constructor.invoke()` creates the instance; a Java variable can hold it as `Object`, an interface, or a superclass implemented by the hidden class.

**Do not look up the class by name:** `Class.forName(hiddenType.getName())` is not a way to recover a hidden class. The `Class<?>`, `Lookup`, and existing instance are the real handles for using the class. A hidden class's runtime name is not an ordinary binary name for developers to link directly from other Java code.

## 3. Approach A: Invoking via a Public Interface

Suppose an application defines:

```java
public interface Action {
    String greet(String name);
}
```

The implementation class (before being defined as a hidden class) can be:

```java
final class HiddenAction implements Action {
    @Override
    public String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

The two snippets above are **two separate files** `Action.java` and `HiddenAction.java` in the example's package. `HiddenAction` being package-private in source code **does not automatically make it a hidden class**; its bytecode must be passed into `defineHiddenClass` as in section 2.

Once the factory has created an instance:

```java
Action action = (Action) instance;
String result = action.greet("Linh");
```

`result` equals `"Xin chào, Linh!"`. The JVM knows the object implements `Action`, so the cast and **interface dispatch** succeed. Clients do not have to write the hidden implementation name in their source or constant pool.

**Advantages:** compile-time type checking, clear method names/signatures, easy testing, easy IDE autocomplete, well-suited for public APIs. The factory can change how the hidden class is generated/defined while keeping the API signature `Action`.

**Limitation:** callers can only invoke methods present on the `Action` contract (or another static type the caller can access). A separate method `marks(int)` on the hidden implementation cannot be called via `action.marks(3)` if `Action` does not declare it.

Module note: an interface declared `public` is not necessarily accessible from every module. With **named modules**, the public API's package must be appropriately `exports`-ed and the caller module must read that module. The `implements` relationship also depends on **class identity** (class loader + binary name of the interface): two interfaces with the same name in two different class loaders do not automatically become the same type.

## 4. Approach B: Obtaining a `MethodHandle` from the Hidden Class

Framework code holding `hiddenLookup` and `hiddenType` of the hidden class can obtain a handle to an instance method:

```java
MethodHandle greet = hiddenLookup.findVirtual(
        hiddenType, "greet",
        MethodType.methodType(String.class, String.class));
```

The key point is distinguishing the **method type when looking up** from the **method type of the handle after lookup**:

- `findVirtual` takes `MethodType.methodType(String.class, String.class)`: meaning **returns `String`**, **one `String` argument**; **do not list the receiver** in the lookup parameters.
- `greet.type()` of the returned handle conceptually has the form `(HiddenAction/0x..., String)String`: the first argument is the **receiver** of the hidden class type, followed by `name`. The actual hidden class name/suffix may vary across runs.
- `hiddenLookup.findVirtual(...)` checks access against `Lookup`'s privileges; without suitable privileges, the handle will not be obtained as desired.

Once you have `Object instance`:

```java
String message = (String) greet.invoke(instance, "Nam");
```

Even though `instance` has static type `Object`, `invoke` can **adapt types** at the call site to cast the receiver to the runtime hidden class before invoking. The object must actually be an appropriate instance; an incompatible object type can cause `ClassCastException`.

The result in the example is `"Xin chào, Nam!"`. Section 6 verifies this with a runnable program.

### 4.1. MethodHandle Is Not Ordinary Java Reflection

`MethodHandle` has a **method type** checked at invocation linkage/execution time; it can be obtained from `Lookup.findVirtual`, `findStatic`, `findConstructor`, or adapted using combinators/adapters.

- **`findVirtual`**: instance method; an unbound handle has the **receiver as its first parameter**.
- **`findStatic`**: static method; **has no receiver**. Use only when the method is declared static and the lookup has privileges.
- **`findConstructor`**: returns an object-creation handle; using `MethodType.methodType(void.class, ...)` when looking up the constructor does not mean invoking the handle returns `void`.
- **`bindTo(object)`**: binds the reference receiver at the first position, producing a new handle with **one fewer parameter**.
- **`asType(newType)`**: creates an adapter allowing argument/return type adjustments per MethodHandle-permitted conversions.

Method handles **do not bypass** Java access control on their own. An under-privileged `Lookup` still cannot obtain handles to arbitrary members. Do not treat knowing a `Class<?>` or a method name string as permission to call any private member.

### 4.2. `invoke` vs. `invokeExact`: Crucial Differences

| Criterion | `invoke(...)` | `invokeExact(...)` |
|---|---|---|
| Type at call site | Can be adapted equivalent to `asType`, if conversions are valid | **Must match `handle.type()`** exactly |
| Static `Object` receiver when handle expects hidden class | Can cast dynamically if the object is the right type | `WrongMethodTypeException` error because signatures do not match |
| Primitive/return parameters | Certain valid boxing, unboxing, widening, or casts may apply | Does not automatically alter call-site types |
| When to use | Dynamic integration where runtime types do not yet match completely | When you control the exact descriptor and want a strict call contract |
| Typical errors | `WrongMethodTypeException`, `ClassCastException`, exceptions from target | `WrongMethodTypeException` on mismatched method type; target exceptions if invoked |

**Incorrect** example with a handle taking the hidden class as receiver:

```java
// Illustrative within a scope having MethodHandle greet and Action action.
String wrong = (String) greet.invokeExact(action, "Test");
```

This call **compiles** because `invokeExact` is signature-polymorphic, yet at runtime throws `WrongMethodTypeException` because the compiler emits descriptor `(Action, String)String`, while the raw handle requires `(HiddenClass, String)String`. Java source code has no stable hidden class type name to write directly into the call-site descriptor.

**Fix with an adapter:**

```java
MethodHandle viaAction = greet.asType(
        MethodType.methodType(String.class, Action.class, String.class));
String ok = (String) viaAction.invokeExact(action, "Bình");
```

This is a solution when Java code only knows a **public interface** at compile time. The adapter has the exact type `(Action, String)String`, casts the `Action` receiver to the hidden class at runtime, and invokes the target. If `Action` does not actually originate from the expected hidden class, the receiver conversion fails rather than silently calling another implementation.

**Often-overlooked detail:** with `invokeExact`, **the return type at the call site must also be exact**. The `(String)` cast in the expression above is not decorative: it makes the compiler emit a `String` return descriptor. If you omit the cast and call it purely as a statement, the call site has return type `void` and may fail to match a handle returning `String`.

### 4.3. Binding the Receiver with `bindTo`

When repeatedly invoking on the same instance, you can bind the receiver:

```java
MethodHandle bound = greet.bindTo(instance);
String result = (String) bound.invokeExact("Mai");
```

If `greet.type()` had two parameters `(hiddenType, String)`, `bound.type()` has only one parameter `(String)`. Then `invokeExact("Mai")` is valid without mentioning the hidden class in the signature. `bindTo` requires the first parameter to be a **reference type**, matching an instance method's receiver; it is not for arbitrarily binding primitives.

Consider lifetime: a bound handle holds a reference to the instance; retaining the handle long-term can simultaneously keep the associated instance/class alive longer than intended. Performance optimizations should rely on controlled measurements, not assuming every `MethodHandle` call is faster than interface dispatch.

### 4.4. Calling a Method Not Present on the Interface

Suppose `HiddenAction` also has a method `public String marks(int count)`. A client typed as `Action` cannot write `action.marks(3)`. Code with an appropriate `Lookup` can do:

```java
MethodHandle marks = hiddenLookup.findVirtual(
        hiddenType, "marks", MethodType.methodType(String.class, int.class));
String result = (String) marks.invoke(instance, 3);
```

With implementation `return "#".repeat(count);`, the result is `"###"`. This is a practical use case of MethodHandle: **the framework calls a method discovered at runtime** even though that method is not published in the client's interface.

For long-lived public APIs, avoid letting clients depend on string `"marks"` or internal implementation names. Instead, publish a method on an interface, a public wrapper, or a capability-restricted handle if dynamic invocation is genuinely needed.

## 5. Quick Comparison and Choosing the Right Approach

| Requirement | Interface / public superclass | MethodHandle |
|---|---|---|
| Ordinary client invoking behavior with a stable contract | **Preferred** | Usually unnecessary |
| Compile-time checking, IDE refactoring, readable API docs | **Strong** | Method names/types are normally checked dynamically when creating handles |
| Framework already holding hidden class `Class<?>` and `Lookup` | Can cast if the implementation declares an interface | **Well-suited** for looking up/binding methods |
| Calling methods existing only on the implementation | Cannot call directly through an interface that lacks the declaration | Possible, with a sufficiently privileged lookup |
| Storing a callback for repeated invocation | Functional interfaces like `Runnable`, `Function`, or a custom interface | Bound/adapted handles also work |
| Swapping implementations while keeping API stable | **Very well-suited** | If exposing raw handles, method types must be carefully managed |
| Access control | Standard Java access control on public types | `Lookup` privileges at handle creation time and capability boundaries |
| Performance | Interface dispatch is well-optimized | Optimizable by the JVM, though depends on call-site types/adapters; benchmark required |

When callers only need `greet`, **`Action` is a clearer and less error-prone design**. When runtime code must call a method on a newly defined class with no static public name, `MethodHandle` provides type-safe dynamic invocation. In frameworks, you can combine both: hold handles internally and return interfaces externally.

## 6. Complete Java Program (Verified on Java 17+)

The example has three files in the same default package; its purpose is to simulate compiling an ordinary implementation and then **reloading the classfile via `defineHiddenClass`**. In real projects, place them in explicitly managed packages; the requirement that bytecode and lookup share the same package remains in effect.

Layout:

```text
Action.java             (public interface)
HiddenAction.java       (implementation; compiled for bytecode)
HiddenCallDemo.java     (loads bytecode, defines hidden class, invokes both ways)
```

### 6.1. `Action.java`

```java
public interface Action {
    String greet(String name);
}
```

### 6.2. `HiddenAction.java`

```java
final class HiddenAction implements Action {
    @Override
    public String greet(String name) {
        return "Xin chào, " + name + "!";
    }

    public String marks(int count) {
        return "#".repeat(count);
    }
}
```

`marks` is a method present only on the implementation; the `Action` interface does not declare it. `String.repeat(int)` has been supported in Java since before Java 15, so the example requires no preview features.

### 6.3. `HiddenCallDemo.java`

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.nio.file.Files;
import java.nio.file.Path;

public class HiddenCallDemo {
    public static void main(String[] args) throws Throwable {
        byte[] classBytes = Files.readAllBytes(Path.of("HiddenAction.bytes"));
        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(classBytes, true);
        Class<?> hiddenType = hiddenLookup.lookupClass();

        MethodHandle constructor =
                hiddenLookup.findConstructor(hiddenType, MethodType.methodType(void.class));
        Object instance = constructor.invoke();
        Action action = (Action) instance;

        System.out.println("hidden=" + hiddenType.isHidden());
        System.out.println("interface=" + action.greet("Linh"));

        MethodHandle greet = hiddenLookup.findVirtual(
                hiddenType, "greet", MethodType.methodType(String.class, String.class));
        System.out.println("mh-receiver-hidden=" + greet.type().parameterType(0).isHidden());
        System.out.println("mh-invoke=" + (String) greet.invoke(instance, "Nam"));

        MethodHandle viaAction = greet.asType(
                MethodType.methodType(String.class, Action.class, String.class));
        System.out.println("mh-exact=" + (String) viaAction.invokeExact(action, "Bình"));

        MethodHandle bound = greet.bindTo(instance);
        System.out.println("mh-bound=" + (String) bound.invokeExact("Mai"));

        MethodHandle marks = hiddenLookup.findVirtual(
                hiddenType, "marks", MethodType.methodType(String.class, int.class));
        System.out.println("hidden-only=" + (String) marks.invoke(instance, 3));

        try {
            String value = (String) greet.invokeExact(action, "Test");
            System.out.println("unexpected=" + value);
        } catch (WrongMethodTypeException ex) {
            System.out.println("raw-exact=WrongMethodTypeException");
        }

        try {
            String value = (String) greet.invoke(new Object(), "Test");
            System.out.println("unexpected=" + value);
        } catch (ClassCastException ex) {
            System.out.println("wrong-receiver=ClassCastException");
        }

        try {
            Class.forName(hiddenType.getName());
            System.out.println("unexpected=by-name");
        } catch (ClassNotFoundException ex) {
            System.out.println("by-name=ClassNotFoundException");
        }
    }
}
```

### 6.4. Compiling and Running

Use **JDK 17 or newer**; the core APIs `defineHiddenClass`, `MethodHandle`, `MethodType`, and `Class.isHidden` are supported with target Java 17. From the directory containing the three Java files, on **macOS/Linux**:

```bash
javac --release 17 -encoding UTF-8 Action.java HiddenAction.java HiddenCallDemo.java
mv HiddenAction.class HiddenAction.bytes
java -cp . HiddenCallDemo
```

On **Windows PowerShell**:

```powershell
javac --release 17 -encoding UTF-8 Action.java HiddenAction.java HiddenCallDemo.java
Rename-Item HiddenAction.class HiddenAction.bytes
java -cp . HiddenCallDemo
```

Why rename the `.class` file to `.bytes`? This **is not a bytecode transformation**: the file contents do not change. Renaming prevents the `HiddenAction` class from **accidentally being found by the class loader as an ordinary named class** during the demo. `defineHiddenClass` is what actually defines the hidden class. `Path.of("HiddenAction.bytes")` depends on the working directory; when packaging a real application, you can package the classfile as a **resource** and read it via an appropriate classpath/module resource API.

**Exact stdout** of the program:

```text
hidden=true
interface=Xin chào, Linh!
mh-receiver-hidden=true
mh-invoke=Xin chào, Nam!
mh-exact=Xin chào, Bình!
mh-bound=Xin chào, Mai!
hidden-only=###
raw-exact=WrongMethodTypeException
wrong-receiver=ClassCastException
by-name=ClassNotFoundException
```

Interpretation:

- `hidden=true`: the object was created from an actual hidden class.
- `interface=...`: casting to the public interface and dispatching normally succeeded.
- `mh-receiver-hidden=true`: the receiver in `greet.type()` is the runtime hidden class itself, not `Action` or `Object`.
- `mh-invoke=...`: `invoke` adapted the `Object` receiver to the proper type.
- `mh-exact=...`: `asType` produced a handle with call-site descriptor `(Action,String)String`, so `invokeExact` worked.
- `mh-bound=...`: `bindTo(instance)` removed the receiver from the new handle's parameter list.
- `hidden-only=###`: the `marks` method absent from the interface was still callable with an appropriate `Lookup`.
- `raw-exact=...`: `invokeExact` on the raw handle with a receiver declared as `Action` failed because of a **mismatched method type**.
- `wrong-receiver=...`: passing another `Object` not belonging to the hidden class caused the receiver cast to fail.
- `by-name=...`: the hidden class could not be loaded again via `Class.forName` using its returned runtime name.

The output strings contain no varying hidden class runtime names, so they can be compared directly across runs. The demo's `main throws Throwable` is only to avoid hiding method handle exceptions; production APIs should specify error handling at a more appropriate level.

## 7. Common Mistakes When Invoking via MethodHandle

| Symptom | Common cause | Resolution |
|---|---|---|
| `WrongMethodTypeException` at `invokeExact` | Call site differs from `handle.type()` in receiver, arguments, **or return type** | Print `handle.type()`; use `asType(...)`, `bindTo`, or fix casts/static types |
| `WrongMethodTypeException` at `invoke` | Unable to adapt method type/arity via `asType` | Recheck argument count, return type, primitive/reference, arity |
| `ClassCastException` on invoke | Receiver or reference argument cannot be cast to target type | Check runtime type and class loader; do not pass `new Object()` instead of an instance |
| `NoSuchMethodException` on `findVirtual` | Wrong name, wrong parameter/return type, or method is static rather than virtual | Use exact name and `MethodType`, distinguish `findVirtual`/`findStatic` |
| `IllegalAccessException` during lookup | Lookup lacks privileges for class/member or wrong module/package | Create/retain lookup from trusted code with valid privileges; do not substitute `publicLookup()` |
| Error in `defineHiddenClass` | Invalid classfile, classfile package does not match lookup, lookup lacks full privilege | Verify file, runtime package, and privileges; do not attempt to bypass module access control |
| `ClassNotFoundException` from `Class.forName(hiddenType.getName())` | Hidden class has no binary name for lookup by name | Use existing `Class<?>`, instance, public interface, or `Lookup` |
| `NullPointerException` when binding/passing receiver | Receiver is null or API requires a real object | Validate data before calling; `bindTo` must receive a valid receiver |
| Factory runs in IDE yet cannot find `.bytes` when packaged in JAR | Using relative paths based on working directory | Bundle bytecode as a resource in the right package and read via resource APIs |
| Calling `invokeExact` in a statement fails despite identical arguments | Call-site return type may default to `void`, mismatching a value-returning target | Assign/cast the result to the right return type or use an explicitly adapted handle |
| Unintentionally exposing internal methods to clients | Returning a broad-privilege `Lookup` or `MethodHandle` directly | Return an interface or restricted capability; do not leak full-privilege lookups |

**Target method errors:** exceptions thrown by the target during execution can propagate directly through a method handle. `MethodHandle.invoke`/`invokeExact` does not behave like `java.lang.reflect.Method.invoke`, which wraps many target exceptions in `InvocationTargetException`. Because the method handle API declares `throws Throwable`, the example uses `main throws Throwable`; in production builds, define explicit policies for expected exception types rather than swallowing everything with a generic `catch (Throwable)`.

A handle created from a privileged lookup represents an **already-authorized invocation capability**. Therefore, treat sensitive handles or lookups as **capabilities** whose recipients must be restricted. Hidden classes are not a security sandbox mechanism.

## 8. Design Decisions Worth Noting

### 8.1. When Publishing an API, Prefer Types the Client Knows

A framework might expose:

```java
public static Action newAction() {
    // Create the hidden class instance inside the factory;
    // return the Action interface to API users.
    throw new UnsupportedOperationException("Public API signature illustration");
}
```

This is **only an API signature illustration**, not an actual implementation or runnable statement. The full example in section 6 does not use this placeholder. The lesson is that **public signatures should be based on `Action`**, avoiding forcing clients to accept `Class<?> hiddenType` or look up hidden class names to call `greet`.

If a code generator cannot implement any known interface, `MethodHandle` is suited for internal control boundaries. When exposing to clients, you can wrap a handle inside an implementation of a public functional interface, though the wrapper must still uphold the handle's error, type, lifetime, and privilege contracts.

### 8.2. `NESTMATE` Is Not Needed for Public Interfaces

`Lookup.ClassOption.NESTMATE` lets a hidden class be added as a nestmate of the lookup class, thereby applying same-nest private access rules when conditions hold. It is **not required** for the public interface + public method example here. Do not use `NESTMATE` merely to solve `WrongMethodTypeException`: that is a **method handle descriptor** issue, not a nestmate privilege issue.

`Lookup.ClassOption.STRONG` changes the lifecycle relationship between a hidden class and its defining class loader. It also **does not** make `invokeExact` adapt types automatically. Consider `STRONG` only when genuine lifecycle requirements exist, after understanding the impact of keeping classes alive longer.

### 8.3. Do Not Use MethodHandle When Unnecessary

A public interface is normally the better choice when methods are known at compile time. `MethodHandle` brings flexibility yet adds:

- runtime errors from mismatched method types;
- access control complexity;
- bytecode/resource and lookup management;
- lifetime coupling if handles retain receivers or classes;
- testing requirements for error paths, type conversions, and initialization scenarios.

There is no rule that **"MethodHandle is always faster than interfaces"**. Performance depends on call-site kinds, type stability, JIT optimizations, adapters, and workload. Before optimizing, measure with carefully designed benchmarks while preserving correctness and controlled error handling.

### 8.4. Separating Class Creation from Usage

A durable design pattern:

1. **Internal framework** produces/receives the classfile and defines the hidden class using a privileged lookup.
2. **Internal factory** locates the constructor, instantiates the object, and selects the appropriate interface or method handles.
3. **Public API** returns `Action`/published superclass, or an appropriately capability-restricted callback/handle.
4. **Client** depends solely on the public contract; never persists runtime hidden class names in configuration or data IDs.

When multiple versions of hidden classes must be invoked, do not cache handles under **runtime names** assumed to be stable. Separate `defineHiddenClass` calls can produce distinct class definitions from the same classfile; manage instance/handle/class identity according to real lifecycles.

## 9. Pre-Production Verification Checklist

- [ ] Public interface/superclass genuinely exposes all behavior clients need.
- [ ] Bytecode classfile has a valid package and implements the interface loaded in a compatible class loader.
- [ ] Lookup used to define the hidden class has full privilege access and the right runtime package; module access is designed.
- [ ] Constructor and method handles are looked up with exact `MethodType`s; you account for `findVirtual` prepending the receiver to the handle.
- [ ] When using `invokeExact`, argument types **and return type at the call site** match `handle.type()` completely; otherwise use appropriate `asType`/binding.
- [ ] When using `invoke`, receiver casts, argument conversions, and target errors are tested.
- [ ] Nothing relies on `Class.forName` or a stable runtime name to locate hidden classes.
- [ ] Broad-privilege lookups or internal handles are not leaked; only necessary capabilities are exposed.
- [ ] Tested on supported JDKs, both in the IDE and in the actual release package; bytecode resources are bundled and read properly.
- [ ] Both routes are tested: interface dispatch and MethodHandle invocation, including type/receiver mismatch cases.

## 10. Conclusion

Invoking methods of a hidden class in Java 15+ has two complementary paths. A **public interface** provides static Java ergonomics, easy usability, and serves well as an application's durable contract. **`MethodHandle`** enables frameworks to look up and call methods on classes known only at runtime; it requires an exact understanding of **receivers, `MethodType`, `invoke`, `invokeExact`, `asType`, and `bindTo`**.

Hidden classes conceal the **linkable identity of the implementation**, without preventing passing an instance under a public supertype or invoking via valid method handles. Good design keeps privileged lookups/method handles inside trusted components, gives callers the minimal API surface needed, and tests type/access boundaries.

**Official documentation still applicable:**

- [Oracle Java SE 26 — `MethodHandles.Lookup` and `defineHiddenClass`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html).
- [Oracle Java SE 26 — `MethodHandle` (`invoke`, `invokeExact`, `asType`, `bindTo`)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [Oracle Java SE 26 — `MethodType`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodType.html).
- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371) (foundation of the API introduced in Java 15, still in use).