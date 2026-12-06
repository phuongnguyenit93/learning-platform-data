# Transformer Return Values and Chained Execution Order

## 1. Where does a transformer sit in the class loading process?

`ClassFileTransformer` is the extension point of the Java Instrumentation API. An agent registers a transformer with `Instrumentation.addTransformer()` so the JVM invokes the `transform()` method when a class is loaded, redefined, or retransformed according to runtime capabilities.

A transformer receives bytecode as class-file bytes before the JVM verifies and applies the class definition. It can:

- Return `null` to keep the current input bytecode unchanged.
- Return a new `byte[]` array containing the transformed class file.
- Throw an exception to report a processing error; per the API contract, the effect on the pipeline is the same as no transformation.

When there are multiple transformers, the JVM chains the transformations together. The byte array returned by the preceding transformer becomes the input for the next transformer. Therefore, return values and invocation order determine the exact final bytecode the JVM receives.

This lesson belongs to the **Java agent** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on return value semantics, how transformers collaborate, the order of the four transformer groups, differences between class load/redefine/retransform, exception handling, registering and removing transformers, as well as pipeline testing. ClassFileTransformer and Instrumentation have existed since Java 5; retransformation was added in Java 6; the overload with Module information appeared in Java 9. Version boundaries are explicitly noted so code stays compatible with the target runtime.

## 2. The transform signature and parameter meanings

The original signature from Java 5:

~~~java
byte[] transform(
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer
) throws IllegalClassFormatException;
~~~

Parameters:

| Parameter | Meaning |
|---|---|
| `loader` | Defining class loader; may be null if the bootstrap loader defines the class |
| `className` | Class name in internal form, e.g., `com/acme/OrderService` |
| `classBeingRedefined` | null when defining the class for the first time; contains a Class object when redefining or retransforming |
| `protectionDomain` | ProtectionDomain of the class being defined or replaced |
| `classfileBuffer` | Byte array containing the input class file; the transformer must not modify this array |

Class names use forward slashes instead of dots. Do not convert the name yourself before passing it to a bytecode library if that library expects the internal name.

`loader == null` does not mean the class has no defining loader; it usually indicates the bootstrap loader. Classes defined by an application server or plugin loader may have their own loaders even with the same binary name.

## 3. Three outcomes of transform

The return value contract has three cases to distinguish:

| Outcome | Meaning | How does the pipeline proceed? |
|---|---|---|
| `null` | Transformer did not transform the class | Next transformer receives the current bytecode |
| New valid byte array | Transformer replaced the class file | Next transformer receives the new array |
| Exception | Transformer did not provide a transformation result | JVM treats it as no transformation and still calls the next transformer |

If a transformer returns null, it does not mean the entire pipeline is skipped. It only means the current transformer did not modify the bytecode it received.

If transformer A returns bytecode A' and transformer B returns null, result A' continues to be used. If B returns B', transformer C receives B'.

Do not use an empty array to represent "no change". An empty array is an invalid class file and can cause the JVM to throw ClassFormatError.

## 4. Why must classfileBuffer not be modified directly?

The API requires transformers not to modify the input `classfileBuffer` array. When transformation is needed, create a new array containing the output class file.

Reasons:

- The input may be the result of a previously executed transformer.
- Other transformers need to receive the exact bytecode passed along the pipeline.
- Some invocations may reuse the input data for retransformation.
- In-place modification makes it difficult to identify which transformer changed the bytes and causes call-order-dependent bugs.

Processing pattern:

~~~java
public byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain domain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException {

    if (!shouldTransform(className, loader)) {
        return null;
    }

    byte[] transformed = bytecodeEditor.transform(classfileBuffer);

    if (transformed == null) {
        return null;
    }

    return transformed;
}
~~~

In the example, `bytecodeEditor` represents an adapter to a vetted bytecode library. The adapter must read the input without modifying it and return a new array containing a valid class file. Do not treat the example snippet as a built-in JDK library.

