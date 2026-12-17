# Distinguishing Loading, Linking, and Initialization

When the JVM needs to use a Java class, that class must be brought into the runtime, verified and linked to the types it references, and then initialized if an action requires initialization. These three phases are commonly called **loading**, **linking**, and **initialization**.

They are related, yet not synonymous. Loading creates the class definition in the JVM from its binary representation. Linking makes that definition valid and allows needed references to be used. Initialization executes the static initialization of the class. The fact that a class has been loaded does not mean it has been initialized; a class can be loaded and linked before the program actually runs a static method or creates an instance of it.

This lesson places the three phases in their proper positions within the class lifecycle, explains the steps of verification, preparation, and resolution, points out which actions trigger initialization, and guides reading logs and diagnosing class-loading errors.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish loading, linking, and initialization by purpose and outcome.
2. Explain that linking consists of verification, preparation, and resolution.
3. Describe how a class loader brings bytecode into the JVM and creates a class definition.
4. Identify active actions that trigger initialization and operations that do not.
5. Explain the role of the class initialization method and superclass initialization order.
6. Analyze the behavior of compile-time constants, static fields, and static initializers.
7. Identify errors occurring during loading, linking, or initialization.
8. Use javap and JVM logging to observe the class loading and initialization process.

## 1. Three Phases in the Class Lifecycle

### 1.1. The Overall Picture

The JVM specification describes the process of bringing a class into the runtime through three main phases:

~~~mermaid
flowchart TD
    A["Application needs a data type"] --> B["Loading"]
    B --> C1["Linking: Verification"]
    C1 --> C2["Preparation"]
    C2 --> C3["Resolution"]
    C3 --> D["Initialization"]
    D --> E["Class is ready for initialization behavior"]
    B -->|Error finding or reading definition| X["Loading failure"]
    C1 -->|Invalid bytecode| Y["Verification / Linkage error"]
    C3 -->|Cannot resolve reference| Z["Resolution / Linkage error"]
    D -->|Initializer fails| W["Initialization failure"]
~~~

| Phase | Key Question | Result |
|---|---|---|
| Loading | Where are the class bytes and how is the class definition created in the JVM? | The JVM has a class definition bound to a defining class loader. |
| Linking | Is that definition valid and can the references be used? | The class undergoes verification, preparation, and resolution as needed. |
| Initialization | When the class is used in a way that requires initialization, what static code must run? | The class initialization method executes according to JVM rules. |

You should not interpret the diagram as meaning all classes must be loaded, have all references resolved, and be initialized immediately at JVM startup. The JVM can load classes lazily, and certain symbolic references are only resolved when actually needed.

### 1.2. Loading Does Not Mean Initialization

For example, an application may request loading a class by name:

~~~java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
Class<?> type = loader.loadClass("com.example.Report");
~~~

Calling `loadClass` asks the loader to locate and load the class definition. This call by itself does not require executing `Report`'s static initializer.

Conversely:

~~~java
Class<?> type = Class.forName("com.example.Report");
~~~

The single-argument overload of `Class.forName` requests class initialization by default. You can control this behavior using the overload:

~~~java
Class<?> type = Class.forName(
    "com.example.Report",
    false,
    loader
);
~~~

The `false` argument requests not initializing the class at the time of the call. The class can still be loaded and linked as needed.

This distinction is very useful when frameworks scan the classpath, read annotations, inspect types, or discover plugins. A framework may need to know a class exists and read its metadata without wanting to run that class's static initializer yet.

### 1.3. Processes Can Occur Lazily and on Demand

The JVM does not necessarily load every class that might appear in a program right at startup. A class is typically loaded when requested via a loader or when the JVM needs a type to perform an operation.

Linking does not necessarily complete all resolution immediately either. The specification allows the JVM to resolve symbolic references eagerly or defer them until those references are used, provided errors are surfaced at the points required by the specification.

Initialization happens even later: a class can already be loaded and linked without having executed its static initialization because there has been no active use yet.

Therefore, when an error appears only on the first request, when a plugin is just activated, or on a rare branch, check whether the involved class or reference was only loaded, resolved, or initialized at that exact moment.

## 2. Loading: Bringing the Class Definition into the JVM

### 2.1. Sources of Class Bytes

A class loader locates the binary representation of a class. Sources of bytes can be:

