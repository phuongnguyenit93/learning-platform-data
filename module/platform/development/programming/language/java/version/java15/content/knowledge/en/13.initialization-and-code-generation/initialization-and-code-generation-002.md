# Distinguishing Loading, Linking, and Initialization in Java 15+ — Initialization and Code Generation

## 1. Three Distinct Concepts in a Class Lifecycle

In Java, the fact that the JVM knows about a class **does not mean** the code inside its `static` block has executed. The JVM distinguishes three activities:

1. **Loading:** obtains the binary representation of a class/interface and creates the corresponding `Class<?>` object in the JVM.
2. **Linking:** verifies the validity of the class file and bytecode (*verification*), prepares static storage (*preparation*), and resolves symbolic references (*resolution*) when appropriate.
3. **Initialization:** executes `static` field initializers and `static { ... }` blocks; in the JVM model, class initialization logic corresponds to the special `<clinit>` method.

These mechanisms remain specified in the Java Language Specification (JLS) §12.2–§12.4 and Java Virtual Machine Specification (JVMS) Chapter 5, applying across Java 17+ and modern JDKs. In the Java 15 module, they are especially useful when understanding `MethodHandles.Lookup.defineHiddenClass`, class loaders, and code generation.

```text
.class / byte[] produced by a compiler or code generator
                         |
                         v
              LOADING  → Class<?>
                         |
                         v
              LINKING
                - Verification
                - Preparation
                - Resolution (*)
                         |
                         v
              INITIALIZATION → run static blocks and static initializers
                         |
                         v
              Use initialized class
```

**Important `(*)` note:** Resolution may be performed eagerly or deferred until a reference is used. The diagram only illustrates conceptual relationships and does not promise that every JVM will resolve all dependencies before executing static initialization.

| Activity | Main outcome | Does the operation itself require running the static initializer? |
| --- | --- | --- |
| Loading | Creates/obtains the `Class<?>` representing the class | No |
| Linking | Verifies, prepares, and resolves according to JVM rules | No |
| Initialization | Executes the class's static initialization code | Yes |

Core rule: a class **must be loaded, verified, and prepared before initialization**; however, loading or linking does not necessarily trigger initialization.

## 2. Loading: How Is a Class Identified in the JVM?

For a normally named class, the JVM uses a `ClassLoader` to locate a binary representation (usually a `.class` file) and create the representing `Class<?>` object. The class loader plays a role in establishing class identity and the loading environment.

