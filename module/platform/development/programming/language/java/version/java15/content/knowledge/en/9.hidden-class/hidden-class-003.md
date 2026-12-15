# Using Hidden Class Instances Through Public Types (Java 15+)

## 1. The Problem: The Class Is Hidden, Yet Its Instances Can Still Be Used

A **hidden class** is a class dynamically defined by the Java Virtual Machine, typically via `MethodHandles.Lookup.defineHiddenClass(...)`. This feature was introduced in Java 15 and continues to be supported in current JDKs. Hidden classes target scenarios where frameworks or libraries generate implementation classes at runtime and **do not want the implementation class to become an ordinary class name that other code can link against directly**.

The key takeaway of this lesson: **an instance of a hidden class is still an ordinary Java object in terms of typing and behavior**. If the hidden class `implements` an accessible **public interface** or `extends` a suitable **public superclass**, external code can receive the instance via that type, call methods declared in the public contract, store it in variables or collections, and pass it to APIs expecting the public type.

The *hidden* property affects **naming and linking to the implementation class itself**; it does not forbid using the instance through a supertype visible to the caller.

Conceptual example:

```java
// This is an inline illustration inside a method, not a standalone program.
Greeting service = GreetingFactory.create();
String message = service.greet("Linh");
```

`Greeting` is a public interface, and `GreetingFactory.create()` is a public method returning that interface. The caller **does not need to know, name, or import** the implementing hidden class's name.

## 2. Distinguishing Static Type and Runtime Class

An object variable can be viewed at two layers:

- **Static (compile-time) type**: the Java type that public source code can declare, such as `Greeting`, `Runnable`, `Callable<String>`, a public abstract superclass, or `Object`. The compiler uses this type to check method calls.
- **Runtime class**: the concrete class returned by `object.getClass()`. This may be a hidden class; `object.getClass().isHidden()` returns `true`.

Suppose a hidden class implements `Greeting`:

```java
Greeting greeting = GreetingFactory.create();
boolean ok = greeting instanceof Greeting;
boolean hidden = greeting.getClass().isHidden();
```

Both `ok` and `hidden` can be `true` simultaneously. There is no contradiction: **the implementation class's name is hidden**, while **its `implements` relationship with the interface remains a real type relationship** checked by the JVM.

When writing `greeting.greet("Linh")`, the caller's bytecode links to the method on the public `Greeting` interface. At runtime, the JVM dispatches to the method on the implementing instance. Method invocation through an interface or superclass works normally.

Conversely, when `Greeting` declares only `greet`, the caller cannot write `greeting.onlyInImplementation()` simply because the hidden class has that method: **the public static type does not expose that method**. To support it publicly, place the behavior on an appropriate interface/superclass or expose it through another public API.

## 3. Conditions for a Public Contract to Be Usable in Practice

You must distinguish the **implementation class** from the **published contract**:

1. The interface or superclass must be an **ordinary type, linkable by name**, with appropriate visibility (for example, `public interface Greeting` in a package readable by client applications).
2. The hidden class may `implements Greeting` or `extends` a public superclass, provided the bytecode is valid and the inheritance relationship conforms to JVM rules.
3. The factory or API returning the instance must have a signature using a **public type**, such as `public static Greeting create()`; you cannot write the hidden class name directly in a public Java signature for callers to link against.
4. Any method a client wants to call must be part of the contract accessible via the static type. Marking a method `public` on a hidden class **does not make the hidden class name linkable**.
5. The same `Greeting` interface must be resolved through compatible class loading. Having an interface with the same name loaded by different class loaders can cause a `ClassCastException` on cast.

Relationship diagram:

```text
Client (package lesson.client)
  |
  | compiles against Greeting + GreetingFactory
  v
public interface Greeting <------ implements ------ hidden runtime class
  ^                                            |
  |                                            | object instance
  +-------- factory returns Greeting <---------+
```

The caller links only to **`Greeting` and `GreetingFactory`**. Discoverability of the hidden class's name plays no part in the contract for calling `greet`.

## 4. Complete Example: A Client in Another Package Can Still Call It

