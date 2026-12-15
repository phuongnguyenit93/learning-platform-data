# Java 15 — Hidden Classes and the Goal of Supporting Runtime-Generated Code

## 1. What Is a Hidden Class, and What Problem Does It Solve?

A **Hidden Class** is a Java class or interface defined by the JVM from bytecode at runtime, but **without a conventional binary name that other code can use to look it up and link to it by name**. The feature was standardized in **Java 15, JEP 371**, and the API continues to be supported in modern JDKs.

Its primary goal is to support libraries, frameworks, and runtimes that **generate code on demand**: classes that serve only a single call site, expression, proxy, or internal execution unit. Typical examples include runtimes implementing lambdas or libraries generating call-site adapters. Ordinary business applications usually **use existing frameworks** rather than generating bytecode themselves.

Imagine a system that needs to turn a runtime request into executable code:

~~~text
Configuration / expression / runtime call
              |
              v
      Generate .class bytecode
              |
              v
MethodHandles.Lookup.defineHiddenClass(...)
              |
              v
  Lookup / Class<?> of the hidden class
              |
              v
Create instance / MethodHandle / adapter via interface
              |
              v
      Execute and manage lifecycle
~~~

The **bytecode generation** step may be performed by a classfile generation tool or a specialized framework. `defineHiddenClass(...)` takes existing bytes and **defines the class in the JVM**; it is **not itself a compiler from Java source to bytecode**.

### 1.1. Why Not Use Named Java Classes for Every Code Generation?

A framework may need thousands of short-lived, distinct implementations—for example, compiling each dynamic method or configuration into a new class. If every class were a **conventional named class**, it would participate in the class loader's namespace and linking rules. Naming, avoiding collisions, and managing dependencies and lifecycles can become complex; that kind of class also typically ties its lifecycle to the class loader.

Hidden Classes address three important needs:

1. **No binary name is needed for other classes to reference directly.** Code uses the hidden class through its `Class<?>` object, a `MethodHandle`, or a **known interface/superclass**.
2. **Can have a shorter lifecycle than its class loader.** By default, a hidden class is eligible for unloading when it is no longer referenced, even while its class loader remains alive. This is a **capability**, not a guarantee that GC will unload it immediately.
3. **Still uses standard JVM mechanisms** for bytecode verification, linking, initialization, and execution; frameworks do not have to invent a separate execution language just to run generated code.

Hidden Class is a tool for **runtime implementers**, not a replacement for ordinary pre-written `class`/`interface` declarations in a project.

## 2. Core Properties of a Hidden Class

| Property | Hidden Class | Meaning in a Code-Generation System |
| --- | --- | --- |
| Created from classfile bytes | Yes | Framework must generate or obtain valid bytecode |
| Has a `Class<?>` object | Yes | Supports reflection, building `MethodHandle`s, type checks |
| `Class.isHidden()` | `true` | Clearly identifies the class kind at runtime |
| Has a binary name discoverable by `Class.forName` | **No** | Do not design APIs around looking up hidden classes by name |
| Can implement a known interface | Yes | Return `Runnable`, `Function`, or another contract to business code |
| Can be used with `instanceof` against a known interface | Yes | A hidden class is still a type-checked Java type |
| Can be unloaded while its loader is still alive | Possible by default | Suitable for short-lived code; still depends on references and the JVM |
| Acts as a sandbox or mechanism to hide secrets | **No** | Bytecode still runs with normal JVM permissions |

**Display name differs from binary name.** `Class.getName()` on a hidden class may return a string containing a JVM-generated suffix, usually with a `/`. That string is useful for diagnostics, but it is **not a binary name** for calling `Class.forName(...)` or `ClassLoader.loadClass(...)`. Do not embed that dynamic suffix in business logic or in tests requiring an exact string match.

**A hidden class is a real type.** It still has constructors, methods, fields, and a superclass; it can implement interfaces, and Java reflection / Method Handles still work when the caller holds the `Class<?>` or `Lookup` object. The word "hidden" refers to **discoverability by name/linking**, not protecting source code, encrypting classfiles, or isolating untrusted code.

### 2.1. Defining the Same Bytecode Twice Still Creates Two Types