Example using a loader by name:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
Class<?> type = loader.loadClass("java.util.ArrayList");
```

The call above can return the `Class<?>` for `ArrayList`; it **does not itself request execution of the class's static initializer**. A class's identity is generally determined by its *binary name* combined with its defining class loader; the same name defined by two different loaders can be two distinct classes.

Distinctions to keep in mind:

- *Finding/loading a class* is not equivalent to *creating an instance of the class* with `new`.
- A class that has a `Class<?>` but has not yet been initialized is still a valid runtime class.
- When loading a class, the JVM may also have to load its superclass and required dependencies.
- A class can be loaded from bytecode produced by `javac` or from dynamic class-generation mechanisms supported by Java.

**Specifically for hidden classes:** `Lookup.defineHiddenClass(byte[], ...)` creates a class from `byte[]` and returns a `Lookup` for the new class. A hidden class still has a `Class<?>` object, but **it has no binary name for `Class.forName` or `ClassLoader.loadClass` to look up by name**. Do not confuse a name-lookup restriction with “not loaded or not linked”.

## 3. What Three Activities Does Linking Include?

### 3.1. Verification — Verifying Bytecode

The JVM checks the format and correctness of the class file/bytecode: valid opcodes, matching operand stack types, branch targets aligned with instruction boundaries, method signatures, and related JVM structures.

A malformed class file can cause `ClassFormatError`; a class file whose version is unsupported by the current JVM can cause `UnsupportedClassVersionError`; bytecode that fails verifier rules can cause `VerifyError`.

These errors **do not wait for the static initializer to run**: for dynamically generated classes, simply defining/linking the class can already surface these errors.

### 3.2. Preparation — Preparing Static Fields

Preparation allocates runtime storage and structures for `static` fields, with default values according to their data types. Assignments from source code for ordinary `static` field initializers are executed during **initialization**, not preparation.

```java
class Counter {
    static int count = 10;
}
```

During preparation, `count` is prepared with the `int` default value `0`; when the class is initialized, the assignment `count = 10` runs.

**Exception to remember:** *constant variables* such as `static final int LIMIT = 10` follow `ConstantValue` rules and can be embedded by the compiler directly into the bytecode at use sites. Do not infer that every `static final` field waits for `<clinit>` before its value can be read.

### 3.3. Resolution — Resolving Symbolic References

A class file can contain symbolic references to other classes, methods, and fields. Resolution is the activity of converting those references into appropriate runtime entities, while also checking access rights and compatibility.

For example: bytecode references a method by name and descriptor, but at runtime the dependency version has changed. The JVM may throw `NoSuchMethodError`, `NoSuchFieldError`, or `IllegalAccessError` when resolving or actually using the reference.

**Not all resolution occurs before initialization.** The JVM is permitted to resolve some references eagerly and others lazily when needed. Therefore, you cannot rely on a single log output to claim a fixed resolution schedule across all JVMs.

## 4. Initialization: When Does `<clinit>` Run?

Class initialization executes static field initializer expressions and `static { ... }` blocks in the specified order. The JVM automatically synchronizes class initialization across multiple threads, and a successfully initialized class does not re-run its static initializer on every call.

Common situations that **require** a class to be initialized before use include:

- Creating an instance with `new` when that class has not yet been initialized.
- Invoking a `static` method declared by the class.
- Assigning to a `static` field or reading a `static` field that is not a *constant variable*.
- Calling `Class.forName(binaryName)` or `Class.forName(binaryName, true, loader)`.
- Certain reflection or Method Handle operations that require initialization.
- Explicitly calling `MethodHandles.Lookup.ensureInitialized(clazz)` using a lookup with appropriate access.

When initializing a class, the JVM also ensures required superclasses are initialized first; superinterfaces declaring default methods have related conditions under JLS §12.4.1. You should not assume that every interface is initialized merely because a class is loaded.

### 4.1. Operations That Do Not Automatically Request Initialization

```java
Class<?> type = Example.class;
Class<?> loaded = loader.loadClass("com.example.Example");
Class<?> found = Class.forName("com.example.Example", false, loader);
```

`Example.class` (a class literal), `ClassLoader.loadClass(String)`, and `Class.forName(name, false, loader)` **do not themselves request** the `static` block to run. However, the class may already have undergone loading or linking, and related classes may undergo separate activities.

Conversely, `Class.forName(name)` or `Class.forName(name, true, loader)` requests that the class be initialized. Therefore, when reading class/plugin configuration by name, choosing the `initialize` parameter can change when static initializer side effects appear.

### 4.2. Compile-Time Constants vs. Ordinary Static Fields

```java
class Config {
    static final int VERSION = 7;    // compile-time constant
    static int runtimeVersion = compute();