The following example uses APIs supported since Java 15 and compiles for Java 17 so it can run on JDK 17+. It demonstrates separating a **public interface**, an **implementation class that will become a hidden class**, a **public factory**, and a **client in a different package**.

File layout:

```text
lesson/
  api/
    Greeting.java
    HiddenGreeting.java
    GreetingFactory.java
  client/
    Client.java
```

### 4.1. Public interface: `lesson/api/Greeting.java`

```java
package lesson.api;

public interface Greeting {
    String greet(String name);
}
```

This is the **public type** library consumers use to declare variables, parameters, return types, or collections. It does not depend on the implementation name `HiddenGreeting`.

### 4.2. Implementation bytecode: `lesson/api/HiddenGreeting.java`

```java
package lesson.api;

final class HiddenGreeting implements Greeting {
    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

This file only exists to **compile the example and obtain bytecode**. A hidden class's nature does not come from `final`, `public`, or declaring it package-private in source; the class becomes a hidden class **when its bytecode is passed through `defineHiddenClass`**. On its own, the code above is an ordinary Java class if loaded in the normal way.

### 4.3. Public factory: `lesson/api/GreetingFactory.java`

```java
package lesson.api;

import java.io.IOException;
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class GreetingFactory {
    private GreetingFactory() {}

    public static Greeting create() throws Throwable {
        byte[] bytes;
        try (InputStream input = GreetingFactory.class.getResourceAsStream("HiddenGreeting.bytes")) {
            if (input == null) {
                throw new IOException("Missing HiddenGreeting.bytes");
            }
            bytes = input.readAllBytes();
        }
        MethodHandles.Lookup hiddenLookup =
                MethodHandles.lookup().defineHiddenClass(bytes, true);
        Class<?> hiddenType = hiddenLookup.lookupClass();
        MethodHandle constructor =
                hiddenLookup.findConstructor(hiddenType, MethodType.methodType(void.class));
        return (Greeting) constructor.invoke();
    }
}
```

Step-by-step explanation:

1. `getResourceAsStream("HiddenGreeting.bytes")` reads the bytecode resource in **package `lesson.api`**. The `.bytes` suffix is only a resource filename used in the example, not a special classfile format; the contents are still valid `.class` bytecode.
2. `MethodHandles.lookup()` creates a `Lookup` bound to `GreetingFactory` in the same package. `defineHiddenClass(bytes, true)` defines the **hidden class**; the `true` argument requests initializing the class upon definition. The API returns a `Lookup` whose `lookupClass()` is the newly created hidden class.
3. `findConstructor` obtains a method handle for the hidden class's no-arg constructor. Calling `constructor.invoke()` instantiates it.
4. `(Greeting)` is a cast backed by the real **`implements`** relationship; the factory returns the object under the **public type**.

The example declares `throws Throwable` to stay focused on class loading and instantiation. A production factory should expose a cleaner exception contract, explicitly handling resource and bytecode errors rather than leaking arbitrary `Throwable` to callers.

`defineHiddenClass` enforces `Lookup` privilege and package requirements: the lookup must have **full privilege access**, and the input classfile must belong to the **same package** as the lookup class. You cannot arbitrarily use `publicLookup()` to define hidden classes in any package or cross module boundaries.

### 4.4. Client in another package: `lesson/client/Client.java`

```java
package lesson.client;

import lesson.api.Greeting;
import lesson.api.GreetingFactory;

public class Client {
    public static void main(String[] args) throws Throwable {
        Greeting greeting = GreetingFactory.create();
        System.out.println("message=" + greeting.greet("Linh"));
        System.out.println("hidden=" + greeting.getClass().isHidden());
        System.out.println("public-type=" + (greeting instanceof Greeting));
        System.out.println("assignable=" + Greeting.class.isAssignableFrom(greeting.getClass()));
        try {
            Class.forName(greeting.getClass().getName());
            System.out.println("by-name=found");
        } catch (ClassNotFoundException exception) {
            System.out.println("by-name=not-found");
        }
    }
}
```

`Client` imports only `lesson.api.Greeting` and `lesson.api.GreetingFactory`. `Client` **does not import the hidden class**, does not need to know the classfile name ahead of definition, and still invokes `greet` normally.

### 4.5. Compile, Turn Bytecode into a Resource, and Run

Run from the parent directory containing `lesson`. On macOS/Linux:

```bash
javac --release 17 -encoding UTF-8 \
  lesson/api/Greeting.java \
  lesson/api/HiddenGreeting.java \
  lesson/api/GreetingFactory.java \
  lesson/client/Client.java

