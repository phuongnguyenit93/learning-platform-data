# Class loading, linking, initialization, and class loaders

## 1. How does a Java class begin operating?

When running a Java 27 application, the JVM does not necessarily load and initialize every class mentioned in the source code immediately. Bringing a type into a usable state consists of stages with distinct contracts:

1. **Loading:** find the binary representation and create an object representing the class or interface in the JVM.
2. **Linking:** verify the binary representation, prepare class-level data, and resolve symbolic references as needed.
3. **Initialization:** execute static variable initializers and **static { ... }** blocks, in textual order and according to language rules.
4. **Execution:** create objects, invoke methods, and run business logic after the required steps.

The **class loader** is the component that determines how to locate or create a class definition; it also helps define the **runtime identity of a class**. This directly affects plugins, application servers, dependency isolation, reflection, JPMS, linkage errors, and class metadata reclamation.

~~~mermaid
flowchart TD
    S["Need to use a class"] --> L["Loading: find bytes, create Class"]
    L --> K["Linking"]
    K --> V["Verification: check class file / bytecode"]
    V --> P["Preparation: prepare static fields with default values"]
    P --> R["Resolution: link symbolic references when needed"]
    R --> I["Initialization: <clinit> if present and triggered"]
    I --> E["Object creation / method invocation"]
    N["ClassLoader and module environment"] --> L
    R -.->|"May resolve lazily, even after init"| E
~~~

This diagram is explanatory, **not a rigid execution schedule**: the JVM is permitted to resolve certain references *lazily* while still honoring rules on error timing. What is mandatory is that a class be loaded before linking; **verification and preparation must complete before initialization**.

This content belongs to the **JVM, memory, and garbage collection** chapter, scoped to **Java 27 and related topics**. All illustrated APIs and tools remain applicable in Java 27; they do not rely on the extension mechanism, finalization, or deprecated class-loading mechanisms.

## 2. Class, object, and class loader are different things

Three concepts are easily mixed up:

| Concept | Explanation | Example |
|---|---|---|
| **Class file** | Binary representation, usually ending in **.class**, produced by a compiler or bytecode generator | **Order.class** on disk |
| **Class<?>** | **java.lang.Class** object representing a type at runtime | **Order.class** in Java code |
| **ClassLoader** | Object/agent that defines or delegates class loading | Application class loader |
| **Instance** | Object created from a specific class | **new Order(...)** |
| **Class metadata** | Runtime information needed to execute classes, methods, constant pool... | Internal JVM-managed structures |

A class can be **loaded** before its first instance is created. Conversely, creating an instance requires the class to be prepared and initialized according to the rules.

~~~java
record Order(String id) {}

Class<Order> type = Order.class; // Obtain Class object
Order instance = new Order("O-1"); // Create instance

System.out.println(type == instance.getClass()); // true
~~~

For **record**, **enum**, interface, annotation interface, and array types, the JVM also has corresponding Class objects. Do not assume ClassLoader applies only to ordinary classes.

## 3. Loading: finding the binary representation and creating the runtime type

**Loading** starts from a type name and a class loader. It can involve reading bytes from the classpath/module path/JAR, from an application-managed source, or from a runtime-provided mechanism.

Depending on implementation, a class loader can:

- Search for the class from configured locations.
- Delegate the search to a parent loader.
- Check whether the class has already been loaded.
- Turn valid class-file bytes into a definition through the appropriate API.
- Return the **Class<?>** representing an existing definition.

**A loaded class does not mean all of its static initializers have run.** That is why a framework can inspect metadata before actually initializing a class.

Do not guess how a loader reads data: with named modules, classes can come from a module image or module layer; with plugins, classes can come from JARs. Not every class maps to a regular file on the filesystem.

## 4. Binary name and runtime class names

For a top-level class, the binary name typically has the form **package.Type**. For a nested class, the binary representation typically contains **$**:

~~~java
public class NameDemo {
    static class Nested {}

    public static void main(String[] args) {
        System.out.println(Nested.class.getName());
        // NameDemo$Nested

        System.out.println(Nested.class.getCanonicalName());
        // NameDemo.Nested
    }
}
~~~

**Class.forName(String)** and **ClassLoader.loadClass(String)** take names according to their API contracts; do not replace **$** with **.** when loading a nested class by binary name.

A class file's **binary name** must match the name the loader is defining; arbitrarily altering bytes or spoofing a class name can lead to **NoClassDefFoundError**, **ClassFormatError**, **LinkageError**, or other verification failures.