If the bytecode library has an API that modifies a byte array directly, pass a copy into the library and only return the new result after transformation completes.

## 5. Example of a filter-only, non-transforming transformer

A transformer is not required to modify every class it receives:

~~~java
import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class ApplicationClassFilter
        implements ClassFileTransformer {

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain domain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if (className == null) {
            return null;
        }

        if (!className.startsWith("com/acme/")) {
            return null;
        }

        // Lớp thuộc phạm vi quan sát, nhưng chưa cần sửa bytecode.
        return null;
    }
}
~~~

This example returns null for all classes. It can be a first step when an agent only wants to count or record class loading metadata. If recording metadata, keep the transform callback lightweight and avoid initializing heavy logging frameworks directly inside the class loading path.

Package filters must account for the class loader. Two classes with the same name but defined by two different loaders have two different class identities.

## 6. How transformers chain results

Suppose there are three transformers A, B, and C:

~~~text
Class file đầu vào
        |
        v
Transformer A
        |
        | trả bytes A'
        v
Transformer B
        |
        | trả null
        v
Transformer C
        |
        | trả bytes C'
        v
JVM nhận bytes C'
        |
        v
Verify và áp dụng định nghĩa lớp
~~~

B receives bytes A' because A transformed the bytes. B returns null so bytes A' continue to C. C returns C' so the JVM uses C' as the output class file of the pipeline.

If A returns null, B receives the initial class file. If B throws an exception, the effect is equivalent to B returning null; the next transformer is still called.

A transformer should not assume the input is always the original bytecode from the compiler. It may have been transformed earlier by another agent. Parse the actual input class file and only modify structures owned by the transformer.

## 7. Order of the four transformer groups

Java Instrumentation specifies the application order of transformer groups as follows:

| Order | Group |
|---:|---|
| 1 | Retransformation-incapable Java transformers |
| 2 | Retransformation-incapable native transformers |
| 3 | Retransformation-capable Java transformers |
| 4 | Retransformation-capable native transformers |

Within each group, transformers are called in registration order. Native transformers are provided via JVMTI's `ClassFileLoadHook` event.

This order matters when a Java agent collaborates with profilers, debuggers, or native tools. Do not assume all transformers in a process are invoked in a single list solely based on when each agent launched.

If multiple Java agents register transformers within the same group, registration order determines the transformation chain in that group. The output bytecode of the previous invocation is the input of the next invocation.

## 8. How incapable and capable transformers differ

There are two kinds of transformers based on the `canRetransform` parameter at registration:

- **Retransformation-incapable:** registered with `addTransformer(transformer)` or `addTransformer(transformer, false)`.
- **Retransformation-capable:** registered with `addTransformer(transformer, true)` when supported by the JVM.

An incapable transformer is still invoked when the class is first defined and when the class is redefined. During a retransform, the JVM does not call the incapable transformer again; the JVM automatically reapplies the previous transformation result of this transformer.

A capable transformer is called again in every retransform. Thus, the agent can recompute the transformation from the input provided by the JVM during the retransform.

Retransform capability was added in Java 6. Java 5 only has the `addTransformer(ClassFileTransformer)` overload, and transformers registered that way are incapable.

## 9. Processing order on initial class definition

When a class is loaded for the first time, the JVM invokes the transformer groups in the specified order. Within each group, registration order is preserved.

Suppose we have:

- Java transformer A registered as incapable.
- Java transformer B registered as incapable.
- Java transformer C registered as capable.
- Native transformer N in the incapable group.
- Native transformer M in the capable group.

The pipeline has group order:

~~~text
A -> B -> N -> C -> M -> JVM
~~~

In this example, if both A and B modify the class file, N receives B's output. C receives N's output. M receives C's output. The JVM verifies and applies the final bytes.

This is group ordering; the position of Java/native transformers depends on capability, not solely on registration time.