mv lesson/api/HiddenGreeting.class lesson/api/HiddenGreeting.bytes

java -cp . lesson.client.Client
```

In PowerShell on Windows, the equivalent commands are:

```powershell
javac --release 17 -encoding UTF-8 lesson/api/Greeting.java lesson/api/HiddenGreeting.java lesson/api/GreetingFactory.java lesson/client/Client.java
Rename-Item lesson/api/HiddenGreeting.class HiddenGreeting.bytes
java -cp . lesson.client.Client
```

The rename step **only renames the file holding the bytecode**. It does not change the class name in the constant pool and does not itself create a hidden class. Calling `defineHiddenClass` at **runtime** is what actually creates the hidden class. By renaming `.class` to `.bytes`, we prevent the ordinary class `lesson.api.HiddenGreeting` from being accidentally loaded by name from the classpath in the example. When packaging a JAR, include `HiddenGreeting.bytes` as a resource in the same package as the factory.

**Exact stdout:**

```text
message=Hello, Linh!
hidden=true
public-type=true
assignable=true
by-name=not-found
```

What this demonstrates:

- `message=...`: the client actually invokes the public method implemented by the hidden class.
- `hidden=true`: the object's runtime class is a hidden class.
- `public-type=true` and `assignable=true`: the public type relationship is recognized by the JVM.
- `by-name=not-found`: calling `Class.forName` with the name returned by `getClass().getName()` **cannot find the hidden class**.

A hidden class's runtime name typically contains an unstable special identifier; the example intentionally **does not print the full name** so stdout stays reproducible across runs and JDKs.

## 5. Why Can It Still Be Invoked If It Cannot Be Found by Name?

A hidden class **has no ordinary binary name** for other classes to record symbolic references to in their constant pools. Consequently:

- You cannot rely on `Class.forName(hiddenClass.getName())` or `ClassLoader.loadClass(hiddenClass.getName())` to look up the defined hidden class.
- A client cannot write `new HiddenRuntimeName()`, `HiddenRuntimeName.class`, or use the real hidden class name in Java source signatures of ordinary classes.
- However, once the factory hands the **already-created object** to the client as a `Greeting`, the JVM does not need to look up the object's hidden class name: it already holds the object reference and knows its runtime type.
- Clients can still call `getClass()`, `isHidden()`, `isAssignableFrom(...)`, or appropriate reflection APIs once they hold a `Class<?>` or `Object`, **subject to access checks**. *Not discoverable by name* does not mean *all reflection operations are forbidden*.

For example, `Greeting.class.isAssignableFrom(greeting.getClass())` returns `true`, even though `Class.forName(greeting.getClass().getName())` fails.

An ordinary class named `HiddenGreeting` could also exist if you left the `.class` file on the classpath; that would create **a separate ordinary class**, neither exposing nor replacing the hidden class already defined. The demo renames it to a `.bytes` resource to avoid confusion during testing.

## 6. Public Types That Can Serve as Entry Points

| Type Visible to Client | Can a Hidden Class Instance Be Used? | Important Limitations |
|---|---|---|
| **`public interface`** implemented by the hidden class | **Yes**: assign to variables, call interface methods, `instanceof`, cast | Interface must be accessible; implementation-only methods are not exposed automatically |
| **`public abstract class` / superclass** extended by the hidden class | **Yes**: call public/protected methods under Java rules, use polymorphism | Must satisfy inheritance, constructor, `final`, module, and access rules |
| **`java.lang.Object`** | **Yes**: any object is assignable to `Object` | Loses domain API; calling specific methods requires another shared type or dynamic mechanism |
| **`List<Greeting>`, `Optional<Greeting>`** | **Yes**: containers holding interface-typed references | Does not turn the hidden class into a nameable type; generics still rely on the public type |
| **Method handle / reflection** via an internal factory | **Possible** to invoke members given valid privileges and handle/metadata | Requires careful privilege and error design; unsuitable as a default public contract |

Example of a service returning a collection:

```java
// Illustration inside a method that has Greeting greeting.
java.util.List<Greeting> items = java.util.List.of(greeting);
String text = items.get(0).greet("Linh");
```

Storing it in a `List<Greeting>` is valid because each element implements `Greeting`. A factory can swap in future versions of hidden implementations **without changing any public API signature**, as long as the `Greeting` contract stays stable.

For a superclass, the same rules apply. For instance, `public abstract class Task { public abstract String run(); }` can be a published superclass; a hidden class that extends `Task` and overrides `run()` can be returned as `Task`. This is a **syntax illustration**, not a standalone program; in real designs you must also ensure compatible constructors and module/package access.

## 7. Distinguishing "Public" at Each Level

**A `public interface` does not automatically open access to everything inside a hidden class.** Java enforces multiple distinct layers of checks:

- **Access to the public API**: clients see `Greeting` if package and module rules allow; under the Java Platform Module System, the package containing the public API must be `exports`-ed to client modules when using named modules.
- **Access to the implementation**: the hidden class still has members with `private`, package-private, `protected`, and `public` visibility as defined in its bytecode; reflection and method handles must still pass access checks.
- **Privilege to define a hidden class**: `Lookup.defineHiddenClass` requires a lookup with **full privilege access**; the bytecode must belong to the same package as the lookup class. Obtaining a sufficiently privileged lookup across modules or packages has its own module readability/openness requirements; there is no automatic bypass for access control.
- **Nestmate relationship**: if a use case genuinely needs the hidden class to be a nestmate of the lookup class, `Lookup.ClassOption.NESTMATE` can be used; this option affects private access between members of the same nest and is **not needed** merely to implement a public interface as in the example.
- **Class retention**: by default, a hidden class does not have a strong link to its defining class loader like an ordinary class; the JVM can unload it when nothing keeps it alive. `Lookup.ClassOption.STRONG` changes that relationship. This is a lifecycle and resource consideration, not what determines whether it can be cast to `Greeting`.

Thus, receiving an object through a public interface does **not** make every private method of the hidden implementation public. Conversely, a hidden class not being discoverable by name is **not** a security boundary or sandbox: the bytecode resource may still exist in a JAR, and Java access control remains the real authorization mechanism.

## 8. Best Practices When Designing Real APIs

### 8.1. Keep Public Signatures Stable

Factory methods should expose `Greeting`, `Task`, `Function<T,R>`, or another suitable public type:

```java
public static Greeting create() throws Throwable
```

This is the signature *in the example*, where `Throwable` directly demonstrates `MethodHandle.invoke()`. Production APIs should handle errors at the factory boundary and declare meaningful exceptions for callers, avoiding forcing every client to catch generic `Throwable`.

Do not design APIs that require clients to know the actual hidden class, assert an exact runtime name, invoke the implementation constructor directly, or identify the implementation through a reloadable class name.

### 8.2. Do Not Use Hidden Class Names as Long-Lived IDs

Because a hidden class's runtime name is not a stable binary name, avoid storing it as a key in business configuration, persistent registries, wire protocols, or serialization formats that depend on implementation class names.

If you need a stable identity, use an **explicit public ID** or an application-defined data structure (DTO). The fact that an object `implements Greeting` does not automatically make it serializable in any given format; serialization policy depends on the specific API and types.

### 8.3. Do Not Assume Every Plugin Discovery System Will Find the Implementation

Mechanisms based on **class names**, such as `Class.forName`, classpath scanning by binary name, or standard class-registration metadata will not automatically discover a runtime-defined hidden class. To expose plugin-like behavior, register a **public factory**, a **public provider**, or **constructed interface instances** in an explicit registry.

Hidden classes fit framework patterns such as generating runtime implementations to hide code-generation details; ordinary Java applications do not need to force every class to be hidden when regular Java classes already satisfy the contract cleanly.

## 9. Common Errors During Experimentation

| Symptom | Likely Cause | How to Check |
|---|---|---|
| `Class.forName(hiddenType.getName())` throws `ClassNotFoundException` | A hidden class has no binary name loadable by name | This is expected behavior; pass instances via an interface or retain `Class<?>`/`Lookup` for internal operations |
| `greeting instanceof Greeting` returns `false`, or cast fails | Hidden implementation does not implement the interface, or interface loaded by an incompatible class loader | Check bytecode, shared identity of `Greeting`, and class-loading path |
| `IllegalAccessException` during `defineHiddenClass` | Lookup lacks privileges or package/module scope mismatch | Create `Lookup` from a class with full privileges in the target package; do not use `publicLookup()` instead of full privilege |
| `IllegalArgumentException` at definition step | Classfile invalid for the context, e.g., different package from lookup class | Verify the classfile's actual package, the lookup class, and API requirements |
| `NoClassDefFoundError` or linkage error | Bytecode references an unresolvable type or one from another class loader | Keep referenced interfaces and dependencies accessible in the relevant loader/module |
| `HiddenGreeting.bytes` not found | Resource not placed in the right package on classpath/JAR | Read resource from the same package as the factory; inspect build/packaging steps |
| Trying to call an implementation-only method via `Greeting` | Interface does not declare that method | Extend the public contract appropriately or use another API |
| Two hidden instances look identical yet have different `getClass()` | Each `defineHiddenClass` creates a new class definition | Do not use `==` on runtime classes to infer identical functionality; manage identity via application API |
| `Class.forName("lesson.api.HiddenGreeting")` succeeds after compilation | Ordinary `HiddenGreeting.class` still exists on the classpath | Distinguish the ordinary class from the created hidden class; in the demo, rename the resource to `.bytes` as instructed |
| Confusing `NESTMATE` with interface accessibility | Nestmate governs private access among classes in the same nest | Implementing a public interface only requires valid `implements` and visibility |

Errors due to package, access, or linkage should be reported and handled according to the actual failure type. Never catch everything and silently return `null`, which hides the root cause from callers.

## 10. Testing the Public Contract

A reliable test for an API backed by hidden classes should verify **behavioral outcomes**, without hardcoding implementation class names. Minimum test cases:

1. The factory returns **non-null** and an instance of the public interface.
2. Every behavior published on the interface returns the right result for test inputs, e.g., `greet("Linh")`.
3. `object.getClass().isHidden()` is `true` if the API **specifically requires** generating a hidden class.
4. `Interface.class.isAssignableFrom(object.getClass())` returns `true`.
5. No client code needs to import or instantiate the object via the implementation name.
6. Verify delivery of the `.bytes` resource inside the JAR and how the factory reports errors if bytecode is missing.
7. If defining many dynamic classes, measure resource lifecycle, reference retention, and unloading behavior; do not assert that the JVM will garbage-collect at a fixed instant.

Testing from outside the API package is especially valuable because it exposes accidental dependencies on package-private implementation details. The example in Section 4 places the client in `lesson.client`, proving the public contract works across packages.

## 11. Conclusion

A hidden class in Java 15+ **cannot be referenced by a binary name**, yet it can still **be instantiated, participate in polymorphism, be cast, and be invoked through a public type**. The typical design pattern is: the framework defines a hidden implementation via `MethodHandles.Lookup.defineHiddenClass`, instantiates it internally, and returns a public interface or superclass. Clients depend solely on the contract and do not need to know how the implementation class was generated.

To keep APIs maintainable, separate three concerns: a **stable public contract**, the **hidden-class definition mechanism inside the library/framework**, and the **object handed to clients via a public type**. Verify `Lookup` privileges, class loaders, modules, and lifecycle at the definition layer, and test behavior through the interface at the consumer layer.

**Current official documentation:**

- [Java SE 26 — `MethodHandles.Lookup` (`defineHiddenClass`)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html)
- [Java SE 26 — `Class` (`isHidden`, hidden classes)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html)
- [Java SE 26 — `MethodHandles.Lookup.ClassOption` (`NESTMATE`, `STRONG`)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html)
- [JEP 371 — Hidden Classes](https://openjdk.org/jeps/371) (feature design introduced in Java 15; remains the basis for the current API).