- Directories containing class files.
- JARs or modules on the module path.
- A remote repository or server.
- Bytecode generated dynamically at runtime.
- A custom source supplied by an application or framework.

A class file typically contains a magic number, format version, constant pool, superclass and interface info, fields, methods, bytecode, and attributes.

You can inspect class file structure using:

~~~bash
javap -v -p com.example.Report
~~~

This command displays metadata and attributes of the class. To view method bytecode specifically, you can add the `-c` option.

### 2.2. The Class Loader Creates the Class Definition

At a high level, loading performs these tasks:

1. Locate or receive the class bytes.
2. Check the class file format sufficiently to read the structure.
3. Ask the JVM to create a class definition from the binary representation.
4. Associate the class definition with the defining class loader.
5. Create a `Class` object representing the class definition in the runtime.

The `Class` object is how Java reflection represents a class or interface. Two class definitions can share the same binary name while being created by two different defining class loaders; they are two distinct data types.

### 2.3. Parent Delegation and Defining Loader

In the common parent-first model, a class loader typically asks its parent loader first. Only if the parent loader cannot find the class does the current loader attempt to locate bytes from its own sources.

This model keeps platform classes consistent. Some plugin frameworks or application servers may apply child-first loading for certain groups of classes to isolate dependencies.

Distinguish:

- **Initiating loader:** the loader that initiates the request to load a class.
- **Defining loader:** the loader that actually defines the class in the JVM.

The identity of a class is tied to its binary name and defining loader. Hence, two classes with the same name `com.example.Plugin` defined by two different loaders are not the same type.

This explains certain errors such as `ClassCastException` between two classes with identical names or interface compatibility errors in plugin systems.

### 2.4. Special Cases

Not every data type is loaded from an ordinary class file:

- Primitive types like `int` and `boolean` have representing `Class` objects, yet are not loaded by a class loader as application class files.
- Array classes are created by the JVM at runtime; the defining loader of an array type depends on its reference element type. Arrays of primitive types do not require an application loader to load an element type.
- Certain platform classes are defined by the bootstrap loader; when calling `Class.getClassLoader()`, classes defined by the bootstrap loader typically return `null`.

### 2.5. Successful Loading Does Not Prove a Class Can Run

After loading, a class can still fail during linking or initialization. For example:

- The class file has a version unsupported by the JVM.
- Bytecode is invalid and rejected by the verifier.
- The class references a type or method that cannot be resolved.
- A static initializer throws an exception when the class is initialized.

Thus, seeing a successful class loading log entry is not enough to conclude that all dependencies and initialization logic of the class are valid.

## 3. Linking: Making the Class Definition Ready for Use

Linking consists of three steps: verification, preparation, and resolution. These three steps serve different purposes and may be executed by the JVM at different times.

~~~mermaid
flowchart TD
    A["Class definition has been loaded"] --> B["Verification"]
    B --> C["Preparation"]
    C --> D["Resolution"]
    B -->|Invalid| X["VerifyError or other linkage error"]
    C --> E["Static fields have initial values"]
    E --> D
    D -->|Missing class / field / method| Y["Corresponding LinkageError"]
    D --> Z["References can be used"]
~~~

### 3.1. Verification: Checking Validity

Verification checks that the class file and bytecode adhere to JVM format constraints and the type model. The goal is to ensure bytecode can execute safely within the JVM model.

Typical checks include:

- The class file has a valid structure and version.
- Class name, superclass, interfaces, and members are declared in valid format.
- Bytecode instructions use operands of the proper types.
- The operand stack neither underflows nor exceeds its bounds.
- Merged control-flow paths have compatible stack states.
- Local variables are read only after holding an appropriate value.
- Type and member access rules are obeyed.

For example, a handcrafted bytecode sequence trying to read an integer from an uninitialized slot or perform an operation on an incompatible type will be rejected by the verifier.

Modern class files may contain a `StackMapTable` to assist type verification at points in bytecode. This is metadata supporting the verifier, not instructions called directly by the program.

If bytecode is invalid, the JVM may throw `VerifyError` or another linkage error depending on the violation. Such errors commonly appear when using bytecode generators, instrumentation agents, incompatible compilers, or libraries whose bytecode has been transformed.

Verification does not replace application-level security checks. A program with valid bytecode can still contain business bugs, unauthorized data access, or unsafe resource usage.

### 3.2. Preparation: Preparing Static Data

