# premain Entry Point and Launching with -javaagent

## 1. What Problem Does a Java Agent Solve?

A Java agent is a component loaded into the same JVM process to observe or intervene in the class loading process. An agent can register transformers to read bytecode, modify bytecode before the JVM defines a class, or use instrumentation operations permitted by the JVM.

Practical applications include profiling, tracing, telemetry, APM, coverage, diagnostics, and inspecting or transforming bytecode without modifying the application's source code.

The startup agent mechanism uses the `-javaagent` option and the `premain` entry point. The instrumentation API was introduced in Java 5 and remains the foundation of many modern Java tools.

An agent runs in the same JVM as the application. It has broad permissions to observe and change behavior, so it must be packaged, granted deployment permissions, and tested as a trusted runtime component.

## 2. When Does premain Run?

When the JVM starts with the `-javaagent` option, the JVM initializes the runtime environment, loads the agent class, and calls the `premain` method before calling the application's `main` method.

```text
java -javaagent:agent.jar=mode=trace -jar application.jar
             |
             v
       JVM initialization
             |
             v
       Load agent class
             |
             v
          premain()
             |
             v
   Register ClassFileTransformer
             |
             v
       Application main()
             |
             v
      Application workload
```

Because premain runs before main, the agent can register transformers before most application classes are loaded. However, some foundational classes or classes needed to initialize the agent have already been loaded earlier; transformers do not automatically transform existing classes retroactively.

If you need to affect already loaded classes, you must use redefine/retransform capabilities supported by the JVM and declared by the agent in the manifest.

## 3. Two Valid Signatures of premain

The JVM looks for one of the following two public static methods in the class declared by Premain-Class:

```java
public static void premain(
        String agentArgs,
        java.lang.instrument.Instrumentation instrumentation) {
    // Khởi tạo agent.
}
```

Or the simpler form:

```java
public static void premain(String agentArgs) {
    // Khởi tạo agent không dùng Instrumentation.
}
```

If both valid methods exist, the JVM prefers the form with two parameters String and Instrumentation. If the two-parameter form is absent, the JVM looks for the one-parameter form.

The method name, parameter types, return type, and modifiers must be exact. The method is not a constructor, not an instance method, and must not return a value.

## 4. Instrumentation Passed Into premain

The `Instrumentation` argument is a handle to the API allowing the agent to interact with the JVM's instrumentation mechanism:

```java
import java.lang.instrument.Instrumentation;

public final class StartupAgent {
    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        System.out.println("Agent options: " + agentArgs);
        System.out.println("Redefine supported: "
                + instrumentation.isRedefineClassesSupported());
    }
}
```

This object is provided by the JVM. Do not create your own implementation and do not assume every JVM supports every instrumentation feature.

The agent can use Instrumentation to register ClassFileTransformer, list loaded classes, check class modifiability, and perform operations permitted by the runtime.

## 5. Manifest Must Have Premain-Class

The JVM determines the startup agent's entry point from the manifest in the agent JAR. The required attribute is `Premain-Class`:

```text
Manifest-Version: 1.0
Premain-Class: com.example.agent.StartupAgent
```

The value is the fully qualified name of the Java class, using dots between package and class. Do not add a .class suffix, do not write the source filename, and do not put a method name here.

The manifest must reside inside the JAR under the standard path `META-INF/MANIFEST.MF`. If Premain-Class is missing or the class cannot be loaded, the JVM cannot launch the agent.

## 6. Declaring Capabilities in the Manifest

Certain features must be declared in advance by the agent in the manifest:

```text
Manifest-Version: 1.0
Premain-Class: com.example.agent.StartupAgent
Can-Redefine-Classes: true
Can-Retransform-Classes: true
Can-Set-Native-Method-Prefix: false
```

| Attribute | Purpose |
|---|---|
| `Premain-Class` | Class containing the premain entry point |
| `Can-Redefine-Classes` | Request capability to redefine loaded classes |
| `Can-Retransform-Classes` | Request capability to retransform loaded classes |
| `Can-Set-Native-Method-Prefix` | Request capability to set a prefix for native methods |

Only declare capabilities actually needed. The JVM/provider still determines support; the manifest cannot force a VM lacking a feature to provide that feature.

