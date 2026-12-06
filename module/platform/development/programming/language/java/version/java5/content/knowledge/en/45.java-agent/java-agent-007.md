# Registering, Removing, and Handling Errors in Transformers

## 1. Where Does a Transformer Fit in Java Instrumentation?

The Java Instrumentation API allows a Java agent to observe and transform the bytecode of a class when the JVM defines, redefines, or retransforms the class. The component that receives the transformation callback is `ClassFileTransformer`.

An agent receives the `Instrumentation` object from the JVM in the `premain` or `agentmain` initializer method, then registers a transformer using `addTransformer`. When future class transformations are no longer needed, the agent calls `removeTransformer`.

Basic lifecycle:

1. The JVM loads the agent and invokes the entry point.
2. The agent checks the instrumentation capabilities of the runtime.
3. The agent creates a transformer and registers it with Instrumentation.
4. The JVM invokes the transformer when a matching class passes through the pipeline.
5. The agent monitors errors, state, and resources of the transformer.
6. When stopping the feature, the agent removes the exact transformer instance.

The Instrumentation API belongs to `java.lang.instrument`, has existed since Java 5, and is still used in modern Java. This topic focuses on transformer lifecycle management, compatibility, and error handling inside the callback.

## 2. Startup Agents and the Instrumentation Instance

An agent running at JVM startup declares the method:

~~~java
public static void premain(
        String agentArgs, Instrumentation instrumentation) {
    AgentRuntime.start(agentArgs, instrumentation);
}
~~~

The JVM invokes `premain` before invoking the application's `main` when the agent is declared with `-javaagent`. The `Instrumentation` parameter is the object the agent uses to register transformers and query capabilities.

The agent JAR requires a `Premain-Class` manifest entry pointing to the class containing the premain method. If the entry is missing or the method signature is invalid, the JVM cannot initialize the agent properly.

Keep the Instrumentation instance in the agent's lifecycle management component. Do not fake an Instrumentation implementation to invoke the transformer; this object is provided by the JVM.

## 3. Manifest Declaring Agent Capabilities

A startup agent can use the manifest:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.Agent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
~~~

The two capability attributes are requests the agent sends to the JVM:

- `Can-Redefine-Classes`: the agent needs the capability to redefine classes.
- `Can-Retransform-Classes`: the agent needs the capability to retransform classes.

Setting the value to true does not guarantee that every runtime supports it. After receiving Instrumentation, you must still call the capability-checking methods before using the corresponding API.

Declare only the capabilities that are actually needed. If the agent only transforms new classes when they are loaded, there is no need to request retransformation or redefinition.

## 4. Dynamic Agents and agentmain

An agent can be loaded into a running JVM via the attach mechanism if the runtime allows it. The entry point has the form:

~~~java
public static void agentmain(
        String agentArgs, Instrumentation instrumentation) {
    AgentRuntime.start(agentArgs, instrumentation);
}
~~~

The JAR declares `Agent-Class` in its manifest. Attach capability depends on the JDK, attach tools, process permissions, and operational policy. The attach API was added after Java 5; do not assume it exists on a Java 5 runtime.

Newer runtimes may warn or enforce policies restricting dynamic agent loading. For application-owned agents, prefer declaring them explicitly at startup if possible; when attach is needed, check the policy of the exact deployment JDK and do not attempt to bypass environment controls.

## 5. ClassFileTransformer as the Bytecode Transformation Callback

A transformer implements the `ClassFileTransformer` interface. On Java 5 through Java 8, the callback method has the signature:

~~~java
public byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException {
    return null;
}
~~~

Meaning of the parameters:

- `loader`: the class loader defining the class; null may represent the bootstrap class loader.
- `className`: the class name in internal name form, using slashes, for example `com/example/Order`; may be null for array classes.
- `classBeingRedefined`: the existing class being redefined/retransformed; null for a new definition.
- `protectionDomain`: the protection domain associated with the class.
- `classfileBuffer`: the input bytecode for the transformer.

The callback may be invoked for many different class loaders and many different classes. Do not assume only a single thread invokes the transformer.

## 6. Return Rules of transform

The result from `transform` has clear meanings:

| Return value | Meaning |
| --- | --- |
| `null` | The transformer does not modify the class; the pipeline uses the current input bytecode |
| New `byte[]` | The returned bytecode becomes the input for the next transformer or the JVM |
| `IllegalClassFormatException` | Indicates that the class bytes are invalid for processing by the callback |

