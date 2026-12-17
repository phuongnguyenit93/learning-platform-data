# Loading Two Classes with the Same Name Using Two Class Loaders to Observe Type Identity

In Java, the fully qualified name of a class is not enough to determine its runtime type. The JVM also considers the class loader that defined that class. Therefore, two classes with the same binary name—even when created from the exact same bytecode file—can still be two distinct types if defined by two different class loaders.

This property is the foundation of plugin isolation, application servers, module reloading, and many architectures using dedicated class loaders. It also explains confusing failures such as two objects printing the same class name yet failing to cast to each other, split static state, or old class loaders failing to be reclaimed.

This lesson belongs to the Capstone Practice section of the RUNTIME_JVM_RUNTIME module. It guides you through creating two independent class loaders, loading identical bytecode with the same name, observing class identity via Java reflection, explaining parent delegation and defining loaders, and then connecting this to type compatibility, runtime packages, static state, class unloading, and common operational issues.

## Objectives

After this lesson, you can:

- Explain how class identity depends on both binary name and defining class loader.
- Distinguish a defining loader from an initiating loader.
- Create two independent class loaders that both define a class with the same name.
- Observe results via Class.getName, Class.getClassLoader, the == operator, and isInstance.
- Explain why two objects with the same class name cannot be cast to each other.
- Understand the impact of parent delegation and child-first loading.
- Identify differences in static state and runtime packages between two class definitions.
- Analyze class loader isolation in plugins, application servers, and redeployments.
- Investigate ClassCastException and class loader leaks.

## 1. Class Identity in the JVM

The JVM does not identify a type solely by class name. Under the JVM's type identity model, a class is identified by its binary name together with its defining class loader.

This concept can be represented as:

\[
\text{Class identity} =
(\text{binary name}, \text{defining loader})
\]

For example, the following two classes share the same binary name:

- demo.model.Payload defined by loader A.
- demo.model.Payload defined by loader B.

If loader A and loader B are two distinct defining loaders, the JVM treats them as two different types.

### 1.1. Same Name Does Not Mean Same Type

| Property | Class A | Class B |
|---|---|---|
| Binary name | demo.model.Payload | demo.model.Payload |
| Bytecode source | Payload.class | Payload.class |
| Defining loader | Loader A | Loader B |
| Class object | Class object A | Class object B |
| Type identity | Different from B | Different from A |

Two classes can have identical methods, fields, modifiers, and bytecode yet still be type-incompatible at runtime.

### 1.2. Role of a Class Loader

A class loader is responsible for locating and defining classes. When the JVM needs a class, the loading mechanism determines which loader to ask, checks whether the class is already loaded, locates the bytecode, and defines the class if needed.

A class loader can:

- Delegate to a parent loader.
- Search for classes in a JAR, directory, or network location.
- Read bytecode from a custom source.
- Define a class using defineClass.
- Create an isolated class namespace for a plugin or application.

Class loaders establish type identity boundaries and can support dependency isolation, but they are not a complete security sandbox for untrusted Java code.

## 2. Defining Loader and Initiating Loader

These two concepts are frequently confused.

### 2.1. Defining Loader

The defining loader is the class loader that actually defines the class via the JVM mechanism, typically through defineClass. This loader is a key component of class identity.

If two different loaders both invoke defineClass for the same binary name in their own namespaces, they can produce two distinct class identities.

### 2.2. Initiating Loader

The initiating loader is the loader recorded by the JVM as having initiated the loading process for a class, even if it delegates to another loader to define the class.

Example:

~~~text
ApplicationLoader requests java.lang.String
        |
        v
ApplicationLoader delegates to parent
        |
        v
Bootstrap loader defines String
        |
        v
ApplicationLoader is the initiating loader
Bootstrap loader is the defining loader
~~~

When analyzing type identity, pay attention to the defining loader. Knowing only which loader was asked first is not enough to determine which namespace the class belongs to.

### 2.3. Observing the Defining Loader

Java reflection provides:

~~~java
ClassLoader loader = SomeType.class.getClassLoader();
System.out.println(loader);
~~~

If the result is null, the class was defined by the bootstrap loader. Do not interpret null as "the class has no loader"; it is how the API represents the bootstrap loader.

## 3. Class Loader Hierarchy and Parent Delegation

Common loaders in a modern JVM include:

