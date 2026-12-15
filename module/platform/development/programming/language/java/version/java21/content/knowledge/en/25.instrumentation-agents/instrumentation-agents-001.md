# Purpose of Changing Agent Loading Policy in JDK 21

JDK 21 implements JEP 451: **emitting a warning when a Java agent or JVM TI agent is loaded dynamically into a running JVM**. This change prepares for the direction of strengthening JVM integrity: in a future release, dynamic loading of agents is expected to be disallowed by default. Agents loaded at JVM startup via command-line options such as `-javaagent`, `-agentlib`, or `-agentpath` do not trigger a warning from this change.

In JDK 21, dynamic agent loading is still allowed by default on HotSpot; the warning does not mean the feature has been disabled. It can be explicitly allowed with `-XX:+EnableDynamicAgentLoading`, or dynamic agent loading can be disabled with `-XX:-EnableDynamicAgentLoading` to test compatibility. The goal is to clarify which applications actually need to modify bytecode after the JVM is already running and move necessary agents to controllable startup configurations.

## 1. What is an agent and why does it have broad privileges?

A Java agent is a component that runs inside the JVM process and can observe or modify class bytecode. The Java Instrumentation API resides in the `java.lang.instrument` package; JVM TI (JVM Tool Interface) provides a native interface for lower-level tools such as profilers, debuggers, and diagnostic tools.

Agents are commonly used for:

- Collecting performance information, method call timings, and runtime metrics.
- Tracking tracing, coverage, or observing application behavior.
- Modifying bytecode to add instrumentation, support mocking, or inspect behavior.
- Supporting debuggers, profilers, and serviceability tools.

An agent can register a `ClassFileTransformer` to transform bytecode when classes are loaded or during retransformation; depending on JVM capabilities and the manifest, an agent can also redefine or retransform already-loaded classes. Because an agent runs in the same process and has very broad access, loading an agent is equivalent to introducing privileged code into the application.

Therefore, it is necessary to verify the origin, version, signature, and contents of the agent JAR/native library before allowing it to run. An agent is not a sandbox and should not be treated like an untrusted plugin.

## 2. Distinguishing startup agent loading from dynamic loading

There are two main points in time to introduce an agent into the JVM:

| Loading method | Timing | Common mechanism | Entry point |
|---|---|---|---|
| Startup Java agent | When the JVM starts, before `main` | `-javaagent:<jar>[=<options>]` | `premain(...)` |
| Startup JVM TI agent | When the JVM starts | `-agentlib:<name>` or `-agentpath:<path>` | `Agent_OnLoad(...)` |
| Dynamic Java agent | After the JVM is already running | Attach API, e.g., `VirtualMachine.loadAgent(...)` | `agentmain(...)` |
| Dynamic JVM TI agent | After the JVM is already running | Attach API or corresponding tool | `Agent_OnAttach(...)` |

JEP 451 focuses on loading agents after the JVM is already running. Explicitly configured agents from the start of the process remain the appropriate approach when the application or deployment environment knows in advance which instrumentation tools are needed.

## 3. Startup Java agent with -javaagent

A startup Java agent is declared on the command line:

```shell
java -javaagent:observability-agent.jar=service=orders -jar app.jar
```

The main manifest of the agent JAR must declare `Premain-Class`:

```text
Manifest-Version: 1.0
Premain-Class: com.example.agent.ObservabilityAgent
Can-Retransform-Classes: true
```

The JVM invokes the `premain` method before calling the application's `main`. The agent can receive `Instrumentation` to register a transformer or use supported features:

```java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class ObservabilityAgent {
    public static void premain(String agentArgs, Instrumentation instrumentation) {
        System.out.println("Agent options: " + agentArgs);
        instrumentation.addTransformer(new ObservabilityTransformer(), true);
    }
}
```

`ObservabilityTransformer` in the example is the agent's class implementing `ClassFileTransformer`. The example focuses on the `premain` entry point; a production transformer must handle bytecode properly, avoid modifying unnecessary classes, and not slow down class loading.

