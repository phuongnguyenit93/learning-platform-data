# Finding Class Representations and Creating Classes in the JVM

When a Java program uses a type for the first time, the JVM must locate the binary definition of that type, create a runtime class representation, and make that representation ready for verification, linking, and execution. This work belongs to the **class loading** and **linking** processes.

A Java class exists in several forms throughout its lifecycle: `.java` source code, `.class` class file, metadata structures managed by the JVM, a `java.lang.Class` object accessible to the program, and finally object instances created from the class. These forms are related, yet they are not the same thing. Understanding them helps explain why two classes with the same name can still be two different types, why loading a class does not mean executing its `static` blocks, and why an application can encounter class-loading errors even when the JAR file still exists.

## 1. From Source Code to Binary Representation

The `javac` compiler transforms Java source code into a class file. For example, the source code:

```java
package com.acme.billing;

public class InvoiceService {
    private final String currency;

    public InvoiceService(String currency) {
        this.currency = currency;
    }

    public String currency() {
        return currency;
    }
}
```

produces a binary representation in `com/acme/billing/InvoiceService.class` (when using standard compilation and directory structure). A `.class` file does not only contain bytecode instructions. It also contains information about format version, access flags, class and superclass names, the constant pool, fields, methods, descriptors, as well as attributes such as debug information, annotations, generic signatures, and method bytecode.

The JVM operates on the class file format according to the JVM specification. It does not need to know how the original source code was written, nor whether the bytecode file came from a directory, a JAR, the network, or was generated in memory. What the JVM requires is a valid binary representation that can be defined as a class.

Two common naming conventions need to be distinguished:

| Concept | Example | Where Commonly Encountered |
|---|---|---|
| Binary name | `com.acme.billing.InvoiceService` | Java APIs such as `Class.forName` and `ClassLoader.loadClass` |
| Internal name | `com/acme/billing/InvoiceService` | Class file structures and descriptors in bytecode |

The binary name identifies a type according to Java conventions; the internal name uses `/` to separate packages in the class file representation. When calling class-loading APIs, you typically pass the dot-separated binary name.

## 2. ClassLoader Locating and Defining Classes

The JVM coordinates with a `ClassLoader` object to locate a class definition. A class loader can obtain bytes from many sources: classpath directories, JAR files, modules, custom repositories, the network, or a bytecode generator. A custom class loader can also generate bytecode and then define the class directly from a `byte[]` array.

### 2.1 Common Class Loaders

In modern JDKs, applications typically interact with the following groups of loaders:

| Class Loader | General Role |
|---|---|
| Bootstrap ClassLoader | Loads core runtime platform classes, such as many classes in `java.base`. This is a loader implemented specially by the JVM; `Class.getClassLoader()` returns `null` for classes defined by the bootstrap loader. |
| Platform ClassLoader | Loads platform classes belonging to Java platform modules not loaded by the bootstrap loader. Accessible via `ClassLoader.getPlatformClassLoader()` since Java 9. |
| Application/System ClassLoader | Loads application classes according to the classpath or module path configuration. Accessible via `ClassLoader.getSystemClassLoader()`. |
| Custom ClassLoader | A loader created by an application or framework to load classes from custom sources or according to custom policies. |

In the default parent delegation model, a child loader asks its parent loader first. If the parent finds the class, the child loader uses that exact definition. Only if the parent cannot find it does the child loader search on its own. This mechanism keeps platform classes consistent and reduces the risk of an application accidentally replacing core types.

### 2.2 The `loadClass` Sequence

The default implementation of `ClassLoader.loadClass` can be summarized as follows. This is pseudocode to illustrate the processing flow; certain internal details depend on the JDK version and loader type.