## 10. Order during retransformation

During retransformation:

1. The JVM starts from the original class file bytes or the bytes from the most recent redefine.
2. Previous results of incapable transformers are automatically reapplied, without re-invoking their transform method.
3. Capable transformers are called again according to group order and registration order.
4. The JVM applies the resulting class file after the pipeline completes.

Overview diagram:

~~~text
Original / last redefined bytes
             |
             v
Reapply previous incapable transformations
             |
             v
Call capable transformer A
             |
             v
Call capable transformer B
             |
             v
Call capable native transformers
             |
             v
Verify and install new class definition
~~~

Because incapable transformers are not called again, external side effects such as counting transformations inside the callback will not increment for them on each retransform. Do not use the callback count of an incapable transformer as a counter of total times a class was retransformed.

## 11. How transform input differs between load, redefine, and retransform

The input to the first transformer depends on the operation:

| Operation | Initial input bytecode |
|---|---|
| Class load | Bytes passed to ClassLoader.defineClass or native equivalent |
| Class redefine | Bytes in ClassDefinition passed to Instrumentation.redefineClasses |
| Class retransform | Bytes of the initial definition or most recent redefine, after the JVM automatically reapplies incapable transformations |

During retransformation, constant pool layout or some attributes may differ from the original class file. Transformers should not rely on fixed constant pool indices, fixed byte offsets, or preserved method ordering.

Identify methods by name and descriptor, parse class file structures using an appropriate library, and verify output according to redefine/retransform semantics.

## 12. Returning null at each stage

Returning null always means the current transformer does not supply a new transformation. However, the retained bytecode may differ depending on position in the pipeline:

- If the first transformer returns null, the original input continues to the next transformer.
- If a middle transformer returns null, the previous transformer's result continues to the next transformer.
- If the last transformer returns null, the previous transformer's result is passed to the JVM.
- If all transformers return null, the JVM uses the original input class file or the incapable results reapplied by the JVM during retransform.

Do not interpret null as "erasing previous transformations". A transformer does not have the authority to erase earlier results simply by returning null.

If instrumentation needs to be reverted, a transformer must actively produce an output class file corresponding to the desired state and must comply with redefine/retransform limits.

## 13. What impact do exceptions in transform have?

Per the ClassFileTransformer contract, if a transformer throws an uncaught exception, subsequent transformers are still called and the JVM still attempts to load, redefine, or retransform the class. The effect of an exception is the same as the transformer returning null.

This has two consequences:

- An exception is not a mechanism to reject class loading.
- A bug in an agent can cause a class to be loaded with bytecode that was not transformed by that agent.

If the input is not a valid class file, `IllegalClassFormatException` may be thrown to aid logging and debugging. However, this exception also has pass-through behavior; it does not guarantee the JVM will reject the class.

An agent needs to record transform errors itself via lightweight logging/metrics and decide operational policy. If the agent is an observability tool, skipping the transformation may be a controlled degradation choice. If instrumentation enforces a mandatory policy, a fail-fast mechanism outside the transform callback or another control architecture is needed; do not rely on exceptions to block classes.

## 14. Do not use return null to report serious errors

A common mistake is catching all exceptions and returning null without recording them:

~~~java
try {
    return bytecodeEditor.transform(classfileBuffer);
} catch (Exception ignored) {
    return null;
}
~~~

This approach makes transformation errors vanish from logs while the JVM still loads the class without expected changes. The application may keep running with missing instrumentation behavior and be hard to diagnose.

An observable handling approach:

~~~java
try {
    return bytecodeEditor.transform(classfileBuffer);
} catch (IllegalClassFormatException e) {
    recordTransformFailure(className, "invalid input format");
    throw e;
} catch (RuntimeException e) {
    recordTransformFailure(className, "transform implementation failed");
    throw e;
}
~~~

