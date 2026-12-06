# The Instrumentation Interface and JVM Capabilities

## 1. What is Instrumentation?

Java Instrumentation is an API that allows a **Java agent** to observe and exert controlled influence over the class definition process in the JVM. The agent receives an `Instrumentation` object from the JVM, registers bytecode transformers, queries loaded classes, and — if the JVM supports it — requests redefining or retransforming running classes.

This API was introduced in Java 5 in the `java.lang.instrument` package. It is still used in monitoring tools, profiling, coverage measurement, tracing, testing, and frameworks that need to add behavior to bytecode.

Key capabilities:

- Register a `ClassFileTransformer` to observe or modify bytecode when a class is loaded.
- List loaded classes and classes initiated by a class loader.
- Check whether the JVM supports redefining or retransforming classes.
- Redefine the bytecode of an already-loaded class if the class and JVM allow it.
- Estimate the shallow memory size of an object using `getObjectSize()`.
- On newer JDKs, use extended APIs for retransformation, modules, and attaching agents.

Instrumentation is not an API for reading the entire heap, accurately measuring object graph size, automatically profiling CPU, or replacing JMX. Each tool has its own scope.

This lesson belongs to the **Java agent** chapter of the `JAVA_VERSION_JAVA5` module. The focus is on the Java 5 parts that still apply today, while also clearly noting capabilities added after Java 5 to avoid introducing new APIs into source code that requires Java 5 compatibility.

## 2. Java agent and Instrumentation

A Java agent is a component loaded by the JVM to run management code or class transformation. An agent typically has a static entry point that receives configuration arguments and an Instrumentation object.

There are two ways to load an agent:

| Loading method | Entry point | Timing |
| --- | --- | --- |
| Startup agent | `premain(String, Instrumentation)` | When the JVM starts up, before calling the application's main |
| Dynamic agent | `agentmain(String, Instrumentation)` | When the agent is attached to a running JVM, if the runtime allows it |

A startup agent is the more controllable choice for production systems: the agent is explicitly declared in the launch command and is ready before the application loads business classes.

Dynamic attach is useful for targeted diagnostics but depends on the Attach API, process permissions, and runtime policy. Newer JDKs are also tightening dynamic agent loading; a later section will present this boundary.

### 2.1. Instrumentation is only provided to an agent

Regular Java applications do not call a constructor themselves to create an `Instrumentation` object. The JVM passes this object to the `premain` or `agentmain` method of a properly loaded agent.

Do not design an application to depend on a global static variable to simulate Instrumentation. Pass this object to the agent component that needs it and limit its access scope.

### 2.2. Agents run in the same JVM as the application

An agent is not a separate sandboxed process. Agent code runs inside the target JVM and can affect class loading, performance, memory, and data that the process has permission to access.

Therefore, only load agents from trusted sources. A buggy or malicious agent can cause the application to fail to start, alter class behavior, or expose data in memory.

## 3. Startup agent with premain

The JVM identifies a startup agent via the `Premain-Class` manifest attribute in the agent JAR. The declared class must have a matching public static `premain` method.

Common signature:

```java
public static void premain(
        String agentArgs,
        Instrumentation instrumentation) {
    // Khởi tạo agent và đăng ký transformer.
}
```

`agentArgs` is an optional string taken from the part after the equals sign in the `-javaagent` parameter. `instrumentation` is the object provided by the JVM.

Minimal agent example:

```java
package example.agent;

import java.lang.instrument.Instrumentation;

public final class MonitoringAgent {

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        if (instrumentation == null) {
            throw new IllegalStateException(
                    "Instrumentation is not available"
            );
        }

        System.out.println("Agent started: " + agentArgs);

        instrumentation.addTransformer(
                new TracingTransformer()
        );
    }
}
```

If the agent fails to initialize or `premain` throws an unhandled exception, the JVM may stop the application from starting. Therefore, a startup agent needs to validate configuration early and output initialization errors to diagnosable logs.

### 3.1. Agent manifest

A minimal manifest:

```text
Manifest-Version: 1.0
Premain-Class: example.agent.MonitoringAgent
```

If the agent needs to redefine or retransform classes, explicitly declare the corresponding capability:

```text
Manifest-Version: 1.0
Premain-Class: example.agent.MonitoringAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
```

