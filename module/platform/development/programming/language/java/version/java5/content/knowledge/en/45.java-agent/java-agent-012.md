# Impact on Performance, Correctness, and Class Loading

## 1. When does a Java agent intervene in the JVM?

A Java agent is a component running inside the JVM that can observe or transform class bytecode through the `java.lang.instrument` API. Profiling, tracing, coverage, observability, and diagnostic tools use this mechanism to add behavior to an application without modifying the source code of individual classes.

This intervention capability creates three groups of impacts:

- **Performance:** increases startup/class-loading time, CPU on method call paths, allocation, latency, and metadata management overhead.
- **Correctness:** alters execution order, exceptions, synchronization, class verification, linkage, reflection behavior, or application semantics.
- **Class loading:** depends on class loaders, modules, transformer ordering, helper class visibility, and when classes are defined.

This lesson belongs to the **Java agent** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on how agents operate, constraints of the Instrumentation API, bytecode instrumentation costs, impacts on class loading/JIT, common errors, and controlled deployment. Java agents and the Instrumentation API have existed since Java 5 and continue to be used in modern Java tooling; capabilities added in Java 6, Java 7, Java 9, and newer JDKs are explicitly labeled with their versions. Only apply APIs and operational practices that remain appropriate, without relying on internal mechanisms or obsolete solutions.

## 2. Two ways to launch an agent: premain and agentmain

A Java agent can be loaded at the same time the JVM starts or attached to a running JVM.

| Comparison point | Startup agent | Dynamic agent |
|---|---|---|
| Entry point | `premain()` | `agentmain()` |
| Timing | Before the application calls main | After the JVM is already running |
| Loading method | `-javaagent:agent.jar` | Attach API or serviceability tools |
| Observing classes from the start | Can receive subsequent class loads from the moment the agent registers a transformer | Previously loaded classes are processed only if appropriate retransformation/redefinition occurs |
| Operational impact | Requires startup configuration | Requires attach permissions and policy allowing dynamic agent loading |

Startup agents are typically suitable for APM, tracing, or instrumentation that needs early observation. Dynamic agents are useful for targeted diagnostic operations, but are increasingly tightly controlled because an agent can alter running code inside the process.

An agent JAR can declare both Premain-Class and Agent-Class if it wants to support both loading modes. Each entry point requires the exact signature and separate error handling.

## 3. The agent JAR manifest

The manifest specifies the startup class and the capabilities the agent requests:

~~~text
Manifest-Version: 1.0
Premain-Class: example.agent.MonitoringAgent
Agent-Class: example.agent.MonitoringAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
~~~

The attributes:

- `Premain-Class`: the class containing the premain method for use with `-javaagent`.
- `Agent-Class`: the class containing the agentmain method for use during dynamic loading.
- `Can-Redefine-Classes`: declares that the agent needs the ability to redefine already-loaded classes.
- `Can-Retransform-Classes`: declares that the agent needs the ability to retransform already-loaded classes.

Only enable capabilities that the agent actually needs. Declaring a capability in the manifest does not guarantee the JVM/provider supports it; it must be checked via the Instrumentation API.

Retransformation capability was added after Java 5. When targeting an older runtime, do not declare or call APIs that do not exist in that runtime. On modern JDKs, still check capability results before calling retransform/redefine.

## 4. The premain entry point and registering a transformer

An agent launched via `premain(String, Instrumentation)` can register a ClassFileTransformer:

~~~java
package example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;

public final class MonitoringAgent {

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        ClassFileTransformer transformer =
            new MonitoringTransformer();

        instrumentation.addTransformer(transformer);
    }
}
~~~

`premain()` must be a public static method returning void. The JVM calls it before the application's main method. The agent can receive an argument string after the equals sign in `-javaagent:agent.jar=...`; the application should parse arguments explicitly, validate configuration, and reject invalid values.