During preparation, the JVM creates the structures needed for the class and prepares storage for static fields. Static fields are set to default values according to their types:

| Field Type | Default Value |
|---|---|
| Integer types | 0 |
| float | 0.0f |
| double | 0.0d |
| boolean | false |
| char | null character |
| Reference | null |

Example:

~~~java
class Configuration {
    static int retries = 5;
    static String endpoint = "https://service.example";
    static Object client = new Object();
}
~~~

During preparation, static fields initially hold default values. Initialization expressions such as `retries = 5` or `new Object()` execute during initialization via class initialization, in source-code order.

There is one special case: a `static final` field that is a constant variable under Java's definition, holding a compile-time constant value represented by a `ConstantValue` attribute. That constant value is established per preparation rules before the class is initialized. Not every `static final` field is a constant variable.

Example:

~~~java
class Limits {
    static final int MAX_RETRIES = 3;
    static final String REGION = "ap-southeast-1";

    static final Integer DEFAULT_PORT = Integer.valueOf(8080);
}
~~~

`MAX_RETRIES` and `REGION` can be constant variables because their initialization expressions are suitable compile-time constants. `DEFAULT_PORT` is not a constant variable because it is an object reference produced by a method call.

### 3.3. Resolution: Resolving Symbolic References

Bytecode usually does not store direct memory addresses to a class or method. Instead, it uses symbolic references in the constant pool.

For example, a method call instruction may reference:

- Class or interface name.
- Method name.
- Descriptor describing parameter types and return type.

Resolution converts a symbolic reference into a reference the JVM can use at runtime. This may involve locating the corresponding class, field, or method, checking access permissions, and verifying reference validity.

Source example:

~~~java
class InvoiceService {
    void create() {
        TaxCalculator calculator = new TaxCalculator();
        calculator.calculate();
    }
}
~~~

In `InvoiceService`'s bytecode, references to `TaxCalculator` and `calculate()` are described in the constant pool. When the JVM needs to use these references, it must locate the class definition and determine the matching member.

Errors that can occur during resolution include:

- `NoClassDefFoundError` when a required class cannot be found or its definition cannot be used.
- `NoSuchMethodError` when the referenced method does not exist in the matching runtime definition.
- `NoSuchFieldError` when the referenced field does not exist.
- `IllegalAccessError` when the reference violates access rules.
- `IncompatibleClassChangeError` when member kind or type relationships are incompatible with compiled bytecode.

### 3.4. Resolution Can Be Deferred

The JVM specification permits resolution to be performed eagerly or lazily. The JVM may resolve a reference early, or wait until bytecode actually uses that reference.

This has a practical consequence: an application can start up cleanly even if a rarely used branch references a missing or incompatible dependency. The error only surfaces when that branch runs.

For example, an application has modules for report processing, PDF export, and email sending. If the PDF dependency is only invoked when a user selects PDF export, a resolution error for the PDF library may only appear on the first request for that feature.

When investigating a late-appearing error, identify the bytecode instruction or call path that triggered resolution, rather than checking only process startup.

## 4. Initialization: Executing Class Initialization

### 4.1. The Class Initialization Method

Initialization is the phase that executes the class initialization method with the special name &lt;clinit&gt;, if the class has one.

The Java compiler generates &lt;clinit&gt; from:

- Static field initialization expressions that are not constant variables.
- Static initializer blocks.

Execution order follows textual appearance in the class source code.

Example:

~~~java
class AppSettings {
    static int first = initializeFirst();

    static {
        System.out.println("static block A");
    }

    static int second = initializeSecond();

    static {
        System.out.println("static block B");
    }

    private static int initializeFirst() {
        System.out.println("initialize first");
        return 10;
    }

    private static int initializeSecond() {
        System.out.println("initialize second");
        return 20;
    }
}
~~~

When `AppSettings` is initialized, the output order is:

~~~text
initialize first
static block A
initialize second
static block B
~~~

The compiler gathers these actions into &lt;clinit&gt; in textual order. There is no &lt;clinit&gt; if the class has no static initialization work to execute.

A constructor like `AppSettings()` is an instance initialization method, typically named &lt;init&gt; in bytecode. It is completely distinct from &lt;clinit&gt;:

| Special Name | Role | Timing |
|---|---|---|
| &lt;clinit&gt; | Initializes static data of a class or interface | When the class definition is initialized, at most once per class definition |
| &lt;init&gt; | Initializes a new instance | When an object constructor is invoked |

