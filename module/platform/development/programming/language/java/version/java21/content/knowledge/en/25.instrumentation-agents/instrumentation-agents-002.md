# Distinguishing Startup-Loaded Agents from Dynamic Attach

A Java agent is a component that can observe or modify class behavior when the JVM loads and runs an application. In Java 21, there are two common ways to introduce a Java agent into the JVM: loading at startup via `-javaagent` and loading into a running JVM via the Attach API. These two approaches use different entry points and execution timing, which affects class instrumentation capabilities, deployment methods, and security policies.

An agent loaded at startup invokes the `premain(...)` method before the application's `main` runs. Dynamic attach invokes `agentmain(...)` after the JVM has already started. For agents used in known production configurations, startup loading is generally easier to control. Dynamic attach is useful for diagnostic tools or instrumentation that needs to be enabled while a system is running, but it must be permitted and managed as a privileged operation.

## 1. The two agent loading mechanisms

| Criterion | Startup agent | Dynamic attach |
|---|---|---|
| Loading method | `-javaagent:<jar>[=<options>]` | Attach API, typically calling `VirtualMachine.loadAgent(...)` |
| Entry point | `premain(String, Instrumentation)` or `premain(String)` | `agentmain(String, Instrumentation)` or `agentmain(String)` |
| Timing | During JVM startup, before the application's `main` | After the target JVM is already running |
| Primary manifest attribute | `Premain-Class` | `Agent-Class` |
| Unloaded classes | Can register a transformer before application classes are loaded | Can instrument classes that will be loaded after attach |
| Already-loaded classes | Can retransform/redefine if supported and the class is modifiable | Needs retransform/redefine to modify already-loaded classes; must be supported |
| Best suited for | APM, coverage, profiling, or instrumentation always enabled from the start | Incident investigation, diagnostics, or enabling an agent on operational demand |

Both mechanisms can receive a `java.lang.instrument.Instrumentation` object. The primary difference is when the JVM invokes the agent and its visibility into classes loaded before the agent starts.

## 2. Startup loading with -javaagent and premain()

The JVM accepts a Java agent via the `-javaagent` option. The agent's JAR file must have the `Premain-Class` manifest attribute pointing to the class containing the `premain` method.

Example manifest:

```text
Manifest-Version: 1.0
Premain-Class: com.example.agent.StartupAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true
```

Only declare the last two capabilities if the agent actually needs and implements the corresponding operations. If omitted, the agent is not granted retransformation or redefinition capabilities by default.

The agent class can declare either of the following two signatures:

```java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class StartupAgent {
    public static void premain(String agentArgs, Instrumentation instrumentation) {
        System.out.println("Startup agent args: " + agentArgs);
        System.out.println("Retransform supported: "
                + instrumentation.isRetransformClassesSupported());
    }

    private StartupAgent() { }
}
```

The JVM prioritizes the two-parameter signature with `Instrumentation`. If that signature is not present, the JVM looks for the version taking only `String`. The `agentArgs` parameter is the string passed after the `=` sign in the `-javaagent` option; it may be `null` if no arguments are provided.

Launching the application:

```bash
java -javaagent:startup-agent.jar=mode=observe -jar application.jar
```

When the JVM processes the option, the agent is loaded and `premain` is called before the JVM invokes the application's `main` method. Therefore, the agent can register a `ClassFileTransformer` early to process classes loaded afterward.

Multiple `-javaagent` options can be specified; agents are initialized in the order they appear on the command line. Each agent requires a valid manifest and entry point class. If a startup agent fails to initialize, the JVM cannot proceed to launch the application normally; this is why agents must be tested with the exact target JDK and production configuration.

## 3. Registering a transformer in a startup agent

An agent typically registers a `ClassFileTransformer` to receive bytecode before the JVM defines a class. The transformer can return transformed bytecode or return `null` if it does not wish to modify the class.

Illustrative example of registering a transformer without modifying bytecode:

```java
public final class StartupAgent {
    public static void premain(String args, Instrumentation instrumentation) {
        ClassFileTransformer transformer = new ClassFileTransformer() {
            @Override
            public byte[] transform(
                    ClassLoader loader,
                    String className,
                    Class<?> classBeingRedefined,
                    ProtectionDomain protectionDomain,
                    byte[] classfileBuffer) {

                if (className != null && className.startsWith("com/example/")) {
                    // Analyze bytecode or delegate to a tested
                    // instrumentation library.
                }

                return null; // Keep the current class unchanged.
            }
        };

        instrumentation.addTransformer(
                transformer,
                instrumentation.isRetransformClassesSupported()
        );
    }
}
```

Class names in `ClassFileTransformer` use `/` instead of `.`. Transformers must be safe across multiple class loaders and should not assume all classes belong to the application class loader. For agents that actually modify bytecode, use a well-tested bytecode library, restrict the target packages, and verify compatibility with the target JDK's class file version.

## 4. Dynamic attach with Attach API and agentmain()

Dynamic attach allows another process to connect to a running JVM and request that the JVM load an agent JAR. The agent JAR must declare `Agent-Class` in its manifest:

```text
Manifest-Version: 1.0
Agent-Class: com.example.agent.LiveAgent
Can-Retransform-Classes: true
Can-Redefine-Classes: true
```

The agent class provides `agentmain`:

```java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class LiveAgent {
    public static void agentmain(String agentArgs,
                                 Instrumentation instrumentation) {
        System.out.println("Dynamic agent args: " + agentArgs);
        System.out.println("Retransform supported: "
                + instrumentation.isRetransformClassesSupported());
    }

    private LiveAgent() { }
}
```

The JVM invokes `agentmain` when the agent is loaded into a running process. If an agent JAR has both `Premain-Class` and `Agent-Class`, it can support both mechanisms; which entry point is called depends on how the agent is loaded.

### Controller process calling VirtualMachine.loadAgent()

The Attach API resides in the `jdk.attach` module. A controller program can connect to a target process by PID, load the agent JAR, and then detach:

```java
import com.sun.tools.attach.VirtualMachine;

public final class AttachClient {
    public static void main(String[] args) throws Exception {
        String pid = args[0];
        String agentJar = args[1];

        VirtualMachine vm = VirtualMachine.attach(pid);
        try {
            vm.loadAgent(agentJar, "mode=diagnostic");
        } finally {
            vm.detach();
        }
    }
}
```

Compile and run the controller program on a JDK that includes the `jdk.attach` module:

```bash
javac --add-modules jdk.attach AttachClient.java
java --add-modules jdk.attach AttachClient <pid> /opt/agents/live-agent.jar
```

The target process must support attach, and the controller process must have appropriate operating system permissions. `VirtualMachine.attach(pid)` is not an arbitrary remote network connection mechanism; it uses the platform's attach mechanism to communicate with the target JVM within the same supported system environment.

In production operational code, handle attach, load agent, and detach errors separately. Do not assume `loadAgent` will succeed simply because `attach` succeeded. The agent JAR must have a valid `Agent-Class`, be compatible with the target JDK, and be permitted to load.

## 5. How loading timing affects class instrumentation

A startup agent has the opportunity to register transformers before most application classes are loaded. A dynamic agent starts later, when the application may already be running and many classes have already been defined.

| Class state | Startup agent | Dynamic agent |
|---|---|---|
| Unloaded class | Transformer can process it on first load | New transformer can process it if the class is loaded after the agent registers |
| Already-loaded class | Can request retransform/redefine if capability and class allow | Also needs retransform/redefine to modify current bytecode |
| Unmodifiable class | Cannot be modified via retransform/redefine | Cannot be modified via retransform/redefine |
| Class already executed methods before agent load | Agent cannot undo behaviors that already occurred | Dynamic attach cannot retroactively observe prior execution history |