- Bootstrap loader: loads core runtime platform classes.
- Platform loader: loads modules/platform classes provided by the runtime.
- Application/System loader: loads the classpath or application class path per configuration.
- Custom loader: a loader created by the application to load plugins, modules, or bytecode from a dedicated source.

Exact class names and implementation details depend on the JDK. Do not rely on internal implementation class names as a stable API.

### 3.1. Parent Delegation

The standard pattern is for a loader to ask its parent first. If the parent cannot find the class, the current loader attempts to find it in its own sources.

~~~text
Request loadClass(name)
        |
        v
Check if class already loaded by this loader?
        |
        +-- Yes --> return existing Class
        |
        +-- No
             |
             v
        Ask parent loader
             |
        +----+----+
        |         |
      Found    Not found
        |         |
        v         v
    Use class   Current loader
   from parent  finds/defines itself
~~~

Parent delegation ensures platform classes and shared APIs have a single unified identity. For instance, an application should not define its own copy of java.lang.String to replace the platform class.

### 3.2. When Is Child-First Needed?

A plugin loader may need to prioritize the plugin's own classes to isolate different versions of dependencies. This approach is commonly called child-first or local-first loading.

However, child-first must be applied selectively. APIs shared between host and plugin should be loaded by a common loader; otherwise, the host may receive an object whose class has the same interface name yet does not implement the exact interface identity used by the host.

### 3.3. Two Loaders Do Not Necessarily Create Two Classes

If two custom loaders are both parent-first and the parent has already defined the target class, both may receive the same Class object back from the parent. In that case:

- Class names are identical.
- Defining loaders are identical.
- Class identities are identical.

To observe two separate identities, ensure each loader actually defines the target class within its own namespace.

## 4. Preparing the Lab

Create the directory structure:

~~~text
class-loader-lab/
  src/
    demo/model/Payload.java
    demo/LoaderIdentityDemo.java
    demo/IsolatedPayloadLoader.java
  out/
~~~

The lab uses a standalone Payload class with no dependencies on other application classes besides java.lang.String. This avoids cases where a dependency in the same package gets loaded from the parent loader and distorts the result.

### 4.1. The Class Loaded Twice

File Payload.java:

~~~java
package demo.model;

public class Payload {
    public static int counter = 0;

    public String value() {
        return "payload";
    }
}
~~~

Compile this class once. The two class loaders in the exercise will read the same Payload.class bytecode and define it in two separate namespaces.

## 5. Writing a Custom Class Loader

We need a loader that applies child-first priority only for the target class. All other classes continue using parent delegation to avoid creating duplicates of platform classes and shared libraries.

File IsolatedPayloadLoader.java:

~~~java
package demo;

public final class IsolatedPayloadLoader extends ClassLoader {
    private final String targetName;
    private final byte[] targetBytes;

    public IsolatedPayloadLoader(
            ClassLoader parent,
            String targetName,
            byte[] targetBytes) {
        super(parent);
        this.targetName = targetName;
        this.targetBytes = targetBytes.clone();
    }

    @Override
    protected Class<?> loadClass(String name, boolean resolve)
            throws ClassNotFoundException {
        synchronized (getClassLoadingLock(name)) {
            Class<?> loaded = findLoadedClass(name);

            if (loaded == null && name.equals(targetName)) {
                loaded = defineClass(
                        name,
                        targetBytes,
                        0,
                        targetBytes.length);
            }

            if (loaded == null) {
                loaded = super.loadClass(name, false);
            }

            if (resolve) {
                resolveClass(loaded);
            }
            return loaded;
        }
    }
}
~~~

### 5.1. Explaining the Key Parts

- targetName identifies the single class this loader will define itself.
- targetBytes holds the bytecode read from Payload.class.
- findLoadedClass prevents redefining the same class repeatedly within one loader.
- defineClass creates a Class object bound to the current loader.
- Other classes are forwarded to super.loadClass to preserve parent delegation.
- getClassLoadingLock synchronizes loading by class name while supporting parallel-capable semantics.

This example is strictly for the lab. Production class loaders must handle bytecode sources, package sealing, protection domains, signers, resource loading, concurrency, dependency graphs, and lifecycle.

### 5.2. Why Child-First Only for One Class?

If child-first is applied to every class, a loader might redefine an API that the host needs to share. For example, host and plugin end up with two copies of the com.example.spi.Plugin interface, each defined by its own loader. An object implementing the plugin loader's copy of the interface will not be recognized by the host as an instance of the interface defined by the host loader.