### 4.2. Actions That Trigger Initialization

The Java Language Specification defines several active uses that cause a class or interface to be initialized if it has not been initialized yet.

Common cases:

1. Creating a new instance of a class using the `new` operator.
2. Calling a static method declared by the class.
3. Assigning a static field declared by the class or interface.
4. Reading a static field declared by the class or interface, except for constant variables.
5. Certain reflection operations requiring class initialization, such as `Class.forName(name)` by default.

Example:

~~~java
class Feature {
    static {
        System.out.println("Feature initialized");
    }

    static void run() {
        System.out.println("run");
    }
}

public class Main {
    public static void main(String[] args) {
        Feature.run();
    }
}
~~~

`Feature.run()` is an active use because it invokes a static method declared by `Feature`. The JVM must initialize `Feature` before executing that call if the class has not been initialized yet.

### 4.3. Operations That Do Not Necessarily Trigger Initialization

Certain operations only need the class definition or metadata, without requiring class initialization:

- Calling `ClassLoader.loadClass(name)` does not require initialization.
- Calling `Class.forName(name, false, loader)` does not require initialization.
- Obtaining a class literal like `Feature.class` does not by itself initialize `Feature`.
- Calling `getClass()` on an existing object does not require initializing the class merely because of that operation.
- Creating an array whose element type is a class does not automatically initialize the element class.
- Reading a constant variable from another class generally does not initialize the declaring class, because the constant value can be embedded into the caller's bytecode.

This enables frameworks to read metadata or inspect types without executing static class logic yet. However, a subsequent operation can become an active use and trigger initialization.

### 4.4. Constant Variables and static final

A constant variable is a `final` variable of primitive type or `String` initialized with a constant expression as defined by the JLS.

Example:

~~~java
class ProductInfo {
    static {
        System.out.println("ProductInfo initialized");
    }

    static final int VERSION = 2;
    static final String NAME = "Learning Platform";
    static final Integer BUILD = Integer.valueOf(42);
}
~~~

Another class:

~~~java
public class Client {
    public static void main(String[] args) {
        System.out.println(ProductInfo.VERSION);
        System.out.println(ProductInfo.NAME);
    }
}
~~~

The compiler can embed the values of `VERSION` and `NAME` into `Client`'s bytecode. Reading these constant variables does not necessarily initialize `ProductInfo`.

`BUILD` is an `Integer` object, not a constant variable. Accessing `BUILD` is a static field access and can trigger initialization of `ProductInfo`.

This also explains certain binary compatibility issues: if a library changes the value of a compile-time constant without recompiling clients, clients may continue using the old value embedded in their bytecode.

### 4.5. Initialization Order of Superclass and Subclass

When a class is initialized, its superclass must be initialized first. This ensures the superclass's static part has run before the subclass's static part.

Example:

~~~java
class Parent {
    static {
        System.out.println("Parent initialized");
    }
}

class Child extends Parent {
    static {
        System.out.println("Child initialized");
    }
}

public class InitOrder {
    public static void main(String[] args) {
        new Child();
    }
}
~~~

Output:

~~~text
Parent initialized
Child initialized
~~~

The rules also cover superinterfaces declaring default methods in the order prescribed by the JLS when a class is initialized. Do not overgeneralize that every parent interface is automatically initialized simply because another class or interface is initialized.

Initializing an interface does not automatically initialize all of its superinterfaces merely because of the `extends` relationship. An interface is initialized when an appropriate active use occurs according to Java rules.

### 4.6. Initialization Is Synchronized

Initialization of a class definition is synchronized by the JVM using a lock associated with the class. The purpose is to ensure &lt;clinit&gt; executes successfully at most once for that class definition.

In summary:

- One thread acquires the right to perform initialization.
- That thread runs &lt;clinit&gt;.
- Other threads needing to initialize the same class wait until the initialization state is determined.
- If the same thread requests initialization of a class already being initialized by itself, the JVM handles it according to reentrant initialization rules and does not run &lt;clinit&gt; repeatedly.

This mechanism prevents other threads from observing static state as if initialization had finished while &lt;clinit&gt; is still running.

However, initialization can cause a deadlock if a static initializer spawns or waits on another thread while that thread needs to initialize a class locked by the first thread. Therefore, avoid placing network calls, thread waiting, or complex logic inside static initializers.