Do not return an empty byte array to indicate "no change". Use null for that case.

Do not directly modify the `classfileBuffer` passed in. If transformation is needed, create a separate result byte array and return it. The bytecode must be in valid class file format and satisfy JVM constraints.

## 7. Writing a Transformer That Filters Target Classes

A transformer typically processes only a predefined set of classes. For example:

~~~java
public final class OrderTransformer implements ClassFileTransformer {
    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if (!"com/example/Order".equals(className)) {
            return null;
        }

        // Helper trả bytecode mới nếu có thay đổi, null nếu không đổi.
        return transformOrderClass(classfileBuffer);
    }

    private byte[] transformOrderClass(byte[] original)
            throws IllegalClassFormatException {
        // Gọi bytecode library đã được agent đóng gói và kiểm thử.
        return null;
    }
}
~~~

The example only illustrates the filtering point and callback. In a real transformer, if the bytecode does not change, return null instead of returning an identical copy. This makes the pipeline clearer and avoids unnecessary work.

Filter classes using exact internal names. Avoid overly broad conditions such as every class starting with `com/` if the agent only needs to instrument certain packages.

## 8. Avoiding Self-Transformation of Agent Classes

An agent should exclude the agent's own packages and the bytecode libraries it uses. If a transformer attempts to transform its own classes while executing a callback, it can cause class loading loops, recursion, or initialization errors.

Useful principles:

- Exclude agent packages from the transformation scope.
- Avoid calling reflection or initializing unnecessary auxiliary classes inside the callback.
- Bundle and initialize the bytecode library before enabling the transformer if appropriate.
- Do not load configuration over the network inside the callback.
- Do not hold broad locks while calling the bytecode library.
- Do not use target classes for logging or message formatting if doing so could trigger recursive class loading.

The callback should perform short, deterministic, and predictable work.

## 9. Registering a Transformer with addTransformer

Basic registration:

~~~java
Instrumentation instrumentation = obtainInstrumentation();
ClassFileTransformer transformer = new OrderTransformer();

instrumentation.addTransformer(transformer);
~~~

The one-parameter overload has existed since Java 5. The transformer is registered in non-retransformation-capable mode. It can still be invoked when new classes are defined and in class instrumentation operations that the JVM allows for this group.

Keep a reference to the exact transformer instance so it can be removed later. Do not create a new instance when calling removeTransformer because the JVM manages transformers by the registered object.

In real agent code, `obtainInstrumentation` is the access point to the Instrumentation already passed by the JVM to premain/agentmain; it is not a built-in JDK method.

## 10. Registering a Transformer with Retransformation Capability

Since Java 6, there is an overload:

~~~java
instrumentation.addTransformer(transformer, true);
~~~

The true parameter requests registering the transformer in the retransformation-capable group. Before calling it, check:

~~~java
if (!instrumentation.isRetransformClassesSupported()) {
    throw new IllegalStateException(
            "Runtime does not support class retransformation");
}

instrumentation.addTransformer(transformer, true);
~~~

If the runtime does not support retransformation and the agent requests this capability, the API may throw `UnsupportedOperationException`. The manifest also needs to declare `Can-Retransform-Classes: true`.

Java 5 only has the `addTransformer(transformer)` overload; do not use the boolean overload or `retransformClasses` in code that must run on Java 5.

## 11. Retransformation-Capable and Retransformation-Incapable

Transformers are divided into two groups:

- Incapable: registered using the one-parameter overload or the boolean overload with false.
- Capable: registered using the boolean overload with true when the runtime supports it.

When a class is newly defined or redefined, matching transformers are invoked in a pipeline. During retransformation, the incapable group is not invoked again; the JVM reuses the result that this group produced in the previous definition/redefinition. The capable group is invoked again on the basis of the original bytecode corresponding to that definition/redefinition.

This distinction matters when removing a transformer. Removing a transformer from the list does not automatically revert bytecode that has already been applied. With an incapable transformer, its previous output may continue to be reused during retransformation; restoring the class may require the original bytecode source and redefining within JVM limits.

## 12. Transformer Order in the Pipeline

Java transformers are invoked by capability group:

1. Retransformation-incapable transformers.
2. Retransformation-capable transformers.