An agent can provide an overload `premain(String, Instrumentation)` or `premain(String)`. If both are present, the JVM prioritizes the overload that accepts `Instrumentation`. Multiple `-javaagent` options can be declared on the same command line; the `premain` methods are invoked in the order the agents appear.

## 4. Startup JVM TI agent with -agentlib and -agentpath

A JVM TI agent is a native library, typically written in C/C++. It can be loaded at startup using:

```shell
java -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=*:5005 -jar app.jar
```

The example using `jdwp` illustrates a JVM TI agent bundled with the JDK. For custom native agents, `-agentlib:<name>` searches for the library according to platform search rules; `-agentpath:<path>` specifies a concrete library path:

```shell
java -agentpath:/opt/agents/libmonitor.so=mode=observe -jar app.jar
```

These startup agents are loaded as part of the JVM configuration from the beginning and do not fall under the dynamic loading case warned about by JEP 451. In operations, you must still validate native libraries, verify architecture/OS/JDK compatibility, and restrict file access permissions.

## 5. Dynamic Java agent and the agentmain method

A dynamic Java agent is introduced into a running JVM. The agent JAR must declare `Agent-Class` in its manifest and have an `agentmain` method:

```text
Manifest-Version: 1.0
Agent-Class: com.example.agent.LiveDiagnosticsAgent
Can-Retransform-Classes: true
```

```java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class LiveDiagnosticsAgent {
    public static void agentmain(String agentArgs, Instrumentation instrumentation) {
        System.out.println("Dynamic agent options: " + agentArgs);
        instrumentation.addTransformer(new DiagnosticsTransformer(), true);
    }
}
```

The JVM invokes `agentmain` when the agent is loaded into a running process. This method should initialize what is needed and return; it should not block the attach operation for a long time or perform heavy synchronous work directly inside the entry point.

An agent JAR can declare both `Premain-Class` and `Agent-Class` if it wants to support both startup and dynamic loading. When using `-javaagent`, the JVM invokes `premain`; when attaching to a running JVM, the JVM invokes `agentmain`.

## 6. Attach API and dynamic agent loading example

In the JDK, `com.sun.tools.attach.VirtualMachine` belongs to the `jdk.attach` module. A tool can attach to a running JVM, request loading an agent JAR, and then detach:

```java
import com.sun.tools.attach.VirtualMachine;

public class AttachAgent {
    public static void main(String[] args) throws Exception {
        String targetPid = args[0];
        String agentJar = args[1];
        String agentOptions = "mode=observe";

        VirtualMachine vm = VirtualMachine.attach(targetPid);
        try {
            vm.loadAgent(agentJar, agentOptions);
        } finally {
            vm.detach();
        }
    }
}
```

Compile and run the attach tool in an environment that includes the `jdk.attach` module:

```shell
javac --add-modules jdk.attach AttachAgent.java
java --add-modules jdk.attach AttachAgent 12345 diagnostics-agent.jar
```

`12345` is an illustrative PID of the target JVM. The user running the tool must have appropriate attach permissions according to the operating system and runtime policy. Attach can fail if the target JVM does not support it, the process has restricted permissions, the attach mechanism is disabled, or the agent fails to initialize.

Dynamic attach is useful for diagnostics after an application is already running, but it also allows modifying code in a process without restarting. This is precisely the capability JEP 451 aims to clarify and place under more explicit approval.

## 7. New warnings in JDK 21 under JEP 451

When a Java agent or JVM TI agent is dynamically loaded into a running JVM without `-XX:+EnableDynamicAgentLoading` enabled, HotSpot emits a warning to standard error. Typical output:

```text
WARNING: A Java agent has been loaded dynamically (...)
WARNING: If a serviceability tool is in use, please run with -XX:+EnableDynamicAgentLoading to hide this warning
WARNING: If a serviceability tool is not in use, please run with -Djdk.instrument.traceUsage for more information
WARNING: Dynamic loading of agents will be disallowed by default in a future release
```

The message may vary slightly depending on the agent type, JDK provider, and update version. Key takeaways:

- An agent has been loaded into a running JVM.
- The JDK reminds the operator to confirm that loading the agent is intentional.
- If this is an authorized serviceability tool, you can explicitly opt in with a JVM flag.
- If you do not know which component loaded the agent, you can enable tracing to find where the Instrumentation API is being used.

In JDK 21, dynamic loading is still allowed by default; the warning prepares for a future policy change and does not mean the agent was blocked. Agents loaded at startup via command-line options do not emit this warning.

## 8. EnableDynamicAgentLoading: allowing or disabling dynamic loading

On HotSpot, the `EnableDynamicAgentLoading` option controls dynamic agent loading:

| Option | Behavior in JDK 21 |
|---|---|
| Unspecified | Dynamic loading is allowed; when an agent is loaded dynamically, the JVM emits a warning |
| `-XX:+EnableDynamicAgentLoading` | Opt in to allow dynamic agent loading and suppress the warning |
| `-XX:-EnableDynamicAgentLoading` | Disallow dynamic loading of agents into a running JVM |

Explicitly allow when operational tools actually need to attach:

```shell
java -XX:+EnableDynamicAgentLoading -jar app.jar
```

Disable dynamic loading to test whether the application and tools still work when agents cannot be attached after startup:

```shell
java -XX:-EnableDynamicAgentLoading -jar app.jar
```

This flag must be set when launching the target JVM. Adding the flag to the command line of the attach program does not change the policy of the target process. This is a HotSpot implementation option, not a portable Java SE API that applies uniformly across every JVM implementation.

You should not mechanically add `-XX:+EnableDynamicAgentLoading` just to silence the warning. First determine which agent is being loaded, what requests it, and why it cannot be loaded at startup. If the agent is a necessary, managed component, opting in is an intentional operational decision; if the agent appears unexpectedly, investigate rather than hiding the warning.

## 9. Tracing components that use the Instrumentation API

JDK 21 provides the `jdk.instrument.traceUsage` system property. When enabled, using APIs in `java.lang.instrument` generates trace messages and stack traces, helping identify the library or component calling the instrumentation API:

```shell
java -Djdk.instrument.traceUsage -jar app.jar
```

Or:

```shell
java -Djdk.instrument.traceUsage=true -jar app.jar
```

This property is for investigation; it does not enable or disable dynamic loading and does not by itself prevent agents from being loaded. It can produce substantial log output if the application or a library frequently calls the Instrumentation API; enable it only when needed to trace the source of usage.

The trace can help locate libraries such as agent frameworks, profilers, or mocking tools that use the Instrumentation API. For native JVM TI agents that do not go through the Java Instrumentation API, this property does not replace the native agent's own logs or diagnostic mechanisms.

## 10. Why does the JDK change the policy?

JEP 451 balances two goals:

- **Serviceability:** profilers, debuggers, monitoring, and diagnostic tools sometimes need to attach to a running JVM to collect information or instrument code without restarting.
- **Integrity by default:** applications and operators should know in advance which code has the privilege to modify bytecode in a process. Allowing another process to silently attach and load an agent can alter an application's behavior after it has started.

Loading agents at startup makes deployments easier to inventory: agents appear in the command line, container/service configuration, or application manifest. Dynamic attach still has a role in serviceability, but it should be explicitly allowed rather than remaining an unnoticed default capability.

This change does not remove the Java Instrumentation API, does not ban startup agents, and does not stop all profilers/debuggers from working. Tools can transition to startup agents, or require operators to opt in when dynamic attach is genuinely necessary.

## 11. How to prepare applications and tools

When upgrading an application to JDK 21, inventory agents and how they are loaded:

1. Inspect service command lines for `-javaagent`, `-agentlib`, and `-agentpath`.
2. Identify libraries or plugins that use the Attach API to self-attach to the current JVM or attach to another JVM.
3. Test with `-Djdk.instrument.traceUsage` if you need to trace components using `java.lang.instrument`.
4. Test with `-XX:-EnableDynamicAgentLoading` in test environments to detect dependencies on dynamic loading.
5. For permanently needed agents, configure them at startup if the tool supports it.
6. If dynamic attach is needed in production, document the reason, tool owner, access permissions, and approval process; intentionally enable `-XX:+EnableDynamicAgentLoading` on the target JVM.
7. Update agents/tools to JDK 21-compatible versions and test the redefine/retransform features the agent requires.