    static int compute() {
        return 8;
    }
}
```

Reading `Config.VERSION` may only use the constant `7` inlined by the compiler, **without triggering initialization** of `Config`. However, reading `Config.runtimeVersion` requires the class to initialize, so `compute()` is executed.

This is a common reasoning mistake when testing “whether a class has initialized” solely by reading a `static final` field.

## 5. Comparing APIs in Modern Java

| API / operation | Obtains / defines a class? | Proactively requests initialization of target class? |
| --- | --- | --- |
| `SomeClass.class` | Obtains `Class<?>` of the class | No |
| `loader.loadClass(name)` | Looks up / loads a named class | No |
| `Class.forName(name, false, loader)` | Finds/loads, links class when needed | No |
| `Class.forName(name)` | Finds/loads class | Yes |
| `Class.forName(name, true, loader)` | Finds/loads class | Yes |
| `Lookup.defineHiddenClass(bytes, false)` | Defines and links a new hidden class | No |
| `Lookup.defineHiddenClass(bytes, true)` | Defines and links a new hidden class | Yes |
| `hiddenLookup.ensureInitialized(hidden)` | Uses an existing class | Yes, if the class is not yet initialized |

Note: **`initialize=false` does not mean “load only, do not link”**. For `defineHiddenClass`, the API specification explicitly states that the new hidden class is **linked** by the JVM after creation; the `initialize` flag controls whether to proceed with running class initialization.

## 6. Complete Standalone Java 17+ Example

This example uses a named class, another class initialized via `Class.forName(..., true, ...)`, and then uses a nested class's bytecode as a template to create a **hidden class**. Log lines clearly distinguish when each static initializer executes.

Create the file **`ClassLifecycleDemo.java`**:

```java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class ClassLifecycleDemo {
    static class Named {
        static final int CONSTANT = 7;
        static int value = init();
        static int init() {
            System.out.println("Named <clinit>");
            return 42;
        }
    }
    static class Eager {
        static {
            System.out.println("Eager <clinit>");
        }
    }
    static class Template {
        static {
            System.out.println("Hidden <clinit>");
        }
        static String hello() {
            return "hidden-ready";
        }
    }

    static byte[] templateBytes() throws Exception {
        Class<?> type = Template.class;
        String path = "/" + type.getName().replace('.', '/') + ".class";
        try (InputStream in = type.getResourceAsStream(path)) {
            if (in == null) {
                throw new IllegalStateException("Missing: " + path);
            }
            return in.readAllBytes();
        }
    }

    public static void main(String[] args) throws Throwable {
        ClassLoader loader = ClassLifecycleDemo.class.getClassLoader();
        String name = ClassLifecycleDemo.class.getName() + "$Named";

        System.out.println("constant=" + Named.CONSTANT);
        Class<?> loaded = loader.loadClass(name);
        System.out.println("loadClass=" + loaded.getSimpleName());
        Class<?> linked = Class.forName(name, false, loader);
        System.out.println("forNameFalseSame=" + (loaded == linked));
        System.out.println("beforeNamedActiveUse");
        System.out.println("namedValue=" + Named.value);
        System.out.println("namedValueAgain=" + Named.value);

        String eagerName = ClassLifecycleDemo.class.getName() + "$Eager";
        System.out.println("beforeForNameTrue");
        Class.forName(eagerName, true, loader);
        System.out.println("afterForNameTrue");

        MethodHandles.Lookup hiddenLookup = MethodHandles.lookup()
                .defineHiddenClass(templateBytes(), false,
                        MethodHandles.Lookup.ClassOption.NESTMATE);
        Class<?> hidden = hiddenLookup.lookupClass();
        System.out.println("isHidden=" + hidden.isHidden());
        System.out.println("beforeHiddenInit");
        hiddenLookup.ensureInitialized(hidden);
        System.out.println("afterHiddenInit");
        hiddenLookup.ensureInitialized(hidden);
        MethodHandle mh = hiddenLookup.findStatic(hidden, "hello",
                MethodType.methodType(String.class));
        System.out.println("hiddenCall=" + (String) mh.invokeExact());
    }
}
```

Use JDK 17 or newer, **compile before running** (so `ClassLifecycleDemo$Template.class` is also generated), then run:

```bash
javac --release 17 ClassLifecycleDemo.java
java ClassLifecycleDemo
```

Exact output (verified on JDK 24 when compiled with `--release 17`):

```text
constant=7
loadClass=Named
forNameFalseSame=true
beforeNamedActiveUse
Named <clinit>
namedValue=42
namedValueAgain=42
beforeForNameTrue
Eager <clinit>
afterForNameTrue
isHidden=true
beforeHiddenInit
Hidden <clinit>
afterHiddenInit
hiddenCall=hidden-ready
```

### 6.1. Explaining the Named Classes Section

1. `constant=7` appears before any `Named <clinit>` log, because `CONSTANT` is a compile-time constant and is inlined at the use site.
2. `loadClass=Named` proves `loader.loadClass(name)` finds the class without **running** its initializer yet.
3. `forNameFalseSame=true` proves the `false` overload returns the same `Class` object while still uninitialized.
4. As soon as `Named.value` is read, the JVM must initialize `Named`; thus `Named <clinit>` appears **before** `namedValue=42`.
5. `namedValueAgain=42` has no repeated initializer log.
6. `Class.forName(eagerName, true, loader)` requests initialization of `Eager`, so `Eager <clinit>` appears between `beforeForNameTrue` and `afterForNameTrue`.

### 6.2. Explaining the Hidden Class Section

1. `Template.class` and `getResourceAsStream` obtain the bytecode of the nested class without running `Template`'s static initializer.
2. `defineHiddenClass(..., false, NESTMATE)` **defines and links** a new hidden class from the bytecode. `false` does not request immediate initialization; `hidden.isHidden()` still returns `true`.
3. `beforeHiddenInit` appears, and then `hiddenLookup.ensureInitialized(hidden)` executes the `static` code, producing the `Hidden <clinit>` log.
4. After `afterHiddenInit`, calling `ensureInitialized` a second time does not run the static initializer again.
5. `findStatic` creates a matching `MethodHandle`; `invokeExact()` invokes the hidden class's method and returns `hidden-ready` even though the class cannot be looked up again by an ordinary name.

`<clinit>` in the logs is a string intentionally printed by the code, **not a line printed automatically by the JVM**.

## 7. `Lookup.defineHiddenClass`: Loading, Linking, and Initialization in Code Generation

For dynamically generated classes, a framework can build a class file `byte[]` and then call:

```java
MethodHandles.Lookup hiddenLookup =
        lookup.defineHiddenClass(classBytes, false);