## 5. When Initialization Fails

### 5.1. Exceptions in &lt;clinit&gt;

Consider:

~~~java
class BrokenConfig {
    static final String VALUE = loadValue();

    private static String loadValue() {
        throw new IllegalStateException("Configuration unavailable");
    }
}
~~~

If an error occurs during initialization, the JVM marks that class definition as erroneous. On the first attempt, if the cause is a throwable that is not an `Error`, the JVM typically throws `ExceptionInInitializerError` wrapping the cause.

If &lt;clinit&gt; throws an `Error`, the JVM may propagate that `Error` directly instead of wrapping it in `ExceptionInInitializerError`.

### 5.2. Subsequent Uses May Receive NoClassDefFoundError

Once a class definition has been marked erroneous due to failed initialization, subsequent active uses do not re-run &lt;clinit&gt;. They typically receive `NoClassDefFoundError` indicating the class could not be initialized.

Therefore, distinguish two scenarios:

| Error | Meaning |
|---|---|
| ExceptionInInitializerError | The current initialization attempt failed due to an exception in static initialization. |
| Subsequent NoClassDefFoundError | The class definition previously failed initialization and is currently in an erroneous state. |

Do not look solely at `NoClassDefFoundError` and conclude a class file is definitely missing. Check earlier logs for an `ExceptionInInitializerError` or the original cause.

### 5.3. Initialization Cannot Be Retried by Calling a Static Method Again

Because the erroneous state is attached to the class definition created by the defining loader, calling the static method again or instantiating the class does not make the JVM re-run &lt;clinit&gt; for that definition.

In some plugin systems, creating a new defining class loader can create a new class definition, yet that is not a fix for a configuration error. It can also cause class loader leaks and create multiple copies of data types with the same name.

The proper remedy is to fix the root cause of the initialization failure, check configuration or dependencies, and then restart or reload within a clearly designed lifecycle.

## 6. Distinguishing Errors by Phase

Not every error with "Class" in its name is a loading error. Identify which phase the error occurred in and what the immediate cause is.

| Error | Typically Associated Phase | Meaning |
|---|---|---|
| ClassNotFoundException | Loading by requested class name | The loader could not find the requested class by name. This is a checked exception in APIs like `Class.forName`. |
| NoClassDefFoundError | Loading/linking or earlier failed initialization | The JVM cannot supply the required class definition; sometimes a consequence of an earlier failed initialization. |
| UnsupportedClassVersionError | Reading/defining class file | The class file has a version newer than the JVM supports. |
| VerifyError | Verification | Bytecode failed verifier checks. |
| NoSuchMethodError | Resolution/linking | Bytecode references a method that does not exist in the matching runtime class. |
| NoSuchFieldError | Resolution/linking | Referenced field does not exist. |
| IllegalAccessError | Resolution/linking | Member access is invalid under runtime access rules. |
| ExceptionInInitializerError | Initialization | Static initializer failed due to a throwable that is not an `Error`. |
| Original Error from &lt;clinit&gt; | Initialization | Initializer threw an `Error`; the error may be propagated directly. |

### 6.1. ClassNotFoundException and NoClassDefFoundError

`ClassNotFoundException` typically occurs when the program explicitly asks a loader to find a class by name, such as `Class.forName` or `ClassLoader.loadClass`, and it is not found.

`NoClassDefFoundError` is a `LinkageError`. It typically occurs when bytecode or runtime needs a class definition and cannot use it. Possible causes include:

- A dependency was present at compile time but absent at runtime.
- Incorrect classpath or module path.
- Class loader cannot see the required class.
- The class previously failed during initialization.
- A dependency was replaced incompatibly.

When seeing `NoClassDefFoundError`, read the full message and cause chain. `Could not initialize class` usually points to an earlier initialization failure; a message naming a missing class usually points to a dependency or class loader issue.

### 6.2. NoSuchMethodError and NoSuchFieldError

These errors typically reflect binary incompatibility between compiled code and the libraries present at runtime.

For example:

1. An application is compiled against a library version having `calculate()`.
2. Runtime loads a different library version that removed or changed the method signature.
3. When bytecode invokes that method, the JVM cannot resolve the corresponding reference.
4. The JVM throws `NoSuchMethodError`.

Check the dependency tree, actual class loaders, loaded JAR location, and method signatures with `javap`. Do not fix it merely by adding another JAR without verifying which version the loader selects.