```java
Class<?> loadClass(String name, boolean resolve)
        throws ClassNotFoundException {
    synchronized (getClassLoadingLock(name)) {
        // 1. Check whether this loader has already loaded the class.
        Class<?> type = findLoadedClass(name);

        if (type == null) {
            // 2. Try delegating to the parent (or bootstrap loader) first.
            try {
                ClassLoader parent = getParent();
                if (parent != null) {
                    type = parent.loadClass(name);
                } else {
                    type = findBootstrapClassOrNull(name);
                }
            } catch (ClassNotFoundException ignored) {
                // Parent did not find it; the current loader will try next.
            }

            // 3. Find and define the class itself if the parent does not have it.
            if (type == null) {
                type = findClass(name);
            }
        }

        // 4. Link the class when the caller requests resolve.
        if (resolve) {
            resolveClass(type);
        }
        return type;
    }
}
```

Key points in this flow:

1. `findLoadedClass` avoids defining the same name multiple times within the same loader.
2. `getParent()` represents the parent-child relationship of loaders. For the bootstrap loader, the parent is represented as `null`.
3. `findClass` is the extension point commonly overridden by custom loaders to locate bytecode.
4. `resolveClass` requests the JVM to link the class. Many symbolic references can be resolved lazily when needed, so the exact resolution time does not necessarily match the time `loadClass` is called.

Parent delegation is the default behavior, not a mandatory rule for every loader. Some frameworks, application servers, or plugin systems use a child-first policy within a specific scope to isolate library versions. When overriding `loadClass`, you must preserve proper synchronization, loaded-class checks, and rules for platform packages; otherwise, the application may create multiple incompatible versions of a type or break runtime assumptions.

### 2.3 Defining a Class from Bytecode

A custom loader typically overrides `findClass`, obtains the bytecode, and then calls `defineClass`. Minimal example:

```java
import java.util.Map;

public final class ByteArrayClassLoader extends ClassLoader {
    private final Map<String, byte[]> definitions;

    public ByteArrayClassLoader(
            ClassLoader parent,
            Map<String, byte[]> definitions) {
        super(parent);
        this.definitions = definitions;
    }

    @Override
    protected Class<?> findClass(String name)
            throws ClassNotFoundException {
        byte[] bytecode = definitions.get(name);
        if (bytecode == null) {
            throw new ClassNotFoundException(name);
        }

        return defineClass(name, bytecode, 0, bytecode.length);
    }
}
```

`defineClass` requires the input bytes to have a valid class file structure. The class name declared in the class file must match the name passed to the API; malformed bytecode, unsupported versions, or verification failures can cause linkage errors. The example above only demonstrates defining a class from a byte array; in real-world applications, a loader must also handle bytecode sources, packages, access permissions, concurrency, and data lifecycle.

## 3. Class Name, Class Loader, and Type Identity

A fundamental rule of the JVM is that the runtime identity of a class is determined by its **binary name and defining class loader** (the loader that actually defines the class).

Therefore, two classes with the same name `com.acme.Plugin` but defined by two different class loaders are two distinct runtime types. An instance of the first class cannot automatically be treated as an instance of the second class, even if both class files have identical contents.

```java
Class<?> first = loaderA.loadClass("com.acme.Plugin");
Class<?> second = loaderB.loadClass("com.acme.Plugin");

System.out.println(first == second); // Can be false
System.out.println(first.getName());
System.out.println(first.getClassLoader());
```

This commonly occurs in plugin systems, application servers, isolated test environments, or when the same library is packaged in multiple places. It also explains seemingly confusing `ClassCastException` errors: two objects may print the same class name yet still fail to cast to one another because they belong to two different definitions.

The JVM specification also distinguishes between an **initiating loader** and a **defining loader**. The initiating loader is the loader involved in requesting the class load; the defining loader is the loader that actually creates the class definition. For example, a child loader calls `loadClass`, while the parent loader finds and defines the class. In that case, the child loader is the initiating loader, and the parent loader is the defining loader. The `Class.getClassLoader()` API reports the defining loader.

A loader must not redefine a class with the same binary name within its own namespace. Attempting to define a duplicate class usually results in a `LinkageError`. The JVM also enforces loading constraints in situations where types with the same name must be viewed consistently across loader boundaries, such as when they appear in parameter types or return types of linked methods.

## 4. How the JVM Creates the Runtime Representation of a Class