`Can-Retransform-Classes` belongs to the mechanism introduced in Java 6. An agent using only Java 5 APIs needs to avoid calling retransform methods or the transformer registration overload with a retransform flag.

## 7. Packaging the Agent JAR

A minimal agent JAR has the structure:

```text
agent-project/
  src/
    com/example/agent/StartupAgent.java
  classes/
    com/example/agent/StartupAgent.class
  MANIFEST.MF
  agent.jar
```

Create the JAR with the jar tool:

```text
jar cfm agent.jar MANIFEST.MF -C classes .
```

The command above creates agent.jar, uses MANIFEST.MF as the manifest, and puts the contents of the classes directory into the archive. The class name in the manifest must match the actual package/class.

If the agent depends on bytecode libraries such as ASM or Byte Buddy, the dependencies must be present within a scope visible to the class loader when the agent runs. You can package appropriate dependencies into the agent JAR (shading/relocation when needed) or configure the class path according to your deployment strategy.

Do not let two different versions of the same instrumentation library be accidentally loaded from the application's and the agent's classpaths.

## 8. Launching the Application with -javaagent

General syntax:

```text
java -javaagent:<agent-jar-path>[=<agent-options>] -jar <application.jar>
```

Example:

```text
java -javaagent:build/agent.jar=mode=trace,include=com.example -jar app.jar
```

The JVM passes the part after the equals sign as a single string `agentArgs` to premain. The agent defines its own way to parse that string; the JVM does not automatically convert it into a map or list of options.

If there is no options part, agentArgs may be null. The code should handle null as the case with no optional configuration.

The agent JAR path must exist and be readable by the JVM. When using Windows, pay attention to spaces and path quoting rules for the shell being run.

## 9. Combining with Classpath and Main Class

An agent can be used with classpath launch mode:

```text
java -javaagent:agent.jar=mode=metrics -cp "app.jar;lib/*" com.example.Main
```

On Unix-like shells, the classpath separator is usually a colon; on Windows it is a semicolon. The -javaagent option is placed before the main class name or -jar per launcher syntax.

The agent JAR does not replace the application JAR. The agent is loaded to run premain; afterwards the JVM still launches the main class or the application JAR's Main-Class.

## 10. Multiple Agents in the Same JVM

Multiple -javaagent options can be passed:

```text
java ^
  -javaagent:security-agent.jar=policy=strict ^
  -javaagent:tracing-agent.jar=sample=0.1 ^
  -javaagent:metrics-agent.jar ^
  -jar app.jar
```

The JVM calls each agent's premain in the order they appear on the command line, before calling the application's main. Each agent has its own manifest and Premain-Class.

Agents can all register ClassFileTransformers. The final bytecode result depends on transformer order and how each transformer handles bytecode produced by the preceding transformer.

Avoid having agents transform the same class under conflicting assumptions. When there are multiple agents, verify launch order, transformer order, and bytecode library version compatibility.

## 11. Minimal premain Example

An agent can log and register a transformer:

```java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class StartupAgent {
    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        String options = agentArgs == null ? "" : agentArgs;

        System.out.println("Startup agent active: " + options);

        instrumentation.addTransformer(
                new AuditTransformer());
    }
}
```

`AuditTransformer` will be defined in the next section. The agent is called before application main, so it can register transformers before business classes are loaded.

Do not perform heavy work inside premain. You should parse configuration, check dependencies, initialize minimal state, and register transformers; connecting telemetry or fetching remote configuration needs clear timeouts and failure policies.

## 12. What Does ClassFileTransformer Do?

`ClassFileTransformer` receives class bytecode during JVM class definition or processing of loaded classes via the instrumentation API. A transformer can observe the class name, class loader, and protection domain; read bytecode; return new bytecode if needed; or return null to leave the transformer result at that step unchanged.

Foundational transform signature from Java 5:

```java
byte[] transform(
        ClassLoader loader,
        String className,
        Class<?> classBeingRedefined,
        ProtectionDomain protectionDomain,
        byte[] classfileBuffer)
        throws IllegalClassFormatException;
```