Example startup agent configuration for an application:

```shell
java -javaagent:/opt/agents/apm-agent.jar=service=checkout -jar checkout-service.jar
```

Example testing without depending on dynamic attach:

```shell
java -XX:-EnableDynamicAgentLoading -jar checkout-service.jar
```

If the application still starts and executes required functionality in the second configuration, that is a good sign of compatibility with stricter policies in the future. However, separately verify diagnostic tools used by operations teams; they may require startup agents or an authorized attach procedure.

## 12. Common misconceptions

| Misconception | Reality |
|---|---|
| JDK 21 has already banned dynamic agent loading | JDK 21 still allows it by default but emits a warning when an agent is loaded into a running JVM |
| Every agent emits a warning | Agents loaded at startup via command-line options do not trigger a warning under JEP 451 |
| `-XX:+EnableDynamicAgentLoading` is a way to load an agent | This is an opt-in flag for the dynamic loading policy; an attach tool still needs to load the agent |
| `-Djdk.instrument.traceUsage` blocks agents | This property only traces usage of the Instrumentation API; it does not block dynamic loading |
| `-XX:-EnableDynamicAgentLoading` blocks `-javaagent` | This flag controls dynamically loading agents into a running JVM; startup agents remain supported |
| JEP 451 removes the Instrumentation API | The JEP changes dynamic loading warnings/policy; it does not remove the instrumentation API |
| A warning proves an agent is malicious | The warning only indicates an agent was loaded dynamically; verify its origin and purpose |
| You can add the flag to the attach process to alter the target JVM | The flag must be placed on the target JVM's command line at startup |

## 13. Operational and security notes

- Only allow agents from trusted sources whose signatures, checksums, versions, and distribution permissions have been verified.
- Protect access to PIDs, the Attach API, serviceability sockets/endpoints, and directories containing agent JARs/native libraries.
- Do not allow untrusted users or workloads to overwrite agent JARs on the service's filesystem.
- Prefer startup agents for permanent monitoring/profiling so configurations are managed alongside the application.
- Reserve dynamic attach for necessary diagnostic situations with an approval process.
- Evaluate the impact of transformers on startup, class loading, CPU, latency, and framework compatibility.
- Do not enable `-XX:+EnableDynamicAgentLoading` just to hide warnings if you have not yet identified what is loading the agent.

## 14. JDK 21 adoption checklist

- Distinguish startup Java agents (`-javaagent`) from startup JVM TI agents (`-agentlib`, `-agentpath`).
- Understand `premain` as the startup entry point and `agentmain` as the dynamic Java agent entry point.
- Verify the manifest has `Premain-Class` or `Agent-Class` matching the loading mechanism.
- Recognize the JEP 451 warning when an agent is loaded into a running JVM.
- Know that dynamic loading is still allowed by default on HotSpot JDK 21.
- Use `-XX:+EnableDynamicAgentLoading` when you have decided to opt in for dynamic attach.
- Use `-XX:-EnableDynamicAgentLoading` in test environments to detect dependencies.
- Use `-Djdk.instrument.traceUsage` to trace where the Java Instrumentation API is used when needed.
- Move permanent agents to startup configuration if the tool supports it.
- Verify agent trustworthiness and access permissions before deployment.

JEP 451 in JDK 21 does not remove agents or the Instrumentation API. The core change is warning when an agent is dynamically loaded into a running JVM and providing an opt-in/disable mechanism for applications to control this capability. Understanding both startup and dynamic loading paths helps development teams prepare tools, reduce unnecessary attach dependencies, and maintain JVM process integrity.

## References

- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)
- [JDK 21 Release Notes — Prepare to Disallow the Dynamic Loading of Agents](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
- [Java SE 21 API — Package java.lang.instrument](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Java SE 21 API — Instrumentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [Java SE 21 API — Attach API](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html)