After obtaining the bytecode, the JVM creates a class definition and manages the information needed to verify, link, reflect on, and execute the class. The process can be conceptualized as follows:

```mermaid
flowchart TD
    A[Application requests a type] --> B{Has the loader already loaded this type?}
    B -- Yes --> C[Return existing Class object]
    B -- No --> D[Try bootstrap or parent loader]
    D -- Found --> E[Use definition provided by parent loader]
    D -- Not found --> F[findClass: retrieve bytecode]
    F --> G[defineClass: create class definition]
    E --> H[Link when needed]
    G --> H
    H --> I[Class object and runtime metadata ready]
    I --> J[Initialize on active request]
```

### 4.1 The `java.lang.Class` Object

For every type defined by the JVM, a Java program can access an object representing that type through `java.lang.Class`. For example:

```java
Class<InvoiceService> type = InvoiceService.class;

System.out.println(type.getName());
System.out.println(type.getSuperclass());
System.out.println(type.getDeclaredMethods().length);
System.out.println(type.getClassLoader());
```

The `Class` object is the Java-level gateway to type information: name, superclass, interfaces, constructors, fields, methods, annotations, and class loader. Reflection uses this information. `Class` also enables creating instances via reflection, checking type assignability, and querying associated resources.

You should not equate the `Class` object with all the internal data the JVM needs for execution. `Class` is the Java-level representation; the JVM also manages its own internal metadata and runtime structures.

### 4.2 Metadata in the JVM and the HotSpot Example

The JVM specification describes the behavior and format to comply with, without requiring every JVM to use the exact same internal memory layout. In HotSpot, you can picture two related parts:

- **Class metadata** stores information about the class such as inheritance relationships, the runtime constant pool, field and method descriptors, dispatch tables, and data needed for verification/linking. HotSpot manages this metadata in **Metaspace**, which uses native memory.
- **Class mirror** is the `java.lang.Class` object residing on the Java heap, associated with the class metadata and visible to Java code through expressions like `InvoiceService.class`.

In HotSpot, `static` field values are attached to the class mirror on the heap, while descriptive field and class information resides in metadata. Layout details may vary by JVM and version; Metaspace is a HotSpot-specific term, not a memory region mandated by the JVM specification for every implementation.

An instance such as `new InvoiceService("VND")` is a separate object on the heap. It has an object header and storage for instance fields according to a JVM-determined layout. The instance references the class metadata so the JVM knows the object's type and how to invoke its methods. Bytecode and method metadata are not duplicated into each instance.

### 4.3 Special Cases: Primitive Types and Arrays

Not every type is found by reading a regular `.class` file:

- Primitive types such as `int`, `boolean`, `long`, and `void` have corresponding `Class` objects, but they are not classes defined by an application class loader. `int.class.getClassLoader()` returns `null`.
- Array classes are created by the JVM on demand, without needing a separate class file for each array type. For example, `InvoiceService[]` is an array type.
- For reference arrays, the defining loader of the array class is tied to the defining loader of the element type. Primitive arrays are defined by the bootstrap loader.

Therefore, finding `InvoiceService.class` and the JVM creating the `InvoiceService[]` type are two different scenarios, even though both can be observed through a `Class` object.

## 5. Distinguishing Loading, Linking, and Initialization

Loading, linking, and initialization are related phases with distinct meanings. Distinguishing them is especially important when investigating slow startup, missing-class errors, or the behavior of `static` variables.

### 5.1 Loading

Conceptually, loading consists of finding the binary representation of a class and creating its class definition in the JVM. As a result, the JVM has a runtime type and a corresponding `Class` object. For ordinary classes, a class loader participates in locating and defining the bytecode.

A class can be loaded before the program creates any instance of it. Conversely, having a `.class` file on the classpath does not mean the JVM has loaded it: the loader only looks up the class when an appropriate request occurs.

### 5.2 Linking

Linking prepares a class definition so the JVM can use it safely. According to the specification model, linking consists of three activities:

1. **Verification:** checks class file structure, bytecode validity, data types, and safety constraints. For example, the JVM checks that operand flow is type-consistent and jump instructions do not target invalid bytecode offsets.
2. **Preparation:** allocates storage for `static` fields and assigns default values according to their types; constant fields with a `ConstantValue` attribute are assigned their constant value according to class file rules. At this stage, initialization expressions requiring Java code execution such as `static int limit = computeLimit()` are not executed yet; that code belongs to the initialization phase.
3. **Resolution:** transforms symbolic references in the runtime constant pool into direct references to the target class, field, or method. The JVM may perform this eagerly or defer it until the reference is used, depending on the implementation and context.

For example, a method's bytecode may contain a symbolic reference to `java/lang/String.length:()I`. When that reference is resolved, the JVM identifies the corresponding method according to lookup rules and language/runtime access checks.

### 5.3 Initialization

Initialization is when the JVM executes class initialization code, primarily the special `<clinit>` method generated by the compiler from `static` field initializers and `static` blocks.

```java
public class CacheConfig {
    static final int DEFAULT_SIZE = 128;
    static int currentSize;

    static {
        currentSize = DEFAULT_SIZE * 2;
        System.out.println("CacheConfig initialized");
    }
}
```

Preparation sets `currentSize` to its default value `0`. When the class is initialized, `<clinit>` runs and assigns `currentSize = 256`. Thus, loading or linking a class does not automatically mean that its `static` block has run.

Initialization is typically triggered by active operations such as creating an instance, calling a `static` method, reading/writing a `static` field that is not a compile-time constant per JVM rules, or calling `Class.forName` with its default initialization mode. Before initializing a class, the JVM ensures the necessary superclasses have been initialized; superinterfaces declaring default methods also have specific ordering rules in the specification.

Compare the following calls:

```java
// Load the class via the loader; does not request class initialization.
Class<?> a = ClassLoader.getSystemClassLoader()
        .loadClass("com.acme.billing.InvoiceService");

// Load the class without initializing it.
Class<?> b = Class.forName(
        "com.acme.billing.InvoiceService",
        false,
        ClassLoader.getSystemClassLoader());

// The single-argument form requests class initialization by default.
Class<?> c = Class.forName("com.acme.billing.InvoiceService");
```

`ClassLoader.loadClass` by standard contract does not actively execute initializers. `Class.forName(String)` requests initialization; the overload with the `initialize` parameter lets you choose the behavior explicitly.

## 6. Class Lifecycle and Memory

Within a single class loader, a loaded class definition is typically reused for subsequent requests. The JVM does not create a new metadata copy each time the program calls `new`; each `new` merely creates a new instance of the already defined type.

In HotSpot, class metadata is managed in Metaspace, object instances and class mirrors reside on the Java heap, and JIT-compiled machine code is managed in the Code Cache. These regions serve different purposes:

| Component | Typical Contents | Managed Region in HotSpot |
|---|---|---|
| Class metadata | Class information, methods, runtime constant pool | Metaspace (native memory) |
| Class mirror | `java.lang.Class` object, Java-level class data | Java heap |
| Instance | Object header and per-object fields | Java heap |
| JIT machine code | Compiled native code for fast execution | Code Cache |

A class loader can be reclaimed when there are no remaining reachable reference paths to it and class-unloading conditions are met. When a loader becomes eligible for reclamation, the classes it defined can be unloaded; this usually occurs during a GC cycle that supports class unloading. You should not rely on an exact unloading time because the JVM decides when reclamation occurs.

A class loader leak happens when an application unintentionally keeps a loader alive longer than expected. Common examples include long-lived threads holding an old context class loader, a `ThreadLocal` retaining objects from a plugin, a static cache holding plugin `Class` objects or instances, or listeners not unregistered when an application is redeployed. The consequence can be classes failing to unload, Metaspace steadily growing, and ultimately running out of native memory.

## 7. Observing Class Loading Activity

When you need to know where a class was loaded from or which loader defined it, you can start with built-in JDK tools.