`className` typically uses an internal name with forward slashes, for example `com/example/Service`. `classBeingRedefined` is null when a class is loaded for the first time; for redefine/retransform operations, this parameter receives the corresponding class.

## 13. Observation-Only Transformer

Example of a transformer that only records loaded classes and returns null:

```java
package com.example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class AuditTransformer
        implements ClassFileTransformer {

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if (className != null
                && className.startsWith("com/example/")) {
            System.out.println("Observed class: " + className);
        }

        return null;
    }
}
```

Returning null means this transformer does not supply replacement bytecode. The JVM continues using the result from the previous transformer or the original bytecode if no transformer has made changes yet.

Do not log entire bytecode by default. That can generate huge logs and expose the internal structure of the application.

## 14. Transforming Bytecode Requires a Suitable Library

The Java Instrumentation API does not provide high-level APIs to insert instructions or modify method bodies. It provides the ClassFileTransformer hook and byte arrays; agents typically use a specialized bytecode library to read/write class files.

Common choices are ASM or Byte Buddy. Choose a version compatible with the bytecode target and the JDK running the agent; package dependencies to avoid conflicts with the application.

The transformer must return a valid class file in the format accepted by the JVM. Invalid bytecode can cause class loading to fail with VerifyError, ClassFormatError, or other linkage errors.

Do not modify the input byte array in place. Create a new result byte array via the bytecode library and return it; if no changes are needed, return null.

## 15. Transformers Can Be Invoked Concurrently

The JVM can invoke a transformer from multiple threads when multiple classes are loaded concurrently. Therefore, the transformer must be designed to be thread-safe.

Practical principles:

- Do not use a single global mutable buffer without synchronization.
- Do not store state by class name in an unsafe map.
- Do not assume callbacks always run on the main thread.
- Avoid slow I/O or network calls inside transform.
- Limit logging and metrics on the hot path.
- Do not retain strong references to ClassLoader or Class unnecessarily, avoiding preventing class loaders from being collected.

A transformer should typically only perform deterministic work from the input bytecode, using immutable state or appropriate synchronized structures.

## 16. Avoiding Class Loading Recursion and Deadlocks

Transformers run during class loading. If transforming one class then calls Class.forName to load another class, that class may also trigger the transformer and create an uncontrollable recursion chain.

You should not reload the class currently being transformed, invoke large uninitialized frameworks from the transform callback, acquire a global lock and trigger other class loading, perform network calls, or wait on an executor inside the callback.

If you need to use a bytecode library, exclude the agent's and its dependencies' packages from the instrumentation scope. Check class loaders and initialization order to avoid circularity or deadlocks.

## 17. Choosing Which Classes to Transform

Do not transform every class in the JVM if you only need to instrument one package. Filter by internal class name:

```java
private boolean shouldTransform(String className) {
    if (className == null) {
        return false;
    }

    return className.startsWith("com/example/service/")
            && !className.startsWith("com/example/service/generated/");
}
```

Class names in the callback use forward slashes, not dots. Array or primitive classes do not pass through the transformer as a normal class file.

You should exclude agent packages, bytecode libraries, logging, and platform classes unless specifically required. Instrumenting too broadly can increase startup time, CPU, memory, and compatibility risks.

## 18. Meaning of Class Loader and ProtectionDomain

The transformer receives the `ClassLoader` defining the class and the `ProtectionDomain` associated with that class. These two values help the agent understand the loading source and protection domain of the class.

The same class name can be defined by multiple different class loaders and become different runtime classes. Therefore, do not cache solely by className if the agent needs to distinguish application/plugin loaders.

The class loader may be null for the bootstrap loader. Do not assume all classes are loaded by the system/application class loader.

ProtectionDomain may contain CodeSource and permissions according to the runtime model. Use this information to diagnose the source of a class, not as sole proof of code trustworthiness.

## 19. Registering and Removing Transformers

Register a transformer with `Instrumentation.addTransformer`:

```java
ClassFileTransformer transformer = new AuditTransformer();

instrumentation.addTransformer(transformer);
```

To stop a transformer, keep the exact registered instance and call `removeTransformer`:

```java
boolean removed = instrumentation.removeTransformer(transformer);

if (!removed) {
    System.out.println("Transformer was not registered");
}
```