If premain throws an unhandled exception, JVM startup may fail. Therefore, the agent should validate configuration early, report errors clearly, and have a fail-fast or disable-instrumentation policy appropriate for the deployment purpose.

Do not perform heavy work, network connections, or synchronous full-classpath scans inside premain if unnecessary. The startup path should be short and predictable.

## 5. The agentmain entry point and dynamic attach

A dynamic agent has the entry point:

~~~java
public static void agentmain(
        String agentArgs,
        Instrumentation instrumentation) {
    // Khởi tạo agent trong JVM đang chạy.
}
~~~

An agent can be loaded via the JDK's Attach API, typically using `com.sun.tools.attach.VirtualMachine` in the `jdk.attach` module on modern modular JDKs. The attach tool connects to the target process and requests loading the agent JAR.

Dynamic attach requires process access permissions and can be restricted by user identity, containers, OS policies, JVM options, or operational policies. Do not assume an application can always attach to itself or attach to another process.

Since JDK 21, JEP 451 issues a warning when an agent is loaded dynamically to prepare for policies strengthening integrity. The `-XX:+EnableDynamicAgentLoading` option expresses explicit permission for dynamic agent loading and suppresses the corresponding warning; `-XX:-EnableDynamicAgentLoading` can be used to test denial behavior. Policies may change in later JDKs, so check the release notes/target runtime. For agents that need to run routinely, prefer declaring them at startup with `-javaagent`.

Do not suppress warnings mechanically. Identify which tool is attaching, who owns it, where the agent JAR comes from, and why the process needs to allow bytecode modification at runtime.

## 6. ClassFileTransformer operates during class definition

`ClassFileTransformer` receives bytecode before the JVM defines or applies a new version of a class. The transformer can return new bytecode or return null if no change is made.

Java 5-style transform method:

~~~java
byte[] transform(
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer
) throws IllegalClassFormatException;
~~~

Meaning of the parameters:

- `loader`: the class loader defining the class; null may represent the bootstrap loader.
- `className`: the class name in internal name form, e.g., `com/example/OrderService`.
- `classBeingRedefined`: null when loading a new class; holds the Class object when redefining/retransforming.
- `protectionDomain`: the protection domain of the class.
- `classfileBuffer`: input bytecode; must not be modified directly.

If no transformation is needed, return null. If transforming, create a new byte array and return a valid class file. Do not mutate classfileBuffer directly because other transformers may participate in the transformation chain.

Java 9 added a transform overload with a Module parameter. A Java 5-compatible transformer can still override the old signature; on newer runtimes, understanding the target class's module is necessary when instrumentation depends on module access permissions.

## 7. Filtering classes before transformation

You should not transform every class loaded by the JVM. A transformer should filter by explicit packages or application class sets:

~~~java
package example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class MonitoringTransformer
        implements ClassFileTransformer {

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if (className == null) {
            return null;
        }

        if (!className.startsWith("com/acme/service/")) {
            return null;
        }

        if (className.startsWith("com/acme/service/agent/")) {
            return null;
        }

        // Chỉ biến đổi các lớp đã được chọn.
        return null;
    }
}
~~~

The example only illustrates filtering; actual bytecode transformation is delegated to a bytecode library or verified logic.

Early filtering reduces CPU, allocation, and the risk of recursive class loading. Avoid using complex regexes or heavy reflection on every transform callback. If metadata is needed, cache by class loader and class name, but include a cache eviction policy so unloaded class loaders are not retained.

Two classes with the same name defined by different class loaders have different class identities. Caching solely by className can mix metadata across different plugins or applications.

## 8. Do not mutate classfileBuffer and how transformers compose

Multiple transformers can be registered together. The output bytecode of the earlier transformer becomes the input to the next transformer in the JVM's application order.

Principles:

- Do not mutate the input byte array.
- Return null if making no changes.
- When making changes, return a new and valid byte array.
- Do not assume only one agent exists in the process.
- Do not rely on agent ordering outside the transformer contract.
- Design transformations to be compatible with the output of other transformers.
- Record class name, loader, and transformer version to aid diagnostics.

