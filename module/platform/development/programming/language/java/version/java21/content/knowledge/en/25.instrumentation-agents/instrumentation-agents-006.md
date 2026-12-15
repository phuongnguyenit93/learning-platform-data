# Testing Applications When Dynamic Agent Loading Is Disallowed

Java agents and JVMTI agents can modify bytecode or observe internal JVM activity. An agent can be loaded at JVM startup, or loaded into a running JVM via the attach mechanism. The latter is called *dynamic agent loading* and can alter an application's behavior after the process has already started.

JEP 451 was introduced in Java 21 to prepare for restricting dynamic agent loading toward integrity by default. On HotSpot JDK 21, dynamic loading is still allowed by default, but the JVM emits a warning when an agent is dynamically loaded. You can run an application with `-XX:-EnableDynamicAgentLoading` to test the case where loading agents after startup is disallowed. This is an important way to uncover test frameworks, mocking libraries, or observability tools that silently depend on self-attach.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish agents loaded at JVM startup from dynamically loaded agents.
- Explain Java 21's changes under JEP 451.
- Use `-XX:-EnableDynamicAgentLoading` to test applications and test suites.
- Identify libraries or tools using the Attach API to load agents.
- Distinguish disallowing dynamic agent loading from disabling the entire Attach Mechanism.
- Configure test JVMs to detect dependencies on dynamic attach.
- Move required agents to startup loading via `-javaagent`, `-agentlib`, or `-agentpath` when tools support it.
- Verify that the application still functions properly when dynamic agent loading is rejected.

## 1. Agents can be loaded at two points in time

Java instrumentation agents typically implement `premain` or `agentmain` through `java.lang.instrument`. Native JVMTI agents have corresponding entry points per the JVMTI contract.

### 1.1. Loading an agent at JVM startup

The agent is specified on the command line before the application starts:

```bash
java -javaagent:observability-agent.jar -jar application.jar
```

The JVM loads the agent before calling `main()` and invokes the Java agent's `premain` method. Native agents can be loaded at startup using `-agentlib` or `-agentpath`.

Startup loading has the advantage that the application owner explicitly declares the agent in the launch command or deployment configuration. The agent is selected before the application begins processing work.

### 1.2. Loading an agent into a running JVM

An external process—or the application itself if the runtime permits self-attach—can use the Attach API to connect to a running JVM and request loading an agent:

```java
import com.sun.tools.attach.VirtualMachine;

static void loadAgent(String pid) throws Exception {
    VirtualMachine vm = VirtualMachine.attach(pid);
    try {
        vm.loadAgent("runtime-agent.jar");
    } finally {
        vm.detach();
    }
}
```

For Java instrumentation agents, dynamic loading invokes `agentmain` instead of `premain`. The Attach API also provides methods to load a native agent library or path. Self-attach may be subject to additional runtime restrictions and should not be assumed always enabled. Some libraries attach to the current JVM to install an agent for mocking, profiling, or instrumentation without the user noticing from the command line.

### 1.3. Comparison

| Characteristic | Startup loading | Dynamic loading |
|---|---|---|
| Timing | Before the application runs | After the JVM has started |
| Java agent entry point | `premain` | `agentmain` |
| How requested | `-javaagent` | Attach API, e.g., `VirtualMachine.loadAgent()` |
| Native JVMTI agent | `-agentlib` or `-agentpath` | Attach API loading library/path |
| Blocked by `-XX:-EnableDynamicAgentLoading` | No | Yes |
| Common purpose | Agents pre-declared by deployment | Tools attaching or libraries self-installing instrumentation at runtime |

Disabling dynamic loading does not mean disabling all instrumentation. Agents loaded at startup remain permitted under this mechanism.

## 2. Java 21 changes under JEP 451

JEP 451 is titled *Prepare to Disallow the Dynamic Loading of Agents*. Its goal is to move applications gradually toward a state that protects integrity by default: agent code cannot be arbitrarily injected into a running JVM without the application owner's permission.

On HotSpot JDK 21:

- Dynamic agent loading remains enabled by default to preserve compatibility.
- The JVM emits a warning when a Java agent or JVMTI agent is loaded dynamically.
- `-XX:+EnableDynamicAgentLoading` indicates the application owner explicitly permits dynamic loading and suppresses the corresponding warning.
- `-XX:-EnableDynamicAgentLoading` rejects dynamic agent loading and can be used to test application behavior if dynamic loading is no longer allowed.
- Startup agents via `-javaagent`, `-agentlib`, or `-agentpath` are unchanged by JEP 451.

An example warning typically reads similarly to:

```text
WARNING: A Java agent has been loaded dynamically (...)
WARNING: If a serviceability tool is in use, please run with -XX:+EnableDynamicAgentLoading to hide this warning
WARNING: If a serviceability tool is not in use, please run with -Djdk.instrument.traceUsage for more information
WARNING: Dynamic loading of agents will be disallowed by default in a future release
```