Within each group, invocation order follows registration order. The byte array returned by the previous transformer becomes the input for the next transformer. If a transformer returns null, the current input bytecode is passed forward unchanged.

This means a transformer cannot assume it always receives the pristine bytecode. A transformer registered later may receive output already transformed by an earlier transformer.

The design must clearly define interactions among multiple agents. Avoid depending on agent installation order not controlled by the application; if transformations conflict, testing on the exact agent/runtime combination is required.

## 13. removeTransformer Removes the Exact Instance

Remove a transformer using the exact object that was registered:

~~~java
boolean removed = instrumentation.removeTransformer(transformer);

if (!removed) {
    reportTransformerWasNotRegistered();
}
~~~

A result of true indicates the transformer was found and removed from the registration list; false indicates no matching instance was in the list at the time of the call.

Store the transformer reference in the lifecycle management component. Do not rely on class name or creating a new object of the same type to remove a registered transformer.

If the same object is registered multiple times, management becomes hard to track and may leave lingering registrations. The best practice is to register once, track registration state, and remove exactly once.

## 14. removeTransformer Does Not Immediately Stop In-Flight Callbacks

Removing a transformer affects subsequent definition/transformation passes. It does not guarantee that all ongoing class loading has finished at the time the method returns. The callback may still be invoked further due to a class loading operation that started earlier.

Therefore:

- The transformer must tolerate callbacks concurrent with the shutdown process.
- Do not release shared state immediately when remove returns if an in-flight callback might still access it.
- An atomic active/closed state can be used so new callbacks quickly skip work.
- Wait for in-flight callbacks to finish before closing dependent resources, if the lifecycle requires that guarantee.

Removing from the registry and completing shutdown are two separate concerns.

## 15. Removing a Transformer Does Not Revert Already Transformed Classes

`removeTransformer` does not automatically replace the bytecode of already loaded classes. Running classes continue executing the bytecode already defined by the JVM.

If reverting is needed, a separate strategy is required:

- Use retransformation if the runtime supports it and the transformer was registered with the appropriate capability.
- After removing a capable transformer, retransform the class so the pipeline runs without that transformer.
- With an incapable transformer, the applied output may be reused; redefining the class from the original bytecode may be necessary if permitted.
- Respect the schema restrictions of redefine/retransform and other agents in the pipeline.

Do not assume every transformation is reversible. Store or reconstruct the original bytecode when rollback is genuinely required, while safely managing class versions.

## 16. Retransform and Redefine Have Restrictions

Since Java 6, `retransformClasses` requires the runtime to support retransformation and the target class to be modifiable. The method may throw `UnsupportedOperationException` if the runtime does not support retransformation or `UnmodifiableClassException` if the target class cannot be modified.

Redefinition uses `redefineClasses` and `ClassDefinition`. The method may throw `UnsupportedOperationException` if the runtime does not support redefine, `ClassNotFoundException` if the class is not found, and `UnmodifiableClassException` if the class cannot be modified. This capability is also constrained by runtime capabilities and JVM rules on class structural changes.

Typically, hot updates cannot arbitrarily add/remove fields, change method signatures, superclasses, or interfaces. Design transformations within permitted schema boundaries and check `isModifiableClass` before operating.

Do not call retransform/redefine repeatedly as a workaround for callback errors. Fix the root cause and verify the bytecode first.

## 17. Java 9 Adds Module to the transform Callback

Since Java 9, `ClassFileTransformer` has a callback overload that additionally receives `Module`:

~~~java
public byte[] transform(
        Module module,
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException {
    return transform(
            loader, className, classBeingRedefined,
            protectionDomain, classfileBuffer);
}
~~~

Module helps the transformer know which module a class belongs to, useful when instrumenting applications using the Java Platform Module System.

The interface keeps the old callback for compatibility. If compiling on Java 5–8 is needed, only implement the five-parameter signature. If building with Java 9+, you can override the six-parameter overload to apply module-based policies; do not reference the `Module` type in source that must compile on Java 5.

## 18. Handling Exceptions in transform

The callback declares `IllegalClassFormatException`. This exception is used to signal that the transformer cannot process the class bytes due to invalid format.

According to the transformer contract:

- If a transformer throws an uncaught exception (including `IllegalClassFormatException` or `RuntimeException`), subsequent transformers are still invoked and the load/redefine/retransform operation continues, having the same effect as returning `null`.
- `IllegalClassFormatException` helps distinguish and facilitate logging or debugging malformed input class bytes, rather than aborting class loading or transformation.
- Returning null means no transformation, not an error.

Do not throw `RuntimeException` or `IllegalClassFormatException` expecting the JVM to abort class loading. If the input bytecode is malformed according to the conditions required by the transformer, you may throw `IllegalClassFormatException` with diagnostic information for debugging, rather than treating it as a mechanism to reject class loading.

## 19. Invalid Output Bytecode Can Cause Errors in the JVM

A transformer may return a byte array whose bytecode is still invalid. The JVM may reject the class during parsing or verification, leading to errors such as:

- `ClassFormatError`: invalid class file structure.
- `VerifyError`: bytecode fails the verifier.
- `LinkageError`: invalid or conflicting class/method/field linkage.
- Compatibility errors when changing class structure beyond redefine limits.

These errors can appear at the class definition step or when the JVM resolves/verifies later, not necessarily right at the line calling transform.

Validate the output using a bytecode library and test on the exact target JDK. Do not treat a transformer returning byte[] as proof that the class will be accepted by the JVM.

## 20. Callbacks Can Run Concurrently

The JVM can load multiple classes in parallel across different class loaders. Therefore, the same transformer instance can receive multiple callbacks concurrently.

Do not use unsynchronized mutable fields to store per-class state. If statistics are needed, use atomic counters or concurrent structures; if caching is needed, use keys with sufficient class loader/class identity and a memory-bounding policy.

Do not hold global locks inside transform. Callbacks can occur during class initialization; a lock may deadlock with another thread waiting on class initialization or a class loader lock.

Keep transformer configuration immutable after registration if possible. When disabling is needed, use a thread-safe state flag so running callbacks can skip work.

## 21. Avoiding Recursion and Side Effects in Callbacks

The transform callback sits on the class loading path. A seemingly ordinary action such as logging a message, calling reflection, or initializing a helper can cause the JVM to load additional classes while the transformer is running.

Some measures:

- Initialize transformer dependencies early.
- Exclude agent packages and bytecode libraries.
- Avoid network, file, or database I/O inside the callback.
- Avoid calling the target application from the transformer.
- Do not recursively call class retransform/redefine from the callback.
- Limit logging; prefer counters or safe diagnostic buffers.

If heavy work is needed, the callback should only collect minimal metadata and offload the work to another component after the class bytes have been properly processed.

## 22. Error Management and Lifecycle Cleanup

A transformer management component should hold Instrumentation, the transformer instance, and registration state:

~~~java
public final class TransformerRegistration {
    private final Instrumentation instrumentation;
    private final ClassFileTransformer transformer;
    private boolean registered;

    public TransformerRegistration(
            Instrumentation instrumentation,
            ClassFileTransformer transformer) {
        this.instrumentation = instrumentation;
        this.transformer = transformer;
    }

    public synchronized void register() {
        if (!registered) {
            instrumentation.addTransformer(transformer);
            registered = true;
        }
    }

    public synchronized void unregister() {
        if (registered) {
            instrumentation.removeTransformer(transformer);
            registered = false;
        }
    }
}
~~~

The example illustrates preventing duplicate registration/removal in a simple lifecycle. If the transformer can be invoked concurrently, the internal state of the transformer itself must still be thread-safe; synchronized on registration does not synchronize callbacks invoked by the JVM.

If using the retransformation-capable overload, check capability and register using the boolean overload in the register method. On shutdown, remove the transformer first, then wait for in-flight callbacks to finish before releasing dependent resources.

## 23. Monitoring Status and Diagnostics

A well-operated agent should record:

- Which transformers are registered and their capabilities.
- Number of callbacks invoked and number of classes actually transformed.
- Number of transforms skipped because they were out of scope.
- Number of format errors or bytecode errors.
- Callback processing time and cases exceeding thresholds.
- Number of register/remove calls and remove results.
- Retransform/redefine status when requested by the agent.

Do not log entire bytecode or sensitive data in the constant pool. Use filtered class names, error codes, agent version, and appropriate request/correlation IDs.

Metrics and logging must not turn the callback into a bottleneck. Avoid synchronous logging for every loaded class; prefer counters, sampling, and error-based logging.

## 24. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Creating a new instance when removing | Fails to remove the exact registered transformer | Keep the exact reference |
| Registering the same transformer multiple times | Duplicate callbacks and hard-to-manage lifecycle | Register once with state tracking |
| Assuming remove reverts bytecode | Already loaded classes keep the old bytecode | Use retransform/redefine per capability and limits |
| Using the boolean overload on Java 5 | Fails to compile on the older baseline | This overload exists since Java 6 |
| Not declaring manifest capabilities | Runtime does not grant required capability | Declare manifest properly and check API |
| Treating transform exceptions as aborting class load | JVM continues as if returning null | Do not rely on exceptions to block loading; use IllegalClassFormatException to signal/log input format errors |
| Returning unverified bytecode | ClassFormatError/VerifyError when loading | Validate output and test on target runtime |
| Modifying the input byte array directly | Corrupts pipeline data | Create a separate output byte array |
| Using dot-separated class names | Does not match internal name | Use slash notation |
| Assuming loader is always non-null | Misses bootstrap classes | Handle null loader |
| Sharing unsynchronized mutable state | Races under concurrent callbacks | Immutable state/atomic/concurrent structures |
| Logging or loading helpers in callback | Class loading recursion, deadlock | Pre-initialize, keep callback short |
| Assuming capable transformer always gets previous output | Duplicate bytecode application or wrong logic | Understand retransformation rules and baseline bytes |
| Closing resources right after remove | In-flight callbacks may still use them | Manage draining/waiting for callbacks to finish |
| Ignoring module when running Java 9+ | Inaccurate module-based policy | Override six-parameter callback if needed |

## 25. Practice Exercises

**Exercise 1 — Startup agent.** Create an agent JAR with Premain-Class and register a transformer that only records class names belonging to a test package. Verify the transformer is invoked when classes are loaded.

**Exercise 2 — Return null.** Write a transformer that only observes classes and always returns null. Verify classes load normally and the transformer does not alter bytecode.

**Exercise 3 — Bytecode transformation.** Use a current bytecode library to modify a simple method. Inspect the class after loading and verify the verifier accepts it.

**Exercise 4 — Registration and removal.** Register an instance, call remove using the exact reference, and check the boolean. Then try removing again and observe the result.

**Exercise 5 — In-flight callbacks.** Create a callback with a short controlled processing time, call remove concurrently, and verify a callback that already started can still complete after remove.

**Exercise 6 — Retransformation.** On a supporting JDK, declare Can-Retransform-Classes, register a capable transformer, call retransformClasses, and record callbacks. Compare with an incapable transformer.

**Exercise 7 — Format error.** Create a fixture of invalid class bytes and test IllegalClassFormatException. Distinguish it from normal exceptions and invalid output bytecode.

**Exercise 8 — Concurrency.** Load many classes from multiple class loaders in parallel. Use thread-safe counters and verify the transformer has no races or deadlocks.

**Exercise 9 — Java version boundary.** Compile the five-parameter implementation against a Java 5 baseline. For Java 9+ source, additionally override the callback with Module and apply module-based filtering.

**Exercise 10 — Rollback.** Transform a class using a capable transformer, remove the transformer, and retransform the class if the runtime supports it. Note the limitations when the transformer is incapable or the class is unmodifiable.

## 26. Key Takeaways

- `ClassFileTransformer` is the bytecode transformation callback; `Instrumentation.addTransformer` registers and `removeTransformer` removes the exact instance.
- Return null when not transforming; return a new byte array when transforming; do not modify the input buffer directly.
- Class names use internal form with slashes; the bootstrap loader may be null.
- Transformer callbacks can run concurrently; keep state thread-safe and avoid class loading recursion.
- removeTransformer only removes from future passes; in-flight callbacks may still be invoked and already loaded classes are not automatically reverted.
- Java 6 added the addTransformer overload with the retransformation flag and the retransform API; Java 5 only has the one-parameter overload.
- Retransformation-incapable transformers are not invoked again on retransform; their previous output is reused by the JVM.
- Capable transformers are invoked again on retransform; check manifest capability and isRetransformClassesSupported before using.
- Normal exceptions inside transform may be treated as no transformation; use IllegalClassFormatException to report invalid class bytes.
- Invalid output bytecode can lead to ClassFormatError, VerifyError, or LinkageError.
- Java 9 added the callback with Module; only use the six-parameter overload when the build target supports it.
- The `java.lang.instrument` API has existed since Java 5 and still applies in modern Java; dynamic agent loading must comply with the policy of the deployment runtime.