## 7. Comprehensive Example: Observing the Three Phases

### 7.1. Creating a Demonstration Program

~~~java
class BaseConfig {
    static {
        System.out.println("BaseConfig <clinit>");
    }
}

class ServiceConfig extends BaseConfig {
    static final int RETRIES = 3;

    static {
        System.out.println("ServiceConfig <clinit>");
    }

    static void start() {
        System.out.println("ServiceConfig.start");
    }
}

public class LifecycleDemo {
    public static void main(String[] args) throws Exception {
        ClassLoader loader = LifecycleDemo.class.getClassLoader();

        System.out.println("before loadClass");
        Class<?> type = loader.loadClass("ServiceConfig");
        System.out.println("after loadClass");

        System.out.println("before Class.forName false");
        Class.forName("ServiceConfig", false, loader);
        System.out.println("after Class.forName false");

        System.out.println("before active use");
        ServiceConfig.start();
        System.out.println("after active use");
    }
}
~~~

Compile and run:

~~~bash
javac LifecycleDemo.java
java LifecycleDemo
~~~

Conceptual output:

~~~text
before loadClass
after loadClass
before Class.forName false
after Class.forName false
before active use
BaseConfig <clinit>
ServiceConfig <clinit>
ServiceConfig.start
after active use
~~~

The output illustrates that `loadClass` and `Class.forName` with `initialize=false` do not require running static initializers. Calling the static method is an active use and triggers initialization. `BaseConfig` is initialized before `ServiceConfig`.

Exact loading/linking timing and internal logs may vary by JVM. The program demonstrates initialization rules, rather than asserting that all linking work must finish at a specific source line.

### 7.2. Observing Class Loading and Initialization

With modern JDKs supporting unified logging:

~~~bash
java -Xlog:class+load=info,class+init=info LifecycleDemo
~~~

- `class+load` displays loaded class information.
- `class+init` displays initialization information.
- Logs can include many platform and library classes; filter by application class names.

On older JDKs, you can use the option:

~~~bash
java -verbose:class LifecycleDemo
~~~

Logging syntax and detail levels depend on the JVM version. Run `java -Xlog:help` to see supported tags and levels in the running runtime.

### 7.3. Inspecting Bytecode and the Constant Pool

Use:

~~~bash
javap -c -v -p LifecycleDemo
javap -c -v -p ServiceConfig
~~~

Focus on:

- Constant pool entries for class names, methods, and fields.
- `Code` attributes of `main` and `start`.
- The `invokestatic` instruction used to call `ServiceConfig.start()`.
- `ConstantValue` attribute if a constant variable field is emitted.
- The &lt;clinit&gt; method if the class has static initializers.

`javap` shows bytecode and metadata inside the class file. It does not reveal all internal JVM resolution timing; combine it with runtime logs when investigating.

## 8. Factors Affecting Order and Timing

### 8.1. Loading Is Driven by Runtime Demand, Not File Order

The JVM is not required to load classes alphabetically, by JAR order, or by source-code declaration order. A class may be loaded because of a superclass, interface, descriptor, reflection, framework scanning, or a runtime call that requires it.

Class loading log order can change when:

- Adding libraries or agents.
- Changing classpath/module path.
- Changing the JDK.
- Enabling/disabling framework components or plugins.
- Changing the first incoming request flow.

Do not rely on class loading log order as an application contract.

### 8.2. Linking Is Not Necessarily Eager

The JVM can defer resolution. A class can be loaded and verified successfully while a method reference is only resolved when the bytecode branch containing the invocation runs for the first time.

This frequently happens in applications with many optional features. A dependency used only in a rare feature may not trigger an error until that feature is invoked.

### 8.3. Initialization Only Occurs on Active Use

When a framework discovers a class or obtains a `Class` object, it does not necessarily run &lt;clinit&gt;. Initialization depends on active use and Java rules.

If a static initializer has side effects such as opening connections, reading config files, or registering global listeners, those side effects occur only when the class is initialized. This is one reason to avoid static initializers with I/O or overly complex environment dependencies.

### 8.4. Class Loaders Create Independent Namespaces

An application can have multiple loaders defining the same class name. That makes loading and resolution depend on which loader is performing the request.

When investigating class cast or linkage errors in plugins, record:

- Binary class name.
- `ClassLoader` of the object.
- Defining loader of the interface and implementation.
- JAR or module source used by the loader.
- Delegation rules of the loader.

Comparing class names alone is insufficient to determine whether two objects have the same runtime type.

## 9. Symptom-Based Investigation Guide

| Symptom | Phase to Check First | Data to Collect |
|---|---|---|
| ClassNotFoundException during plugin scan | Loading | Classpath/module path, class name, initiating loader, byte source. |
| UnsupportedClassVersionError | Loading/reading class file | Compile-time JDK and runtime JDK versions, class file major version. |
| VerifyError after instrumentation | Verification | Bytecode before/after transformation, StackMapTable, agent and compiler versions. |
| NoSuchMethodError after deploy | Resolution | Runtime JAR version, dependency tree, defining loader, method descriptor. |
| NoSuchFieldError after library upgrade | Resolution | Field signature, compile/runtime library versions. |
| ExceptionInInitializerError on first request | Initialization | Root cause, static initializer, config, I/O, and dependencies used in &lt;clinit&gt;. |
| NoClassDefFoundError: Could not initialize class | Earlier failed initialization | First log entry of `ExceptionInInitializerError` or original `Error`. |
| Slow application startup due to static initializer | Initialization | `class+init` log, JFR, I/O duration, and locks in initializers. |
| ClassCastException between two same-named classes | Loading/namespace | Defining loaders of both types and class origins. |

### 9.1. A Short Diagnostic Workflow

When encountering a class-related error:

1. Record the full exception, cause chain, and stack trace.
2. Determine whether the error occurred during a load request, when using a reference, or while running a static initializer.
3. Check the class loader and byte source of the class.
4. If it is a linkage error, compare compile-time and runtime dependency versions.
5. If it is an initialization error, find the root error inside &lt;clinit&gt; and identify the first active use.
6. Use class loading/initialization logs and `javap` to confirm your hypothesis.
7. After fixing the dependency or initializer, restart in an appropriate lifecycle and verify the class loads/initializes cleanly.

Do not treat every `NoClassDefFoundError` by adding a JAR to the classpath. If the class was already marked erroneous from a failed initialization, adding a JAR will not fix the state of the existing class definition.

## 10. Pitfalls to Avoid

1. **Assuming loadClass equals initialize.** `loadClass` requests loading the class, not running static initialization.
2. **Assuming linking is merely finding dependency files.** Linking comprises verification, preparation, and resolution.
3. **Assuming resolution always completes right after loading.** The JVM can defer resolution until the symbolic reference is used.
4. **Assuming static field initializers run during preparation.** Default values are established during preparation; ordinary static expressions execute in class initialization during initialization.
5. **Assuming every static final is a compile-time constant.** Only constant variables per Java's definition have special constant-value embedding behavior.
6. **Assuming every class literal or reflection call initializes the class.** Single-argument `Class.forName` initializes by default; the overload with `initialize=false` does not. Class literals do not initialize the class on their own.
7. **Assuming subclass initialization can skip the superclass.** Superclasses are initialized before subclasses per Java rules.
8. **Assuming all parent interfaces initialize when a class initializes.** Rules concern superinterfaces declaring default methods; not every parent interface initializes automatically.
9. **Assuming ExceptionInInitializerError is always the root error.** Check the cause; if the initializer throws an `Error`, that `Error` may be propagated directly.
10. **Assuming NoClassDefFoundError always means a missing class file.** It can also appear because a class definition failed initialization.
11. **Assuming the same class name means the same type.** Type identity also depends on the defining class loader.
12. **Assuming static initializers are the right place to start all services.** I/O, networking, or waiting on threads in class initialization can slow startup, cause deadlocks, or leave the class in an erroneous state.

## Conclusion

Loading brings a class definition into the JVM and associates it with a defining class loader. Linking makes the class definition valid and usable via verification, preparation, and resolution. Initialization executes class initialization on active use per Java rules; it is synchronized and runs once per class definition.

When diagnosing errors, classify the phase before acting: class lookup errors point to loaders and byte sources; `VerifyError` points to bytecode; `NoSuchMethodError` or `NoSuchFieldError` points to resolution and binary compatibility; `ExceptionInInitializerError` or a subsequent `NoClassDefFoundError` points to static initialization. Combining `javap`, class loading logs, initialization logs, and cause chains will pinpoint exactly where in the class lifecycle the error arose.