### 7.1 Enabling Class Load and Unload Logging

With modern JDKs, Unified Logging lets you enable logs right at JVM startup:

```bash
java -Xlog:class+load=info,class+unload=info \
     -cp app.jar com.acme.Main
```

Class load logs show which classes are loaded and often include source/loader details depending on the JDK version. Class unload logs help confirm whether classes are being reclaimed. On older JDKs without Unified Logging, `-verbose:class` can be used.

### 7.2 Inspecting Class Loaders Programmatically

```java
static void describe(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    System.out.println("name   = " + type.getName());
    System.out.println("loader = " + loader);
    System.out.println("module = " + type.getModule());
}
```

If `loader` is `null`, the class was defined by the bootstrap loader. When debugging plugins or server applications, you should check the class loaders of both the interface class and the implementation class; having the same class name is not enough to prove they belong to the same runtime type.

### 7.3 Viewing Process Loader Statistics

You can use `jcmd` to query a running Java process:

```bash
jcmd <pid> VM.classloader_stats
```

This command provides statistics on class loaders and associated metadata on supported JDKs. Available diagnostic commands can vary by version and distribution; run `jcmd <pid> help` to view the commands supported on a specific process. Java Flight Recorder also provides class-loading events, which are useful when correlating class loading with CPU, GC, and thread timelines.

## 8. Common Errors and Investigation Strategy

| Error | Typical Meaning | What to Check |
|---|---|---|
| `ClassNotFoundException` | An explicit class-loading operation could not find the requested name. | Check the binary name, classpath/module path, bytecode source, and the loader being invoked. |
| `NoClassDefFoundError` | The JVM needed a class definition but could not use it; possibly due to a missing runtime dependency or an earlier initialization failure. | Read the full cause chain and logs before the first failure; verify the dependency is present at runtime. |
| `UnsupportedClassVersionError` | The class file version is newer than what the running JVM supports. | Compare the compile-time JDK with the runtime JDK; compile for the appropriate target or upgrade the runtime. |
| `ClassFormatError` / `VerifyError` | Malformed class file or bytecode failed verification. | Inspect bytecode generated/transformed by the compiler, bytecode enhancer, or agent. |
| `LinkageError` | Conflict when defining or linking a class, field, or method. | Check for duplicate JARs, incompatible API versions, and class loader relationships. |
| `ClassCastException` despite identical class names | Two classes with the same name were defined by different loaders. | Print `getClassLoader()` for both types and identify where each loader was created. |

A practical investigation workflow can follow this order:

1. Record the full binary name of the class in the exception.
2. Identify whether the failing operation was `loadClass`, reflection, instance creation, or linking a method/field.
3. Print the class loaders of the calling class and the involved class; if using plugins, check the thread's context class loader.
4. Enable `class+load` logging to see from which source the JVM loaded the class.
5. Check dependencies and bytecode versions in the actually deployed artifact.
6. If the issue appears after multiple deployments, check whether surviving class loaders, threads, `ThreadLocal`, caches, or listeners are retaining references to the old application.

## 9. Key Takeaways

- A class loader locates the binary representation and defines the class in the JVM; bytecode sources can be files, JARs, the network, or in-memory generated data.
- In the default model, a child loader delegates to its parent first, and only then locates the class via `findClass` and defines it via `defineClass`.
- The runtime identity of a class depends on both its binary name and its defining class loader. Two classes with the same name but different defining loaders are two distinct types.
- The `java.lang.Class` object is the Java interface for observing a type; HotSpot also manages separate metadata, typically in Metaspace.
- Loading, linking, and initialization are distinct phases. `static` blocks run during initialization, not merely because the class file was found.
- Class loading logs, `Class.getClassLoader()`, `jcmd`, and Java Flight Recorder help trace class origins, loader conflicts, and class loader leaks.

Whenever you encounter a class-related error, trace all three factors: **class name**, **bytecode source**, and **defining class loader**. Together, these three pieces of information usually reveal whether the problem lies in finding bytecode, defining the type, linking references, or loader lifecycle.