These two capability attributes are optional. Only declare them when the agent actually uses that feature and support has been verified on the target JVM. Declaring them in the manifest cannot force an unsupported JVM to gain the capability.

### 3.2. Launching an application with an agent

Syntax:

```text
java -javaagent:monitoring-agent.jar -jar application.jar
```

Passing separate arguments to the agent:

```text
java -javaagent:monitoring-agent.jar=profile=light,trace=false -jar application.jar
```

The JVM calls `premain` before the application's `main`. If multiple `-javaagent` flags are declared, startup agents are invoked in the order they appear on the command line.

Do not place secrets such as passwords or tokens directly in the agent argument if they might appear in process listings, startup logs, or management systems.

### 3.3. Creating an agent JAR

An overview build process:

```text
javac -d build/classes src/example/agent/MonitoringAgent.java src/example/agent/TracingTransformer.java
jar cfm monitoring-agent.jar MANIFEST.MF -C build/classes .
```

The commands illustrate how to compile classes and package the manifest. Modern JDKs no longer support all very old source/target levels; if you must generate bytecode to run on an older JVM, an appropriate toolchain is needed and class-file version limits must be checked.

## 4. ClassFileTransformer: the bytecode extension point

`ClassFileTransformer` is the interface an agent registers to receive callbacks when the JVM defines a class or performs an appropriate redefine/retransform operation.

Java 5 method:

```java
byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException;
```

Parameter meanings:

| Parameter | Meaning |
| --- | --- |
| `loader` | The class loader defining the class; may be null for the bootstrap loader |
| `className` | Internal name of the class, using slashes, e.g., `com/example/OrderService` |
| `classBeingRedefined` | The existing class when redefining/retransforming; null when loading the class for the first time |
| `protectionDomain` | The ProtectionDomain associated with the class definition |
| `classfileBuffer` | Input class file bytecode for this transformation pass |

The transformer returns:

- A new byte array if you want to replace the bytecode.
- `null` if the class is not modified.

Do not directly modify the passed-in `classfileBuffer` array. When transforming, create a new output byte array according to the bytecode library's contract.

### 4.1. Observation-only transformer

The following example only records the target class and returns null, meaning it does not change the bytecode:

```java
package example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class TracingTransformer
        implements ClassFileTransformer {

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if ("com/example/OrderService".equals(className)) {
            System.out.println(
                    "Observed OrderService, loader=" + loader
            );
        }

        return null;
    }
}
```

Class names in the callback use slashes, not dots. For example, `com.example.OrderService` in Java code corresponds to `com/example/OrderService` in the `className` parameter.

This example is an observation transformer. It does not inject logging into methods, modify method bodies, or change the class file.

### 4.2. Actual bytecode transformation

To change bytecode, a transformer needs to read the class file, modify the class structure, and return a valid byte array. The Instrumentation API does not provide a high-level API to add methods or insert Java instructions.

Maintained bytecode libraries such as ASM or Byte Buddy are commonly used for this task. Choose a version compatible with the target class-file version and JDK; do not manually edit bytecode with string operations or arbitrary byte replacements.

General workflow:

1. Check the class name and the kind of class to transform.
2. Parse `classfileBuffer` using a bytecode library.
3. Make small, bounded, and well-defined changes.
4. Generate a new class file byte array.
5. Return the byte array to the JVM.
6. Test that the class loads, verifies, links, and runs properly on the target JDK.

An invalid byte array can cause class loading or redefinition to fail. The transformer needs to handle errors intentionally and avoid corrupting out-of-scope classes.

### 4.3. Errors in a transformer

If a transformer returns `null`, the JVM proceeds with the current bytecode or the output of the previous transformer in the chain.

If a transformer throws an exception, the JVM does not treat that exception as a business error thrown directly back to the caller of class loading; subsequent transformers may still be called and the class operation may still continue as if this transformer made no change. Therefore, the transformer needs to log sanitized diagnostics itself and have an error observation mechanism.

If a transformer returns malformed or incompatible bytecode, the JVM may reject the class with a format or linkage error. Do not swallow transformation errors and assume the class was successfully instrumented.

## 5. Registering and removing transformers

Java 5 provides:

```java
instrumentation.addTransformer(transformer);
instrumentation.removeTransformer(transformer);
```

Registering a transformer receives class definitions that occur after the time of registration. A transformer does not automatically re-run on all classes already loaded earlier.