Exact wording may vary by JDK vendor or update release. Do not handle the warning by mechanically adding `-XX:+EnableDynamicAgentLoading`; first identify which agent is being loaded and why.

### 2.1. Running the JVM with dynamic agent loading disabled

To test the application:

```bash
java -XX:-EnableDynamicAgentLoading -jar application.jar
```

If a component attempts to load an agent after startup, that operation will fail. The error may surface as an exception from the Attach API or an error message raised by the library calling attach. Inspect the root cause rather than checking only for a single fixed exception string.

On JDK 21, this flag is an active way to simulate the stricter policy toward which JEP 451 is heading. When moving to another JDK or another vendor, check the target runtime's release notes and documentation to confirm defaults and corresponding configuration options.

## 3. Why test with dynamic loading disallowed?

An application may run normally in development while depending on dynamic agent loading through an indirect dependency. When the runtime rejects attach, failures might appear only in certain tests or rarely executed features.

Common dependency sources:

- Mocking frameworks needing to instrument classes, methods, or constructors at runtime.
- Bytecode manipulation libraries self-installing an agent upon initialization.
- Profilers or diagnostic tools attaching to the process to load an agent.
- APM or tracing integrations with a post-startup attach mode.
- Persistence or runtime enhancement frameworks installing an agent to transform classes.
- Test plugins self-attaching to a test JVM fork to collect coverage or instrumentation.

Not every tool in these categories requires dynamic loading. Many support startup agents or do not require an agent at all. Check the exact version, configuration, and execution mode of the dependency in use.

Testing with dynamic loading disabled helps answer these questions:

1. Does the application start and serve its primary features without dynamically attached agents?
2. Does the test suite depend on a library's self-attach?
3. Which agents are genuinely required and can be loaded at startup?
4. Can an optional instrumentation feature be replaced with an API or configuration that needs no agent?
5. Are operational tools using dynamic agent loading as a required part of their workflow?

## 4. Distinguishing related JVM flags

Do not confuse disabling dynamic agent loading with disabling the Attach Mechanism:

| Flag | Effect | Primary impact |
|---|---|---|
| `-XX:-EnableDynamicAgentLoading` | Rejects loading agents into a running JVM | Prevents dynamic Java/JVMTI agent loading |
| `-XX:+EnableDynamicAgentLoading` | Explicitly allows dynamic agent loading | Permits agent attach and avoids JEP 451 warnings on JDK 21 |
| `-XX:+DisableAttachMechanism` | Disables HotSpot's Attach Mechanism | Can prevent tools needing attach, including some diagnostic commands, from connecting |
| `-Djdk.instrument.traceUsage` | Prints traces when `java.lang.instrument` APIs are used | Helps identify components using the instrumentation API |

`-XX:-EnableDynamicAgentLoading` does not mean disabling all JVM diagnostic capabilities. The Attach Mechanism and dynamic agent loading are two distinct layers. If the goal is solely to verify that the application does not load agents dynamically, use the `EnableDynamicAgentLoading` flag rather than disabling attach altogether.

`-Djdk.instrument.traceUsage` is a diagnostic tool, not an agent-blocking flag. It helps trace where the instrumentation API is used; it does not replace running tests with dynamic loading disabled.

## 5. Application testing workflow on Java 21

Test in multiple layers to clearly determine whether an agent originates from the application, test framework, or operational tooling.

### 5.1. Startup testing and smoke tests

Launch the application with dynamic agent loading rejected:

```bash
java -XX:-EnableDynamicAgentLoading -jar application.jar
```

After the application starts, run smoke tests covering primary functions:

- Initialize dependencies and connect to external services.
- Process a representative request.
- Execute a background task.
- Emit logs, metrics, and traces as configured.
- Shut down the application through the normal shutdown flow.

If the application fails immediately at startup, inspect the stack trace to find the dependency initializing the dynamic agent. If only one feature fails, inspect the code path triggered by that feature.

### 5.2. Testing the entire test suite in forked JVMs

JVM flags must be passed when the test process starts. This policy cannot be changed via `System.setProperty()` after the JVM is already running.

With Maven Surefire, add the flag to the forked JVM:

```xml
<plugin>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <argLine>-XX:-EnableDynamicAgentLoading</argLine>
    </configuration>
</plugin>
```

If the build already uses `argLine` for JaCoCo or another startup agent, merge the arguments rather than overwriting existing configuration. For example, retain the build-managed placeholder and append the test flag:

```xml
<argLine>${argLine} -XX:-EnableDynamicAgentLoading</argLine>
```

Confirm that the actual build placeholder is initialized properly; example configurations must be adapted to plugin versions and how JaCoCo is integrated.

With Gradle Groovy DSL:

```groovy
tasks.withType(Test).configureEach {
    jvmArgs("-XX:-EnableDynamicAgentLoading")
}
```

With Gradle Kotlin DSL:

```kotlin
tasks.withType<Test>().configureEach {
    jvmArgs("-XX:-EnableDynamicAgentLoading")
}
```

Run the project's exact test task and inspect logs to confirm test workers actually receive the flag. Some plugins run tests in separate processes or spawn child JVMs; apply the flag to every relevant process.

### 5.3. Verifying startup agents still function

If the application needs an approved agent from startup, you can combine the startup agent with disallowing dynamic loading:

```bash
java \
  -XX:-EnableDynamicAgentLoading \
  -javaagent:approved-agent.jar \
  -jar application.jar
```

The startup agent is still loaded before `main()`. This test confirms the application does not need dynamic attach outside the pre-declared agent list.

If the goal is to verify the application requires no Java agents at all, run an additional pass without `-javaagent`, `-agentlib`, or `-agentpath`. Those two test goals are distinct.

## 6. Finding the component performing dynamic attach

### 6.1. Reading the JEP 451 warning

On Java 21, run the application under default settings and capture standard error. Dynamic loading warnings usually state the name or location of the loaded agent JAR. This is the first clue to identify the dependency.

Do not ignore the warning simply because the application still runs. Record:

- Agent name or JAR/library path.
- Timestamp when the warning appeared.
- Test or feature running at the time.
- Related direct/transitive dependencies.
- Whether the agent was loaded by the application, test framework, or an external tool.

### 6.2. Using `-Djdk.instrument.traceUsage`

To trace where the instrumentation API is used, run the JVM with:

```bash
java -Djdk.instrument.traceUsage -jar application.jar
```

Or enable this property in the test JVM:

```text
-Djdk.instrument.traceUsage=true
```

The JVM prints trace/stack information when `java.lang.instrument.Instrumentation` APIs are used. Use the stack trace to trace back to the calling library and determine its purpose.

This property is an investigative tool. It does not guarantee detecting every attach activity at every layer, especially when a component calls the Attach API without going through the instrumentation usage paths tracked by the trace. Combine it with warnings, dependency trees, and tool configurations.

### 6.3. Inspecting the dependency tree

When stack traces point to an intermediate library, inspect the dependency tree of the runtime or test configuration to identify the resolved version:

```bash
# Maven
mvn dependency:tree

# Gradle
./gradlew dependencies --configuration testRuntimeClasspath
```

Look for dependencies related to bytecode instrumentation, the Attach API, agent loaders, or mocking. Verify the version and operating modes in the library's official documentation.

Do not remove a dependency solely based on its artifact name. A library may offer multiple features where only one specific mode requires dynamic loading.

## 7. Handling dependencies that require instrumentation

Once the component needing an agent is identified, there are several paths forward.

### 7.1. Switching to a startup agent

If the tool supports startup loading, configure the agent explicitly in the test JVM or application process:

```bash
java \
  -javaagent:approved-agent.jar \
  -XX:-EnableDynamicAgentLoading \
  -jar application.jar
```

The agent is loaded via `premain` and does not need the Attach API after startup. This suits profiling, coverage, APM, or bytecode instrumentation tools that support startup agents.

For test frameworks needing an auxiliary agent, configure it in the test JVM instead of letting the library self-attach. Use the exact agent version required by the framework and check agent ordering/configuration per the vendor's documentation.

### 7.2. Using agent-free features if available

Some libraries offer multiple modes: runtime instrumentation mode, proxy/interface mode, code generation mode, or modes requiring no class transformation. If business requirements do not need special agent capabilities, choose a lower-privilege mode.

For example, when tests can mock via interfaces or dependency injection, there is no need to enable modes requiring static/final/constructor instrumentation if the project does not need those capabilities. Decisions must be based on the APIs and limitations of the specific framework.

### 7.3. Upgrading or reconfiguring the library

Check release notes for versions that support startup agents or no longer require self-attach in the target environment. Do not assume every upgrade removes dynamic loading; verify by running tests with the disallow flag.

If a library has no supported mode when dynamic loading is disabled, re-evaluate tool choice or accept a policy allowing dynamic agents in a controlled environment. Do not hide the issue by removing the flag from CI without documenting the reason.

## 8. Tools commonly worth checking

The categories below may involve agents; exact modes depend on version and configuration:

| Category | Questions to verify |
|---|---|
| Mocking/bytecode library | Does it self-attach to instrument classes? Does it support startup `-javaagent`? |
| Coverage tool | Is the agent loaded at JVM startup or does a plugin attempt to attach after tests begin? |
| APM/tracing agent | Is the agent declared in the startup command or installed via attach? |
| Profiler | Does the tool use JFR/JMX/diagnostic commands or must it dynamically load a native/Java agent? |
| Runtime enhancement | Are classes enhanced at build time, startup, or via a dynamic agent? |
| IDE/debugger | Which features require an agent and which only require Attach API/diagnostic commands? |

