# ClassDefinition and redefineClasses Where Supported

## 1. Replacing the Bytecode of a Loaded Class

Once the JVM has loaded and defined a class, recompiling the class file on disk does not automatically change the definition running in memory. Java Instrumentation provides the **class redefinition** mechanism so an agent can ask the JVM to replace the definition of a loaded class with new bytecode.

Two central APIs:

- **ClassDefinition** binds an existing Class object with the byte array of the new class file.
- **Instrumentation.redefineClasses(...)** asks the JVM to install the new definition for one or more classes.

This is a standard API since Java 5 and still exists in modern JDKs. Redefinition capability is optional: the agent must declare the capability in its manifest and the JVM must support it. Applications need to check capability before executing.

Class redefinition is useful for debugging tools, controlled hot-fixes, instrumentation, and developer tools. It does not replace normal application deployment workflows: bytecode replacement has restrictions on class structure, does not migrate object state, and does not switch in-flight calls to the new bytecode mid-execution.

After this lesson, you will be able to:

- Explain the roles of ClassDefinition and Instrumentation.
- Declare Can-Redefine-Classes in the agent manifest.
- Check JVM capability before calling redefinition.
- Prepare new bytecode matching the loaded class.
- Perform redefinition for a single class or a group of related classes.
- Understand restrictions on structural changes, object state, and active stack frames.
- Distinguish redefinition from class loading and retransformation.

## 2. Place of ClassDefinition in Java Instrumentation

An agent receives the Instrumentation object when the JVM launches the agent via premain. From this object, the agent can register transformers, query loaded classes, and request redefinition if the capability is enabled.

ClassDefinition is a simple parameter object. It does not read files, compile source, or modify classes itself. The agent must provide:

1. The exact Class object currently managed by the JVM.
2. Valid new bytecode for that same class.

```text
Agent JAR
   |
   | Premain-Class
   | Can-Redefine-Classes: true
   v
JVM gọi premain(String, Instrumentation)
   |
   v
Instrumentation
   |
   +--> isRedefineClassesSupported()
   |
   +--> ClassDefinition(targetClass, newClassBytes)
                 |
                 v
       redefineClasses(definition)
                 |
                 v
       JVM kiểm tra và cài class definition mới
```

Redefinition does not create a new class with a different identity. The JVM replaces the definition of the specified class; existing objects remain instances of that same class.

## 3. What Does ClassDefinition Contain?

Standard constructor:

```java
ClassDefinition definition =
        new ClassDefinition(targetClass, replacementClassBytes);
```

Two components:

| Component | Meaning |
| --- | --- |
| targetClass | The loaded Class object whose definition needs to be replaced |
| replacementClassBytes | Byte array containing the new class file |

Accessors:

- getDefinitionClass() returns the target class.
- getDefinitionClassFile() returns the supplied class file byte array.

The constructor does not copy the byte array. ClassDefinition holds a reference to the array passed by the caller. Therefore, the agent should not modify that byte array while or after using it as the source for a redefinition. If the data is reused or shared, make a separate copy.

ClassDefinition has existed since Java 5. It only encapsulates the class/bytecode pair; format checking, structural compatibility, and installation are performed by the JVM when redefineClasses is called.

## 4. Conditions for the JVM to Allow Redefinition

Not every JVM supports redefinition. This capability depends on two conditions:

1. The agent JAR declares Can-Redefine-Classes: true in the main manifest.
2. The running JVM/provider supports that capability.

The agent checks with:

```java
if (!instrumentation.isRedefineClassesSupported()) {
    throw new UnsupportedOperationException(
            "This JVM does not support class redefinition");
}
```

If the manifest does not declare the capability, the default is considered false. Only call redefineClasses after checking support; otherwise, the JVM may throw UnsupportedOperationException.

isRedefineClassesSupported() has existed since Java 5. This is a general JVM capability check. On newer JDKs, isModifiableClass(Class<?>) also indicates whether a specific class can be modified; that API was added in Java 6 and does not exist in Java 5.