Do not create a new instance of AuditTransformer and pass it to removeTransformer; the JVM removes by the registered transformer object.

Removing does not necessarily cancel callbacks that had already started before the removal point. The transformer should have a thread-safe shutdown state and not assume in-flight callbacks stop immediately.

## 20. Redefining Already Loaded Classes

Instrumentation can support replacing the definition of already loaded classes via `redefineClasses` if the agent declares the capability and the JVM supports it.

```java
if (instrumentation.isRedefineClassesSupported()) {
    ClassDefinition definition =
            new ClassDefinition(targetClass, replacementBytes);

    instrumentation.redefineClasses(definition);
}
```

`targetClass` is the loaded Class; `replacementBytes` is the new bytecode compatible with that class. The example only illustrates the capability condition, not complete code for generating replacement bytecode.

Redefinition is subject to JVM HotSwap limitations. Normally you cannot add/remove/rename fields or methods, change signatures, superclasses, or arbitrarily alter class structure. Check runtime documentation and potential errors.

## 21. Retransforming Classes and Version Differences

`retransformClasses` allows the JVM to regenerate bytecode of loaded classes through the transformer chain, if supported by the JVM and the agent declares the corresponding capability. This API was added in Java 6.

The manifest needs:

```text
Can-Retransform-Classes: true
```

When registering a transformer that wants to participate in retransformation, use the overload with a flag:

```java
instrumentation.addTransformer(transformer, true);
```

This overload and the retransform API are not part of the Java 5 baseline. On modern runtimes, before calling you must check `isRetransformClassesSupported()`; if unsupported, the operation may throw UnsupportedOperationException.

Redefine and retransform are not synonymous. Redefine supplies a new class definition; retransform asks the JVM to re-run the transformation process according to Instrumentation API rules.

## 22. Capabilities Must Be Checked Before Use

Do not just look at the manifest and assume a feature works. Check Instrumentation directly:

```java
System.out.println("Redefine: "
        + instrumentation.isRedefineClassesSupported());

System.out.println("Retransform: "
        + instrumentation.isRetransformClassesSupported());

System.out.println("Native prefix: "
        + instrumentation.isNativeMethodPrefixSupported());
```

Capability methods indicate whether the current JVM supports the corresponding operation in this configuration. An agent should report a clear initialization error if a required capability is missing.

If a feature is optional, it can continue in a limited mode and clearly record this in diagnostics. Do not silently pretend to have instrumented classes when the operation did not actually take place.

## 23. Error Handling in premain

The JVM requires the agent to initialize successfully before proceeding to main. If premain throws an unhandled exception, the JVM treats startup agent initialization as failed and application startup is aborted.

Configuration errors can be categorized and reported clearly:

```java
public static void premain(
        String agentArgs,
        Instrumentation instrumentation) {

    try {
        AgentConfig config = AgentConfig.parse(agentArgs);
        validateRuntime(instrumentation, config);
        installTransformers(instrumentation, config);
    } catch (RuntimeException e) {
        System.err.println("Unable to initialize startup agent: "
                + e.getMessage());
        throw e;
    }
}
```

`AgentConfig` and the validate/install functions are code of the agent application. The example illustrates fail-fast; if the agent has an optional mode, the policy must clearly decide whether it can continue running without instrumentation.

Do not swallow all exceptions and proceed as if the agent were installed successfully. Doing so loses observability and can leave the application running in a state violating policy.

## 24. Parsing agentArgs Safely

The options string after the equals sign is passed verbatim to premain. The agent defines the syntax itself, for example `mode=trace,include=com.example`.

When parsing options:

- Handle null and empty strings.
- Reject unknown keys if configuration requires strict mode.
- Validate enum/boolean/number values.
- Limit string length.
- Do not evaluate option contents as scripts.
- Do not load arbitrary classes or configurations from untrusted URLs.

Do not put secrets on the command line if avoidable; the command line may appear in process listings or management systems. Use an appropriate secret store/credential mechanism and do not log agentArgs verbatim if it may contain sensitive information.

## 25. Agent and Dependency Class Loaders