Class<?> hidden = hiddenLookup.lookupClass();
```

An important requirement of the API is that the lookup must have appropriate privileges and the class file must belong to the same runtime package as the lookup class per the contract. The JVM defines the new class and then **links the class**, meaning format and verification requirements do not disappear.

If `true` is passed:

```java
MethodHandles.Lookup hiddenLookup =
        lookup.defineHiddenClass(classBytes, true);
```

the hidden class is also **initialized immediately before the call returns**. If the initializer has side effects, they occur right here.

With `false`, when explicit initialization is needed later:

```java
hiddenLookup.ensureInitialized(hidden);
```

Use a `Lookup` with access rights to the corresponding class; creating method handles or invoking members is also governed by standard Java access rules.

**Do not use `Class.forName(hidden.getName())` to locate a hidden class.** The `Class.getName()` string of a hidden class is not a binary name usable by name-based class-lookup APIs. If you need to use the class in a later step, retain its `Lookup`, `Class<?>`, instance, or method handle, not just a name string.

The `NESTMATE` option in the example relates to nestmate access privileges; it **does not** replace the `initialize` flag and does not bypass the verifier.

## 8. Class Initialization vs. Object Construction

Class initialization only executes the `static` part; it is different from creating individual objects and running constructors.

```java
class Example {
    static {
        System.out.println("class init");
    }