In plugin systems, there are typically package groups that must be parent-first or shared-loader, private dependency groups that are child-first, and clear rules for API packages.

## 6. Loading the Same Bytecode with Two Loaders

File LoaderIdentityDemo.java:

~~~java
package demo;

import java.io.IOException;
import java.io.InputStream;

public final class LoaderIdentityDemo {
    public static void main(String[] args) throws Exception {
        String className = "demo.model.Payload";
        byte[] bytes = readPayloadBytes();
        ClassLoader parent = LoaderIdentityDemo.class.getClassLoader();

        ClassLoader loaderA =
                new IsolatedPayloadLoader(parent, className, bytes);
        ClassLoader loaderB =
                new IsolatedPayloadLoader(parent, className, bytes);

        Class<?> typeA = Class.forName(className, true, loaderA);
        Class<?> typeB = Class.forName(className, true, loaderB);

        Object objectA = typeA.getDeclaredConstructor().newInstance();
        Object objectB = typeB.getDeclaredConstructor().newInstance();

        System.out.println("name A = " + typeA.getName());
        System.out.println("name B = " + typeB.getName());
        System.out.println("same name = "
                + typeA.getName().equals(typeB.getName()));
        System.out.println("same Class object = " + (typeA == typeB));
        System.out.println("same defining loader = "
                + (typeA.getClassLoader() == typeB.getClassLoader()));
        System.out.println("A accepts object B = "
                + typeA.isInstance(objectB));

        typeA.getField("counter").setInt(null, 10);
        System.out.println("counter A = "
                + typeA.getField("counter").getInt(null));
        System.out.println("counter B = "
                + typeB.getField("counter").getInt(null));

        System.out.println("loader A = " + typeA.getClassLoader());
        System.out.println("loader B = " + typeB.getClassLoader());
    }

    private static byte[] readPayloadBytes() throws IOException {
        String resource = "/demo/model/Payload.class";
        try (InputStream in =
                     LoaderIdentityDemo.class.getResourceAsStream(resource)) {
            if (in == null) {
                throw new IOException("Cannot find " + resource);
            }
            return in.readAllBytes();
        }
    }
}
~~~

The example uses InputStream.readAllBytes, available since Java 9. On older JDKs, replace it with ByteArrayOutputStream and a stream read loop.

### 6.1. Compile and Run

From the class-loader-lab directory:

~~~bash
javac -d out src/demo/model/Payload.java
javac -cp out -d out src/demo/IsolatedPayloadLoader.java
javac -cp out -d out src/demo/LoaderIdentityDemo.java
java -cp out demo.LoaderIdentityDemo
~~~

The first command compiles Payload to produce the bytecode. The next two compile the loader and the demo program. When run, the application loader can load LoaderIdentityDemo, while the two independent IsolatedPayloadLoader instances each define Payload from the same byte array.

## 7. Observing the Output

Expected output looks like:

~~~text
name A = demo.model.Payload
name B = demo.model.Payload
same name = true
same Class object = false
same defining loader = false
A accepts object B = false
counter A = 10
counter B = 0
loader A = demo.IsolatedPayloadLoader@...
loader B = demo.IsolatedPayloadLoader@...
~~~

The address shown in the loader name changes across runs. The boolean values and static counters are what matter.

### 7.1. Same Binary Name

typeA.getName() and typeB.getName() both return demo.model.Payload. This only confirms the two classes share the same binary name.

### 7.2. Different Class Objects

typeA == typeB returns false. The JVM has two java.lang.Class objects representing two distinct class identities.

### 7.3. Different Defining Loaders

getClassLoader() returns two different IsolatedPayloadLoader instances. This is direct evidence of two defining loaders.

### 7.4. Incompatible Instances

typeA.isInstance(objectB) returns false. Object B is an instance of class identity B, not class identity A.

### 7.5. Separate Static State

counter A equals 10 while counter B equals 0. Each class definition maintains its own static state. This also applies to static registries, caches, singleton fields, and other static variables.

## 8. Attempting a Cast to Observe ClassCastException

Add the following snippet after creating objectA and objectB:

~~~java
try {
    Object impossible = typeA.cast(objectB);
    System.out.println(impossible);
} catch (ClassCastException ex) {
    System.out.println(ex);
}
~~~