If a transformer throws an exception, the JVM still continues calling subsequent transformers and still attempts to load/redefine/retransform the class. A transformer exception has an effect equivalent to not transforming (returning null), not a mechanism to reject class loading. Therefore, do not use exceptions to block a class for policy reasons.

If the returned bytecode is invalid, the JVM may reject the class with a verify/linkage error. This error can prevent the application from starting or prevent the class loader from continuing to use that class. Validate output in the build/test pipeline before deployment.

## 9. Performance cost at class-loading time

Instrumentation can increase startup and class-loading time because the JVM must invoke the transformer, parse the class file, modify bytecode, and verify the result.

The cost depends on:

- Number of classes examined.
- Number of registered transformers.
- Complexity of filters and the bytecode library.
- Number of methods/fields analyzed.
- Number of allocations created during transformation.
- Whether retransformation/redefinition occurs while the application is running.

An agent with good package filtering may transform only a small fraction of classes. An agent that scans and transforms every class can significantly increase startup time, especially in applications with many dependencies or plugins.

Measure startup time separately with and without the agent. Use the same JDK, configuration, classpath, workload, and environment; run multiple times to avoid drawing conclusions from a single noisy measurement.

Do not assume transformation overhead occurs only once. Dynamic attach, retransformation, hot deployment, or frameworks generating dynamic classes can trigger the transformer again.

## 10. Cost per method invocation

If an agent inserts code into methods, costs can appear on every invocation:

- Reading clocks or capturing timestamps.
- Creating span/event objects.
- Logging or serializing data.
- Looking up context in ThreadLocal.
- Acquiring locks or updating shared counters.
- Capturing stack traces.
- Sending data over queues or the network.

An instrumentation snippet costing a few microseconds can become a bottleneck when a method is called millions of times per second. Allocation cost can also increase GC and tail latency.

Be especially cautious with small methods, getters, loops, collection accesses, and methods on hot paths. Not every method needs entry/exit-level tracing.

Prefer sampling, aggregation, bounded queues, and asynchronous export. When a queue is full, the agent needs a clear policy: counted drops, bounded backpressure, or reduced sampling. Do not let telemetry stall request threads.

## 11. Impact on the JIT compiler and optimizations

The JVM can compile bytecode to machine code and optimize based on profiling. When an agent inserts method calls, branches, allocations, or changes method structure, optimization assumptions can change.

Impacts may include:

- Methods previously inlined may become harder to inline.
- Larger method bodies with additional branches.
- Profiling data changes due to new execution paths.
- Instrumentation allocations increase pressure on the garbage collector.
- Retransformation/redefinition may cause the JVM to update method execution for new calls.
- Old code already executing in active stack frames may continue running old bytecode while new calls use the transformed version.

Do not treat adding a single method call by an agent as a fixed cost independent of workload. Impact on JIT depends on the JVM, profile, method shape, and call frequency.

Use benchmarks and profilers on representative workloads. Compare throughput, p50/p95/p99 latency, allocation rate, GC pauses, CPU, and startup time.

## 12. Sampling, tracing, and tiered instrumentation

Not all observability data needs to be collected on every method call.

| Technique | How it works | Cost characteristics |
|---|---|---|
| Sampling | Collects a subset of events or stacks at selected intervals | Usually reduces overhead on hot paths |
| Method tracing | Records method entry/exit | Cost scales with invocation count |
| Event instrumentation | Inserts hooks at specific business points | Can bound scope well |
| Counters/aggregation | Updates aggregated metrics | Usually lighter than storing individual events, though contention must be avoided |
| Broad bytecode transformation | Transforms many or all classes | High load-time cost and broad blast radius |

Sampling is not free and can miss short-lived events. Full tracing provides high detail but easily generates large data volumes. Choose the observation level based on the question that needs answering.