    Example() {
        System.out.println("new instance");
    }
}
```

On the first `new Example()`, the JVM ensures the class is initialized before running instance-creation logic. Every `new` invokes the constructor to create a new object, whereas the `static` initializer of the same class identity **does not run again** once it has succeeded.

Nor should resolution during linking be confused with method invocation: resolution resolves symbolic references, without automatically executing the body of every referenced method.

## 9. Why Can Errors Appear Late Even After a Class Is Loaded?

Because the JVM has latitude in choosing when resolution happens, a class can load successfully and still fail later when using a method or field of another dependency. In addition, initialization can call other code, causing dependent classes to be loaded/linked indirectly.

| Typical origin | Possible errors | What to check |
| --- | --- | --- |
| Loading / definition | `ClassNotFoundException` from name-based APIs; `NoClassDefFoundError` for dependent classes | Class loader, module path, classpath, class name |
| Class file format | `ClassFormatError`, `UnsupportedClassVersionError` | File magic, major/minor versions, compiler and JVM version |
| Verification | `VerifyError` | Bytecode, return types, stack/stack-maps, class generator |
| Resolution / linking | `NoSuchMethodError`, `NoSuchFieldError`, `IllegalAccessError` | Runtime dependencies, binary compatibility, access rights |
| Initialization | `ExceptionInInitializerError` when initializer throws an eligible exception | Code in `static`, field init order, dependencies called during init |

If a class has **failed initialization**, subsequent uses may encounter `NoClassDefFoundError` stating that the class could not be initialized. Not every `NoClassDefFoundError` is caused by a `.class` file missing from the classpath.

Specifically in code generation:

- `defineHiddenClass(bytes, false)` can still fail during checking/definition/linking even without running the static initializer.
- `defineHiddenClass(bytes, true)` can fail for those reasons as well as due to code inside the static initializer.
- Do not fix verifier errors by “disabling verification”; fix the generated bytecode and ensure the class file matches the runtime.

## 10. Common Mistakes

1. **“`ClassLoader.loadClass` already runs `static {}`.”** False: `loadClass(String)` does not itself request class initialization.
2. **“`Class.forName(name)` and `Class.forName(name, false, loader)` have the same side effects.”** False: the one-argument overload requests initialization; the `false` overload does not.
3. **“Merely having `SomeClass.class` means the class is initialized.”** False: a class literal does not initialize on its own.
4. **“Preparation executes `static int x = f()`.”** False: calling `f()` belongs to initialization.
5. **“Linking must always resolve every reference before initialization.”** False: resolution can be lazy.
6. **“`static final int LIMIT = 7` always triggers `<clinit>` when read.”** False for inlined compile-time constants.
7. **“`defineHiddenClass(bytes, false)` does not verify or link.”** False: the hidden class is still linked, even though initialization is not requested.
8. **“A hidden class has no class loader, so it cannot be initialized.”** False: a hidden class still has a defining loader and can be initialized; not being *discoverable by name* is a separate matter.
9. **“Every call to a static method re-runs `<clinit>`.”** False: a class is initialized successfully once per class identity.
10. **“`NoClassDefFoundError` always proves a missing file.”** False: a prior initialization failure or dependency linkage failure can also cause this error.

## 11. Applying This in Real Projects

If a code-generation tool needs to **define a class without running static setup yet**, consider `defineHiddenClass(..., false)`; prepare valid class file data and retain the `Lookup` reference for later use.

If you need to **guarantee that static setup completes before running an operation**, request initialization with the proper API:

```java
Class.forName(className, true, loader);   // named class
hiddenLookup.ensureInitialized(hidden);  // hidden class, with an appropriate lookup
```

When testing initialization timing, choose a class never used earlier in that JVM run, log inside the `static` initializer, and measure behavior by **log order**; do not infer the entirety of resolution activity just from a class appearing in a `ClassLoader`. If a test needs to reproduce a fresh initialization, use a new class identity or an isolated test environment rather than hoping an initialized class will reset itself.

Final checklist:

- Do you need to load a class, link bytecode, or execute initializers?
- Have you controlled `initialize` in `Class.forName` or `defineHiddenClass`?
- Is generated bytecode valid in format, version, and verifier compliance?
- Are there any `static final` compile-time constants causing confusion about initialization timing?
- Are you retaining `Class<?>`/`Lookup` for hidden classes?
- Do you understand that resolution can occur lazily and errors may surface at dependency use sites?

**Key takeaway:** Loading creates the runtime representation; linking verifies, prepares, and may resolve lazily; initialization is what runs static initializers. In Java 15+, a hidden class defined via `defineHiddenClass` is **defined and linked even with `initialize=false`**.

## Authoritative Documentation Still Applicable

- [JLS Java SE 26 — Chapter 12: Execution](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html): §12.2 loading, §12.3 linking, and §12.4 initialization.
- [JVMS Java SE 26 — Chapter 5](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-5.html): JVM semantics of loading, linking, initialization, and errors.
- [Oracle Java SE 26 — MethodHandles.Lookup.defineHiddenClass](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html#defineHiddenClass(byte%5B%5D,boolean,java.lang.invoke.MethodHandles.Lookup.ClassOption...)): linking hidden classes and the `initialize` flag.
- [Oracle Java SE 26 — Class.forName](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html#forName(java.lang.String,boolean,java.lang.ClassLoader)): loading and initialization control via parameter.
- [Oracle Java SE 26 — ClassLoader.loadClass](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html#loadClass(java.lang.String)): looking up/loading a class by name.

These mechanisms remain official APIs and semantics of modern Java; the examples are compatible with Java 17+ and do not rely on legacy or expired preview features.