The result is a ClassCastException even though the class name on both sides is identical. Messages on modern JDKs may include both class names and loader information, helping expose the identity conflict.

Do not fix this error by comparing class names and forcing a cast. Two objects are compatible only when the JVM's type identity and assignability rules permit it.

### 8.1. Why Does Reflection Not Make Them Compatible?

Reflection lets you look up methods or fields by metadata, but it does not change class identity. Methods with the same name and descriptor on two classes still belong to two different declaring classes.

If host and plugin need to communicate, define the interface/API in a shared loader. The plugin loader loads its own implementation while delegating the shared interface to the parent.

## 9. Runtime Packages Also Depend on Class Loaders

In Java, two classes with the same package name defined by different class loaders do not necessarily belong to the same runtime package.

Runtime package identity is bound to both the package name and the defining loader. This affects package-private access.

For example:

- demo.model.Payload defined by loader A.
- demo.model.Helper defined by loader B.

Even though both declare package demo.model, they may not access each other's package-private members because they do not belong to the same runtime package.

This is why a class can report IllegalAccessError or an access failure even though source code appears to be in the same package.

### 9.1. Public API vs. Package-Private API

When designing plugins:

- Use public interfaces/classes in API packages shared via the parent.
- Do not rely on package-private access across loaders.
- Avoid split packages unless the module/class loader architecture explicitly supports them.
- Check module access rules if the application uses JPMS.

## 10. Parent Delegation Can Negate the Experiment's Effect

Suppose you create two URLClassLoaders with the same parent and call loadClass("demo.model.Payload"). If the parent already has this class, both loaders may delegate to the parent and return the exact same Class object.

~~~text
Loader A asks parent for Payload
        |
        v
Parent already has Payload
        |
        v
Loader A receives parent Class

Loader B asks parent for Payload
        |
        v
Parent already has Payload
        |
        v
Loader B receives the same parent Class
~~~

In that case, the two loaders do not define two separate class identities. This is correct parent delegation behavior, not a JVM bug.

To load the target class separately:

- Use selective child-first loading.
- Or call defineClass from a dedicated loader after obtaining the bytecode.
- Ensure the class has not already been defined by that loader.
- Keep shared dependencies in the parent loader.

## 11. Connection to Plugins and Application Servers

Class loader isolation enables multiple applications or plugins to use different library versions inside the same JVM.

Example:

~~~text
Application Server
|
+-- Shared API Loader
|   +-- com.example.spi.Plugin
|
+-- Plugin Loader A
|   +-- Plugin A
|   +-- library-x version 1
|
+-- Plugin Loader B
    +-- Plugin B
    +-- library-x version 2
~~~

The two plugins can load different versions of library-x because each loader owns its own namespace. However, objects can only be exchanged safely via API types shared from a common loader or across neutral boundaries such as byte arrays, strings, primitives, serialization, or protocols.

### 11.1. Shared APIs Must Be Loaded from a Common Loader

If the host defines the Plugin interface in the application loader, the plugin loader should delegate that API package to the parent. The plugin implementation can be defined by the plugin loader while implementing the exact interface identity provided by the parent.

If the plugin loads its own copy of the Plugin interface, the JVM treats it as a different type and casting to the host's interface fails.

### 11.2. Dependency Isolation Does Not Automatically Solve All Conflicts

Separate class loaders isolate class namespaces, yet you can still encounter:

- Native library loading conflicts.
- Thread context class loader retained incorrectly.
- Logging/provider registries using static state.
- ServiceLoader locating providers via an unintended loader.
- Resource lookup ordering differences.
- Reflection or serialization requiring a specific class loader.
- JPMS module access and split-package constraints.

Lifecycle and API boundaries must be designed in alignment with the class loader architecture.

## 12. Class Unloading and Class Loader Lifecycle

Class unloading is closely tied to reclaiming the class loader that defined the classes. When a class loader is no longer reachable from GC roots and no runtime conditions retain it, the JVM can reclaim the loader along with its class metadata.

### 12.1. What Can Keep a Class Loader Alive

- A running thread whose context class loader points to the plugin loader.
- A static field or registry holding a plugin object.
- A ThreadLocal holding an object belonging to the plugin.
- A JNI global reference holding a plugin callback/object.
- An executor or scheduled task that has not stopped.
- Logging, JDBC drivers, or service registries holding providers.
- Reflection caches or framework registries holding Class/Method/Constructor objects.