Calling `defineHiddenClass(bytes, ...)` twice on the same valid byte array produces **two distinct class definitions**. The first and second `Class<?>` objects are not identical; static state, exact type checks, and respective instances can belong to two separate classes. This is useful when creating multiple independent implementations, and it is also why you should not generate new classes indefinitely when a single implementation can be reused.

## 3. Core API: `MethodHandles.Lookup.defineHiddenClass`

Since Java 15, the primary call is:

~~~java
MethodHandles.Lookup hiddenLookup =
        MethodHandles.lookup()
                .defineHiddenClass(classFileBytes, true);

Class<?> hiddenType = hiddenLookup.lookupClass();
boolean hidden = hiddenType.isHidden();
~~~

**This is only a snippet placed inside a method**: the `classFileBytes` variable must be a `byte[]` containing a valid `.class` file matching the lookup's package. Related parts:

- `MethodHandles.lookup()` creates a `Lookup` with the access-privilege context of the **calling class**.
- `defineHiddenClass(byte[] bytes, boolean initialize, ClassOption... options)` defines and links a hidden class; it returns a **new `Lookup`** whose lookup class is that hidden class.
- `hiddenLookup.lookupClass()` retrieves the `Class<?>` object of the newly created class.
- `initialize == true` requests class initialization immediately during definition; `false` defers initialization until normal Java initialization triggers occur.
- `Class.isHidden()` is the check to use in code and tests, preferable to inferring from the name string.

When defining a hidden class, the API enforces important constraints: the `Lookup` must have the required **full privilege access**; the classfile must be valid and have a version supported by the JVM; and the class in the byte array must be in the **same package** as the lookup class. These are runtime permission and context checks, so you cannot use an arbitrary `publicLookup()` to define a hidden class in an arbitrary package.

On violation, errors may include `IllegalAccessException` (lookup lacks privileges), `IllegalArgumentException` (package mismatch), `ClassFormatError` (invalid bytecode), `UnsupportedClassVersionError` (classfile newer than the JVM supports), or verification/linking errors. Handle errors according to the actual data source, permissions, and version rather than bypassing or suppressing checks.

## 4. Standalone Java 15+ Example: Creating a Hidden Class from Compiled Bytecode

To observe `defineHiddenClass` without writing a bytecode generator from scratch, this first example **reads the bytes of a nested class compiled by `javac`**. This is an intentional simulation: in a real framework, `classFile` is typically the output of a runtime bytecode generator.

Save the file as **`HiddenClassDemo.java`**:

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.function.IntUnaryOperator;

public class HiddenClassDemo {
    public static class GeneratedTask implements IntUnaryOperator {
        public GeneratedTask() {}

        @Override
        public int applyAsInt(int value) {
            return value * 2 + 1;
        }
    }

    public static void main(String[] args) throws Throwable {
        byte[] classFile;
        try (InputStream in = HiddenClassDemo.class
                .getResourceAsStream("HiddenClassDemo$GeneratedTask.class")) {
            if (in == null) {
                throw new IllegalStateException(
                        "Missing compiled class resource");
            }
            classFile = in.readAllBytes();
        }

        MethodHandles.Lookup host = MethodHandles.lookup();
        MethodHandles.Lookup firstLookup =
                host.defineHiddenClass(classFile, true);
        Class<?> first = firstLookup.lookupClass();
        Class<?> second = host.defineHiddenClass(classFile, true)
                .lookupClass();

        MethodHandle constructor = firstLookup.findConstructor(
                first, MethodType.methodType(void.class));
        IntUnaryOperator task = (IntUnaryOperator) constructor.invoke();

        System.out.println("hidden=" + first.isHidden());
        System.out.println("sameAsNamed=" +
                (first == GeneratedTask.class));
        System.out.println("differentDefinitions=" + (first != second));
        System.out.println("apply(21)=" + task.applyAsInt(21));

        try {
            Class.forName(first.getName());
            System.out.println("discoverable=true");
        } catch (ClassNotFoundException expected) {
            System.out.println("discoverable=false");
        }
    }
}
~~~

Compile and run **from the directory containing the source file**:

~~~bash
javac --release 15 HiddenClassDemo.java
java HiddenClassDemo
~~~

Exact stdout output:

~~~text
hidden=true
sameAsNamed=false
differentDefinitions=true
apply(21)=43
discoverable=false
~~~