The example illustrates how to categorize errors; `recordTransformFailure` must be lightweight, throw no exceptions, and not trigger recursive class loading. If an error is uncaught, the JVM still continues the pipeline as if no transformation occurred. Therefore, logs/metrics must clearly show which class was skipped.

Do not catch Throwable and swallow all errors. Serious errors such as OutOfMemoryError should not be turned into a silent instrumentation skip.

## 15. Returned byte array must be a valid class file

The JVM verifies bytes after transformers finish. The transformer is responsible for returning a well-formed class file matching the runtime's class file version.

Errors that can arise:

- ClassFormatError if the class file structure is malformed.
- VerifyError if bytecode or stack maps are invalid.
- LinkageError if references or class loader constraints are invalid.
- NoSuchMethodError/NoSuchFieldError if bytecode references non-existent members.

Do not use arbitrary byte arrays or incomplete data as a return value. If the bytecode library throws an error or returns null, clearly distinguish whether an adapter's null means "no change" or "failed to produce output"; do not conflate the two states.

Verify output in tests by loading the class on the target JVM and invoking the transformed methods. Merely being able to parse the class file does not mean the bytecode passed the verifier.

## 16. Return values must comply with redefine semantics

A class may be transformed on initial load and later redefined/retransformed. Subsequent results must be a valid class file under rules for replacing the current definition.

Transformers should avoid:

- Adding fields or methods on the first pass and then producing output with a different schema later.
- Inserting duplicate hooks when transform is called again.
- Depending on constant pool indices from the first pass.
- Assuming retransformation bytes are always identical to compiler-generated bytes.
- Handling only class load without handling the case where classBeingRedefined is non-null.

If an agent does not support redefine/retransform, design and register the transformer with the appropriate capability. If supported, test initial load, redefine, and multiple retransforms on the same class.

## 17. Example of registering an incapable transformer

Java 5 pattern:

~~~java
Instrumentation instrumentation = obtainInstrumentation();

ClassFileTransformer transformer =
    new ApplicationClassFilter();

instrumentation.addTransformer(transformer);
~~~

The single-parameter overload has existed since Java 5 and registers an incapable transformer. It is still called on class load or redefine, but the JVM automatically reapplies its previous result during retransformation.

Do not assume calling single-parameter addTransformer will cause the transformer to re-run on every retransform. If re-processing on each retransform is needed, a runtime supporting Java 6+ is required and a capable transformer must be registered.

## 18. Example of registering a capable transformer on Java 6+

On Java 6+, an agent can request retransformation capability:

~~~java
if (!instrumentation.isRetransformClassesSupported()) {
    throw new IllegalStateException(
        "JVM không hỗ trợ retransformation"
    );
}

instrumentation.addTransformer(transformer, true);
~~~

The agent manifest must declare:

~~~text
Can-Retransform-Classes: true
~~~

If the JVM does not support retransformation while the agent requests this capability, addTransformer may throw UnsupportedOperationException. Check capability before registering and only enable the manifest flag when the agent actually needs it.

A capable transformer is called again in each retransformation. Registering as capable does not automatically retransform already-loaded classes; the agent must request that operation using the Instrumentation API when appropriate.

## 19. removeTransformer and in-flight callbacks

`Instrumentation.removeTransformer()` removes a transformer from the registration list and returns a boolean indicating whether the instance to remove was found. If the same instance was added multiple times, the API removes the most recently added instance.

Because class loading happens across multiple threads, a transformer can still receive callbacks after removeTransformer returns. A callback may have already started or already obtained a snapshot of the transformer list before the removal completed.

Therefore:

- Do not release state that callbacks are using immediately after removeTransformer.
- Use lifecycle state so new callbacks can quickly skip processing.
- Wait for in-flight callbacks to finish if shared resources need cleanup.
- Do not add the same instance multiple times; the API allows it, but it easily causes confusion.
- Keep a reference to the exact instance so the transformer can be removed.