Agent classes are loaded by the system class loader. Dependencies needed in premain/transformer must be visible from that class loader or loaded via a dedicated strategy.

Common issues:

- Agent JAR missing dependencies.
- ASM/Byte Buddy version conflicting with application libraries.
- Dependencies only present in a child class loader.
- Transformer accidentally instrumenting the bytecode library itself.
- Class loader leaks caused by the agent retaining references to unused class/plugin loaders.

You can bundle dependencies in the agent JAR and relocate packages to reduce conflicts. If sharing APIs with bootstrap-loaded classes is required, you must consider appending to bootstrap search and class loader boundaries; this is an architectural decision, not a default operation.

## 26. Module System on Modern JDKs

Since Java 9, the module system imposes additional readability and encapsulation boundaries. An agent can still register transformers, but reflection or accessing internal packages may be rejected by module access checks.

Do not assume the agent has permission to access every package just because it runs in the same process. Use public APIs first; if opening packages is needed, configure narrowly scoped `--add-opens` or use the appropriate Instrumentation module APIs on supported JDKs.

`Instrumentation.redefineModule` was added in Java 9. It can adjust readability/exports/opens relationships within API limits; it is not a mechanism to bypass all JVM protections.

Do not depend on JDK internal APIs without a strong reason and compatibility plan, because internal APIs may change or be closed in newer JDK releases.

## 27. premain vs agentmain

A startup agent uses `premain` and the `-javaagent` option to run before application main. A dynamic attach agent uses the `agentmain` entry point when the agent is attached to a running JVM via the Attach API.

| Characteristic | premain | agentmain |
|---|---|---|
| Timing | When the JVM starts | After the JVM is already running |
| Loading method | `-javaagent` | Attach API/tooling |
| Entry point | `premain` | `agentmain` |
| Already loaded classes | Transformer applies to subsequently loaded classes; redefine/retransform if supported | Usually needs to handle already loaded classes if you want to observe them |
| Best suited for | Instrumentation from process start | Diagnostics/attach when needed |

This lesson focuses on premain. Do not confuse agentmain with another overload of premain or assume a startup agent can attach into another process.

## 28. Performance and Application Impact

An agent can significantly affect startup time, class loading, CPU, allocation, and latency. Each transformed class incurs overhead; instrumenting methods too broadly can add overhead on every invocation.

You should apply:

- Only instrument necessary packages/classes.
- Avoid reflection and I/O in hot callbacks.
- Cache immutable metadata with bounds.
- Do not create excessive objects/logs for each method invocation.
- Provide sampling or configuration to enable/disable instrumentation.
- Measure overhead before and after enabling the agent.
- Monitor startup time and number of transformed classes.

Instrumentation should have a clear target. An agent observing the entire JDK and all libraries can make the application start slowly, alter timing, and create hard-to-reproduce compatibility bugs.

## 29. Agent Security and Operations

Permission to use `-javaagent` is equivalent to the ability to inject code into the JVM process. Only deploy agents from trusted sources and control changes according to release procedures.

Necessary controls:

- Verify origin and checksum of the agent JAR.
- Pin agent and dependency versions.
- Restrict who can change JVM startup arguments.
- Do not put secrets in agentArgs or manifest.
- Protect telemetry endpoints and data collected by the agent.
- Test the agent with the exact production JDK, frameworks, and class loaders.
- Have a rollback plan by removing -javaagent from startup configuration.
- Document which capabilities are actually enabled.

Do not load agents from unverified sources at startup. If the agent cannot initialize, the decision between fail-fast or optional must be documented as a policy and tested beforehand.

## 30. Diagnosing Common Errors