Do not infer redefinition capability merely from code compiling successfully. An API existing in the JDK does not mean every runtime or every agent manifest enables the corresponding capability.

## 5. Agent Manifest

An agent running from JVM startup must declare Premain-Class. To request redefinition, the manifest adds Can-Redefine-Classes:

```text
Manifest-Version: 1.0
Premain-Class: com.example.agent.RedefinitionAgent
Can-Redefine-Classes: true
```

Meaning:

- Premain-Class indicates the class containing the premain method.
- Can-Redefine-Classes: true asks the JVM to grant redefinition capability to the agent if the JVM supports it.

The class name is a binary name, without the .class suffix. The manifest entries must reside in the main attributes section of META-INF/MANIFEST.MF.

The example above uses a startup agent via -javaagent. The mechanism to attach an agent after the JVM is already running is a different capability, depending on implementation and Java version; it is not necessary for understanding the foundational Java 5 redefinition API.

## 6. Receiving Instrumentation in premain

The agent receives Instrumentation via the premain(String, Instrumentation) signature:

```java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class RedefinitionAgent {
    private static volatile Instrumentation instrumentation;

    public static void premain(
            String agentArgs,
            Instrumentation inst) {
        instrumentation = inst;
    }

    public static Instrumentation getInstrumentation() {
        return instrumentation;
    }
}
```

The JVM invokes premain before invoking the application's main when the agent is loaded with -javaagent. The agent should retain a reference to Instrumentation if it needs to use it after the startup phase.

The field is declared volatile so threads read the reference published by the agent. In large systems, provide a controlled internal API instead of allowing every component to access the instrumentation object directly.

If the agent fails to initialize or premain throws an unhandled exception, the JVM may abort launching the application. Therefore, only perform necessary checks at startup; bytecode replacement operations should be coordinated through an administrative flow with authentication and logging.

## 7. New Bytecode Must Belong to the Exact Class

The bytecode passed into ClassDefinition must describe the same class that targetClass represents:

- The binary name in the class file must match the target class name.
- The class file version must be supported by the current JVM.
- The class must be compatible with redefinition restrictions.
- Type and method references must be linkable in the application's class loader environment.

Class identity in the JVM consists of the binary name and the defining class loader. Two classes with the same name defined by two different class loaders are two different classes. Therefore, you cannot take bytecode of a same-named class from another loader and assume it works for the target class.

For nested classes or tightly coupled classes, all related changes must be verified. If multiple classes must be updated synchronously, multiple ClassDefinition instances can be passed in the same redefineClasses call, provided all satisfy JVM conditions.

## 8. Example: Reading Replacement Bytecode from the Agent JAR

An implementation can package replacement class files under a separate resource path in the agent JAR. The resource path is distinct from the binary name inside the class file; the bytecode must still declare the exact target class name.

Example helper to read an entire resource on Java 5:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

private static byte[] readAll(InputStream input)
        throws IOException {
    ByteArrayOutputStream output =
            new ByteArrayOutputStream();
    byte[] buffer = new byte[4096];
    int count;

    try {
        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
        }
        return output.toByteArray();
    } finally {
        input.close();
    }
}
```

Suppose the agent JAR contains the resource:

```text
replacements/com/example/service/PricePolicy.class
```

This resource is produced from the new version of the class com.example.service.PricePolicy. Do not place replacement classes in the original package/path if doing so causes the class loader to mistakenly load it as an independent class before the agent performs redefinition.

Reading the resource requires checking that the stream is non-null. The agent should also verify the artifact origin, build version, and checksum before using bytecode in production.

Place the readAll helper in the agent class (for example RedefinitionAgent). The code snippet above is a method of that class, not a standalone package-level method declaration.

## 9. Performing redefineClasses for a Single Class

The example below assumes:

- PricePolicy.class has already been loaded by the application.
- The replacement resource is packaged inside the agent JAR.
- The JVM has granted redefinition capability to the agent.

```java
import java.io.InputStream;
import java.lang.instrument.ClassDefinition;
import java.lang.instrument.Instrumentation;

