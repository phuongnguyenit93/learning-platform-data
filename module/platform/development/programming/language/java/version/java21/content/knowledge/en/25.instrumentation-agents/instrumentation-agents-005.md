# jdk.instrument.traceUsage for Tracing Instrumentation Usage

`jdk.instrument.traceUsage` is a JDK system property used for diagnosing usage of the `java.lang.instrument` API. When this property is enabled, calls to the Instrumentation API generate trace messages and stack traces. The stack traces help trace backward from operations such as transformer registration or retransformation to the agent, library, or tool that performed the action.

In Java 21, this property is especially useful when investigating dynamically loaded agent warnings under JEP 451. For example, a testing library or profiling tool may use the Attach API to load an agent into a running JVM. `jdk.instrument.traceUsage` helps locate the code using Instrumentation and determine whether that agent can be configured to start at launch via `-javaagent`.

This property only observes usage of `java.lang.instrument`; it does not enable or disable agent loading, is not a complete inventory of all agents in the JVM, and does not replace dynamic loading controls.

## 1. Instrumentation API and Java agents

Instrumentation allows an agent to work with the bytecode of Java classes being loaded or already loaded by the JVM. Tools such as profilers, coverage tools, mocking frameworks, and runtime monitoring can use this API to register transformers or modify class definitions within the limits allowed by the JVM.

A Java agent receives an `Instrumentation` object in one of two common ways:

- **Agent started with the JVM:** the JVM loads the agent via `-javaagent:<jar>` and calls the `premain` method.
- **Agent loaded into a running JVM:** an attach tool loads the agent JAR and the JVM calls the `agentmain` method.

The two launch mechanisms use different manifest attributes:

| Launch mechanism | Manifest attribute | Entry method |
|---|---|---|
| Startup agent via `-javaagent` | `Premain-Class` | `premain(String, Instrumentation)` or `premain(String)` |
| Dynamic agent via Attach API | `Agent-Class` | `agentmain(String, Instrumentation)` or `agentmain(String)` |

Example structure of a startup agent:

```java
import java.lang.instrument.Instrumentation;

public final class ExampleAgent {
    public static void premain(String options, Instrumentation instrumentation) {
        System.out.println("Example agent started at JVM startup");
        instrumentation.addTransformer(
                (loader, className, classBeingRedefined, protectionDomain, classfileBuffer) -> null);
    }
}
```

Example structure of a dynamic agent:

```java
import java.lang.instrument.Instrumentation;

public final class ExampleAgent {
    public static void agentmain(String options, Instrumentation instrumentation) {
        System.out.println("Example agent attached to running JVM");
        instrumentation.addTransformer(
                (loader, className, classBeingRedefined, protectionDomain, classfileBuffer) -> null,
                true);
    }
}
```

Both examples illustrate the entry method and registering a no-op transformer that does not modify bytecode (returning `null`). A real-world transformer must implement proper bytecode-processing logic; this empty transformer should not be used as production instrumentation code.

## 2. What does the jdk.instrument.traceUsage property do?

When `jdk.instrument.traceUsage` is enabled, the JDK prints trace messages and stack traces whenever the `java.lang.instrument` API is used. For example, the stack trace can help locate calls to methods such as:

- `Instrumentation.addTransformer(...)`.
- `Instrumentation.removeTransformer(...)`.
- `Instrumentation.retransformClasses(...)`.
- `Instrumentation.redefineClasses(...)`.
- Other Instrumentation APIs used by the agent.

The stack trace reveals the call path leading to the Instrumentation operation. From there, you can identify the package name, agent class, dependent library, or framework making the call.

This property is not limited to dynamic agents. A startup agent loaded with `-javaagent` can also generate traces when calling the Instrumentation API. Therefore, read the stack trace to distinguish `premain` context from `agentmain` or another execution thread.

`jdk.instrument.traceUsage` is a JDK-specific diagnostic property, not a Java SE API that applications can rely on as a portable contract across all JVM vendors. Trace behavior and output format should be verified on the actual JDK in use.

## 3. Enabling traceUsage at JVM startup

The most direct way is to pass the system property using `-D` when launching the application:

```bash
java -Djdk.instrument.traceUsage -jar application.jar
```

You can specify the value `true` explicitly:

```bash
java -Djdk.instrument.traceUsage=true -jar application.jar
```

If the application launches a startup agent, place the property alongside `-javaagent`:

```bash
java \
  -Djdk.instrument.traceUsage=true \
  -javaagent:monitoring-agent.jar=profile \
  -jar application.jar
```

JVM options must appear before `-jar` or the main class name. Enable the property during a diagnostic run to record Instrumentation usage from the beginning of the application lifecycle.