removeTransformer does not revert bytecode of already-transformed classes. It only prevents future invocations after the removal takes effect; already-instrumented classes retain their current definitions until an appropriate replacement mechanism or JVM restart occurs.

## 20. Thread safety and reentrancy of a transformer

The JVM can invoke a transformer concurrently from multiple class loading threads. A transformer using counters, caches, or a mutable bytecode editor must ensure thread safety.

Avoid:

- Using a shared mutable parser without synchronization.
- Holding a global lock while parsing/transforming class files.
- Invoking reflection or Class.forName on the class being transformed.
- Initializing logging frameworks or dependency injection inside the callback.
- Calling application code that can trigger recursive class loading.
- Storing class loaders in a static map indefinitely.

Keep callbacks short, low-allocation, and free of synchronous I/O. If metadata needs to be recorded, use thread-safe structures and bound cache size.

Reentrancy guards can be useful, but do not use a global flag that causes callbacks on other threads to be mistakenly skipped. If using a ThreadLocal guard, always clean it up in finally.

## 21. Java 9: Module-aware transform overload

Since Java 9, ClassFileTransformer has an overload receiving the `Module` object of the class being transformed. This helps an agent understand which module contains the target class and handle module access policies more accurately.

Module information is useful when:

- Instrumenting classes belonging to a named module.
- The agent needs to check module readability.
- The agent's helper classes reside in a different module.
- Coordinating with `Instrumentation.redefineModule()` to narrowly open packages.

Module-aware signature:

~~~java
byte[] transform(
    Module module,
    ClassLoader loader,
    String className,
    Class<?> classBeingRedefined,
    ProtectionDomain protectionDomain,
    byte[] classfileBuffer
) throws IllegalClassFormatException;
~~~

This API does not exist in Java 5 or Java 8. If the agent supports multiple runtimes, keep implementations version-compatible or build for the appropriate release; do not reference Module in bytecode that must run on Java 8.

## 22. Debugging the pipeline with metadata, without dumping secrets

When multiple transformers collaborate, logs should help answer:

- Which transformer was called?
- Which class name and class loader?
- Was the call for load, redefine, or retransform?
- Did the transformer return null, return new bytes, or encounter an exception?
- How long did the transformation take?
- How did input/output size change?
- Which JDK/provider and agent version are running?

Do not dump entire bytecode or constant pools into production logs without justification and data controls. Class files can contain package names, methods, string literals, or internal application information.

Use sampling or bounded debug modes. Metrics for transform duration, failure count, transformed class count, and skipped count are usually sufficient for day-to-day monitoring.

## 23. Testing return values and processing order

Have independent tests for each scenario:

| Scenario | Expected result |
|---|---|
| Transformer returns null | Current input continues to the next transformer |
| Transformer returns new bytes | Next transformer receives the exact new bytes |
| Transformer A returns bytes, B returns null | Output A continues to be retained |
| Transformer throws exception | Next transformer is still called; class is still attempted to load |
| Transformer returns empty array | Test detects invalid class file |
| Two transformers in same group | Invoked in registration order |
| Java and native transformers | Follow the four-group order |
| Retransform with incapable transformer | Incapable is not called again; previous result is used |
| Retransform with capable transformer | Capable transformer is called again |
| Remove during concurrent class loading | Accepts in-flight callbacks; does not release state prematurely |
| Same class name, different loader | Does not mix metadata or caches |
| Module-aware transform | Module and loader are properly recognized on Java 9+ |
| Transformed bytes are invalid | JVM rejects during verify/define with the corresponding error |

Order tests should use stub transformers that record call names and byte markers into the output to verify the chain. It is not necessary to instrument real business classes for every unit test.