For production, typically start with metrics and sampling; enable detailed tracing only within a controlled scope or during investigation windows.

## 13. Impact on method correctness

When transforming a method, the agent must preserve the behavioral contract except for the explicitly designed changes.

Error-prone points:

- Return values are no longer correct.
- Exceptions are swallowed, changed in type, or reordered.
- finally blocks do not execute on all exit paths.
- Instrumentation alters the order of side effects.
- Added locks alter synchronization order or cause deadlocks.
- Added reentrant callbacks cause the same method to be called nested.
- Recording timing without handling exception paths.
- Synchronized methods having their locking semantics altered.
- Constructors having instructions inserted before valid parent/sibling constructor calls complete.

If timing a method, both the normal return path and exception throw paths must be handled. A common approach uses a try/finally-equivalent structure, though generated bytecode must be verified and telemetry logic must never replace the original exception.

Do not mutate business state solely to collect telemetry. Instrumentation should observe and export data separately from business logic.

## 14. Reentrancy, thread safety, and recursive class loading

A transformer can be invoked while the JVM is loading a class. If transform invokes a logging framework, reflection, dependency injection, or another class loader, those operations can trigger loading additional classes and invoke the transformer recursively.

Dangerous situations:

- The transformer needs to load the very class currently being transformed.
- An agent helper class is not yet loaded and triggers the transformer again.
- Logging inside transform initializes many dependencies.
- Two threads concurrently transform classes with circular dependencies.
- Mutable caches or counters are not synchronized.
- The transformer holds a lock while class loading requires another lock.

Keep the transform path small with minimal dependencies. Avoid calling application code, avoid loading target classes via Class.forName, and avoid holding broad locks across callbacks. Reentrancy guards can be used, and only safely pre-initialized helpers should be referenced.

Design the transformer to be thread-safe because multiple class loaders or threads can request class definitions concurrently. Do not assume transform callbacks always run on a single thread.

## 15. Class identity and class loader isolation

In the JVM, a class's identity is not just its fully qualified name. The same binary name defined by two different class loaders constitutes two distinct class identities.

Plugin example:

~~~text
ApplicationClassLoader
    └── com.example.Plugin

PluginClassLoader-A
    └── com.example.Plugin

PluginClassLoader-B
    └── com.example.Plugin
~~~

The three classes above may have the same name, yet they are not interchangeable in casts or linkage when loaders differ.

When instrumenting:

- Use both className and loader identity to distinguish metadata.
- Handle a null loader for bootstrap classes.
- Do not retain class loaders in static caches indefinitely.
- Do not cast a plugin class to a same-named class defined by the application loader.
- Check whether helper classes are visible to the target loader.
- Check package sealing, protection domains, and module access.

A strong cache holding a ClassLoader can prevent the class loader and the entire plugin from being garbage collected. Use lifecycle-aware caches, controlled weak references, or cleanup tied to the plugin lifecycle.

## 16. Helper classes and class loading capability

Injected bytecode may invoke agent helper classes. If the target class's class loader cannot see the helper, execution may throw NoClassDefFoundError or ClassNotFoundException.

Design options:

- Instrument only classes belonging to loaders the agent controls.
- Place helpers where target loaders can see them according to the chosen architecture.
- Use a small, stable bridge API with a clear lifecycle.
- Avoid putting the entire agent library onto the bootstrap class path.
- If bootstrap classes must be supported, understand the risks and limitations of bootstrap visibility.

Do not assume every class loader delegates up to the system class loader. Plugins, application servers, module layers, and frameworks can use different delegation models.

On modern JDKs, the module system also adds module readability and package access constraints. Verify module readability/exports/opens rather than relying solely on the class loader finding the class.

## 17. Module system and reflective access from Java 9+

Since Java 9, classes belong to named modules. An agent may encounter reflective access errors when a module does not open a package to the module containing the agent.

The Instrumentation API added `Instrumentation.redefineModule()` to adjust module read relationships and exports/opens within permitted capabilities.