public static void redefinePricePolicy(
        Instrumentation instrumentation)
        throws Exception {

    if (instrumentation == null) {
        throw new IllegalStateException(
                "Instrumentation is not available");
    }

    if (!instrumentation.isRedefineClassesSupported()) {
        throw new UnsupportedOperationException(
                "Class redefinition is not supported");
    }

    Class<?> target =
            com.example.service.PricePolicy.class;

    InputStream stream = RedefinitionAgent.class
            .getResourceAsStream(
                    "/replacements/com/example/service/PricePolicy.class");

    if (stream == null) {
        throw new IllegalStateException(
                "Replacement class resource is missing");
    }

    byte[] replacementBytes = readAll(stream);
    ClassDefinition definition =
            new ClassDefinition(target, replacementBytes);

    instrumentation.redefineClasses(definition);
}
```

The snippet illustrates the order of checks and API calls. In a real implementation, handle ClassNotFoundException, UnmodifiableClassException, class format errors, and linkage errors individually; also record the target class, artifact version, and operation outcome.

Do not call redefinition concurrently from multiple management threads without a coordination mechanism. Two competing bytecode replacement requests can create an unpredictable deployment order.

## 10. What Changes Are Allowed?

Standard class redefinition is designed primarily to replace method implementations. The following structural changes are not supported:

- Adding, removing, or renaming fields.
- Adding, removing, or renaming methods.
- Changing method signatures.
- Changing class inheritance relationships.

Changes to method bodies, the constant pool, and certain class-file attributes may be accepted if they satisfy JVM TI rules and do not violate runtime-specific restrictions.

Conceptually valid example:

```java
// Bản cũ
public int calculate(int amount) {
    return amount * 2;
}

// Bản mới: giữ nguyên tên và signature
public int calculate(int amount) {
    return amount * 3;
}
```

Example unsuitable for standard redefinition:

```java
// Thêm field mới
private int discountRate;

// Thêm method mới
public void resetDiscount() {
    discountRate = 0;
}
```

This is an important limitation: redefinition is not an object schema upgrade mechanism. If adding state, changing constructors, altering hierarchy, or changing public contracts is needed, deploy a new application version through an appropriate deployment workflow.

## 11. What Happens to Existing Objects?

After a class is redefined:

- Previously created instances remain instances of the same class.
- Existing field state of objects is preserved.
- The JVM does not re-run static initializers or instance initializers merely due to redefinition.
- Current static field values are preserved.
- New method invocations use the new implementation after redefinition completes.

Because new fields cannot be added, an agent cannot use redefinition to attach a new state region to every existing object. Method changes must work with the field structure and state that existing objects already have.

This is also why live-data compatibility testing is needed. A new method body may run on objects created by old code, so invariants and state semantics must remain compatible.

## 12. Active Stack Frames

If a method is currently running at the time of redefinition, the existing stack frame continues executing the old bytecode. New calls to that method will use the new bytecode.

Example:

```text
Thread A: đang ở giữa calculate() theo bytecode cũ
                       |
                       | redefineClasses()
                       v
JVM cài method body mới
                       |
Thread A: frame hiện tại tiếp tục bytecode cũ
Thread B: lời gọi calculate() mới dùng bytecode mới
```

Therefore, for a period of time, the same method may be executing in old frames while being newly invoked with the new implementation. Do not assume a redefinition operation immediately switches all running requests to the new logic.

If a method change affects invariants, synchronization protocols, or shared data formats, design so that both in-flight calls and new calls are safe during the transition period.

## 13. Multiple Related Classes in a Single Redefinition

redefineClasses accepts a ClassDefinition[] array. The API allows replacing a set of classes in the same operation, useful when class A and class B must be updated synchronously to link with each other. The array form below is directly compatible with the Java 5 API signature; it also works with the varargs signature in modern JDKs.

Example:

```java
ClassDefinition first =
        new ClassDefinition(
                OrderPolicy.class,
                orderPolicyBytes);