### 12.2. Class Unloading Does Not Happen Immediately

Even after a loader becomes unreachable, when class unloading occurs depends on GC cycles and the collector. You should not test this by calling System.gc() and assuming a leak exists if the loader has not disappeared yet.

Monitor:

- Class loading/unloading logs.
- Metaspace usage over time.
- Class loader statistics.
- Heap dumps and GC root paths.
- Thread context class loaders and thread lifecycles.

### 12.3. Closing a Plugin Properly

An unload sequence may include:

1. Stop accepting new requests for the plugin.
2. Cancel plugin tasks, timers, and executors.
3. Wait for in-flight requests/callbacks to finish.
4. Unregister listeners, service providers, and registry entries.
5. Clear JNI global references if any.
6. Clear ThreadLocals and stop threads carrying the plugin's context loader.
7. Release native resources.
8. Drop all remaining Java references to the plugin loader.
9. Observe class unloading/Metaspace after appropriate GC cycles.

A generic close API cannot force a class loader to unload if references remain alive.

## 13. Diagnosing ClassCastException with the Same Class Name

A common error:

~~~text
ClassCastException:
com.example.api.Message cannot be cast to com.example.api.Message
~~~

The message looks absurd, yet it usually indicates two classes with the same name were defined by different loaders.

### 13.1. Gathering Evidence

In logs or a debugger, record:

- Class names of the object and the target type.
- Defining loader of the object's class.
- Defining loader of the target class.
- Class loader hierarchy.
- Code path performing the cast.
- Source JAR/bytecode loaded.

### 13.2. Using Reflection

~~~java
static void printType(String label, Class<?> type) {
    System.out.println(label + ".name=" + type.getName());
    System.out.println(label + ".loader=" + type.getClassLoader());
    System.out.println(label + ".module=" + type.getModule());
}
~~~

Call this with object.getClass() and the target type to compare. Module name is supplementary information; it does not replace class identity.

### 13.3. Checking Class Loading Logs

With HotSpot, you can enable:

~~~bash
-Xlog:class+load=info
~~~

Logs help identify from which source and loader a class was loaded based on runtime-provided information. Log levels and details depend on the JDK.

### 13.4. Remediation

- Share API types from a common loader.
- Adjust delegation rules for API packages.
- Remove duplicate API JARs from plugin artifacts if unnecessary.
- Avoid passing implementation objects across boundaries expecting a different type identity.
- If an independent boundary is needed, transfer data via neutral DTOs/protocols.

Do not "fix" this by comparing class names and ignoring the cast failure; that does not resolve type incompatibility.

## 14. Extended Experiments

### 14.1. Comparing Static Fields

Modify counter in class A and B independently. Observe that each loader maintains separate static state. This simulates two plugins both loading a library with a static cache: the cache is not shared when the class is defined separately by each loader.

### 14.2. Trying Parent-First

Create a loader that only uses super.loadClass for all class names. Once the parent has loaded Payload, both loaders can receive the same Class object. Compare with the child-first loader in the main exercise.

### 14.3. Trying a Shared Interface

Define a Plugin interface in a package loaded by the parent loader. Have two implementation classes loaded separately by two plugin loaders. Verify both implementations can be cast to the shared interface.

### 14.4. Trying a Duplicate Interface

Package an extra copy of the interface into the plugin artifact and change the loader to apply child-first to the API package as well. Observe casting to the host's interface failing. Then remove the duplicate or fix delegation rules to resolve it.

### 14.5. Observing Class Unloading

Create a loader in an isolated scope, load classes, create objects, and drop all references. You can use a WeakReference to the loader and observe its state across multiple GC cycles in the lab. Results do not determine exact timing because GC is not guaranteed to run on demand.

For real investigations, use class unloading logs, class loader stats, Metaspace metrics, and heap dumps rather than relying solely on a WeakReference test.

## 15. Supporting Commands and Tools

### 15.1. Viewing Class Loading

~~~bash
java -Xlog:class+load=info -cp out demo.LoaderIdentityDemo
~~~

You can log to a file:

~~~bash
java -Xlog:class+load=info:file=/evidence/class-load.log -cp out demo.LoaderIdentityDemo
~~~

### 15.2. Viewing Class Loader Statistics

With HotSpot:

~~~bash
jcmd <pid> VM.classloader_stats
~~~