## 24. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Returning null intending to reject a class | JVM still proceeds to attempt loading the class | Use another policy mechanism; exceptions do not block the pipeline |
| Returning an empty byte array to mean unchanged | ClassFormatError | Return null |
| Modifying classfileBuffer | Violates the contract and corrupts the pipeline | Create a new output byte array |
| Assuming subsequent transformers always receive original bytes | Breaks compatibility with prior agents | Process the current bytecode passed by the pipeline |
| Assuming order is based solely on registration time | Wrong when native and capable groups exist | Apply the four-group order |
| Assuming incapable re-runs on retransform | Wrong callback counts and state | Understand previous results are reapplied by the JVM |
| Catching exception and returning null without logging | Silent loss of instrumentation | Record lightweight error metrics/logs |
| Assuming IllegalClassFormatException rejects a class | Class is still attempted to be processed with current bytes | Use exceptions for format diagnostics |
| Depending on fixed constant pool indices | Breaks on retransform/redefine | Parse the class file structurally |
| Removing transformer and releasing state immediately | Running callbacks may access closed state | Manage lifecycle and in-flight calls |
| Using a mutable non-thread-safe transformer | Races and nondeterministic output | Narrow synchronization or immutable state |
| Not testing output on the JVM | Verifier/linkage errors surface in production | Test load, verify, and execution on target JDK |

## 25. Self-check exercises

### Exercise 1 — Return null

If a transformer returns null, what data does the next transformer receive?

**Answer:** Receives the current bytecode prior to that transformer; if a previous transformer transformed it, the input is the previous transformer's result.

### Exercise 2 — Return bytes

When a transformer returns a new byte array, does the JVM immediately use that array to define the class?

**Answer:** Not yet. That array is passed to the next transformer; the JVM only uses the final pipeline result after all transformers finish.

### Exercise 3 — Exception

If transform throws IllegalClassFormatException, does the JVM definitely reject the class?

**Answer:** No. An exception has an effect equivalent to returning null; the pipeline continues and the JVM still attempts to process the class.

### Exercise 4 — Order

What is the order of the four transformer groups?

**Answer:** Retransformation-incapable Java, retransformation-incapable native, retransformation-capable Java, retransformation-capable native. Within each group, registration order is preserved.

### Exercise 5 — Retransformation

Is an incapable transformer called again during each retransform?

**Answer:** No. The JVM automatically reapplies the incapable transformer's previous transformation result.

### Exercise 6 — Java version

From which version does the addTransformer(transformer, true) overload exist?

**Answer:** Java 6. Java 5 only has the single-parameter overload and that transformer is incapable.

### Exercise 7 — removeTransformer

Once removeTransformer returns, is it guaranteed that no callbacks are still running?

**Answer:** No. Because class loading is multi-threaded, callbacks that already started or were scheduled may still occur after removal.

### Exercise 8 — Input buffer

May a transformer modify classfileBuffer directly?

**Answer:** No. The API requires keeping the input buffer intact; create a new byte array for transformed output.

## 26. Takeaways for modern Java

**The return value of transform controls which bytecode is passed to the next transformer.** Return null to keep the current input unchanged; return a new byte array to replace the input; exceptions also have pass-through behavior and are not a way to reject class loading.

The JVM calls transformers in four groups: incapable Java, incapable native, capable Java, and capable native; within each group registration order is preserved. During retransformation, incapable transformers are not called again and their previous results are reapplied by the JVM; capable transformers are called again.

Do not modify classfileBuffer, do not return empty arrays, do not assume bytecode is the original, and do not ignore class loaders. Manage multi-threaded callbacks, removeTransformer races, exception diagnostics, and redefine semantics. Test the pipeline on the exact target JDK/provider before deployment.

ClassFileTransformer has existed since Java 5, retransformation capability since Java 6, and the Module-accepting overload since Java 9. Choose APIs according to the target runtime and keep transformers simple, deterministic, and observable.

## 27. API Reference Documentation

- [ClassFileTransformer — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
- [Instrumentation — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [ClassFileTransformer — Java SE 8](https://docs.oracle.com/javase/8/docs/api/java/lang/instrument/ClassFileTransformer.html)
- [ClassFileTransformer — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)