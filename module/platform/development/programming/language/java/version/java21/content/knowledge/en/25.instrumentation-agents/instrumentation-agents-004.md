# Identifying Testing or Observability Libraries That Self-Attach Agents

## 1. Why do libraries self-attach agents?

A Java agent is a component that runs inside the JVM and can observe or modify application bytecode. Agents are commonly used for profilers, APMs, testing tools, coverage, advanced mocking, and runtime diagnostic tools.

Some libraries do not require users to configure an agent at JVM startup. Instead, when a feature is first used, the library locates or bundles an agent and **attaches to the running JVM** to install a transformer or perform instrumentation. This mechanism is commonly called dynamic attach or self-attach, even though the library may spawn a child process to perform the attach operation against the target JVM.

For example, some versions/configurations of inline mocking libraries use the Byte Buddy agent to support mocking final classes, static methods, or constructors. Some profilers and observability tools also have a mode that attaches to a running process to begin instrumentation without restarting the application.

Not every testing or observability library self-attaches. Many tools use an agent loaded at JVM startup, or only use Java/JMX/JFR APIs without needing a Java agent. You need to identify the actual mechanism in use rather than guessing solely from the library name.

## 2. Distinguishing startup agents and dynamic attach

Java supports two common ways to launch an agent:

| Loading method | Timing | Manifest entry | Entry point |
|---|---|---|---|
| Startup Java agent | At JVM startup, before `main` | `Premain-Class` | `premain(...)` |
| Dynamic Java agent | After the JVM is already running | `Agent-Class` | `agentmain(...)` |

### 2.1. Startup agent via `-javaagent`

An agent can be specified directly on the command line:

```bash
java -javaagent:/opt/agents/observability-agent.jar -jar application.jar
```

The JAR must declare `Premain-Class` in its manifest. The JVM calls `premain` before calling the application's `main`:

```java
import java.lang.instrument.Instrumentation;

public final class StartupAgent {
    public static void premain(String arguments, Instrumentation instrumentation) {
        // Register ClassFileTransformer or initialize instrumentation.
    }
}
```

Multiple `-javaagent` options can be declared on the same command line. The JVM calls `premain` in the order the agents appear. Startup agents are the appropriate choice when the application or deployment environment knows in advance which agents are needed.

Native JVM TI agents can also be loaded at startup via `-agentlib` or `-agentpath`. Agents loaded with these startup options are not dynamic attach after the JVM is running.

### 2.2. Dynamic attach to a running JVM

For a dynamic Java agent, the JAR declares `Agent-Class` and the agent class has an `agentmain` method:

```java
import java.lang.instrument.Instrumentation;

public final class DynamicAgent {
    public static void agentmain(String arguments, Instrumentation instrumentation) {
        // Initialize the agent after the target JVM is already running.
    }
}
```

An attach tool can use the Attach API to connect to the target JVM process and load the agent:

```java
import com.sun.tools.attach.VirtualMachine;

static void attachAgent(String pid, String agentJar) throws Exception {
    VirtualMachine vm = VirtualMachine.attach(pid);
    try {
        vm.loadAgent(agentJar, "mode=test");
    } finally {
        vm.detach();
    }
}
```

This is code in the attach tool process, not code running inside the target application. The module containing this code needs access to `jdk.attach`. A library may hide these steps inside helper classes or a child process, so users only see the warning appear when running tests.

A JAR can declare both `Premain-Class` and `Agent-Class` simultaneously. Looking at the manifest alone is not enough to conclude how the agent was loaded; you need to inspect the command line, logs, and runtime traces.

## 3. Dynamic agent loading warning in Java 21

JEP 451 was introduced in JDK 21 to prepare for restricting dynamic agent loading in the future. In Java 21, dynamic loading is still allowed by default, but the JVM emits a warning when a Java agent or JVM TI agent is loaded into a running JVM.

An example warning may look like:

```text
WARNING: A Java agent has been loaded dynamically (/path/to/byte-buddy-agent.jar)
WARNING: If a serviceability tool is in use, please run with -XX:+EnableDynamicAgentLoading to hide this warning
WARNING: If a serviceability tool is not in use, please run with -Djdk.instrument.traceUsage for more information
WARNING: Dynamic loading of agents will be disallowed by default in a future release
```

The JAR path on the first line is an important clue: it tells you which agent was just loaded. If you see `byte-buddy-agent`, check the dependency tree to find which library pulls in Byte Buddy and triggers the attach mechanism.

Points to understand accurately:

- This is a warning about an agent loaded **after the JVM has started**.
- Agents loaded from the beginning via `-javaagent`, `-agentlib`, or `-agentpath` do not produce this dynamic loading warning.
- In Java 21, the warning does not mean the attach operation was blocked; the agent can still be loaded if the JVM permits it.
- The warning prepares for a security change in a future release, where dynamic loading is expected to be disabled by default.
- The warning usually identifies the agent by the path to the loaded JAR or native library.

Do not ignore the warning in CI simply because tests still pass. It may indicate a dependency relying on post-startup JVM modification capabilities that needs preparation before upgrading the JDK.

## 4. Identifying the library from the warning and stack trace

When the warning appears, start from the JAR path:

```text
WARNING: A Java agent has been loaded dynamically (/home/runner/.m2/repository/net/bytebuddy/byte-buddy-agent/1.x/byte-buddy-agent-1.x.jar)
```

This path identifies the agent artifact. It is not necessarily the direct library that test code calls. For example, tests might use Mockito, MockK, or another framework; that framework calls Byte Buddy; and the Byte Buddy agent is the JAR actually attached.

Distinguish three concepts:

1. **Agent artifact**: the JAR loaded into the JVM, e.g., `byte-buddy-agent`.
2. **Library triggering the attach**: the dependency calling the Attach API or an agent helper.
3. **Feature causing the attach**: for example, inline mocking, class redefinition, or starting a profiler.

To find the true root dependency, trace the stack trace and dependency graph instead of merely excluding the JAR shown in the warning.

## 5. Using `-Djdk.instrument.traceUsage` to find where the Instrumentation API is called

Java 21 provides the `jdk.instrument.traceUsage` system property. When enabled, calls to the `java.lang.instrument` API print trace messages and stack traces, helping identify the code path related to instrumentation.

Launch the application or test JVM with:

```bash
java -Djdk.instrument.traceUsage=true -jar application.jar
```

With Maven Surefire, you can pass the property to the test JVM via `argLine` configuration:

```xml
<configuration>
    <argLine>-Djdk.instrument.traceUsage=true</argLine>
</configuration>
```

If the build already uses `argLine` for JaCoCo or another agent, combine the property with the existing configuration; do not overwrite and lose JVM arguments added by plugins.

With Gradle, add the JVM argument for test workers:

```groovy
tasks.withType(Test).configureEach {
    jvmArgs '-Djdk.instrument.traceUsage=true'
}
```

Set the property on the exact JVM executing the tests. In environments with a Gradle daemon, separate test workers, Maven forks, or IDEs, the JVM receiving the property may differ from the JVM running the build tool.

When reading the trace:

- Look for classes outside the JDK, especially packages of mocking frameworks, bytecode libraries, or profilers.
- Follow the stack from the `Instrumentation` call back to the framework initializing the feature.
- Note the specific test class or operation that causes the agent to be triggered.
- Compare traces with the suspected feature enabled/disabled to determine which dependency actually requires instrumentation.

`jdk.instrument.traceUsage` is a diagnostic tool. It is not a way to allow attach and does not replace agent configuration. Once the cause is identified, remove this property from normal configurations if tracing is no longer needed.

This property tracks usage of the `java.lang.instrument` API; it is not a general tracer for every Attach API command or every native JVM TI agent. If the warning refers to a native JVM TI agent, use the library path in the warning, profiler/serviceability tool logs, and command lines to trace the loading source.

## 6. Finding dependencies that pull the agent into the test runtime