To affect already-loaded classes, the agent must use redefine/retransform if the JVM supports it and the class is modifiable.

### 5.1. Removing a transformer when no longer needed

`removeTransformer` asks the JVM to remove a registered transformer. If the transformer is currently being invoked or class loading is occurring concurrently, some callbacks that have already started may still complete.

Therefore, after removing a transformer, do not assume all related activity has stopped immediately. Manage transformer state so that in-flight callbacks do not access released resources.

### 5.2. Transformers must be thread-safe

Class loading can occur concurrently across multiple threads. Do not assume the `transform` callback only runs on a single thread.

A transformer should:

- Avoid shared mutable state or properly protect state.
- Not block on network I/O or slow operations.
- Limit logging and not log every unnecessary class.
- Not call back into application code that is currently undergoing initialization.
- Avoid causing recursive class loading loops triggered by the transformer itself.
- Not retain class loaders or Class objects longer than needed.

A transformer is invoked during a sensitive class loading phase. Loading additional dependencies, initializing complex logging, or waiting on locks can cause slowdowns, deadlocks, or transformation recursion.

## 6. Querying loaded classes

Instrumentation allows retrieving the list of classes currently loaded by the JVM:

```java
Class<?>[] classes =
        instrumentation.getAllLoadedClasses();

System.out.println("Loaded classes: " + classes.length);
```

The `getAllLoadedClasses()` method returns a Class array representing classes currently loaded in the JVM at the time of the query. This is a JVM-wide view, not limited to the agent application's class loader.

You can filter by name:

```java
Class<?>[] classes =
        instrumentation.getAllLoadedClasses();

for (int i = 0; i < classes.length; i++) {
    Class<?> type = classes[i];

    if ("com.example.OrderService".equals(type.getName())) {
        System.out.println(
                "Found OrderService, loader=" + type.getClassLoader()
        );
    }
}
```

The same class name does not guarantee the same runtime class. Two classes with the same name defined by two different class loaders are two independent definitions.

### 6.1. getInitiatedClasses vs. getAllLoadedClasses

`getInitiatedClasses(ClassLoader loader)` returns the classes for which the specified class loader is an initiating loader.

This differs from the class loader directly defining the class. A loader can ask another loader to load a class; therefore, do not use `getInitiatedClasses` as a list containing only classes defined by that loader.

Example:

```java
Class<?>[] initiated =
        instrumentation.getInitiatedClasses(applicationClassLoader);

for (int i = 0; i < initiated.length; i++) {
    System.out.println(initiated[i].getName());
}
```

If you need to know which class loader defined a specific class, read `Class.getClassLoader()` on each Class object. For the bootstrap loader, the value may be null.

### 6.2. The class list is a snapshot at call time

Classes may be loaded or unloaded after the returned array is created. Do not use a single call to `getAllLoadedClasses()` as an absolute synchronized list for the entire runtime.

If you need trends, sample periodically and attach timestamps/process identity. If you need point-in-time class loading events, combine transformers, logging, or JFR suitable for the runtime.

## 7. Estimating object size

`Instrumentation.getObjectSize(Object objectToSize)` returns an estimate of the storage space used by the JVM for the specified object.

Example:

```java
Object sample = new Object();

long shallowSize =
        instrumentation.getObjectSize(sample);

System.out.println("Approximate size: " + shallowSize);
```

This is the shallow size of the passed-in object. It does not recursively add objects referenced from that object's fields.

For example, if an object has a field pointing to a large array, `getObjectSize` does not add the entire array and its elements to the result. Actual size also depends on JVM implementation, object layout, alignment, and runtime configuration.

### 7.1. Do not use getObjectSize to measure the entire heap

Do not use this API to replace:

- Heap dumps and retained size analysis.
- `MemoryMXBean` or `MemoryPoolMXBean`.
- Profiler tools and JFR.
- Dominator tree or GC roots analysis.

You can use getObjectSize to compare shallow size estimates of some instances in the same runtime, but do not treat the result as an exact byte count stable across JVMs or versions.

## 8. Redefine classes: redefining already-loaded classes

`Instrumentation.redefineClasses(ClassDefinition...)` allows an agent to supply new class definitions for already-loaded classes, if the JVM supports it and the classes are modifiable.

Before calling, check:

- `isRedefineClassesSupported()`: whether the JVM supports redefinition.
- `isModifiableClass(Class)`: whether the specific class is modifiable.
- Whether the agent JAR declares `Can-Redefine-Classes: true` if running via an agent manifest.

Skeleton example placed in an agent class; the method declares the checked exceptions the API can throw:

```java
import java.lang.instrument.ClassDefinition;
import java.lang.instrument.Instrumentation;
import java.lang.instrument.UnmodifiableClassException;

public final class RedefinitionSupport {

    public static void redefine(
            Instrumentation instrumentation,
            Class<?> targetClass,
            byte[] newClassBytes)
            throws ClassNotFoundException, UnmodifiableClassException {

        if (!instrumentation.isRedefineClassesSupported()) {
            throw new UnsupportedOperationException(
                    "Class redefinition is not supported"
            );
        }

        if (!instrumentation.isModifiableClass(targetClass)) {
            throw new UnsupportedOperationException(
                    "Target class is not modifiable"
            );
        }

        ClassDefinition definition =
                new ClassDefinition(targetClass, newClassBytes);

        instrumentation.redefineClasses(
                new ClassDefinition[] { definition }
        );
    }
}
```

`newClassBytes` is bytecode compiled and verified by the application before calling the method. The bytecode must match the target class and comply with the JVM's redefinition limits.

### 8.1. Class structure limitations

Standard HotSwap/redefine primarily allows changing method implementations. Do not rely on redefine to change the schema of a running class.

Changes typically not supported:

- Adding or removing fields.
- Adding or removing methods.
- Renaming fields or methods.
- Changing method signatures.
- Changing the superclass or the set of implemented interfaces.

Specific limitations are defined by the JVM and implementation. Check the target runtime documentation; if class structure changes are needed, use a restart/redeploy process or an appropriate extension design.

### 8.2. Impact on running methods

When a class is redefined, new invocations use the new method definition after the operation completes. Stack frames already executing the old method may continue running the old bytecode until those frames finish.

Redefine also does not re-run static initializers just because the class was redefined. Do not assume static fields are reset or all object instances are recreated.

Therefore, redefine is suitable for certain method body changes in development or diagnostic tools; it is not a safe replacement deployment mechanism for arbitrary application changes.

## 9. Retransform classes: retransforming running classes

Retransformation was added in Java 6. The API allows the JVM to regenerate the transformation pipeline of an already-loaded class and re-invoke transformers registered as supporting retransformation.

Key APIs:

```java
instrumentation.isRetransformClassesSupported();
instrumentation.addTransformer(transformer, true);
instrumentation.retransformClasses(targetClass);
```

The `true` parameter in the `addTransformer` overload marks the transformer as capable of being called again during retransformation. This overload and the retransform API do not exist in Java 5.

### 9.1. Checking capabilities before use

```java
import java.lang.instrument.Instrumentation;
import java.lang.instrument.UnmodifiableClassException;

public final class RetransformationSupport {

    public static void retransform(
            Instrumentation instrumentation,
            Class<?> targetClass)
            throws UnmodifiableClassException {

        if (!instrumentation.isRetransformClassesSupported()) {
            throw new UnsupportedOperationException(
                    "Retransformation is not supported"
            );
        }

        if (!instrumentation.isModifiableClass(targetClass)) {
            throw new UnsupportedOperationException(
                    "Target class is not modifiable"
            );
        }

        instrumentation.retransformClasses(targetClass);
    }
}
```

The agent manifest must declare `Can-Retransform-Classes: true` and the runtime must support the capability. If conditions are missing, the API may report unsupported or class unmodifiable.

### 9.2. How do redefine and retransform differ?

| Criterion | Redefine | Retransform |
| --- | --- | --- |
| Primary input | ClassDefinition containing new bytecode supplied by the agent | JVM regenerates the transformation stream from the existing class definition |
| Purpose | Replace class definition with new bytes | Request re-applying capable transformers |
| Capability | `isRedefineClassesSupported()` | `isRetransformClassesSupported()` |
| Transformer | May be called during redefine | Retransform-capable transformers are called again |
| API version | Java 5 | Java 6 |

During retransformation, retransformation-incapable transformers are not called again; their previous output is reused by the JVM per the API contract. Retransform-capable transformers are called again to produce new transformations.

Do not confuse retransformation with loading a class a second time with a new class loader. It affects the class already loaded in the current namespace.

## 10. JVM capabilities and per-class limits