Principles:

- Open only necessary packages.
- Add read edges only to modules the agent needs to use.
- Avoid opening all JDK modules or all packages.
- Check whether a module is modifiable with `isModifiableModule()`.
- Document which modules/packages are opened and why.
- Review the security impact of expanding reflection permissions.

Do not use deep reflection into internal JDK implementations as a default strategy. If an agent needs to access unexported/unopened APIs, look for public APIs or adjust module access narrowly per deployment policy.

The redefineModule API has existed since Java 9; do not use it in agents that must run on Java 5/8 without a dedicated compatibility branch.

## 18. Class verification, stack map frames, and valid bytecode

Transformed bytecode must comply with the class file format and the JVM verifier's rules. A small error in operand stack, local variables, exception table, branch offsets, or stack map frames can prevent the class from loading.

Points to verify:

- Operand stack has valid types and heights across all branches.
- Local variable indices and descriptors are accurate.
- Return opcodes match the method descriptor.
- Exception handlers have valid ranges and stack states.
- StackMapTable matches the transformed bytecode on class file versions that require it.
- Constant pool indices and attribute lengths are accurate.
- Class file version does not exceed the target runtime's capabilities.
- Constructors obey object initialization rules before using `this`.

Use a maintained bytecode library compatible with the target class file version instead of manually patching byte arrays by offset. Configure the library to recompute frames when needed, then verify output with tests on the exact JDK.

Do not only test that class transformation succeeds. Load, link, and execute the transformed methods on a real JVM.

## 19. Class loading, verification, and linkage failures

Invalid bytecode or invisible helpers can lead to errors such as:

| Error | Possible cause |
|---|---|
| VerifyError | Invalid bytecode or stack map |
| ClassFormatError | Malformed class file |
| NoClassDefFoundError | Helper/dependency not found or prior class load failed |
| NoSuchMethodError | Bytecode calls a method that does not exist at runtime |
| IllegalAccessError | Invalid class/member access per visibility/module rules |
| LinkageError | Definition, loader constraint, or linkage conflict |
| ExceptionInInitializerError | Static initializer of the class/helper failed |

Do not catch every LinkageError and continue as if nothing failed. Some resolution errors cause a reference to be marked as failed and continue surfacing on subsequent accesses.

When an agent transforms core/JDK classes, the risk of class circularity and linkage errors is especially high because the transform process itself may need classes that the JVM is currently loading. Limit instrumentation of core classes; if unavoidable, test specifically on the target runtime and keep the dependency path minimal.

## 20. How do retransform and redefine differ?

The two APIs serve different purposes:

| API | Meaning |
|---|---|
| `retransformClasses()` | Re-runs the transformation process for already-loaded classes, according to transformer capabilities |
| `redefineClasses()` | Supplies new class file definitions to replace existing definitions |

For repeatable instrumentation on already-loaded classes, retransformation is usually the appropriate mechanism. It starts from the original bytecode or the latest redefinition, re-applies results of non-retransform-capable transformers, and re-invokes retransform-capable transformers.

Redefinition is useful for tools replacing specific class definitions, but it is not an unrestricted hot-reload mechanism.

Both depend on JVM support, manifest capabilities, and the modifiability of each class. Check `isRetransformClassesSupported()`, `isRedefineClassesSupported()`, and `isModifiableClass()` before calling.

## 21. Structural change limits during redefine/retransform

Standard instrumentation does not allow arbitrarily changing the schema of an already-loaded class. Changes such as adding/removing/renaming fields or methods, or changing descriptors, superclasses, or interfaces are generally not supported by HotSpot class redefinition.

Supported transformations are typically limited to changing method bodies and bytecode/attributes permitted under JVM TI semantics. Exact capabilities depend on the JVM implementation and class kind.

Additionally:

- Active stack frames continue running the old bytecode.
- New calls use the newly installed method version.
- Static field values do not automatically reset.
- Class initializers do not re-run solely because of redefine/retransform.
- Existing object instances remain instances of the same class; they are not recreated.
- Array classes and primitive classes are not modifiable.

Do not use redefine/retransform as a way to alter the structure of live objects or upgrade a domain schema. If structural changes are needed, design migrations, new class loaders, or restarts according to application architecture.

## 22. Capabilities and class checks before retransformation

Example check before retransforming:

~~~java
if (!instrumentation.isRetransformClassesSupported()) {
    throw new IllegalStateException(
        "JVM không hỗ trợ retransformation"
    );
}

if (!instrumentation.isModifiableClass(targetClass)) {
    throw new IllegalArgumentException(
        "Class không thể retransformation"
    );
}

instrumentation.retransformClasses(targetClass);
~~~

`isRetransformClassesSupported()` and the boolean addTransformer overload were added in Java 6. The transformer must be registered with `canRetransform=true` and the manifest must declare `Can-Retransform-Classes: true`. Only call retransform when the manifest, JVM capability, and target class all satisfy the requirements.

Example order of checks and registration on Java 6+:

~~~java
if (!instrumentation.isRetransformClassesSupported()) {
    throw new IllegalStateException("Retransformation không được hỗ trợ");
}

if (!instrumentation.isModifiableClass(targetClass)) {
    throw new IllegalArgumentException("Target class không modifiable");
}

instrumentation.addTransformer(transformer, true);
instrumentation.retransformClasses(targetClass);
~~~

The snippet assumes the manifest already declared Can-Retransform-Classes: true. In a real agent, manage registering the transformer once, handle exceptions from retransform, and remove the transformer when the agent stops.

Do not call retransform on every running class just to "refresh" instrumentation. Each retransform creates work for transformers, updates class definitions, and impacts latency.

If instrumentation needs to be removed, `removeTransformer()` can be called to unregister the transformer. However, this operation is not an automatic rollback for classes that were already transformed. To revert, design the transformer to be capable of producing uninstrumented output and retransform the appropriate classes, or use a controlled deployment/restart strategy.

## 23. Effects of ordering and repeatability during retransformation

A transformer needs to understand how the JVM handles non-retransform-capable and retransform-capable transformers:

- Non-retransform-capable transformers are not called again during retransformation; their previous output is reused.
- Retransform-capable transformers are called again.
- The output of an earlier transformer becomes the input to the next transformer in application order.
- Input bytecode during retransformation may not be byte-for-byte identical to the original class file; constant pool layout or some attributes may differ.

Therefore, a transformer should not rely on fixed constant pool indices, method ordering, or byte offsets remembered from the first pass. Parse the class file structurally each time, identify methods by name and descriptor, and apply transformations based on semantic targets.

Design transformations deterministically and avoid inserting duplicate hooks. If repeated retransformation inserts an additional instrumentation snippet each time, methods will bloat and behavior may be duplicated.

## 24. Impact on synchronization and memory semantics

Instrumentation can inadvertently alter synchronization if it inserts locks, volatile accesses, callbacks, or queue operations.

Example risks:

- Adding a synchronized block alters contention.
- Calling a callback before releasing a lock increases deadlock risk.
- Adding ThreadLocal context without cleanup in finally causes context leaks across requests on thread pools.
- Writing events to a blocking queue stalls application threads.
- Changing field read/write ordering alters observability.
- Invoking reentrant telemetry code back into the application.

An agent should avoid changing the happens-before relationships of business code unless that is an explicit goal. Use bounded queues and non-blocking operations or bounded timeouts; clean up context on all exit paths.

Do not assume a method transformation is safe merely because it does not change the return value. Instrumentation side effects can still alter timing, scheduling, and contention ordering among threads.

## 25. Measuring overhead and testing correctness

An agent should be evaluated across these dimensions:

| Evaluation dimension | Metrics/tests |
|---|---|
| Startup/class loading | Startup time, class load count, transform duration |
| Runtime performance | Throughput, p50/p95/p99 latency, CPU, allocation rate, GC |
| Correctness | Return values, exception paths, synchronization, class verification, module/loader compatibility |
| Operability | Agent startup failure, dynamic attach policy, disable/rollback, log/metric health |

Practical procedure:

1. Run a baseline without the agent.
2. Run with the agent installed but instrumentation disabled to measure initialization cost.
3. Run with filters and full instrumentation enabled.
4. Use representative workloads and realistic concurrency.
5. Compare latency distributions, not just averages.
6. Test exceptions, cancellation, plugin class loaders, and module boundaries.
7. Test across all JDKs/vendors/runtimes the product supports.
8. Test removing the transformer or restarting to verify the rollback plan.

Do not benchmark using only a small method in a loop and extrapolate production overhead. Real workloads have different I/O, allocation, GC, contention, and class loading behavior.

## 26. Deploying agents safely in production

An agent running in the same process has deep authority over code paths. A deployment process needs:

- Versioned agent JARs that are signed/verified for provenance per supply-chain policy.
- Manifest capabilities enabling only what is required.
- Startup options and agent arguments managed via deployment configuration.
- Explicit package/class allowlists.
- Metrics monitoring transform count, transform duration, errors, and queue drops.
- Bounds on buffers, queues, sampling, and export timeouts.
- Disabling or throttling instrumentation when the agent encounters repeated errors.
- Canary rollouts and the ability to roll back to an agent-free configuration.
- JDK/class file version compatibility checks before upgrading the agent.

An agent should not prevent an application from starting merely because an external telemetry system fails, unless the agent is a mandatory component of runtime policy. Fail-open/fail-fast decisions must be documented: an observability tool can usually degrade gracefully, whereas an agent enforcing security policy may need to fail closed.

Do not load agent JARs from unverified URLs or allow users to arbitrarily specify agent paths.

## 27. Minimal manifest and transformer example

Example manifest for a startup agent:

~~~text
Manifest-Version: 1.0
Premain-Class: example.agent.MonitoringAgent
Can-Redefine-Classes: false
Can-Retransform-Classes: false
~~~

This example only needs to observe class loads and does not require modifying already-loaded classes. Agent code:

~~~java
package example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class MonitoringAgent {

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        instrumentation.addTransformer(
            new ClassFileTransformer() {
                public byte[] transform(
                        ClassLoader loader,
                        String className,
                        Class<?> classBeingRedefined,
                        ProtectionDomain domain,
                        byte[] classfileBuffer)
                        throws IllegalClassFormatException {

                    if (className == null
                            || !className.startsWith("com/acme/")) {
                        return null;
                    }

                    // Chỉ ghi nhận metadata tối thiểu.
                    // Không sửa classfileBuffer.
                    return null;
                }
            }
        );
    }
}
~~~

This transformer does not transform bytecode yet; it illustrates filter placement and the callback. When adding bytecode manipulation, use a library compatible with the class file version, do not mutate the input array, recompute frames when needed, and test output on the target JDKs.

Running the agent:

~~~text
java -javaagent:monitoring-agent.jar -jar application.jar
~~~

Place the option before `-jar`. Arguments can be passed:

~~~text
java -javaagent:monitoring-agent.jar=mode=sample,rate=0.05 -jar application.jar
~~~

The agent must parse and validate agentArgs; do not use arbitrary strings to instantiate classes or load code from external sources.