Agents are often transitive dependencies. Inspect the test runtime classpath instead of looking only at direct dependencies in the build file.

### 6.1. Maven

List test dependencies and find artifacts related to Byte Buddy:

```bash
mvn dependency:tree -Dscope=test -Dincludes=net.bytebuddy:*
```

If the warning names a different artifact, replace the filter with the corresponding group/artifact or inspect the full test dependency tree:

```bash
mvn dependency:tree -Dscope=test
```

Identify the parent dependency in the tree to see which framework brings the agent in. Do not directly exclude a transitive dependency when the framework still needs it; check the framework version and instrumentation configuration guide.

### 6.2. Gradle

Inspect the test runtime classpath:

```bash
./gradlew dependencies --configuration testRuntimeClasspath
```

Trace a specific dependency:

```bash
./gradlew dependencyInsight --dependency byte-buddy-agent --configuration testRuntimeClasspath
```

On Windows, you can use `gradlew.bat` instead of `./gradlew`. If the tests use a different configuration, substitute the exact configuration used by the test task.

### 6.3. Inspecting the JVM command line

`jcmd` can display the command line of a running JVM:

```bash
jcmd <pid> VM.command_line
```

If the agent appears as `-javaagent:...`, it is a startup agent. If the warning appears but the command line lacks a corresponding agent, that is a clue for dynamic attach; use `traceUsage` and logs to confirm.

The command line only shows startup arguments. It does not list all agents loaded after startup.

## 7. Inspecting the agent JAR manifest

The manifest shows which mechanisms the JAR is capable of starting with. You can read `META-INF/MANIFEST.MF` using `jar` or a small Java snippet:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.jar.Attributes;
import java.util.jar.JarFile;