Not every JVM supports every Instrumentation feature. Even when the runtime supports redefine/retransform, a specific class may still be unmodifiable.

Checks to use:

| Method | Question |
| --- | --- |
| `isRedefineClassesSupported()` | Does the JVM support class redefinition? |
| `isRetransformClassesSupported()` | Does the JVM support class retransformation? |
| `isModifiableClass(Class)` | Can this specific class be redefined/retransformed? |
| `isNativeMethodPrefixSupported()` | Does the JVM support native method prefixes? |

`isNativeMethodPrefixSupported` and `setNativeMethodPrefix` belong to the API added after Java 5. Only use them when the agent truly needs native method handling and provider support has been verified.

Do not hard-code assumptions that every HotSpot, OpenJ9, or embedded JVM has identical capabilities. Check the actual runtime and treat unsupported cases as a normal configuration branch.

### 10.1. Checking a class before modifying

Even when the JVM supports redefine, some kinds of classes such as primitive classes or array classes cannot be modified. Use `isModifiableClass` rather than inferring solely from having a Class object.

If a class is unmodifiable, do not loop redefine/retransform indefinitely. Record the skipped class and continue according to the agent's policy.

## 11. Java 5 scope and APIs added later

Java agents are a topic tied to Java 5, though many capabilities commonly seen in modern tools were added across subsequent releases.

| Capability | Version milestone |
| --- | --- |
| `premain` and `Instrumentation` | Java 5 |
| `ClassFileTransformer` and load-time transformation | Java 5 |
| `getAllLoadedClasses`, `getInitiatedClasses` | Java 5 |
| `getObjectSize` | Java 5 |
| `redefineClasses` and redefine check | Java 5 |
| `addTransformer(transformer, canRetransform)` | Java 6 |
| `retransformClasses` | Java 6 |
| `appendToBootstrapClassLoaderSearch` and `appendToSystemClassLoaderSearch` | Java 6 |
| `agentmain` and Attach API | Java 6 |
| Module-aware transformation and module redefinition | Java 9 |

Java 5 remains the foundation of startup agents and class transformation. When writing code that must run on Java 5, do not call methods marked Java 6 or newer.

### 11.1. Module packaging on JDK 9+

Since Java 9, `java.lang.instrument` belongs to the `java.instrument` module. Applications using named modules may need to declare the appropriate module dependency when compiling/running the agent.

The module system also changes how internal packages are accessed. Do not rely on an agent being able to reflect or access all JDK packages as on older runtimes.

Newer Instrumentation APIs have the ability to adjust certain module relationships via `redefineModule`, but this is a JDK 9+ capability and requires an explicit module policy. Do not use it as a way to arbitrarily open all JDK internals.

## 12. Dynamic attach and agentmain

Dynamic attach allows a tool to attach an agent to a running JVM. The agent JAR declares `Agent-Class` in its manifest and provides an `agentmain` method.

Example manifest:

```text
Manifest-Version: 1.0
Agent-Class: example.agent.LiveDiagnosticAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
```

Entry point:

```java
public final class LiveDiagnosticAgent {

    public static void agentmain(
            String agentArgs,
            Instrumentation instrumentation) {

        // Khởi tạo chức năng chẩn đoán có giới hạn.
    }
}
```

A dynamic agent is loaded after the JVM is already running. Therefore, a new transformer does not automatically re-observe all previously loaded classes. To affect existing classes, retransform/redefine must be used if supported by the runtime and the classes.

### 12.1. Attach API is not part of Java 5

The Attach API has been provided since Java 6 in JDK tooling, under package `com.sun.tools.attach`. Since JDK 9, it resides in module `jdk.attach`.

Overview example from an attach tool running in another process:

```java
import com.sun.tools.attach.VirtualMachine;

public final class AgentAttacher {

    public static void loadAgent(
            String targetProcessId,
            String agentPath) throws Exception {

        VirtualMachine vm = VirtualMachine.attach(targetProcessId);

        try {
            vm.loadAgent(agentPath, "mode=summary");
        } finally {
            vm.detach();
        }
    }
}
```

This snippet is Java 6+ code running in a management tool, not inside a Java 5 agent. The process calling attach needs appropriate permissions for the target JVM and operating system.

### 12.2. JDK 21+ and dynamic agent loading warnings