| Error | Cause | How to Handle |
|---|---|---|
| JVM cannot find Premain-Class | Manifest missing or wrong class name | Check META-INF/MANIFEST.MF |
| Cannot load agent class | Class/dependency not visible to system class loader | Check JAR and dependencies |
| premain is not called | Wrong -javaagent syntax or invalid agent JAR | Check command line and manifest |
| JVM stops before main | premain throws exception or agent startup failed | Check stderr/startup logs |
| Transformer does not see loaded classes | Transformer only applies to subsequently loaded classes | Use redefine/retransform if supported |
| Transformer does not run | Class excluded or transformer not registered | Check filter and initialization order |
| VerifyError/ClassFormatError | Invalid resulting bytecode | Check transformer and bytecode library version |
| ClassNotFoundException in premain | Missing dependency or wrong class loader | Package dependencies appropriately |
| UnsupportedOperationException | Capability not supported by JVM or not declared in manifest | Check capabilities and manifest |
| Slow startup | Transforming too many classes or heavy initialization | Narrow scope, measure, and optimize |
| Deadlock during class loading | Transformer causes recursive loading or lock inversion | Avoid class loading/blocking inside transform |
| Conflict between multiple agents | Transformers modify the same class with different assumptions | Check order and compatibility |
| Module access exception | Package not opened/exported to agent | Use public APIs or narrow module configuration |

## 31. Practical Exercise

**Context:** A Java service needs to record classes in the `com.example.service` package loaded at startup to aid diagnostics.

### Part A — Create Agent JAR

1. Write a class with `public static void premain(String, Instrumentation)`.
2. Create a manifest with `Premain-Class`.
3. Package the class into an agent JAR.
4. Inspect the manifest in the JAR.
5. Test running with `-javaagent`.

### Part B — Register Transformer

1. Implement ClassFileTransformer using the Java 5 signature.
2. Filter internal class names with forward slashes.
3. Log target classes and return null.
4. Run the application and inspect observed classes.
5. Remove the transformer using the exact registered instance.

### Part C — Handle Options

1. Pass `mode=trace` via agentArgs.
2. Handle null/empty options.
3. Parse include package and strict mode.
4. Reject invalid configurations.
5. Do not log secrets or sensitive command-line options.

### Part D — Capabilities and Loaded Classes

1. Check redefine support.
2. Declare Can-Redefine-Classes if needed.
3. Check retransform support on JDK 6+.
4. Only use corresponding APIs when supported by the runtime.
5. Test error behavior when a capability is missing in a test environment.

### Part E — Operational Testing

1. Run the same application with and without the agent.
2. Measure startup time and throughput.
3. Test multiple agents in the same JVM.
4. Check for class loader/dependency conflicts.
5. Test rollback by removing the -javaagent option.

**Completion criteria:** create an agent JAR with a valid manifest, premain is invoked before main, the transformer receives class bytecode, understand redefine/retransform limitations, handle capabilities, and operate the agent in a controlled manner.

## 32. Key Takeaways

- `-javaagent` instructs the JVM to load the startup agent before application main.
- The manifest needs the `Premain-Class` attribute pointing to the class containing the entry point.
- The JVM prefers `premain(String, Instrumentation)` if both valid signatures exist; otherwise it looks for `premain(String)`.
- `agentArgs` is an options string; the agent defines how to parse it and needs to handle null.
- `Instrumentation` is provided by the JVM to register transformers, query classes, and use instrumentation capabilities.
- `ClassFileTransformer` receives bytecode; return null to keep the existing result, or return a new byte array to change it.
- `transform` can run concurrently during class loading; the transformer must be thread-safe and avoid recursive loading/blocking.
- Transformers registered in premain primarily affect classes loaded afterwards; already loaded classes need redefine/retransform if supported by the JVM.
- Redefine has class structure limitations; retransform is a Java 6+ API and requires the corresponding manifest capability.
- The agent JAR and dependencies must be visible from the system class loader.
- Multiple agents have premain invoked in command-line order; transformers can interact or conflict.
- The module system since Java 9 adds access boundaries; do not assume the agent has permission to access every package.
- `agentmain` is for dynamic attach; this lesson focuses on startup `premain`.
- Agents have broad intervention permissions in the JVM; verify origin, pin versions, measure overhead, and have rollback.
- The Java Instrumentation API and premain were introduced in Java 5 and remain the foundation of modern agents.

### Standard Reference Documentation

- [Java SE API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [Java SE API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
- [Java SE API — ClassDefinition](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassDefinition.html)
- [Java SE API — IllegalClassFormatException](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/IllegalClassFormatException.html)
- [Java SE API — java.lang.instrument package](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Java Instrumentation Specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html#package-description)