static void inspectAgentManifest(Path jarPath) throws IOException {
    try (JarFile jar = new JarFile(jarPath.toFile())) {
        if (jar.getManifest() == null) {
            System.out.println("No manifest");
            return;
        }

        Attributes attributes = jar.getManifest().getMainAttributes();
        System.out.println("Premain-Class: " + attributes.getValue("Premain-Class"));
        System.out.println("Agent-Class: " + attributes.getValue("Agent-Class"));
        System.out.println("Can-Redefine-Classes: " + attributes.getValue("Can-Redefine-Classes"));
        System.out.println("Can-Retransform-Classes: " + attributes.getValue("Can-Retransform-Classes"));
    }
}
```

Meaning:

- `Premain-Class`: entry point for a startup Java agent via `-javaagent`.
- `Agent-Class`: entry point for a dynamic Java agent loaded into a running JVM.
- `Can-Redefine-Classes`: agent declares need to redefine classes.
- `Can-Retransform-Classes`: agent declares need to retransform classes.

If both `Premain-Class` and `Agent-Class` are present, the JAR can support both mechanisms. The manifest only describes capabilities; inspect the command line and runtime traces to determine which mechanism a specific run used.

## 8. Libraries commonly worth checking

Several categories of libraries may involve agent loading:

| Category | Examples or indicators | What to check |
|---|---|---|
| Bytecode manipulation | Byte Buddy, ASM-based instrumentation | Whether there is a separate agent artifact and code calling attach |
| Advanced mocking | Certain versions/configs of Mockito inline, MockK, or frameworks mocking final/static | Which feature triggers the inline mock maker; whether the framework supports a startup agent |
| Code coverage | JaCoCo or other coverage agents | Often configured at startup via `-javaagent`; verify command line and build plugins |
| APM/observability | OpenTelemetry Java agent, Elastic APM, or vendor agents | Loaded at startup via `-javaagent` or attached by an administration tool |
| Profiler/diagnostic | Profiler or serviceability tools | Intentionally attached when an operator starts a profiling session or triggered automatically by a dependency |

These names are investigative leads, not conclusions that every version performs dynamic attach. For example, JaCoCo typically runs as a startup agent configured by a build plugin; seeing JaCoCo in the test classpath does not by itself prove it causes a dynamic attach warning. Similarly, APM agents are usually deployed with `-javaagent`, though some tools have a separate attach mode.

For Mockito or MockK, behavior depends on version, mock maker, and test configuration. If the warning only appears when tests mock final classes, static methods, or constructors, check the inline mocking configuration and the Byte Buddy dependency used by the framework.

## 9. Distinguishing warnings from test failures

In Java 21, JEP 451 warnings typically do not fail tests immediately. Dynamic loading is still allowed by default, so tests may continue running and pass after printing the warning.

| Outcome | Interpretation |
|---|---|
| Warning appears, tests pass | An agent was loaded dynamically; identify the dependency and prepare for future JDK policies |
| No warning, tests pass | The agent may have been loaded at startup, no agent is used, or the attach code path did not run; insufficient alone to conclude there is no instrumentation |
| Warning followed by `AgentLoadException`/initialization error | Attach or agent initialization failed; check attach permissions, manifest, agent version, and JVM |
| Tests fail when dynamic loading is disabled | A feature depends on post-startup attach; switch to a startup agent or change dependency/configuration |

Do not silence a test failure merely by adding a flag to enable dynamic loading. First determine whether the agent is necessary, compatible with the JDK in use, and from a trusted source.

## 10. How to handle based on root cause

### 10.1. Library supports a startup agent

Prefer configuring the agent at JVM startup if the library documentation supports it. General example:

```bash
java -javaagent:/path/to/approved-agent.jar -jar application.jar
```

For tests, pass `-javaagent` to the exact test worker JVM or forked test process. Do not add it only to the Maven/Gradle daemon JVM if tests actually run in a separate process.

A startup agent must have `Premain-Class`. You cannot arbitrarily take any JAR with `Agent-Class` and use it with `-javaagent`; use the exact artifact and configuration method supported by the vendor.

### 10.2. Dynamic attach is intentional for operational tools

If an operator or serviceability tool needs to attach to a running JVM, you can explicitly opt in on HotSpot:

```bash
java -XX:+EnableDynamicAgentLoading -jar application.jar
```

In Java 21, this option allows dynamic loading and suppresses the corresponding warning. This is explicit approval for the ability to load agent code into a running JVM; it does not eliminate dynamic attach and does not replace evaluating the agent's trustworthiness.

Do not enable this flag globally just to keep logs clean if you do not yet know which library is attaching. Limit its scope to the JVMs that actually need that serviceability tool.

### 10.3. Testing future behavior by disabling dynamic loading

On HotSpot Java 21, you can test with:

```bash
java -XX:-EnableDynamicAgentLoading -jar application.jar
```

This option rejects dynamically loaded agents. Use it in a separate CI job or test environment to find dependencies that still rely on attach. Some intentionally used administrative tools may also stop working; evaluate the results against the functionality being tested.

### 10.4. Upgrading or changing dependencies

If a testing library self-attaches only to support a single feature, check the library's release notes and latest documentation:

- Does a newer version support declaring a startup agent?
- Is there another mock maker or mode that does not require inline instrumentation?
- Can tests relying on static/final mocking be replaced with dependency injection or explicit testing seams?
- Can the agent artifact be loaded once at test worker startup instead of attaching during each test run?

Do not arbitrarily exclude a transitive agent JAR. The framework may require that exact version to initialize instrumentation; removing it can break tests or cause `NoClassDefFoundError`/`AgentInitializationException`.

## 11. Security risks and agent privileges

An agent runs inside the target JVM process and may be granted `Instrumentation` to transform, retransform, or redefine classes if the manifest and JVM allow it. An agent can observe or alter code behavior inside the process; therefore, the privilege to load an agent equates to a very powerful capability.

Before allowing an agent:

- Verify download source, version, checksum/signature, and dependency supply chain.
- Check whether the agent comes from a direct dependency or an unexpected transitive dependency.
- Only allow attach on JVMs and environments where it is truly needed.
- Avoid enabling `-XX:+EnableDynamicAgentLoading` broadly just to hide warnings.
- Do not load agent JARs from untrusted sources into JVMs holding credentials or sensitive data.
- In CI, use dependency locking/version pinning and monitor changes to agent artifacts.

JEP 451 moves toward improving JVM integrity by default by requiring applications to explicitly opt in when dynamic agent loading is needed. This is why warnings should be treated as signals about runtime privileges rather than mere cosmetic messages.

## 12. Investigation workflow in real-world projects

When tests or an application print a dynamic agent loading warning, proceed in order:

1. **Save the exact warning**: record the agent JAR name and path, agent type, and the JVM process emitting the warning.
2. **Identify the process**: check test workers, Maven/Gradle forks, IDEs, or production processes; do not assume the warning comes from the build daemon.
3. **Temporarily enable tracing**: run the right JVM with `-Djdk.instrument.traceUsage=true` to capture Instrumentation API usage stack traces.
4. **Inspect the dependency graph**: use Maven `dependency:tree` or Gradle `dependencyInsight` to find which dependency pulls in the agent and which framework triggers it.
5. **Check startup arguments**: use `jcmd <pid> VM.command_line` or build configurations to distinguish startup agents from dynamic attach.
6. **Check manifest and library documentation**: identify `Premain-Class`, `Agent-Class`, features requiring the agent, and supported configuration methods.
7. **Choose a resolution**: startup agent, upgrade/change dependency, or opt in to dynamic loading for an approved operational tool.
8. **Test strict mode**: run tests with `-XX:-EnableDynamicAgentLoading` in a controlled environment to find remaining attach dependencies.
9. **Re-verify**: tests still pass, no unexpected warnings appear, mocking/profiling/observability features still work, and configurations apply only to the necessary JVMs.

## 13. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Every `-javaagent` is dynamic attach | `-javaagent` loads an agent at JVM startup; JEP 451 warnings target post-startup dynamic loading |
| Having Byte Buddy in the dependency tree guarantees self-attach occurs | Only certain code paths/features invoke the agent; warnings or traces are needed to confirm |
| The JDK 21 warning means agents are already blocked | In Java 21, dynamic loading is still allowed by default while emitting a warning |
| `-Djdk.instrument.traceUsage` allows agents to run | This property only helps trace usage of the Instrumentation API |
| `-XX:+EnableDynamicAgentLoading` turns an agent into a startup agent | This flag permits dynamic loading; the agent still attaches after startup |
| Having `Agent-Class` in the manifest proves the JAR attached | The manifest only indicates the JAR has a dynamic entry point; runtime evidence is needed to confirm |
| No warning means no instrumentation is used | An agent may have been loaded at startup or bypassed the dynamic attach path |
| You can exclude `byte-buddy-agent` from the classpath to remove the warning | A framework may require that artifact; identify the parent dependency and supported configuration |

## 14. Official References

- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451): warning goals and roadmap toward requiring opt-in for dynamic agent loading.
- [JDK 21 Release Notes — Prepare to Disallow the Dynamic Loading of Agents](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html): warning behavior, `-XX:+EnableDynamicAgentLoading`, `-XX:-EnableDynamicAgentLoading`, and `-Djdk.instrument.traceUsage`.
- [Java SE 21 API — `java.lang.instrument`](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/package-summary.html): startup agents, dynamic agents, `premain`, `agentmain`, and manifest attributes.
- [Java SE 21 API — `VirtualMachine`](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.attach/com/sun/tools/attach/VirtualMachine.html): Attach API to connect to a JVM and load agents.
- [Java SE 21 API — `Instrumentation`](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): transformers, class redefinition, and retransformation.

When seeing a dynamic agent loading warning in Java 21, start from the agent JAR path, then use `-Djdk.instrument.traceUsage` and the dependency tree to locate the library triggering attach. Distinguish agents loaded at startup from agents loaded post-startup; prefer startup agent configuration when the library supports it, and only enable `-XX:+EnableDynamicAgentLoading` when dynamic attach is a confirmed operational need. This approach prepares for future JDK policies while keeping JVM trust boundaries clear.