JEP 451 introduces warnings when an agent is loaded dynamically in JDK 21 to prepare for restricting dynamic loading in the future. The `-XX:+EnableDynamicAgentLoading` option allows an organization to explicitly express its intent to enable this capability on supported runtimes.

Do not depend on dynamic attach as the default operational path for a product. For agents needed in production, prefer declaring a startup agent with `-javaagent`. If attach is needed for diagnostics, determine the JDK, process permissions, runtime warnings, and deployment policy in advance.

Startup agents and dynamic agents are two distinct mechanisms; warnings about dynamic loading do not mean `-javaagent` at startup is disabled.

## 13. Protecting the agent and limiting impact

An agent has broad reach within the JVM. An agent can read data in the process, observe classes, modify bytecode, and affect latency.

Operational principles:

- Only load agents from trusted sources and verify checksums/signatures per organizational policy.
- Scope the agent by environment and intended purpose.
- Avoid logging passwords, tokens, sensitive request bodies, or class bytes.
- Do not expose attach/JMX ports or agent control endpoints to public networks.
- Restrict classes/packages processed by the transformer.
- Have timeouts, buffer limits, and event count limits.
- Monitor CPU overhead, allocations, class loading latency, and log volume.
- Have a plan to disable the agent or roll back configuration if it causes an incident.

Do not treat an agent as a security sandbox. If an agent is permitted to run in a process, treat it as code with privileges equivalent to application components in that JVM.

## 14. Designing an efficient transformer

A transformer sits on the class loading path, so small costs can multiply by the number of loaded classes.

Good design:

1. Filter class names early to skip the majority of classes.
2. Avoid loading classes or initializing frameworks inside the transform callback.
3. Initialize the required bytecode library before registering the transformer.
4. Use bounded caches with proper keys if needed.
5. Do not perform slow I/O or remote service calls inside transform.
6. Return null when a class is out of scope or has no changes.
7. Keep output bytecode valid and compatible with the class-file version.
8. Have metrics for transformation count, processing duration, and error count.

### 14.1. Avoiding recursive class loading

In the transform callback, if a transformer needs to load additional dependent classes and those classes in turn trigger the transformer, it can create a nested call chain or deadlock.

Keep the transformer small and avoid using application business classes. If using a bytecode library, load and initialize the necessary parts before registering the transformer; carefully check dependency class loaders.

### 14.2. Do not transform all packages by default

Avoid unconditionally transforming platform packages such as `java.*` or all third-party libraries. The JDK has specific restrictions for platform classes, modules, and the bootstrap loader.

Use a package/class allowlist, check the class loader, and have explicit exclusions for the agent, bytecode library, and infrastructure classes.

## 15. How Instrumentation, JMX, JFR, and JVMTI differ

These technologies complement each other but do not share the same goal:

| Technology | Primary role | When to use |
| --- | --- | --- |
| Java Instrumentation | Agent and bytecode transformation; querying loaded classes | When you need to attach logic to classes or observe class loading |
| JMX/MXBean | Reading metrics and management attributes | Dashboards, health/management, and telemetry |
| Java Flight Recorder | Recording structured runtime events | Investigating CPU, allocation, locks, class loading, and latency |
| JVMTI | Native interface for debuggers/profilers and low-level JVM tools | Native tools needing deep runtime events or capabilities |

Do not use Instrumentation solely to fetch metrics already available via MXBeans. Conversely, JMX does not replace ClassFileTransformer when bytecode modification is needed.

## 16. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Missing Premain-Class | JVM cannot find the startup agent entry point | Check the manifest in the JAR |
| Wrong premain signature | Agent is not invoked properly | Use public static premain(String, Instrumentation) |
| Assuming the agent opens sockets automatically | No transport is created | The agent only runs in the JVM; the application manages I/O itself |
| Thinking returning null from transformer is an error | Class is not transformed, yet can still load normally | null means no change |
| Using dots in className | Fails to match target class | Use internal name with slashes |
| Modifying classfileBuffer directly | Can corrupt input or affect other transformers | Create a new output byte array |
| Assuming transformer runs on a single thread | Race condition | Design for thread safety |
| Using transformer to add fields/methods via redefine | JVM rejects class schema change | Only use redefine for supported changes |
| Not checking capabilities | UnsupportedOperationException or class modification error | Check support and isModifiableClass |
| Calling retransform on Java 5 | No corresponding API exists | Only use from Java 6 onward |
| Assuming redefine resets static state | Application state remains unchanged | Design separate state/migration handling |
| Assuming running methods switch bytecode immediately | Current stack frames may continue running old code | Understand active frame rules |
| Using getObjectSize as retained size | Inaccurate memory estimate | Use heap dump/profiler |
| Dynamically loading an agent without checking runtime | Attach fails or triggers warnings/blocks | Check JDK, permissions, and JEP 451 |
| Logging entire class bytes | Wastes storage and can leak data | Only log sanitized metadata |