For applications launched by a service manager, container, or test runner, set the option in the JVM configuration of the exact Java process you want to observe. Setting the property on the orchestrating Maven/Gradle process does not guarantee it will be forwarded to a separate forked test JVM.

## 4. Reading traces to identify the agent or library

When a trace appears, follow the stack trace from the Instrumentation call toward the caller:

1. Find frames belonging to `java.lang.instrument` or JDK implementation classes to identify which API was invoked.
2. Find the first frame belonging to a non-JDK package; this is usually the agent class or library calling the API.
3. Inspect the frames above it to find the entry point, such as `premain`, `agentmain`, framework initialization code, or attach code.
4. Identify the JAR and dependency version owning that class using the classpath, dependency report, or deployment metadata.
5. Check configurations to determine whether the agent was declared via `-javaagent` or loaded after the JVM was already running.

Illustrative abridged stack trace (actual class names and order depend on the agent/JDK):

```text
java.lang.instrument.Instrumentation.addTransformer(...)
com.vendor.agent.TransformerInstaller.install(...)
com.vendor.agent.AgentMain.agentmain(...)
```

The `agentmain` frame suggests the agent was initialized via dynamic attach. If the stack trace goes through `premain`, the agent is performing the operation from the JVM startup path. This is an investigative clue; confirm it against the actual launch configuration and dependencies.

Do not simply look at a library name in the stack trace and conclude that library self-attaches agents. A framework may call an adapter, plugin, or another service provider; trace further up the frames and configuration to identify the component truly responsible.

## 5. Combining with JEP 451 dynamic agent warnings

JEP 451 was introduced in JDK 21 to prepare for strengthening JVM integrity. When a Java agent or JVM TI agent is loaded dynamically into a running JVM, HotSpot emits a warning. Agents started from the beginning via command-line options such as `-javaagent` or `-agentlib` do not trigger this dynamic loading warning.

The JDK 21 warning directs operators toward two different actions:

- If the dynamically loaded agent is necessary and approved behavior, you can explicitly opt in with `-XX:+EnableDynamicAgentLoading` on HotSpot. In JDK 21, this option allows dynamic loading and suppresses the warning.
- If you do not know why an agent was loaded dynamically, enable `-Djdk.instrument.traceUsage` to collect stack traces and find the component using Instrumentation.

The property and VM options serve different roles:

| Configuration | Type | Effect |
|---|---|---|
| `-Djdk.instrument.traceUsage` | System property | Traces usage of the `java.lang.instrument` API and prints stack traces |
| `-Djdk.instrument.traceUsage=true` | System property | Enables the same feature with an explicit value |
| `-XX:+EnableDynamicAgentLoading` | HotSpot VM option | Permits dynamic agent loading; suppresses the warning in JDK 21 |
| `-XX:-EnableDynamicAgentLoading` | HotSpot VM option | Rejects dynamic agent loading on HotSpot to test whether the application depends on this mechanism |
| `-javaagent:<jar>` | JVM launch option | Loads the agent at JVM startup |

`traceUsage` is neither a way to suppress warnings nor a way to enable dynamic loading. Conversely, `EnableDynamicAgentLoading` does not provide stack traces showing where Instrumentation is called.

## 6. Distinguishing startup agents and dynamic agents during investigation

A startup agent is declared directly on the command line or in the launcher configuration:

```bash
java -javaagent:observability-agent.jar -jar application.jar
```

The JVM calls `premain` before calling the application's `main`. With this approach, agents and startup ordering can be inspected from scripts, service definitions, container commands, or runtime configurations.

A dynamic agent is loaded after the JVM is already running. An external tool can use the Attach API to connect to the JVM and call `loadAgent`:

```java
import com.sun.tools.attach.VirtualMachine;

static void attachAgent(String pid, String agentJar) throws Exception {
    VirtualMachine vm = VirtualMachine.attach(pid);
    try {
        vm.loadAgent(agentJar, "diagnostic=true");
    } finally {
        vm.detach();
    }
}
```

This is code in the external attach process, not code running inside the agent. The API belongs to the JDK module `jdk.attach`; the attach mechanism depends on the platform, user permissions, and target JVM configuration. The agent JAR must declare `Agent-Class` and have an appropriate `agentmain`.

During investigation, combine traces with command lines and deployment configurations:

- If `-javaagent` is found, verify whether the agent is starting in the expected manner.
- If the stack trace shows `agentmain`, locate the tool or dependency calling the Attach API.
- If no matching Java frames are found, check whether the component uses a native JVM TI agent or another mechanism outside the scope of `java.lang.instrument` tracing.

## 7. Workflow for tracing Instrumentation in an application

A practical workflow can follow these steps:

1. **Confirm the warning:** record the JVM version, full warning text, and timestamp of occurrence.
2. **Enable tracing:** relaunch the diagnostic environment with `-Djdk.instrument.traceUsage=true`.
3. **Reproduce:** run tests, start the service, or perform the action that normally triggers the warning.
4. **Collect output:** save logs containing trace messages and stack traces, along with timestamps and runtime version.
5. **Identify the caller:** locate the agent class, `agentmain`/`premain`, package, and JAR in the stack.
6. **Trace the dependency source:** inspect dependency trees, plugins, test frameworks, profilers, APM agents, or developer tools.
7. **Choose a launch method:** if the agent is needed, prefer explicit startup configuration with `-javaagent` when the agent supports it; if unneeded, update or reconfigure the library causing the attach.
8. **Re-verify:** rerun with the new configuration and confirm unexpected traces/warnings no longer appear.

In test environments, mocking frameworks or bytecode generation tools may load an agent to support certain features. Do not immediately remove a dependency upon seeing a trace; first determine which feature needs the agent and the library's official configuration method.

## 8. What traceUsage does not do

`jdk.instrument.traceUsage` is a narrow diagnostic tool. It should not be treated as a complete audit log or a JVM protection mechanism.

- **Does not list all loaded agents:** it traces API usage, not an agent registry query API.
- **Does not trace only dynamic agents:** startup agents can also produce traces when calling the Instrumentation API.
- **Does not replace tracing for all of JVM TI:** the property covers `java.lang.instrument` usage, not a trace of every native JVM TI call.
- **Does not prevent agent loading:** the property does not alter dynamic loading permissions.
- **Does not verify agent trustworthiness:** deployers must still verify the origin and contents of agent JARs.
- **Does not prove no agent exists when no trace appears:** an agent may not have called traced APIs yet, may use native JVM TI, or may not have run during the observation window.

For a fuller picture, combine traces with command lines, service configurations, dependency inventories, warning logs, and attach permission controls.

## 9. Operational impact and log protection

Tracing can generate substantial output if an agent calls the Instrumentation API frequently. Capturing stack traces also adds diagnostic overhead compared to normal execution. Therefore:

- Enable it in development, testing, or a controlled diagnostic window.
- Keep tracing active only as long as needed to find the root cause; disable the property after investigation if no longer required.
- Monitor log volume and prevent unbounded output growth.
- Protect logs because stack traces can reveal internal class names, packages, JAR paths, and deployment structure.
- Do not expose diagnostic logs containing internal paths or details to public systems.

If continuous monitoring of active agents is required, use proper configuration management and inventory mechanisms; do not leave `traceUsage` enabled as a long-term auditing solution.

## 10. JDK version notes

`jdk.instrument.traceUsage` was documented in the JDK 21 Release Notes alongside the JEP 451 change. The core behavior remains useful when diagnosing applications using `java.lang.instrument`, though this is a JDK implementation property rather than a Java SE API guarantee across all JVMs.

JEP 451 outlines the direction of future dynamic agent loading policy changes in upcoming releases. Do not assume that merely running on Java 21 disables dynamic loading: on HotSpot JDK 21, dynamic loading remains allowed by default while emitting warnings; `-XX:-EnableDynamicAgentLoading` can be used to test running when dynamic attach is disallowed.

When running an application on newer JDKs or other JVM vendors, check the release notes and documentation for that exact runtime regarding `jdk.instrument.traceUsage`, `EnableDynamicAgentLoading`, and the Attach API. Separate three questions: whether API usage is traced, whether dynamic agents are allowed to load, and when the agent is started.

## 11. Summary

`-Djdk.instrument.traceUsage` or `-Djdk.instrument.traceUsage=true` enables trace messages and stack traces for `java.lang.instrument` API usage. When an agent or library calls Instrumentation, the stack trace helps locate the responsible package, class, and call path. This is a useful tool for investigating dynamically loaded agents after a JEP 451 warning or for understanding startup agent activity.

Distinguish this property from `-XX:+/-EnableDynamicAgentLoading` and `-javaagent`: one observes API usage, one controls dynamic loading on HotSpot, and one loads an agent at JVM startup. Use tracing within a controlled diagnostic window, protect logs, and re-verify configurations after identifying the relevant agent or dependency.

## References

- [JDK 21 Release Notes — Warning Printed When an Agent Is Loaded into a Running VM](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html) — describes `jdk.instrument.traceUsage`, dynamic agent warnings, and `EnableDynamicAgentLoading`.
- [JEP 451: Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451) — goals, warnings, and policy direction for dynamic agent loading.
- [Java SE 21 API — java.lang.instrument package](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/package-summary.html) — startup agents, dynamic agents, manifest attributes, and entry methods.
- [Java SE 21 API — Instrumentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/Instrumentation.html) — Instrumentation operations an agent can invoke.
- [Java SE 21 API — Attach API VirtualMachine](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html) — attaching to a running JVM and loading agents.