Do not conclude a tool is definitely compatible or incompatible solely from its product name. Check documentation for the version in use and test in a JVM with `-XX:-EnableDynamicAgentLoading`.

## 9. Dynamic agent loading and the Attach Mechanism are two different policies

A JVM can allow tools to attach to query information or send diagnostic commands while rejecting dynamic agent loading. Conversely, disabling the entire Attach Mechanism can break operational tools that need to connect to the JVM.

Therefore:

- Use `-XX:-EnableDynamicAgentLoading` when you want to test that the application does not depend on dynamic Java/JVMTI agents.
- Only consider `-XX:+DisableAttachMechanism` when operational policy requires disabling the Attach Mechanism completely and the impact on JFR, `jcmd`, debuggers, profilers, and management tools has been evaluated.
- Do not add both flags merely to "increase security" without determining actual requirements and impact.

`jcmd` has many diagnostic commands that are not dynamic agent loading. However, certain commands or specific tools may require loading an agent; verify specific behavior rather than inferring from the fact that they use attach.

## 10. Recommended testing matrix

| JVM configuration | Objective | Expected result |
|---|---|---|
| Java 21 default | Detect dynamic loading warnings | If a dynamic agent exists, the JVM warns under JEP 451 |
| `-Djdk.instrument.traceUsage` | Locate instrumentation API usage | Traces help identify callers when the API is used |
| `-XX:-EnableDynamicAgentLoading` | Verify independence from dynamic loading | Apps/tests not needing dynamic agents still run; dynamic load attempts are rejected |
| `-XX:-EnableDynamicAgentLoading -javaagent:approved.jar` | Verify pre-declared startup agents | `premain` still runs; dynamic loading remains rejected |
| No startup agent and dynamic loading disabled | Verify functionality independent of agents | Core features still operate as required |

Run these configurations in the same environment with the same test data for comparison. Record failing tests, stack traces, agent paths, and dependency versions.

## 11. Checklist for adding tests to CI

- Identify the exact JDK vendor and JDK 21 version used in CI.
- Add `-XX:-EnableDynamicAgentLoading` to all test JVM forks under verification.
- Confirm test plugins do not spawn child JVMs missing the flag.
- Run application smoke tests with dynamic loading disabled.
- Capture JEP 451 warnings under default settings to identify dynamically loaded agents.
- Use `-Djdk.instrument.traceUsage` when needed to locate instrumentation API callers.
- Inspect the dependency tree of runtime and test classpaths.
- Classify agents: approved startup agents, dynamic agents requiring changes, or tools no longer needed.
- Configure startup agents explicitly if tools support it.
- Keep separate tests for the no-agent case if that is a product requirement.
- Verify results on the target JDK when upgrading runtimes; do not assume defaults are identical across versions.
- Do not suppress warnings or remove test flags merely to make the pipeline green without addressing root causes.

## 12. Design principles

- Prefer declaring necessary agents right at JVM startup.
- Use `-XX:-EnableDynamicAgentLoading` to test that applications and test suites do not depend on dynamically attached agents.
- Treat JEP 451 warnings as signals requiring investigation, not messages to ignore.
- Use `-Djdk.instrument.traceUsage` to help locate instrumentation API usage.
- Distinguish `-XX:-EnableDynamicAgentLoading` from `-XX:+DisableAttachMechanism`; the two flags have different scopes of impact.
- Inspect each version of mocking, profiling, APM, and enhancement tools rather than guessing from library names.
- Keep approved startup agents intact when testing the disallowed dynamic loading policy.
- Re-enable dynamic loading only when there is a specific need, approved by the application owner, with explicit deployment configuration.
- Test on the actual JDK/vendor and review release notes when upgrading versions.

Testing with dynamic agent loading disabled uncovers hidden instrumentation dependencies before they become operational failures or compatibility issues during JDK upgrades. On Java 21, `-XX:-EnableDynamicAgentLoading` provides a direct way to verify this policy, while startup agents can still be transparently declared via the command line.

## References

- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451): goals, warnings, and dynamic agent loading policy.
- [Oracle — JDK 21 Release Notes, Prepare to Disallow the Dynamic Loading of Agents](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html): Java 21 defaults, `EnableDynamicAgentLoading`, and `jdk.instrument.traceUsage`.
- [Java SE 21 API — `Instrumentation`](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): Java agent instrumentation API.
- [Java SE 21 API — `VirtualMachine`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html): Attach API and loading agents into a running JVM.
- [Java SE 21 API — `java.lang.instrument` package](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/package-summary.html): startup and dynamic Java agent contracts.
- [Java SE 21 — The `java` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): JVM launch options, including supported startup agents and HotSpot options.