Output and command availability depend on the JDK. Statistics can help determine the number of loaders and retained metadata.

### 15.3. Viewing Metaspace

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

NMT must be enabled at startup. Combine with MemoryPoolMXBean or JMX metrics to inspect Metaspace usage. NMT does not replace a heap dump when searching for objects retaining a class loader.

### 15.4. Heap Dump

~~~bash
jcmd <pid> GC.heap_dump /evidence/classloaders.hprof
~~~

In a heap analyzer, look for:

- ClassLoader instances.
- Object graphs retaining the loader.
- Thread context class loader references.
- ThreadLocal values.
- JNI global roots if displayed by the tool/runtime.
- Plugin objects still alive after unload.

A heap dump can cause pauses, consume disk space, and contain sensitive data. Capture it in an appropriate environment and at an appropriate time.

## 16. Common Lab Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Two classes share a name but cast fails | Different defining loaders | Compare getClassLoader and Class objects |
| Two loaders yet same Class object | Parent already defined the class | Check delegation and defining loader |
| Static counter not shared | Two separate class identities | Check static field via each Class |
| Package-private access fails | Runtime package differs by loader | Check package and defining loader |
| Plugin unloaded but Metaspace stays high | Loader still reachable or no GC unload cycle yet | Heap root paths, threads, JNI refs, registries |
| NoClassDefFoundError | Dependency missing from loader namespace | Check source and delegation |
| LinkageError | Duplicate/incompatible type or class constraints | Check loader constraints and API packages |
| ClassNotFoundException | Loader cannot find binary name | Check resource/path and load policy |
| UnsatisfiedLinkError on plugin reload | Native library lifecycle/loader ownership conflict | Check native library loading policy |

## 17. Common Misconceptions

1. **"Same class name means same type."** False. The defining loader is part of class identity.
2. **"Same bytecode means the JVM merges them into one class."** False. Two loaders can define two class identities from identical bytes.
3. **"The first loader asked is always the defining loader."** False. A loader may delegate to its parent.
4. **"Two custom loaders always produce two copies of a class."** False. Parent delegation can return the same class defined by the parent.
5. **"Child-first should be used for all packages."** False. Shared APIs require consistent delegation so host and plugin exchange compatible types.
6. **"Two classes with the same package name can access each other's package-private members."** Not necessarily. Runtime packages also depend on the defining loader.
7. **"Static fields are shared by class name."** False. Two separate class identities have separate static state.
8. **"Reflection can make two class identities compatible."** False. Reflection does not alter defining loaders or type identity.
9. **"Closing a class loader means classes are unloaded."** False. Unloading depends on reachability and GC.
10. **"System.gc() guarantees plugin unloading."** False. GC is not guaranteed to run or unload immediately.
11. **"Class loaders are a security sandbox."** False. Proper security/process isolation is required; class loaders primarily manage namespaces and loading.
12. **"Same-name ClassCastException is always caused by duplicate JARs."** Incomplete. It can stem from identical bytecode defined by two loaders or differing delegation.

## 18. Lab Checklist

- Compiled a standalone Payload class.
- Read the same Payload.class bytecode for both loaders.
- Created two separate class loader instances.
- Ensured each loader defined the target class itself.
- Kept parent delegation for non-target classes.
- Compared binary names and Class object identities.
- Printed the defining loader of each class.
- Tested isInstance and Class.cast.
- Observed separate static state.
- Tested parent-first to see both loaders receiving the same class from the parent.
- Understood runtime packages and package-private access.
- Explained shared APIs in plugin architectures.
- Identified references that can keep a class loader alive.
- Learned how to use class loading logs, VM.classloader_stats, and heap dumps.
- Noted the limitations of class unloading tests.

## Conclusion

In the JVM, class identity is determined by binary name together with the defining class loader. Two classes sharing the same name and bytecode are still two distinct types if defined by two different loaders. This lab used two IsolatedPayloadLoader instances to create two Class objects, proving they are incompatible via isInstance/cast and maintain separate static state.

Parent delegation gives shared APIs a unified identity, while selective child-first loading isolates plugin dependencies. When misapplied, applications can encounter ClassCastException despite identical class names, package access errors, or class loader leaks. During investigation, inspect defining loaders, class loading logs, runtime packages, thread context class loaders, JNI references, and GC root paths. A class loader architecture works reliably only when delegation rules, shared APIs, and lifecycles are designed consistently.