## 28. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Instrumenting every class | Slow startup, higher linkage risk | Filter early by package/loader |
| Heavy logging inside transform | Class loading blocked by logging | Use minimal diagnostics; do not call heavy logging frameworks |
| Mutating classfileBuffer directly | Affects other transformers | Return a new byte array |
| Relying on className while ignoring loader | Mixes plugin class identities | Track loader identity |
| Non-thread-safe transformer | Races when multiple classes load concurrently | Design immutable state or narrow synchronization |
| Loading helpers inside transform causing recursion | Class circularity/linkage | Minimize dependencies and pre-initialize safely |
| Inserting hooks on every retransform | Hooks get duplicated | Design deterministic and idempotent transforms |
| Not computing stack map frames | VerifyError | Use a suitable bytecode library and test with the verifier |
| Adding fields/methods during redefine | Rejected by the JVM | Keep class schema stable |
| Forgetting module access since Java 9 | IllegalAccessError or reflection failure | Use public APIs or open minimal packages |
| Checking only average latency | Misses tail latency | Monitor p95/p99 and throughput |
| Unbounded telemetry queues | Heap growth or blocked application | Bounded queues and a drop policy |
| Disposing/removing transformer thinking classes rolled back | Instrumented bytecode still remains | Planned retransformation or restart |
| Dynamic attach disallowed | Agent fails to load or emits warnings | Prefer startup agents; check JEP 451/runtime policy |
| Agent failure unintentionally breaks app startup | Loss of availability | Choose fail-open/fail-fast per agent role |

## 29. Self-check exercises

### Exercise 1 — premain

At what point is `premain()` called when using `-javaagent`?

**Answer:** Before the application's main method is invoked; the agent can register transformers to observe classes loaded afterward.

### Exercise 2 — agentmain

What is the main difference between agentmain and premain?

**Answer:** agentmain is the entry point when an agent is loaded into a running JVM via the dynamic attach mechanism; premain runs during startup.

### Exercise 3 — Transformer output

When a transformer does not want to modify a class, what should transform return?

**Answer:** null. Do not mutate the input byte array.

### Exercise 4 — Class identity

Are two classes with the same name defined by two different class loaders the same class?

**Answer:** No. Class identity is bound to both name and defining class loader.

### Exercise 5 — Performance

Why can tracing every method invocation increase tail latency?

**Answer:** Each invocation adds CPU, allocation, synchronization, or queue/export work; these costs accumulate and can create contention/GC.

### Exercise 6 — Retransformation

Does retransformation allow adding fields to an already-loaded class?

**Answer:** No under standard JVM redefinition limits; the class schema must remain stable.

### Exercise 7 — Dynamic agent loading

What does JEP 451 in JDK 21 change?

**Answer:** JDK 21 emits a warning when an agent is dynamically loaded and prepares for tightening integrity policies. Startup agents do not emit this warning; check the runtime and opt in if dynamic loading is permitted.

### Exercise 8 — Module system

If an agent needs reflection into a package of a named module from Java 9+, what must be considered?

**Answer:** Module readability and package opens/exports; prefer public APIs, and open only necessary packages via appropriate mechanisms such as redefineModule when permitted.

## 30. Key points when applying in modern Java

**A Java agent can alter bytecode within the same JVM, so performance, correctness, and class loading must be evaluated together.** Use premain and `-javaagent` for instrumentation needed from the start; enable dynamic attach only when there is a clear operational need and runtime policy permits it.

Transformers need early class filtering, must not mutate input byte arrays, must not rely on className while ignoring loaders, must be thread-safe, and must avoid loading dependencies inside callbacks. New bytecode must pass the verifier, preserve method semantics, handle exceptions/synchronization properly, and be compatible with modules/class loaders.

Retransform/redefine have capabilities and schema limits; do not treat them as arbitrary hot reload. Measure startup, throughput, tail latency, allocation, GC, and class-loading cost on real workloads. Roll out via canary, monitor transform/telemetry health, and prepare a controlled way to disable the agent or roll back.

The Instrumentation API from Java 5 remains the foundation of modern tooling. Retransformation, module access, and dynamic agent loading policies were added in later releases; check capabilities and documentation for the exact JDK being deployed.

## 31. API reference documentation

- [Java Instrumentation API — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [ClassFileTransformer — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
- [JEP 451: Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)
- [JDK 21 Release Notes — Dynamic Agent Loading](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