Dynamic attach does not mean the JVM automatically re-runs all classes through the transformer. After registering a transformer, an agent can request retransformation of already-loaded classes if:

- The manifest and JVM permit retransformation.
- `Instrumentation.isRetransformClassesSupported()` returns `true`.
- Each selected class allows modification, checked via `isModifiableClass(clazz)`.
- The transformer was registered as retransformation-capable if it needs to participate in that process.

Example check before requesting retransformation:

```java
static void retransformIfSupported(
        Instrumentation instrumentation,
        Class<?> target) throws UnmodifiableClassException {

    if (!instrumentation.isRetransformClassesSupported()) {
        throw new UnsupportedOperationException("Retransformation is not supported");
    }

    if (!instrumentation.isModifiableClass(target)) {
        throw new UnmodifiableClassException(target.getName());
    }

    instrumentation.retransformClasses(target);
}
```

`retransformClasses` asks the JVM to re-run retransformation-capable transformers for an already-loaded class. A transformer may receive input bytecode according to the JVM's retransformation rules; do not assume the passed-in bytecode is always the output transformed by that transformer's previous run.

## 6. Limitations of redefine and retransform

The Instrumentation API is not a tool for arbitrarily replacing the structure of running classes. On HotSpot/Java 21-compatible JVMs, class retransformation/redefinition has important structural restrictions. Typically, an agent can change method bodies, but cannot freely:

- Add, remove, or rename fields or methods.
- Change method signatures or field types.
- Change the superclass or list of implemented interfaces.
- Modify class structural attributes restricted by the JVM during redefine/retransform.

If a transformer returns bytecode that violates these restrictions, the operation can fail with `UnmodifiableClassException`, `UnsupportedOperationException`, or a class format/definition error depending on the case. Check the `Instrumentation` and `ClassFileTransformer` documentation for the exact target JDK before relying on a specific bytecode change.

Additionally, retransforming a class does not roll back side effects that have already occurred, does not re-run static initializers, and does not recreate existing objects. Agents must plan for compatibility with objects and code already existing in the heap.

## 7. Agent capabilities and manifest attributes

The agent's manifest declares the entry point and the capabilities the agent wants the JVM to provide:

| Manifest attribute | Meaning |
|---|---|
| `Premain-Class` | Class containing `premain` for startup loading |
| `Agent-Class` | Class containing `agentmain` for dynamic loading |
| `Can-Redefine-Classes: true` | Agent requests capability to redefine loaded classes |
| `Can-Retransform-Classes: true` | Agent requests capability to retransform loaded classes |
| `Can-Set-Native-Method-Prefix: true` | Agent requests capability to set a prefix for native methods when using a suitable transformer |

Declaring `true` in the manifest is a capability request, not a guarantee that every JVM or every class can perform every change. Check `isRedefineClassesSupported()`, `isRetransformClassesSupported()`, `isNativeMethodPrefixSupported()`, and `isModifiableClass()` before use.

Request only the capabilities actually needed. This gives the agent a smaller privilege scope and reduces errors when running across different runtimes.

## 8. Dynamic attach in Java 21 and JEP 451 warnings

JDK 21 still allows dynamic loading of Java agents via the Attach API, but emits a warning when an agent is loaded dynamically. This change was introduced via JEP 451 to prepare for restricting dynamic loading by default in a future JDK release.

The warning message indicates that an agent was loaded dynamically and suggests that operators use `-XX:+EnableDynamicAgentLoading` if loading the agent is intentional. Understand accurately:

- The warning in JDK 21 does not mean dynamic attach has been disabled.
- `-XX:+EnableDynamicAgentLoading` indicates that dynamic agent loading is expected in the JVM configuration and suppresses the corresponding warning.
- This option does not load an agent by itself; a controller process must still attach and call `loadAgent`.
- If there is no need for dynamic attach, do not enable this option merely to silence warnings from an unknown tool.