ClassDefinition second =
        new ClassDefinition(
                TaxPolicy.class,
                taxPolicyBytes);

instrumentation.redefineClasses(
        new ClassDefinition[] { first, second });
```

If the operation throws an exception, the JVM does not install part of the class set and leave the rest in the new state. By the API contract, no class in that call is redefined when the operation fails.

Even so, do not treat this as a system-wide business transaction. It does not roll back external side effects, does not migrate data, does not synchronize in-flight requests, and does not guarantee the application will not observe transitional states between method invocations. Keep the class set small, validate bytecode beforehand, and coordinate the operation at an appropriate time.

## 14. Distinguishing Redefinition, Retransformation, and Class Loading

The three mechanisms have different goals:

| Mechanism | Input Data | Purpose |
| --- | --- | --- |
| Class loading | Bytecode when the class is not yet defined in the loader | JVM creates the class definition for the first time |
| Redefinition | ClassDefinition containing a loaded class and new bytecode | Replaces the class definition with bytecode supplied by the agent |
| Retransformation | List of loaded classes; JVM re-runs the transformer pipeline | Reapplies transformers according to retransformation rules |

Redefinition is suitable when the agent already has a new class file and wants to specify the target class and that bytecode directly.

Retransformation was added in Java 6. It uses retransformClasses() and the Can-Retransform-Classes capability; it does not exist in Java 5. For transforming bytecode via a transformer pipeline on modern JDKs, choose retransformation when those are the desired semantics rather than using redefinition as a general substitute.

## 15. Role of ClassFileTransformer During Redefinition

ClassFileTransformer can be registered to transform class bytes. In the redefinition flow, registered transformers are invoked by the JVM before applying the redefine operation according to the instrumentation contract.

This means the final bytecode verified/installed may have passed through transformers of other agents. When multiple agents coexist:

- Transformer order and impact must be predictable.
- Do not assume the supplied bytecode is the final bytecode installed.
- Avoid two agents modifying the same class in incompatible ways.
- Record transformers and agent versions in diagnostics.

Registering a transformer is not synonymous with redefinition. A transformer processes class bytes in the pipeline; ClassDefinition is how the agent specifies the class and new bytecode for the redefinition API.

## 16. Common Errors and How to Handle Them

| Error | Possible Cause | How to Handle |
| --- | --- | --- |
| UnsupportedOperationException | Manifest did not request capability or JVM does not support it | Check Can-Redefine-Classes and isRedefineClassesSupported() |
| UnmodifiableClassException | Target class cannot be redefined | Check JVM/class limits; on newer JDKs check isModifiableClass() |
| ClassNotFoundException | Java 5 API declares this exception when target class is not found | Check Class object and loader; modern JDK docs keep declaration for compatibility |
| ClassFormatError | Malformed bytecode | Check compiler, class file, and bytecode verifier |
| NoClassDefFoundError | Binary name in bytecode does not match target class | Check package and class name |
| UnsupportedClassVersionError | Bytecode compiled for a newer JDK than runtime | Compile targeting the running JVM |
| ClassCircularityError | New definition creates a class linkage cycle | Check dependency relationships and class references |
| LinkageError | Method/type reference cannot be linked | Check class loader, dependencies, and signatures |
| Cannot change fields/methods | Attempting to change class schema | Only change method bodies and permitted class-file parts |
| In-flight requests still see old behavior | Stack frame already active before redefinition | Wait for old calls to finish; evaluate transition period |
| Static state does not reset | Redefinition does not re-run initializers | Design separate state migration if needed |
| Same-named class still fails to redefine properly | Class was defined by a different class loader | Use the exact target Class object |
| Agent does not receive capability | Missing manifest attribute or runtime does not support it | Check packaged manifest and runtime |
| Multi-class call fails | One definition is invalid or a class cannot be modified | Validate the entire set before calling; handle error as a failed operation |

## 17. Controlled Deployment Workflow

A practical workflow should include these steps:

1. Identify the target class and the class loader that owns it.
2. Compile the replacement version from the exact source revision.
3. Verify binary name, class file version, and dependencies.
4. Verify the bytecode does not change schema beyond limits.
5. Package the bytecode into an artifact with version and checksum.
6. Verify the artifact comes from a trusted pipeline.
7. Check agent/JVM redefinition capability.
8. Execute the operation within a controlled operational window.
9. Monitor exceptions, logs, health metrics, and application errors after the change.
10. Have a recovery plan using the previous bytecode version or redeploying instances.

Do not load arbitrary bytecode from an untrusted endpoint and feed it directly into redefineClasses. An agent can alter the behavior of running code; bytecode sources must be authenticated and authorized like a privileged deployment artifact.

## 18. Testing Redefinition

Tests should run on the exact JDK/provider and agent configuration intended for deployment:

- Manifest has Can-Redefine-Classes: true.
- isRedefineClassesSupported() returns true on the test runtime.
- Target class is already loaded before the operation.
- Replacement bytecode has the same binary name and appropriate class loader context.
- Method body changes while class schema stays intact.
- New calls use the new implementation.
- Active stack frames continue with the old bytecode.
- Static fields and instance fields retain their current state.
- Static initializer is not re-run.
- Invalid bytecode causes the operation to fail.
- A multi-class batch does not leave a partial redefine state on error.
- Other agents with transformers are tested for interaction.

On JDK 6 and above, you can also check isModifiableClass() and separate redefinition tests from retransformation tests. Do not put Java 6+ only APIs into source that needs to be compiled with Java 5.

## 19. When Should Redefinition Not Be Used?

Do not use redefinition as a regular deployment method if the change requires:

- Adding fields or methods.
- Changing public APIs, hierarchy, or constructors.
- Transforming live object data.
- Changing runtime configuration or external resources.
- Guaranteeing all in-flight requests switch simultaneously to the new logic.
- Rolling back business logic and side effects outside the JVM.

In those situations, rolling deployments, controlled restarts, or application-level versioning mechanisms are usually more predictable and easier to test. Redefinition is suitable for narrow, controlled bytecode changes on classes the JVM permits modifying.

## 20. Principles for Applying in Modern Java

- Use ClassDefinition and Instrumentation.redefineClasses() when replacing the definition of a loaded class with pre-prepared bytecode.
- Declare Can-Redefine-Classes: true and check isRedefineClassesSupported() before calling.
- Use the exact Class object and bytecode with the corresponding binary name.
- Only change method bodies and class-file parts permitted by the JVM; do not change class schema.
- Remember existing objects and static state are preserved; initializers do not re-run.
- Remember active stack frames continue old bytecode, while new calls use new bytecode.
- For multiple related classes, pass all ClassDefinitions in a single call and validate the entire set beforehand.
- Distinguish redefinition from retransformation; retransformation is a Java 6+ API.
- Test on the exact JVM/provider and have a recovery plan.
- Only use bytecode from trusted artifacts; log and control agent operation permissions.
- Use normal deployment when application structure or state changes are needed.

## References

- [Java SE 25 API – ClassDefinition](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html) — target class and class file bytes.
- [Java SE 25 API – Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html) — capability and redefineClasses.
- [Java SE 25 API – java.lang.instrument package](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html) — agent manifest, premain, and instrumentation lifecycle.
- [Java SE 8 API – Instrumentation](https://docs.oracle.com/javase/8/docs/api/java/lang/instrument/Instrumentation.html) — class change limits during redefinition.
- [Java 5 API – Instrumentation](https://programming.im.ncnu.edu.tw/docs/api/java/lang/instrument/Instrumentation.html) — Java 5 baseline API.
- [JVM Tool Interface – RedefineClasses](https://docs.oracle.com/en/java/javase/25/docs/specs/jvmti.html) — JVM-level rules on class redefinition.