## 17. Java agent deployment checklist

- Does the agent have the correct Premain-Class or Agent-Class in its manifest?
- Does the premain/agentmain method have a valid signature?
- Is the agent loaded from a trusted source?
- Do the agent arguments contain any secrets?
- Does the transformer filter target classes early?
- Is the transformer safe when callbacks run concurrently?
- Are slow I/O and recursive class loading avoided inside transform?
- Is new bytecode generated with a suitable library and tested on the target JDK?
- Does it return null when no changes are needed?
- Are isRedefineClassesSupported/isRetransformClassesSupported checked?
- Is isModifiableClass checked before modifying a class?
- Are redefine and retransform distinguished?
- Is it clearly documented which APIs require Java 6, Java 9, or newer JDKs?
- Is dynamic attach permitted by the runtime and operational policy?
- Are overhead evaluation and a rollback plan in place?
- Do logs avoid passwords, tokens, and sensitive class bytes?

## 18. Self-check exercises

1. Which package provides Java Instrumentation?
2. What is a Java agent?
3. At what point is premain called?
4. Which manifest attribute is required to declare a startup agent?
5. Where does the agentArgs parameter come from?
6. What is ClassFileTransformer used for?
7. Does className in transform use dots or slashes?
8. What does returning null from transform mean?
9. Why should classfileBuffer not be modified directly?
10. How do getAllLoadedClasses and getInitiatedClasses differ?
11. Does getObjectSize measure shallow size or retained size?
12. Can standard class redefinition add new fields?
13. How are active stack frames handled after redefine?
14. In which Java version was retransformation added?
15. Why must Can-Retransform-Classes be declared in the manifest?
16. What question does isModifiableClass answer?
17. How do agentmain and premain differ?
18. Since which Java version has the Attach API existed, and what environment does it belong to?
19. How does JEP 451 affect dynamic agent loading?
20. When should JMX or JFR be used instead of Instrumentation?

**Suggested answers:**

1. java.lang.instrument.
2. A component loaded by the JVM to observe or influence classes/runtime.
3. When the JVM starts up, before the application's main.
4. Premain-Class.
5. The argument part following the equals sign in -javaagent.
6. To receive callbacks and optionally transform class bytecode.
7. Slashes in the internal name.
8. No change to class bytecode.
9. To avoid corrupting the input and affecting other transformers.
10. One lists classes currently loaded across the entire JVM; the other lists classes initiated by that loader.
11. Shallow size, without recursively counting referenced objects.
12. No.
13. Currently executing frames may continue running old bytecode; new invocations use the new definition.
14. Java 6.
15. So the agent declares the retransform capability and the runtime permits it.
16. Whether a specific class can be redefined/retransformed.
17. premain runs at startup; agentmain runs when an agent is loaded into a running JVM.
18. Java 6, in JDK tooling; since JDK 9 it is the jdk.attach module.
19. JDK 21 emits a warning for dynamic loading and prepares to restrict this capability in the future.
20. When only runtime metrics or events are needed; Instrumentation is suitable when an agent/bytecode transformation is required.

## 19. References

- [Java SE API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): capabilities, class enumeration, object size, redefine, and retransform.
- [Java SE API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): class file transformation callback.
- [Java SE API — ClassDefinition](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html): new definition for an already-loaded class.
- [Java SE API — Attach API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html): attaching tools to a running JVM.
- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451): dynamic agent loading warnings and policy direction.
- [Java Virtual Machine Tool Interface (JVMTI)](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html): native interface for low-level JVM tools.

**Remember:** Java Instrumentation provides the foundation for agents to register transformers, observe loaded classes, and — when permitted by the JVM — redefine or retransform classes. Check capabilities, respect class schema limits, keep transformers lightweight and thread-safe, distinguish Java 5 APIs from Attach/retransform in newer JDKs, and only load trusted agents.