Explanation:

1. `javac` produces `HiddenClassDemo.class` and `HiddenClassDemo$GeneratedTask.class`. The `getResourceAsStream` call reads the bytes of the second class from the same package/runtime classpath; `try-with-resources` closes the stream after reading.
2. `defineHiddenClass(classFile, true)` is called **twice** to create two separate hidden class definitions from the same data. `first.isHidden()` returns `true` and `first != second`.
3. `GeneratedTask.class` is the **named** class generated by `javac`, whereas `first` is **a different class** defined by the JVM from those bytes, so `sameAsNamed=false`.
4. `firstLookup.findConstructor(...)` obtains a `MethodHandle` for the no-argument constructor. Invoking the handle creates an instance, casts it to the known **`IntUnaryOperator`** interface, and calls `applyAsInt`. This is the appropriate bridge between runtime-generated code and business code.
5. `Class.forName(first.getName())` fails because a hidden class **cannot be looked up by name** like an ordinary class. In practice, you must retain the `firstLookup`, `Class<?>`, `MethodHandle`, or the needed instance/interface.

The example uses `GeneratedTask` **only to have a pre-built classfile**; `defineHiddenClass` itself does not read Java source and does not write code on its own. If you replace the byte source with output from a bytecode generator, the class-definition API remains the same.

### 4.1. Why Choose an Existing Interface?

Calling code knows the `IntUnaryOperator` contract and can invoke `task.applyAsInt(21)` without knowing the exact name of the generated class. The same approach works with `Runnable`, `Supplier<T>`, or a framework-specific interface.

Do not make business code depend on the generated class's name string; if you need a registry for reuse, use a **stable key for the expression/configuration** mapped to an appropriate factory/`MethodHandle`/instance. Do not use a dynamic hidden class name as a business ID.

## 5. Class Initialization: What Does the `initialize` Parameter Mean?

**Defining and linking** a class does not automatically mean running its static initializer `<clinit>` immediately. The boolean `initialize` parameter in `defineHiddenClass` lets a library choose when initialization happens:

- `true`: the JVM initializes the class during the definition operation, so the static initializer may run **before** `defineHiddenClass(...)` returns.
- `false`: defines the class **without forcing initialization yet**; when the class is used according to normal Java rules (for instance, creating an instance), the JVM initializes it if needed.

Save **`HiddenInitializationDemo.java`** to observe the difference. The example chooses `false`:

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandles;

public class HiddenInitializationDemo {
    public static class Action implements Runnable {
        static {
            System.out.println("hidden class initialized");
        }

        public Action() {}

        @Override
        public void run() {
            System.out.println("action executed");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes;
        try (InputStream in = HiddenInitializationDemo.class
                .getResourceAsStream(
                        "HiddenInitializationDemo$Action.class")) {
            if (in == null) {
                throw new IllegalStateException("Missing class bytes");
            }
            bytes = in.readAllBytes();
        }

        var hiddenLookup = MethodHandles.lookup()
                .defineHiddenClass(bytes, false);

        System.out.println("hidden class defined");

        Runnable action = (Runnable) hiddenLookup.lookupClass()
                .getDeclaredConstructor()
                .newInstance();
        action.run();
    }
}
~~~

~~~bash
javac --release 15 HiddenInitializationDemo.java
java HiddenInitializationDemo
~~~

Output:

~~~text
hidden class defined
hidden class initialized
action executed
~~~

The message `hidden class defined` appears **before** the output from the static initializer because the class was defined but not yet initialized. Instantiating it triggers initialization, after which `run()` is invoked. Changing the parameter to `true` reverses the order of the first two messages. Keep in mind that **static initializers can have side effects**; frameworks should intentionally decide when initialization occurs rather than assuming every new class is side-effect-free.

## 6. Internal Access: The `NESTMATE` Option

In code-generation systems, an adapter sometimes needs to access `private` members of its host class, such as in lambda implementations or optimized method invocation. The JVM has the concept of a **nest**: classes in the same nest can access one another's private members under JVM rules.

By default, a hidden class belongs to its own nest. The option:

~~~java
MethodHandles.Lookup.ClassOption.NESTMATE
~~~

allows the hidden class to be **added to the nest of the lookup class**. This is a deliberate access capability, not permission to "read any private member in the JVM."

Standalone example **`HiddenNestmateDemo.java`**:

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandles;
import java.util.function.Supplier;

public class HiddenNestmateDemo {
    private static String privateMessage() {
        return "private-access-ok";
    }