For arrays, the name from **Class.getName()** uses special syntax such as **[Ljava.lang.String;** or **[I**. If you only need a class literal, use **String[].class** or **int[].class** instead of constructing string names manually.

## 5. Linking: verification, preparation, resolution

**Linking** is not synonymous with checking bytecode alone. It comprises three distinct activities:

| Phase | Role | Notes |
|---|---|---|
| **Verification** | Checks format/type relationships and structural constraints of the class file and bytecode | Do not run untrusted bytes merely because verification succeeded |
| **Preparation** | Prepares **static** fields with **default values** and checks linking constraints | Does not execute ordinary static assignment expressions yet |
| **Resolution** | Turns symbolic references to classes, fields, methods, and other elements into runtime links | Not required to finish all at once |

The JVM specification permits flexible reference resolution strategies. Thus, a method reference error might appear only when a code path actually uses that method, not necessarily when the class is first loaded.

**Do not treat the diagram “Load → Verify → Prepare → Resolve all → Initialize” as a strict total order for all references.** The JVM must preserve specification invariants, but resolution can continue after initialization where permitted.

## 6. Verification: bytecode must be valid

Verification helps the JVM ensure that a class representation does not violate formatting and type rules required for execution.

Related error cases:

- Corrupted or structurally invalid class file → may encounter **ClassFormatError**.
- Bytecode violates verification rules → may encounter **VerifyError**.
- Class file compiled for a newer class-file version than the runtime supports → **UnsupportedClassVersionError**.
- Inconsistent class/interface hierarchy or incompatible change → variants of **LinkageError**.

Typical example: building with JDK 27 and running on an older runtime that does not support the corresponding class-file version. This differs from **ClassNotFoundException**, which generally indicates the class was not found via the requested loading mechanism.

**Verification is not a security sandbox for executing arbitrary bytecode from untrusted sources.** If a plugin runs with process permissions, plugin code can still read/write files or make network calls according to OS permissions and application controls.

## 7. Preparation: static fields receive default values

During preparation, the JVM prepares class-level fields with default values based on their types. Example:

~~~java
final class Settings {
    static int retryCount = 3;
    static boolean enabled = true;
    static String endpoint = "https://example.com";

    static {
        System.out.println("Settings initialized");
    }
}
~~~

Semantically:

- **int**, **boolean**, reference, and other variables are prepared with default values (0, false, null...), subject to special rules for **constant variables**.
- Expressions like **retryCount = 3** or the **static** block belong to **initialization**, not preparation.
- This does not mean an application can directly observe every preparation state through ordinary field reads: reading a static field that is not a compile-time constant normally **triggers initialization first**.

A **constant variable** such as **static final int LIMIT = 100;** receives special treatment under the Java Language Specification and may be inlined as a constant value by the compiler at reference sites.

## 8. Resolution: from symbolic reference to runtime entity

A class file typically contains **symbolic references** in its constant pool, such as class, field, or method names. Resolution turns them into corresponding runtime information according to access and class-loading rules.

~~~java
final class Payment {
    static int calculate(int amount) {
        return amount * 2;
    }
}

int result = Payment.calculate(21); // 42
~~~

To call **Payment.calculate**, the JVM needs to resolve the relevant class and method references when needed. Resolution also checks constraints such as access permissions, field/method existence, types, and matching signatures.

An application can load a class successfully and still fail when invoking a method that was removed from the running library version:

~~~text
App compiled with library-v2: Payment.calculate(int)
Runtime uses library-v1:        no matching method
                                ↓
                         NoSuchMethodError
~~~

This is a **binary compatibility mismatch**. Fix it by aligning the **dependency actually loaded at runtime**, not by wrapping every call in try/catch.

## 9. Initialization: when do static initializers run?

Class initialization assigns static fields from initializer expressions and executes **static { ... }** blocks in the appropriate textual order.

~~~java
final class Configuration {
    static String endpoint = loadEndpoint();

    static {
        System.out.println("Configuration static block");
    }

    static String loadEndpoint() {
        System.out.println("Loading endpoint");
        return "https://example.com";
    }

    static String endpoint() {
        return endpoint;
    }
}
~~~

When **Configuration** is initialized for the first time:

~~~text
Loading endpoint
Configuration static block
~~~

Subsequent uses **within the same class identity**, once initialization has succeeded, do not re-run those initializers.

The JVM name for the class/interface initialization method is **<clinit>**. It is not the instance constructor **<init>**; you cannot invoke **<clinit>** directly as an ordinary Java method.

**Design warning:** Do not use static initializers for long I/O, failure-prone operations, or creating resources without lifecycle management. An error here can render the class unusable within the current loader.

## 10. Actions that normally trigger initialization

According to the Java Language Specification, initialization occurs before active uses of a type, specifically:

1. **new T(...)** creates an instance of class T.
2. Invoking a **static method** declared by T.
3. Assigning to a **static field** declared by T.
4. Reading a **static field** declared by T that **is not a constant variable**.
5. Certain reflection operations or specified runtime mechanisms requiring class initialization.
6. Running a class selected as an entry point must also satisfy initialization rules.

~~~java
final class DatabaseSettings {
    static int poolSize = initializeSize();

    private static int initializeSize() {
        System.out.println("DatabaseSettings initialized");
        return 8;
    }

    static int getPoolSize() {
        return poolSize;
    }
}

// First read of a non-constant static field:
System.out.println(DatabaseSettings.poolSize);
// DatabaseSettings initialized
// 8
~~~

**Only the class that actually declares the static field needs to be initialized by reading that field**. If **SubClass.INHERITED_FIELD** references a field declared in SuperClass, the operation does not automatically initialize SubClass just because SubClass's name was written.

**Loading** a class, **looking up** metadata, or evaluating **SomeType.class** does not necessarily trigger initialization; see the sections below.

## 11. Class literals do not automatically run static initializers

Obtaining a Class object via **T.class** normally does not trigger initialization of T:

~~~java
public class LiteralDemo {
    static final class Target {
        static {
            System.out.println("Target initialized");
        }

        static void ping() {
            System.out.println("Target.ping");
        }
    }

    public static void main(String[] args) {
        Class<?> type = Target.class;

        System.out.println(type.getSimpleName());
        // Target

        Target.ping();
        // Target initialized
        // Target.ping
    }
}
~~~

**Target.class** only creates or retrieves the required type representation; **Target.ping()** is the active use that triggers initialization.

Do not conclude that all reflection calls skip initialization: for example, **Constructor.newInstance** or certain reflective reads/invocations of static members require initialization under API rules.

## 12. static final: compile-time constants vs. runtime values

**static final** does not automatically mean **compile-time constant**. For primitives or Strings initialized with a *constant expression*, the compiler may inline the value at usage sites.

~~~java
public class ConstantDemo {
    static final class Flags {
        static final int VERSION = 27; // constant variable
        static final String LABEL = "Java" + "27"; // constant variable

        static final Integer BOXED_VERSION = 27; // not a constant variable
        static final String RUNTIME =
            System.getProperty("java.version"); // runtime expression

        static {
            System.out.println("Flags initialized");
        }
    }

    public static void main(String[] args) {
        System.out.println(Flags.VERSION); // 27
        System.out.println(Flags.LABEL);   // Java27

        System.out.println(Flags.BOXED_VERSION);
        // Flags initialized
        // 27

        System.out.println(Flags.RUNTIME);
        // Runtime version; does not print "Flags initialized" again
    }
}
~~~

**Integer BOXED_VERSION** is an object reference, not a constant variable in the JLS sense. Reading it triggers initialization of Flags even though the field is **static final**.

**Library upgrade implication:** If a public constant was inlined into client code, changing that constant in a JAR without recompiling the client can leave the client using the old value. For APIs whose values may change, avoid misusing compile-time constants as a dynamic configuration mechanism.

## 13. Class.forName and ClassLoader.loadClass are different

Common APIs:

| API | Primary meaning | Initializes immediately? |
|---|---|---|
| **T.class** | Obtain Class object | Does not automatically trigger initialization |
| **Class.forName(name)** | Find/load/link and initialize class using the appropriate caller loader | **Yes** for the found class under this overload's contract |
| **Class.forName(name, false, loader)** | Find/load/link class using the specified loader | **Does not require initialization** |
| **Class.forName(name, true, loader)** | Find/load/link and initialize | **Yes** |
| **loader.loadClass(name)** | Load class via loader, equivalent to resolve=false in the default overload | **Does not require initialization** |

Standalone demo:

~~~java
public class ForNameDemo {
    static class Lazy {
        static {
            System.out.println("Lazy initialized");
        }
    }

    public static void main(String[] args) throws Exception {
        String name = Lazy.class.getName();
        ClassLoader loader = Lazy.class.getClassLoader();

        Class<?> unloadedInit = Class.forName(name, false, loader);
        System.out.println("Loaded only: " + unloadedInit.getSimpleName());

        Class<?> withInit = Class.forName(name, true, loader);
        System.out.println("Same class: " + (unloadedInit == withInit));
    }
}
~~~

Output:

~~~text
Loaded only: Lazy
Lazy initialized
Same class: true
~~~

**Do not treat initialize=false as a guarantee against any side effects:** loading and linking may still need to read resources, initialize the class loader, or trigger dependency-related errors. The parameter only specifies whether **initialization of the target class itself** is requested.

In addition, each overload has its own detailed contract, especially for modules, array classes, or primitive type names; check the **Class.forName** Javadoc before building a plugin mechanism from arbitrary strings.

## 14. Complete demo: load first, initialize later

The program **ClassLifecycleDemo.java** below confirms class loading/initialization order via the console, without external libraries.

~~~java
public class ClassLifecycleDemo {
    static class Parent {
        static {
            System.out.println("Parent initialized");
        }
    }

    static class Child extends Parent {
        static final int COMPILE_TIME_CONSTANT = 42;

        static final String RUNTIME_VALUE = initializeRuntimeValue();

        static {
            System.out.println("Child static block");
        }

        static String initializeRuntimeValue() {
            System.out.println("Child runtime field initialized");
            return "ready";
        }

        Child() {
            System.out.println("Child constructor");
        }

        static void ping() {
            System.out.println("Child.ping");
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("1. Obtain Class literal");
        Class<?> type = Child.class;
        System.out.println(type.getName());

        System.out.println("2. forName without initialization");
        Class.forName(type.getName(), false, type.getClassLoader());

        System.out.println("3. Read compile-time constant");
        System.out.println(Child.COMPILE_TIME_CONSTANT);

        System.out.println("4. Read non-constant static field");
        System.out.println(Child.RUNTIME_VALUE);

        System.out.println("5. Create instance");
        new Child();

        System.out.println("6. Invoke static method");
        Child.ping();
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 ClassLifecycleDemo.java
java ClassLifecycleDemo
~~~

Output:

~~~text
1. Obtain Class literal
ClassLifecycleDemo$Child
2. forName without initialization
3. Read compile-time constant
42
4. Read non-constant static field
Parent initialized
Child runtime field initialized
Child static block
ready
5. Create instance
Child constructor
6. Invoke static method
Child.ping
~~~

Takeaways:

- **Child.class** and **Class.forName(name,false,loader)** do not run Child's static initializer on their own.
- Reading **COMPILE_TIME_CONSTANT** does not initialize Child.
- Reading **RUNTIME_VALUE** triggers initialization of Parent then Child.
- The **constructor** runs per instance creation, not in place of class initialization.
- Calling **ping** after Child is already initialized does not re-run static blocks.

## 15. Superclasses and superinterfaces: initialization order

When a class is initialized, its uninitialized **superclasses** must be initialized first. In addition, relevant **superinterfaces that declare default methods** are also initialized according to JLS rules, if not yet initialized.

When an interface itself is initialized independently, **it does not by default initialize all of its superinterfaces**.

~~~java
public class ParentOrderDemo {
    static class Parent {
        static {
            System.out.println("Parent");
        }
    }

    static class Child extends Parent {
        static {
            System.out.println("Child");
        }
    }

    public static void main(String[] args) {
        new Child();
    }
}
~~~

Output:

~~~text
Parent
Child
~~~

Note: when referencing **Child.someStaticField** where the field is actually **declared by Parent**, the operation initializes only Parent; simply writing Child's name does not make the JVM initialize Child.

For interfaces, fields are implicitly **public static final**, yet not every initializer is a compile-time constant expression. An interface field whose initializer calls a method can trigger initialization when used.

## 16. Preparation vs. initialization under circular dependencies

Static initialization can reference another class, leading to hard-to-predict initialization chains:

~~~java
public class CircularDemo {
    static class A {
        static int x = B.y + 1;
    }

    static class B {
        static int y = A.x + 1;
    }

    public static void main(String[] args) {
        System.out.println("A.x=" + A.x);
        System.out.println("B.y=" + B.y);
    }
}
~~~

When initializing A begins:

1. A.x already has default value **0** from preparation.
2. Computing A.x requires B.y, so B begins initialization.
3. B computes **A.x + 1** while A is being initialized by the same thread; the observed value may be **0**, so B.y becomes **1**.
4. A resumes and computes **B.y + 1**, so A.x becomes **2**.

Output:

~~~text
A.x=2
B.y=1
~~~

This example only illustrates how dependency order and default values affect results; **it is not a pattern to use in business logic**.

**Recommendation:** avoid circular references in static initializers, I/O, or holding locks for long periods. Use configuration and object initialization via dependency injection or factories with explicit lifecycles when dependencies are complex.

## 17. Multithreaded initialization and deadlock risk

The JVM coordinates class/interface initialization across threads. If two threads need to initialize the same class concurrently, one thread may perform initialization while the other must wait.

A successfully initialized class does not run its **static initializer** multiple times merely because multiple threads access it. However, that does **not** make mutable static state thread-safe after initialization.

Dangerous scenario: **ClassA.<clinit>** acquires a lock or invokes a component waiting on **ClassB.<clinit>**, while another thread initializes ClassB and waits for ClassA. The result can be a hard-to-diagnose deadlock.

~~~text
Thread-1: initializing ClassA
           └─ waits for ClassB

Thread-2: initializing ClassB
           └─ waits for ClassA
                => deadlock risk
~~~

Keep static initialization to small, deterministic values with minimal side effects. If you need to open a connection pool, start a scheduler, or register listeners, place them in an **application lifecycle** with explicit startup/shutdown and clear error reporting.

## 18. What happens if a static initializer fails?

An error during class initialization can leave the class in an **erroneous** state for that class identity.

~~~java
public class FailedInitializationDemo {
    static class Broken {
        static final int VALUE = initialize();

        static int initialize() {
            throw new IllegalStateException("Configuration missing");
        }
    }

    public static void main(String[] args) {
        for (int attempt = 1; attempt <= 2; attempt++) {
            try {
                System.out.println(Broken.VALUE);
            } catch (LinkageError failure) {
                System.out.println(
                    attempt + ": " + failure.getClass().getSimpleName()
                );
            }
        }
    }
}
~~~

Normally on a JVM conforming to the JLS/JVMS contract:

~~~text
1: ExceptionInInitializerError
2: NoClassDefFoundError
~~~

**Why does the second attempt differ from the first?**

- If an initializer throws a non-Error exception, the JVM normally wraps it in **ExceptionInInitializerError**.
- After initialization fails, the class is marked as unable to initialize within the current class identity.
- Subsequent uses typically throw **NoClassDefFoundError** indicating the class could not be initialized.

If the initializer throws an **Error**, that Error may propagate directly, so do not assume the first failure is **always** ExceptionInInitializerError.

**Do not assume NoClassDefFoundError has only one cause, a missing JAR.** It can also follow an earlier initialization failure; locate the first exception in the logs and inspect the cause chain.

## 19. ClassNotFoundException and NoClassDefFoundError

These two errors sound similar but usually reflect different situations:

| Symptom | Common situation | How to handle |
|---|---|---|
| **ClassNotFoundException** (checked) | Code calls **Class.forName** / **ClassLoader.loadClass** requesting a name not found | Check class name, module path/classpath, loader, and JARs |
| **NoClassDefFoundError** (LinkageError) | JVM needs a class during execution, but its definition is missing or failed to initialize | Find missing dependency, binary mismatch, or prior init failure |
| **ExceptionInInitializerError** (Error) | Static initializer threw an exception requiring wrapping | Find the root cause inside static init |
| **UnsupportedClassVersionError** | Class file requires a newer JVM version | Run on a compatible JVM or compile for the proper target |
| **VerifyError** / **ClassFormatError** | Invalid format or bytecode | Check compiler, bytecode generator, or artifact integrity |
| **NoSuchMethodError** / **NoSuchFieldError** | Application runs against a binary-incompatible dependency | Align dependency versions at runtime |
| **IllegalAccessError** | Access permissions during linking disallow the access | Check module exports and binary compatibility |

A **NoClassDefFoundError: Could not initialize class ...** typically points to a previous initializer failure. Do not look only at the latest request's stack trace, because the initial failure may be in startup logs.

## 20. ClassLoader: the delegation model

**java.lang.ClassLoader** is an abstract class responsible for finding or creating class definitions. The default behavior of **loadClass(String, boolean)** follows the **parent delegation** model:

1. Check whether the class has already been loaded by this loader or recorded accordingly.
2. Ask the parent loader to find the class (or bootstrap if there is no parent).
3. If the parent does not find it, call **findClass(name)** on the current loader.
4. If needed and requested, perform corresponding linking.

~~~mermaid
flowchart TD
    R["Request loadClass('com.example.Plugin')"] --> C{"Already loaded?"}
    C -->|"Yes"| O["Return Class<?>"]
    C -->|"No"| P["Delegate to parent loader"]
    P -->|"Parent found"| O
    P -->|"Not found"| F["Child loader's findClass"]
    F -->|"Found"| O
    F -->|"No"| E["ClassNotFoundException"]
~~~

**This is the default model, not an invariant for every custom class loader.** Some plugin environments or application servers use custom strategies for dependency isolation; changing delegation requires understanding the consequences for type identity, package sealing, security, and module compatibility.

Do not override **loadClass** just to "avoid conflicts" when the real issue is wrong version/dependency configuration. For parent-first custom class loaders, normally override **findClass** and let the default loadClass manage delegation.

## 21. Three common built-in class loaders

Java 27 has key built-in class-loading mechanisms:

| Loader | General role | How to obtain reference |
|---|---|---|
| **Bootstrap** | Loads core platform classes according to JVM rules | Usually represented as **null** in Class.getClassLoader() |
| **Platform** | Loads certain platform modules/classes | **ClassLoader.getPlatformClassLoader()** |
| **Application/System** | Loads most application classes according to launcher rules | **ClassLoader.getSystemClassLoader()** |

~~~java
public class LoaderInspectionDemo {
    public static void main(String[] args) {
        System.out.println("String loader: "
            + String.class.getClassLoader());

        System.out.println("App loader: "
            + LoaderInspectionDemo.class.getClassLoader());

        System.out.println("Platform loader: "
            + ClassLoader.getPlatformClassLoader());

        System.out.println("System loader: "
            + ClassLoader.getSystemClassLoader());
    }
}
~~~

Example output on a typical JVM:

~~~text
String loader: null
App loader: jdk.internal.loader.ClassLoaders$AppClassLoader@...
Platform loader: jdk.internal.loader.ClassLoaders$PlatformClassLoader@...
System loader: jdk.internal.loader.ClassLoaders$AppClassLoader@...
~~~

Class loader class names, **toString()** formatting, and identity hashes in the output **are not a stable contract across JVM releases**.

**Bootstrap returning null does not mean "no class loader" at the JVM level.** It is simply how the Java API represents the runtime's built-in bootstrap loader in that context.

## 22. Class identity = binary name + defining loader

One of the most important JVM concepts:

> Two classes with the same **binary name** defined by **two different defining class loaders** can be **two distinct runtime types**.

~~~text
Loader A ── defines "com.example.api.Record" ──> Class A
Loader B ── defines "com.example.api.Record" ──> Class B

Same name, but Class A != Class B
~~~

This explains perplexing errors such as:

~~~text
ClassCastException: com.example.Plugin cannot be cast to com.example.Plugin
~~~

The issue is not necessarily a wrong type name: **two definitions of the same name exist in different loaders**.

The **defining loader** is the loader that actually defines the class. An **initiating loader** may be another loader that requested loading and received the result defined by a delegated loader. Thus, you should not say every loader calling loadClass creates a new definition.

Good plugin design typically shares **API interfaces** through a stable parent loader while isolating implementations and dependencies in separate loaders when justified.

## 23. Demo: two loaders defining the same class name

The **ClassLoaderIdentityDemo.java** example below intentionally creates two custom loaders and redefines the bytes of a simple nested class. This is an **educational demo**, not a pattern for loading untrusted code in production.

~~~java
import java.io.IOException;
import java.io.InputStream;

public class ClassLoaderIdentityDemo {
    static class Payload {
        String message() {
            return "hello";
        }
    }

    static final class IsolatedLoader extends ClassLoader {
        private final String isolatedName;

        IsolatedLoader(String isolatedName) {
            super(ClassLoaderIdentityDemo.class.getClassLoader());
            this.isolatedName = isolatedName;
        }

        @Override
        protected Class<?> loadClass(String name, boolean resolve)
                throws ClassNotFoundException {

            if (!name.equals(isolatedName)) {
                return super.loadClass(name, resolve);
            }

            synchronized (getClassLoadingLock(name)) {
                Class<?> result = findLoadedClass(name);

                if (result == null) {
                    String resource = name.replace('.', '/') + ".class";

                    try (InputStream input =
                             getParent().getResourceAsStream(resource)) {
                        if (input == null) {
                            throw new ClassNotFoundException(name);
                        }

                        byte[] bytes = input.readAllBytes();
                        result = defineClass(name, bytes, 0, bytes.length);

                    } catch (IOException failure) {
                        throw new ClassNotFoundException(name, failure);
                    }
                }

                if (resolve) {
                    resolveClass(result);
                }

                return result;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        String name = Payload.class.getName();

        ClassLoader leftLoader = new IsolatedLoader(name);
        ClassLoader rightLoader = new IsolatedLoader(name);

        Class<?> left = leftLoader.loadClass(name);
        Class<?> right = rightLoader.loadClass(name);

        System.out.println(left.getName().equals(right.getName()));
        System.out.println(left == right);
        System.out.println(left.getClassLoader() == right.getClassLoader());
        System.out.println(Payload.class.isAssignableFrom(left));
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 ClassLoaderIdentityDemo.java
java ClassLoaderIdentityDemo
~~~

Output:

~~~text
true
false
false
false
~~~

The two loaders read **the exact same bytecode source** yet create two definitions with distinct identities. The class loaded by the application parent loader, **Payload.class**, is also not assignable from the Payload defined by the child loader.

**Why intentionally override loadClass in the demo?** This is a **child-first experiment for one specific binary name** to prove identity. In production, you must consider delegation, package definitions, linkage errors, and API sharing; **do not** switch an entire system to child-first merely to reproduce this effect.

A class loader is not a sandbox for executing malicious code. Do not feed arbitrary bytecode from untrusted sources into this loader.

## 24. Classpath, module path, and JPMS

A Java 27 application can start using the classpath or module path:

~~~bash
# Classpath:
java -cp app.jar com.example.Main

# Module path:
java --module-path mods --module com.example.app/com.example.Main
~~~

| Concept | Responsibility |
|---|---|
| **Classpath** | Where classes in the unnamed module can be found under the corresponding configuration |
| **Module path** | Where the JVM/launcher locates named modules and builds the module configuration |
| **module-info.java** | Declares **requires**, **exports**, **opens**, **uses**, **provides** |
| **ClassLoader** | Loads or defines classes according to the runtime environment |
| **Module** | Organizes readability and package access across module boundaries |
| **ModuleLayer** | Runtime structure for defining/resolving groups of modules |

**JPMS and class loading are related mechanisms, not identical ones.** A class may exist on the module path, yet its module might not be resolved into the application configuration. A package may be found by a loader, yet not exported to the caller module, making it inaccessible as public API.

Conversely, a module **exporting** a package **does not by itself** create a new loader or guarantee that a class can be found under a misconfigured path.

**Opening a package with opens** for deep reflection is likewise no solution for **ClassNotFoundException** when the artifact is genuinely absent from the runtime configuration.

## 25. Reflection, ServiceLoader, and the context class loader

In a plugin system, a library may need to discover implementations of an API interface. Rather than scanning and accessing private classes manually, prefer **ServiceLoader** when the contract fits.

A module may declare:

~~~java
module com.example.app {
    uses com.example.spi.Processor;
    exports com.example.spi;
}
~~~

Implementation module:

~~~java
module com.example.processor {
    requires com.example.app;
    provides com.example.spi.Processor
        with com.example.processor.DefaultProcessor;
}
~~~

Application code:

~~~java
for (Processor processor : ServiceLoader.load(Processor.class)) {
    processor.process();
}
~~~

The snippet assumes **Processor** is a public API interface, **DefaultProcessor** is a valid implementation, and the modules are resolved/included in the configuration; this is a **multi-file/multi-module design snippet**, not a standalone Java file.

Some discovery APIs use the **thread context class loader**:

~~~java
ClassLoader context =
    Thread.currentThread().getContextClassLoader();

System.out.println(context);
~~~

The context loader can help a framework find application classes/resources when a base library lacks direct visibility into the caller's classpath/module configuration. However, changing the context loader carelessly can cause a library to load the wrong version, retain references to a plugin loader, or behave inconsistently across threads.

When changing the context loader within a specific scope, always save and restore the previous loader in a **finally** block.

## 26. Loading resources is not the same as loading classes

ClassLoader also supports locating resources:

~~~java
import java.io.InputStream;

ClassLoader loader = ClassLoader.getSystemClassLoader();

try (InputStream input =
         loader.getResourceAsStream("config/app.properties")) {

    if (input == null) {
        throw new IllegalStateException("Missing resource");
    }

    // Read configuration with a byte limit and explicit charset.
}
~~~

Principles:

- **getResourceAsStream** returns null when the resource is not found within the search scope.
- Normal resource paths use **/**, not dot-separated Java package names.
- With **Class.getResourceAsStream**, a path starting with **/** is absolute per API rules; with **ClassLoader.getResourceAsStream**, do not prepend a leading /.
- Resources inside a **named module** are also subject to encapsulation/visibility rules per the API.
- A resource **does not have to be a physical file** on disk; do not always convert resource URLs to **Path.of(...)** to read them.

**Data protection:** Do not pass user-supplied resource names to look up secrets on the classpath; only access resources explicitly exposed by the application.

## 27. Thread safety when writing a custom ClassLoader

A custom ClassLoader must handle concurrent load requests and avoid defining the same name twice.

**getClassLoadingLock(name)** is the API tool for synchronization during class loading. A loader registered as **parallel capable** can lock per class name; a non-parallel-capable loader may use a shared lock, increasing contention.

~~~java
@Override
protected Class<?> loadClass(String name, boolean resolve)
        throws ClassNotFoundException {

    synchronized (getClassLoadingLock(name)) {
        // Check loaded class, delegate, or define it yourself.
        // Never call defineClass repeatedly for the same name.
    }

    // Conceptual illustration, not a complete implementation.
}
~~~

If a loader only needs to add another search location in a parent-first model, consider overriding **findClass** or using an existing suitable loader instead of rewriting the full delegation and locking protocol.

**Do not hold locks while invoking arbitrary plugin code.** Class loaders calling into one another or waiting on other locks can deadlock, especially when loading multiple plugins concurrently.

When defining classes yourself, you must also consider package consistency, protection domains, modules, sealing, and loading constraints. **Reading bytes and calling defineClass alone does not build a sound module/plugin system.**

## 28. JVM memory: class metadata, heap, and metaspace

In modern **HotSpot**, class metadata is typically managed in **metaspace**, using native memory; this differs from Java objects on the heap.

~~~text
JVM process memory (simplified)
├── Java heap
│   ├── application objects
│   ├── Class mirrors and related runtime data
│   └── objects holding references to loaders
├── Metaspace / class metadata (HotSpot)
├── Thread stacks
├── Code cache / JIT-generated code
└── Other native allocations
~~~

Distinguish carefully:

- **You cannot infer total JVM memory from -Xmx alone.**
- **Metaspace** is a HotSpot implementation detail, not an absolute byte-placement mandate for every Java VM.
- Loading too many classes or creating many uncollected loaders can sharply increase metadata memory.
- **Class objects** and **ClassLoader objects** on the heap can hold references that keep corresponding metadata alive.

Example limiting metaspace in a HotSpot process:

~~~bash
java -XX:MaxMetaspaceSize=256m -jar application.jar
~~~

The number **256m is only an example**, not a general recommendation. Setting the limit too low can cause **OutOfMemoryError: Metaspace**, even when the heap still has free space.

## 29. Class unloading and why loaders are easily retained

Class metadata can be reclaimed when reachability conditions and JVM GC/unloading policies allow. However, **there is no guarantee a class will be unloaded immediately once an instance is no longer used**.

For plugins loaded via dedicated class loaders, common retention causes include:

- A **static cache** in a parent application class holding a plugin instance, Class object, or reflection Method.
- A **Thread** or **thread context class loader** still referencing the plugin loader.
- A **ThreadLocal** or task submitted to an executor still holding plugin data.
- Unregistered listeners, callbacks, schedulers, or MBeans.
- A registry, ServiceLoader/cache, or third-party library holding references.
- Executing classes or related objects not yet eligible for collection.

~~~mermaid
flowchart LR
    A["App singleton / cache"] --> B["Plugin instance / Class<?>"]
    B --> C["Plugin ClassLoader"]
    C --> D["Class metadata"]
    E["Long-lived thread / TCCL"] --> C
    F["Scheduled task / listener"] --> B
~~~

**Calling close() on URLClassLoader alone does not guarantee immediate class unloading.** Closing the loader properly releases closeable resources such as JAR handles, but the JVM must still evaluate reachability.

Nor should **System.gc()** be treated as a "forced class unload" operation. It does not guarantee immediate reclamation even when called.

## 30. Diagnosing class loading and unloading with JVM logging

Java 27 on HotSpot supports **Unified JVM Logging**, allowing you to observe class loading and unloading with appropriate tags:

~~~bash
java -Xlog:class+load=info,class+unload=info \
  -cp . ClassLifecycleDemo
~~~

The command above uses **\\** line continuation for compatible shells; in Windows PowerShell, write it on one line or use the shell's line-continuation syntax:

~~~bash
java -Xlog:class+load=info,class+unload=info -cp . ClassLifecycleDemo
~~~

Log output can include class names and where each class was loaded from. **Log volume can be very large** because the JVM loads many internal classes before running application code.

When deeper observation is needed, check the logging tags supported by the running runtime for **class initialization**, class resolution, or class loader data. Avoid very old JVM logging flags as a primary mechanism in Java 27; consult current **-Xlog** documentation.

If you only want to run the static initializer order demo, **you do not need logging enabled**; logging commands are for inspecting JVM internals during investigation.

## 31. Using jcmd to inspect a running JVM

**jcmd** is a JDK diagnostic tool capable of sending commands to a running JVM when sufficient permissions exist.

~~~bash
# List Java processes visible to the tool:
jcmd -l

# Use the actual PID from your environment:
jcmd <pid> VM.classloaders
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.metaspace

# View the list of commands supported by that exact JVM:
jcmd <pid> help
~~~

| Command | What is it for? |
|---|---|
| **VM.classloaders** | Displays the hierarchy/relationships of class loaders |
| **VM.classloader_stats** | Statistics on class loaders and related data |
| **VM.metaspace** | Metaspace statistics in HotSpot |
| **VM.command_line** | Checks the command line of the running JVM |
| **help** | Lists currently supported commands and arguments |

**<pid>** in the examples is a placeholder for a real PID, not a literal string to type. Some commands incur overhead and can affect the process; run them only with operational authorization and genuine need.

Do not rely on a single metric to declare a "metaspace leak." Track class count/loader count over time, redeploy cycles, reference retention, GC activity, and actual workload behavior.

## 32. Measuring loaded classes with ClassLoadingMXBean

**java.lang.management.ClassLoadingMXBean** lets you read summary counts without parsing JVM logs.

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassCountDemo {
    public static void main(String[] args) {
        ClassLoadingMXBean stats =
            ManagementFactory.getClassLoadingMXBean();

        System.out.println("Loaded now: "
            + stats.getLoadedClassCount());

        System.out.println("Total loaded: "
            + stats.getTotalLoadedClassCount());

        System.out.println("Total unloaded: "
            + stats.getUnloadedClassCount());
    }
}
~~~

- **getLoadedClassCount()**: number of currently loaded classes.
- **getTotalLoadedClassCount()**: total number of classes loaded over the JVM lifetime.
- **getUnloadedClassCount()**: total number of classes unloaded per runtime counts.

Counts can change as the program runs and as the JVM loads classes supporting metrics/logging. If the loaded class count keeps rising across repeated plugin loads/unloads where unloading is expected, that is a signal to investigate—**not sufficient proof of a leak from a single snapshot**.

## 33. Class Data Sharing and startup optimization

Modern Java provides mechanisms to reduce class-loading cost or optimize startup, such as **Class Data Sharing (CDS)** and JDK-provided cache/AOT mechanisms.

These mechanisms can reduce work or share metadata according to JVM rules, but they:

- **Do not eliminate class loader boundaries** or make two classes with different defining loaders the same runtime type.
- **Do not allow bypassing Java initialization rules**.
- **Do not prove every class is already initialized** before main runs.
- Depend on launcher configuration, JDK build, workload, class types, and packaging.

When measuring startup, separate **loading/linking** time, **static initialization** time, dependency injection time, I/O, JIT compilation, and service startup steps. A slow application does not necessarily call for a custom class loader.

## 34. Using javap to inspect class files and <clinit>

**javap** helps inspect compiled class file/bytecode structure. For example, after compiling ClassLifecycleDemo:

~~~bash
javap -c -p 'ClassLifecycleDemo$Child'
~~~

On Windows PowerShell, single quotes prevent **$** from being interpreted as a shell variable reference. Other shells may require appropriate quoting.

With **-c**, javap prints method bytecode; **-p** includes non-public members. You can inspect the static initializer method corresponding to **<clinit>**, if the class has runtime initialization to perform.

~~~text
static {};
  Code:
     ...
     invokestatic ...
     putstatic ...
     ...
~~~

This is a bytecode inspection tool, not a mandatory step for understanding every line of Java source. The compiler can generate additional methods or runtime structures, so do not assume a strict one-to-one mapping between source and bytecode for every Java feature.

## 35. Common practical errors and fixes

| Error / symptom | Possible cause | How to investigate |
|---|---|---|
| **ClassNotFoundException** | Wrong name, missing JAR, wrong loader/module resolution | Check binary name, classpath, module path, loader |
| **NoClassDefFoundError** | Missing runtime dependency or prior class initialization failure | Find first error, dependency, cause chain |
| **ExceptionInInitializerError** | Error in static block or field initializer | Inspect root cause; avoid I/O in static init |
| **UnsupportedClassVersionError** | Runtime too old for class file | Align JDK/toolchain and target release |
| **NoSuchMethodError** | Compiled code and runtime JAR lack matching binary contract | Identify actual loaded JAR, check dependency graph |
| **ClassCastException: X to X** | Two classes with the same name defined by different loaders | Inspect **getClassLoader()**, shared API classes |
| **ServiceLoader finds no provider** | Wrong module/service registration or context loader | Check uses/provides, module resolution, runtime environment |
| **Static initializer runs multiple times on hot reload** | Class defined by new loaders | Check loader identity; each class identity initializes independently |
| **Metaspace grows after redeploy** | Class loaders and metadata remain reachable | Check threads, caches, listeners, Class objects, jcmd |
| **Startup deadlock** | Circular static init or locks/loader synchronization | Thread dump; replace static I/O with explicit lifecycle |
| **Cannot read resource despite JAR present** | Wrong resource path or module encapsulation | Check loader, path, exports/opens per API |
| **setAccessible blocked** | JPMS package not open | Use public API or properly scoped qualified opens |
| **Error happens only in production** | Different module path/classpath, JDK, CDS, loader tree | Compare startup flags and runtime class sources |

Always distinguish **class lookup errors**, **linking errors**, **initialization errors**, and **runtime errors during method execution**; their fixes differ.

## 36. Hands-on exercises

**Exercise 1 — Triggers.** Create a class with a compile-time constant, a static final field calling a method, and a static block. Use **T.class**, **Class.forName(name,false,loader)**, read the constant, and read the runtime field; record the exact moment the static initializer runs.

**Exercise 2 — Parent order.** Create Parent and Child with static blocks; access an inherited static field through Child's name, then invoke a static method declared directly on Child. Compare which classes actually initialize.

**Exercise 3 — Error lifecycle.** Write a class whose static initializer throws IllegalStateException. Catch **LinkageError** on the first and second uses; explain ExceptionInInitializerError and NoClassDefFoundError.

**Exercise 4 — Class loader identity.** Run **ClassLoaderIdentityDemo** and print **getClassLoader()**, **getName()**, **==**, and **isAssignableFrom**. Explain why equal class names do not produce the same type.

**Exercise 5 — Module path.** Create two named modules: one exports an API package and the other requires it. Try importing a non-exported internal package; explain why an access error differs from a missing class.

**Exercise 6 — Resource loading.** Place a test resource on the classpath and read it with **Class.getResourceAsStream** and **ClassLoader.getResourceAsStream**. Compare path rules with and without a leading **/**.

**Exercise 7 — Diagnostics.** Run the demo with **-Xlog:class+load=info,class+unload=info**. Find log lines containing your application class names; do not rely on the order of all internal JVM classes.

**Exercise 8 — Metaspace.** In an authorized environment, inspect **VM.classloader_stats** and **VM.metaspace** via jcmd before and after creating/discarding a group of plugin loaders. Measure multiple times; do not conclude from one snapshot.

**Exercise 9 — Plugin design.** Propose how to share interfaces via a parent loader, load implementations with ServiceLoader, and close plugin resources/threads upon unload. Explain why to prevent ClassLoader leaks through static caches.

## 37. Checklist on loading, linking, and initialization in Java 27

- [ ] Distinguish **class file**, **Class object**, **class loader**, **instance**, and metadata.
- [ ] Understand the three core phases: **loading → linking → initialization**.
- [ ] Know that linking includes **verification**, **preparation**, and **resolution**; resolution can occur lazily.
- [ ] Do not confuse preparation (default static values) with initialization (running static expressions/blocks).
- [ ] Distinguish **Class literal**, **Class.forName(false)**, and operations that actively trigger initialization.
- [ ] Check compile-time constants when changing static final values in a library.
- [ ] Remember superclass init runs before subclass, plus rules for superinterfaces with default methods.
- [ ] Avoid static initialization with I/O, long locks, or circular dependencies.
- [ ] Know that a first initializer error may be **ExceptionInInitializerError**, and subsequent ones **NoClassDefFoundError**.
- [ ] Distinguish ClassNotFoundException, NoClassDefFoundError, VerifyError, UnsupportedClassVersionError, and NoSuchMethodError.
- [ ] Use the parent delegation model unless explicit isolation is required.
- [ ] Understand **defining loader + binary name** determines runtime class identity.
- [ ] Share plugin APIs via a stable loader; avoid duplicate API classes.
- [ ] Distinguish module **requires/exports/opens** from ClassLoader responsibilities.
- [ ] Do not treat reflection or custom class loading as a security sandbox.
- [ ] Manage thread context class loaders, caches, listeners, and executor lifecycles.
- [ ] Do not assume closing URLClassLoader or calling System.gc() immediately unloads classes.
- [ ] Monitor metaspace and class loader counts via logging, jcmd, and MXBeans when needed.
- [ ] Do not confuse heap usage with total native/process memory.
- [ ] Verify runtime classpath/module path and class sources when binary mismatches arise.
- [ ] Use current Java 27 APIs/tools rather than the extension mechanism or legacy logging flags.
- [ ] Separate class-loading troubleshooting from running deep Content QA across the whole curriculum.

**Conclusion:** Class loading determines **which type definition enters the JVM and through which loader**; linking ensures the class can be used under JVM constraints; initialization runs static initializers when needed. Understanding all three stages alongside class loader identity explains seemingly baffling errors like "X cannot be cast to X," repeated initialization failures, missing methods at runtime, and metaspace growth after redeploy. In Java 27, prefer explicit dependency/module configuration, stable public APIs, explicit resource lifecycles, and modern JVM observability tools.

## References

- [Java SE 27 — Java Language Specification, Chapter 12](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-12.html): class loading, linking, initialization, and class unloading.
- [Java SE 27 — Java Virtual Machine Specification, Chapter 5](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-5.html): creation, loading, verification, preparation, resolution, and initialization.
- [Java SE 27 — ClassLoader](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassLoader.html): parent delegation, loadClass, findClass, getClassLoadingLock, and resource loading.
- [Java SE 27 — Class](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Class.html): class literals, forName, getClassLoader, and reflection.
- [Java SE 27 — ServiceLoader](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ServiceLoader.html): provider discovery and module-based services.
- [Java SE 27 — ClassLoadingMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/ClassLoadingMXBean.html): class counts managed via MXBean.
- [JDK 27 — java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): module path, classpath, and Unified Logging **-Xlog**.
- [JDK 27 — jcmd](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): VM.classloaders, VM.classloader_stats, and VM.metaspace.
- [JDK 27 — javap](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html): bytecode inspection and static initializer.