Example launching the JVM for an environment designed to accept dynamic agents:

```bash
java \
  -XX:+EnableDynamicAgentLoading \
  -jar application.jar
```

For applications that do not need dynamic attach, you can actively disable the Attach Mechanism using `-XX:+DisableAttachMechanism`. Evaluate the impact before applying it because operational tools relying on attach, such as certain `jcmd` operations or profilers, may also stop working as expected.

JEP 451 is a reason to review APM tools, profilers, debuggers, and agents deployed in real environments. If an agent is a required component of the application, startup loading makes the dependency explicit right in the launch configuration. If dynamic attach is still needed, document the reason clearly and configure appropriate permissions.

## 9. Security and operational risks

An agent runs inside the target JVM process and can have privileges to observe or alter the behavior of application code. Therefore, the privilege to load an agent is nearly equivalent to deep interference in the process.

Measures that should be applied:

1. Only load agent JARs from trusted sources; verify checksums, signatures, and artifact release pipelines.
2. Restrict OS users/roles allowed to attach to the process.
3. Do not grant attach permissions to untrusted users or workloads.
4. Use `-XX:+DisableAttachMechanism` if the environment does not need attach and the impact on operational tools has been evaluated.
5. Audit who loaded which agent, into which process, at what time, and which agent version.
6. Avoid loading multiple agents that instrument the same framework or transform the same class without testing transformer ordering.
7. Test overhead, class loader compatibility, memory leaks, and shutdown behavior before deployment.

Do not download an agent JAR directly from a URL or path supplied by an external request. The attach client must validate the PID, agent path, and operational permissions through a trusted administrative channel.

## 10. Choosing startup agent or dynamic attach?

| Need | Option to consider | Reason |
|---|---|---|
| APM or telemetry always required from the very first request | Startup agent | Transformer can be registered before application classes are loaded |
| Code coverage for the entire test lifecycle | Startup agent | Avoids missing classes that already executed before the agent attached |
| Enabling instrumentation temporarily during production investigation | Dynamic attach | Can be loaded into a running process without restarting, if the environment permits |
| Modifying method bodies of already-loaded classes | Both, if capabilities and classes allow | Requires retransform/redefine and must follow class structural limits |
| Changing fields, method signatures, or superclass of already-loaded classes | Not suitable for standard Instrumentation redefine/retransform | These structural changes are restricted |
| Environment that disallows attach | Startup agent | Agent is loaded through launch configuration |

If the requirement is to always observe all classes from the start, do not choose dynamic attach merely because it seems convenient to deploy. Already-loaded classes and behaviors that occurred before attach time cannot be observed retroactively.

## 11. Agent deployment checklist

1. Determine whether the agent must run before `main` or only needs to be enabled after the JVM is active.
2. Choose the manifest entry point: `Premain-Class` for `-javaagent`, `Agent-Class` for dynamic attach.
3. Only declare redefine/retransform/native prefix capabilities when actually needed.
4. For startup agents, place `-javaagent` in the startup command and verify ordering when multiple agents exist.
5. For dynamic attach, verify the `jdk.attach` module, PID, OS permissions, attach mechanism, and agent manifest.
6. On JDK 21, address JEP 451 warnings with an explicit decision; only use `-XX:+EnableDynamicAgentLoading` when dynamic loading is intentional.
7. Check already-loaded classes with `isModifiableClass` and verify capabilities before retransform/redefine.
8. Keep bytecode changes within the class structural limits permitted by the JVM.
9. Test on the exact JDK, provider, frameworks, and class loaders of the target environment.
10. Audit agent version, load timestamp, target process, and operation outcome.

## Official References

- [Java SE 21 API — Instrumentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [Java SE 21 API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
- [Java SE 21 API — Attach API VirtualMachine](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html)
- [Java SE 21 — Package java.lang.instrument](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [OpenJDK JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)
- [Java SE 21 — java launcher and -javaagent option](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