    public static class Reader implements Supplier<String> {
        public Reader() {}

        @Override
        public String get() {
            return privateMessage();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] bytes;
        try (InputStream in = HiddenNestmateDemo.class
                .getResourceAsStream(
                        "HiddenNestmateDemo$Reader.class")) {
            if (in == null) {
                throw new IllegalStateException("Missing class bytes");
            }
            bytes = in.readAllBytes();
        }

        Class<?> hidden = MethodHandles.lookup()
                .defineHiddenClass(bytes, true,
                        MethodHandles.Lookup.ClassOption.NESTMATE)
                .lookupClass();

        @SuppressWarnings("unchecked")
        Supplier<String> reader = (Supplier<String>) hidden
                .getDeclaredConstructor()
                .newInstance();

        System.out.println(reader.get());
        System.out.println("sameNestHost=" +
                (hidden.getNestHost() == HiddenNestmateDemo.class));
    }
}
~~~

~~~bash
javac --release 15 HiddenNestmateDemo.java
java HiddenNestmateDemo
~~~

Output:

~~~text
private-access-ok
sameNestHost=true
~~~

Here, the bytes come from the nested class `Reader` whose method calls `privateMessage()`. The hidden class is defined with `NESTMATE`, so it can access `private` members of the nest host, and `getNestHost()` points to `HiddenNestmateDemo.class`.

**Important warning:** `NESTMATE` grants broader access within the nest, so **never pass a privileged `Lookup` to untrusted plugins or code**. Allowing class definition in a package/module is a privilege decision. Do not use `NESTMATE` just to "make code work" without understanding the trust boundary.

## 7. Class Lifecycle: Default vs. `ClassOption.STRONG`

Most Java applications consist of ordinary classes defined by class loaders. A conventional named class has a **strong** relationship with its defining loader: only when the appropriate loader becomes unreachable can the class be unloaded.

For hidden classes, the JVM allows a weaker relationship **by default**: a hidden class can be unloaded **even while its class loader is still alive**, if no references remain retaining the class and its related entities. This helps frameworks reduce class metadata accumulation when many generated code units are short-lived.

| Configuration | Lifecycle Meaning | When to Consider |
| --- | --- | --- |
| Without `STRONG` | Hidden class **can** be unloaded independently of its class loader | Short-lived generated code; reducing risk of retaining many classes until the loader is collected |
| With `ClassOption.STRONG` | Hidden class has a strong relationship with its defining loader like a normal class | Runtime needs the class to live for the loader's lifetime or has a specific design reason |

Syntax when **strong is needed**:

~~~java
var defined = MethodHandles.lookup()
        .defineHiddenClass(classFileBytes, true,
                MethodHandles.Lookup.ClassOption.STRONG);
~~~

This is an **illustrative snippet**, in which `classFileBytes` must be valid classfile bytes in the same package and the lookup must have appropriate privileges.

Do not interpret "can be unloaded by default" as "will be unloaded immediately when the method exits." The JVM/GC decides the timing; live references through `Class<?>`, `MethodHandle`, object instances, static caches, threads, or other data structures can keep the class definition alive. Conversely, `STRONG` maintains a strong link to the loader and can cause class metadata accumulation if too many classes are created. Do not use `STRONG` as a general speed-optimization flag for every application.

**Operational principle:** if generating a large number of classes at runtime, bound cardinality, monitor heap/metaspace and class loading/unloading activity, and design caches with an explicit policy. Do not equate heap objects with class metadata: generated classes can consume metaspace even when instances are small.

## 8. Practical Flow in a Runtime Code-Generation Framework

A long-lived library typically separates responsibilities:

1. **Analyze the request:** determine the expression, target interface, parameter types, return type, and required access privileges.
2. **Generate the classfile:** produce bytes compatible with the JVM version and in the required runtime package. You can use a bytecode library or a classfile API supported by modern JDKs; `defineHiddenClass` does not convert Java source into bytes on its own.
3. **Define in the appropriate privilege context:** use a `Lookup` belonging to an authorized package/module, choose `initialize`, and add `NESTMATE` or `STRONG` only when genuinely required.
4. **Bind to business code:** retain `Lookup`/`Class<?>` when internal access is needed, obtain a `MethodHandle` or constructor, implement a known interface, and expose a factory/adapter with a clear contract.
5. **Bounded reuse:** if the same expression is invoked repeatedly, consider caching the factory rather than creating a new hidden class per request. Account for cache memory lifetime and thread safety.
6. **Diagnostics:** record logical identity (expression ID, configuration key, bytecode version) and failure causes from classfile/lookup; do not rely on the JVM-generated hidden class suffix as a stable identifier.

### When Does a Hidden Class Genuinely Help?

- A framework needs **many dynamically generated classes** that have no need to be referenced by name by other modules.
- The generated implementation can be exposed through a known **interface, superclass, or method handle**.
- **Independent unloading** or avoiding name-based linking is important for the runtime lifecycle.
- The framework controls the classfile bytes, `Lookup` privileges, and instance/cache lifetimes.

For ordinary business rules such as "convert temperature" or "filter a list," a lambda, method reference, interface implementation, or ordinary class is usually easier to read, debug, and test. Hidden Classes are meant for infrastructure layers that generate and manage code.

## 9. Limitations and Failure Modes to Understand

### 9.1. No Name to Look Up via `Class.forName`

Retain the `Class<?>` or `MethodHandle` returned at definition time. Do not write a hidden class's name to configuration expecting to retrieve it on the next run with `Class.forName(...)`; hidden classes have no binary name accessible through that mechanism.

Similarly, **default Java serialization based on class names** should not be treated as a safe or stable way to reconstruct instances of a hidden class. If a framework truly needs to persist state, design an external data representation and restoration mechanism controlled by the framework; do not try to turn a hidden class name into a storage contract.

### 9.2. Bytecode Is Still Verified by the JVM

The JVM does not waive classfile verification rules just because a class is hidden. Common errors include malformed bytecode, a classfile version higher than the runtime, a package mismatch with the lookup, or unresolvable type/method references. A hidden class **can fail at definition, linking, initialization, or execution**, so frameworks need to catch errors at the right layer and provide helpful diagnostic messages.

### 9.3. `Lookup` Privileges and Module Boundaries Still Apply

The API requires a lookup with sufficient privileges to define a class in the chosen package/module context. You cannot define a hidden class into an arbitrary package simply by changing the name inside the classfile; `publicLookup()` is restricted, and the API checks access permissions. When operating across modules or packages, permissions must be validly granted under the Java Platform Module System; do not arbitrarily open private access.

### 9.4. "Hidden" Is Not a Security Boundary

A hidden class can still execute whatever arbitrary code its bytecode permits in the existing JVM context; it does not isolate I/O, network, native code, or resources. **Do not execute bytes from untrusted sources just because the API has "hidden" in its name.** Control the source of bytes, code-generator privileges, and input bounds in accordance with your application's security design.

### 9.5. Do Not Assume Fixed GC Speed

Hidden classes allow loader-independent unloading when `STRONG` is omitted, but **make no timing promises**; do not write tests asserting that "as soon as the reference is dropped, the class is definitely unloaded immediately." For applications generating many dynamic classes, measure loaded class counts, metaspace, cache retention, and resource pressure under production-like load.

## 10. Distinguishing Hidden Classes from Familiar Runtime Mechanisms

| Tool | Primary Function | When to Choose |
| --- | --- | --- |
| `new MyClass()` / pre-written class | Instantiate a compiled named class | Most ordinary business code |
| Lambda / method reference | Express concise behavior via a functional interface | When you do not need to manage bytecode yourself |
| `Proxy.newProxyInstance(...)` | Create an interface proxy through the standard API | Intercepting/delegating interface calls without designing a classfile |
| `MethodHandle` | Reference and invoke methods/constructors with access checks at handle creation | Dynamic call adapters, dispatch optimization, runtime access |
| `Lookup.defineHiddenClass(...)` | Define a **new hidden type** from classfile bytes | When a framework needs a runtime-generated class not linked by name with a suitable lifecycle |
| `ClassLoader#defineClass(...)` / `Lookup.defineClass(...)` | Define an **ordinary named class** with corresponding privileges | When a named identity and its loading/linking rules are actually needed |

These mechanisms can work together: for instance, defining a hidden class, then obtaining a `MethodHandle` to its constructor to instantiate it and expose the instance via an interface. Do not think of `MethodHandle` and Hidden Class as two names for the same technology: one is an **invocation** mechanism, and the other is a **new type definition** mechanism.

## 11. Design Rules and Implementation Checklist

Before adding hidden-class generation to a framework or library, check:

- **Do you really need to define a new class?** A compiled interface implementation, lambda, or method handle is often simpler.
- **Are the classfile bytes valid, trusted, and in the right package?** Match the target JDK version; the compiler or bytecode generator must produce a valid classfile structure.
- **Does the `Lookup` have the right privileges?** Never pass a privileged `Lookup` to untrusted code.
- **What is the external access contract?** Have a clear interface, superclass, or method handle without needing to look up the hidden class by name.
- **Is `NESTMATE` needed?** Add it only when nestmate access is actually required.
- **Is `STRONG` needed?** Decide based on class-retention requirements and class metadata cost; the default is usually right for short-lived code.
- **When is the class initialized?** Choose `initialize` intentionally if the static initializer has side effects.
- **When to cache vs. when to unload?** Avoid creating a new class per call when reuse is possible; monitor caches and metaspace.
- **Have you tested against the target JDK constraints?** The API exists since Java 15; test against the real JDK version, module permissions, and packaging of the target environment.
- **Is there logging and error handling for definition/initialization?** Log a logical ID and the failure cause; do not depend on the hidden class's generated suffix.

## 12. Self-Check Questions

**Question 1.** Why do code-generating runtimes often need Hidden Classes instead of making every class an ordinary named class?  
**Answer:** When many temporary implementations are needed that can be accessed through an interface or method handle, hidden classes avoid depending on name-based linking and can be unloaded independently of the class loader by default.

**Question 2.** Does `defineHiddenClass(...)` compile a Java source string on its own?  
**Answer:** No. It takes a **`byte[]` containing a valid classfile**. Producing bytecode is the responsibility of another component.

**Question 3.** Do two calls to `defineHiddenClass` on the same bytes produce the same `Class<?>` object?  
**Answer:** No. Each definition creates a distinct runtime class, as shown by `differentDefinitions=true` in the example.

**Question 4.** Can you look up a hidden class using `Class.forName(hiddenType.getName())`?  
**Answer:** No. A hidden class does not have a conventional binary name that can be looked up by that API; retain the `Class<?>` or handle directly.

**Question 5.** Does `initialize=false` guarantee that the static initializer will never run?  
**Answer:** No. It simply does not require initialization at definition time; the JVM will initialize the class when usage requires it.

**Question 6.** Does `NESTMATE` allow accessing private members of any class in the JVM?  
**Answer:** No. It adds the hidden class to the **nest of the lookup class**, affecting private access only within that corresponding nest.

**Question 7.** By default, is a Hidden Class guaranteed to unload as soon as the class-defining method returns?  
**Answer:** No. The JVM controls GC and unloading and still considers live references. The default only **permits** unloading while the loader remains alive, if conditions allow.

**Question 8.** Why should you not use Hidden Classes to execute untrusted classfiles?  
**Answer:** A Hidden Class is not a sandbox; it provides no mechanism to isolate byte sources or restrict code execution privileges.

## 13. Applicable Authoritative References

- [OpenJDK JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): design goals, hidden classes, and JVM lifecycle.
- [Java SE 26 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `defineHiddenClass`, `defineHiddenClassWithClassData`, `lookupClass`, package constraints, and access privileges.
- [Java SE 26 — `MethodHandles.Lookup.ClassOption`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.ClassOption.html): official definitions of `NESTMATE` and `STRONG`.
- [Java SE 26 — `Class.isHidden()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): distinguishing hidden classes from ordinary classes and name-lookup behavior.
- [Java SE 15 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): reference for the original API introduced in Java 15.
- [Java SE 26 — `MethodHandles.classData`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): extension **since Java 16** via `defineHiddenClassWithClassData(...)` to attach data to a hidden class when modern frameworks need it.
