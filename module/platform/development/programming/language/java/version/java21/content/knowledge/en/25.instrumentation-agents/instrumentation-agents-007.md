# Checking Compatibility of Mocking, Coverage, Profilers, and APM

On Java 21, mocking, coverage, profiler, and APM tools may simultaneously interact with class loading or internal JVM operations. One tool might use a startup Java agent, another might self-attach an agent when tests begin, while a profiler might use a JVM TI native agent or JFR built into the JDK. Therefore, checking compatibility is not just confirming that a tool runs on Java 21; you must verify **agent loading mechanism, bytecode version support, retransformation capability, class loaders, module access, and interactions among multiple tools**.

JEP 451 in JDK 21 emits a warning when an agent is loaded dynamically into a running JVM. Dynamic loading remains permitted by default in JDK 21, but self-attaching tools can trigger warnings and depend on policies that will tighten in newer JDKs. When a tool supports a startup agent, configure it explicitly in the application or test JVM to reduce dependence on dynamic attach.

## 1. Compatibility layers to verify

An instrumentation toolchain may be compatible in one aspect while failing in another. Check at least the following layers:

| Compatibility layer | Question to answer | Common failure symptoms |
|---|---|---|
| JDK/runtime | Does the tool support the exact JDK 21 and update release running? | `UnsupportedClassVersionError`, agent initialization failure |
| Class file/bytecode | Are Java 21 bytecode (major version 65) and new constructs supported by the parser? | `IllegalArgumentException`, ASM/Byte Buddy errors, `VerifyError` |
| Loading mechanism | Does the tool use a startup agent, dynamic attach, JVM TI, or JFR? | JEP 451 warning, attach rejected |
| Instrumentation capability | Does it require retransformation/redefinition or bootstrap instrumentation? | Transformer does not run on already-loaded classes, API reports unsupported |
| Class loader/module | Can the agent see the right classes and does it have necessary access? | `ClassNotFoundException`, `IllegalAccessError`, `InaccessibleObjectException` |
| Agent interaction | Do transformers alter each other's bytecode? | Verifier errors in tests, missing coverage, profiler/APM misses methods |
| Native platform | Does the profiler/JVM TI library match OS, CPU architecture, and runtime? | Failure to load `.so`, `.dylib`, `.dll`, native crashes |
| Operations | Is the agent passed to the right JVM process? | Works locally, but CI or production lacks instrumentation |

Do not judge solely by a single smoke test. Verify each tool individually first, then run realistic combinations in the same JVM.

Java 21 continues enforcing strong encapsulation for JDK modules. If an agent encounters `InaccessibleObjectException` or `IllegalAccessError`, first check the agent version and how it accesses internal APIs. Only add `--add-opens` for the exact package when the tool's documentation requires it and its scope has been reviewed; do not open broad sets of JDK packages as a blanket fix.

When an agent requires retransformation or redefinition, check the capabilities the JVM actually provides. An agent JAR may declare `Can-Retransform-Classes: true` or `Can-Redefine-Classes: true`; agent code should check `Instrumentation.isRetransformClassesSupported()` or `isRedefineClassesSupported()` before relying on that feature. A specific class may also be unmodifiable; use `Instrumentation.isModifiableClass(...)` to check rather than assuming every class can be instrumented.

Example check before registering a retransformation-capable transformer:

```java
if (!instrumentation.isRetransformClassesSupported()) {
    throw new IllegalStateException("JVM does not support retransformation");
}

instrumentation.addTransformer(transformer, true);
```

Not every tool needs retransformation. If an agent only instruments classes on initial load, do not enable this capability unnecessarily.

## 2. Specific considerations on Java 21

### Class file version 65

Java 21 produces class files with major version 65. Bytecode parsing or transformation libraries such as Byte Buddy and ASM must support the class file version produced by the compiler. If a mocking framework or agent pulls in an older bytecode parser, errors can occur when instrumenting a new class even though the application runs normally without the agent.

Check the versions of both the main tool and the bytecode dependencies it uses. Do not upgrade only the build plugin; confirm the agent's runtime dependencies are also updated and not pinned to older versions by dependency management.

### JEP 451 and dynamic agent loading

JDK 21 emits a warning when a Java agent or JVM TI agent is loaded into a running JVM. A common case is a mocking framework self-attaching the Byte Buddy agent when an inline mock maker is needed. Startup agents using `-javaagent` or native agents using `-agentlib`/`-agentpath` do not trigger this JEP 451 warning mechanism.

On HotSpot JDK 21:

- By default, dynamic loading is still permitted, though a warning is emitted when an agent loads dynamically.
- `-XX:+EnableDynamicAgentLoading` represents an explicit opt-in and suppresses the warning.
- `-XX:-EnableDynamicAgentLoading` rejects dynamic agent loading, useful for detecting dependencies on self-attach.
- `-Djdk.instrument.traceUsage` helps trace where the Java Instrumentation API is used.

Do not use `-XX:+EnableDynamicAgentLoading` as the default fix for every warning. First determine which tool is attaching and whether that tool supports startup agent configuration.

## 3. Checking mocking frameworks, especially inline mocking

Mocking frameworks can create mocks via subclassing or by directly instrumenting the class to be mocked. Inline mocking is useful when mocking final classes, final methods, static methods, or constructors, depending on framework capabilities. This mechanism usually requires the Instrumentation API and may require an agent.

With Mockito 5, the inline mock maker is the default mock maker. On JDK 21, the library's self-attach agent mechanism can emit a JEP 451 warning. Mockito documentation instructs configuring Mockito as a startup Java agent so instrumentation is available from the start of the test JVM.

### Configuring Mockito as a startup agent in Gradle Kotlin DSL

The following example assumes the project already uses Mockito in tests and wants to supply the same `mockito-core` artifact for both test runtime and startup agent:

```kotlin
val mockitoAgent = configurations.create("mockitoAgent")

dependencies {
    testImplementation("org.mockito:mockito-core:<version>")
    add("mockitoAgent", "org.mockito:mockito-core:<version>") {
        isTransitive = false
    }
}

tasks.withType<Test>().configureEach {
    jvmArgs("-javaagent:${mockitoAgent.asPath}")
}
```

Replace `<version>` with the exact Mockito version managed by the project. `-javaagent` must be passed to the JVM executing tests. Adding the flag to the Gradle daemon rather than the forked test JVM will not solve the issue.

If using Maven Surefire or Failsafe, configure the agent in the corresponding test JVM. When JaCoCo also manages `argLine`, merge the JVM arguments in the way the plugin supports and preserve the `argLine` value generated by JaCoCo; overwriting the entire `argLine` can accidentally drop the JaCoCo agent.

### Choosing the right mock maker

- If you only mock interfaces or can mock via subclasses, a mock maker that does not require inline instrumentation can reduce dependence on agents.
- If mocking final/static/constructors is required, check the exact requirements of the framework and mock maker in use.
- Do not switch mock makers just to silence warnings if tests rely on inline mocking behavior.
- Upgrade Mockito and Byte Buddy to versions supporting JDK 21; check release notes rather than swapping a single transitive dependency alone.

A test suite that passes while still printing warnings does not mean instrumentation is optimally configured. Inspect warnings, test startup agents, and test `-XX:-EnableDynamicAgentLoading` to determine whether tests still rely on self-attach.

## 4. Checking code coverage with JaCoCo

JaCoCo measures coverage by instrumenting bytecode. The agent is usually loaded into the test JVM via `-javaagent`; Maven/Gradle plugins can configure this step automatically. JaCoCo officially supports Java 21 class files starting from version 0.8.11; for current projects, use a maintained release supporting Java 21 rather than pinning to the minimum version if newer bug-fix releases exist.

### Maven

The JaCoCo Maven Plugin commonly uses the `prepare-agent` goal to add `-javaagent` to the test JVM and collect execution data files:

```xml
<plugin>
    <groupId>org.jacoco</groupId>
    <artifactId>jacoco-maven-plugin</artifactId>
    <version>${jacoco.version}</version>
    <executions>
        <execution>
            <goals>
                <goal>prepare-agent</goal>
            </goals>
        </execution>
        <execution>
            <id>report</id>
            <phase>verify</phase>
            <goals>
                <goal>report</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

`${jacoco.version}` should be managed centrally in Maven properties or the project's version catalog. If the test plugin declares `argLine` itself, preserve the JaCoCo agent argument injected by `prepare-agent`; an overwriting `argLine` configuration can cause coverage loss.

### Gradle

With Gradle, use a JaCoCo plugin compatible with the project's Gradle/JDK versions and run the test task before the report task. The plugin manages the agent and execution data per task. Do not manually add a second JaCoCo `-javaagent` if the plugin already configures the agent for the test JVM.

### Verification points

- Is the agent passed to the exact forked test JVM?
- Is the execution data file generated after tests run?
- Can the report parse Java 21 class files?
- Are the instrumented classes the exact same bytecode version as the class files used to generate the report?
- Are classes excluded or loaders skipped by the agent according to configuration?
- When running alongside Mockito/APM agents, does coverage change unexpectedly?

Unusually low coverage can occur because tests do not execute the code, classes are excluded, the agent is not loaded into the right process, or instrumentation conflicts arise. Do not jump to blaming JaCoCo based solely on a report with missing data.

## 5. Checking profilers: JFR and native profilers

A profiler does not necessarily have to be a Java agent. Distinguishing loading mechanisms avoids misapplying dynamic agent loading policies.

### Java Flight Recorder (JFR)

JFR is built into the JDK and can start recording at launch:

```shell
java -XX:StartFlightRecording=filename=profile.jfr,dumponexit=true -jar app.jar
```

Or control recording on a running process with `jcmd` if environment and operational permissions allow:

```shell
jcmd <PID> JFR.start name=profile settings=profile duration=60s filename=profile.jfr
```

JFR does not need to self-attach a Java agent merely to record standard recordings. Therefore, JEP 451 should not be misunderstood as banning all forms of dynamic profiling; distinguish JFR from agent-based profilers.

### async-profiler and JVM TI/native agents

Some profilers such as async-profiler can start a native agent upfront via `-agentpath`, or use an attach tool to attach to a running JVM. Dynamic attach may be subject to JEP 451 warnings/policies because it is a JVM TI agent loaded into an already-running process.

When checking a profiler, verify:

- The binary/native library matches OS, CPU architecture, and JDK.
- Permissions for perf events, kernel interfaces, and container capabilities if required by the profiler.
- Whether launch is startup (`-agentpath`) or dynamic attach.
- Whether the profiler supports virtual threads and the event types to be measured in the version used.
- Whether profiling overhead is acceptable for representative workloads.

Do not use numbers from a heavy-instrumentation profiling run directly to represent production latency. Compare against a baseline without the profiler enabled and document the collection configuration.

## 6. Checking APM agents

APM agents commonly use Java agents to instrument popular frameworks and libraries, such as HTTP servers/clients, JDBC, messaging, and logging. The usual deployment approach adds `-javaagent` to the JVM command line:

```shell
java -javaagent:/opt/agents/opentelemetry-javaagent.jar \
     -Dotel.service.name=orders-api \
     -jar app.jar
```

For the OpenTelemetry Java agent or other APM vendor agents, check the support matrix for JDK, frameworks, client/server libraries, servlet containers, and database drivers. An agent may support Java 21 while not yet instrumenting a specific framework or library version.

Checkpoints:

- Is the startup agent passed to the right process/container?
- Does the agent log errors when transforming a class or fail to find instrumentation modules?
- Do inbound/outbound, database, and messaging spans appear accurately?
- Is context propagation preserved across executors, CompletableFuture, and virtual threads as supported by the agent?
- Are there duplicate spans or double instrumentation when using both an agent and manual instrumentation?
- Does the agent increase latency, allocation rate, or startup time beyond budget?

Do not conclude APM is working merely because the application starts. Generate representative requests and verify traces/metrics/logs actually reach the observability backend, with the correct service name and resource attributes.

## 7. Testing multiple agents in the same JVM

Mocking, coverage, and APM tools can instrument the same class. The JVM invokes transformers grouped by capability (retransformation-incapable/capable and Java/native), and then in registration order within each group; the resulting bytecode flows through the transformer chain. Consequently, agents may work individually yet conflict when run together.

Possible forms of conflict:

- One transformer alters method or class structure in a way a subsequent transformer cannot handle.
- An agent does not declare or support retransformation while another tool requires retransformation.
- An agent skips classes due to class loader, package, or include/exclude filters.
- One tool instruments a class first, and another tool only receives already-transformed bytecode.
- Multiple agents introduce CPU/allocation overhead or alter timing, making timing-sensitive tests flaky.

Test step by step:

1. Run tests with no agents to establish a baseline.
2. Run with only the mocking agent.
3. Run with only the coverage agent.
4. Run with only the APM/profiler if appropriate for the test environment.
5. Run the combinations required in the real pipeline.
6. If a combination fails, intentionally adjust startup agent ordering and check each tool's documentation; do not assume changing order always resolves conflicts.

Multiple `-javaagent` options can appear on the same command line. Configuration order can affect transformer order and instrumentation behavior, so keep it consistent across local, CI, and production when results need to be compared.

## 8. Checking the exact JVM running tests or applications

A project can involve multiple JVM processes: Gradle daemon, Maven process, forked test worker, application process, and profiler controller. Configuring the agent on the wrong process is a common reason tools fail to work or warnings persist.

Verify runtime:

```shell
java -version
```

Check the target JVM's command line using `jcmd`:

```shell
jcmd <PID> VM.command_line
jcmd <PID> VM.flags
```

For Gradle, check test task execution logs and `Test.jvmArgs` configuration; for Maven, inspect Surefire/Failsafe configuration and `argLine`. Do not rely on `JAVA_HOME` alone if the build tool or CI image might invoke a different Java executable.

For forked tests, `-javaagent` must be present on the test worker's command line. For production APM/profilers, the agent must be attached to the actual service JVM, not merely to a shell or launcher process.

## 9. Recommended compatibility testing matrix

Record results for each tool combination and loading mode, for example:

| Scenario | Mocking | Coverage | Profiler/APM | Purpose |
|---|---|---|---|---|
| Baseline | None | None | None | Confirm application/tests run cleanly on JDK 21 |
| Mocking | Inline or active mock maker | None | None | Verify agent, Byte Buddy, and final/static mocking if needed |
| Coverage | None | JaCoCo | None | Verify class file 65, execution data, and report |
| Observability | None | None | APM startup agent or JFR | Verify telemetry and overhead |
| Combined test | Yes | Yes | Per pipeline | Detect transformer conflicts and agent ordering issues |
| Dynamic attach disabled | Tools per pipeline | Per pipeline | Per pipeline | Run with `-XX:-EnableDynamicAgentLoading` to find self-attach |

For each run, record:

- JDK vendor, version/update, and OS/architecture.
- Versions of mocking framework, Byte Buddy/ASM, JaCoCo, profiler, and APM agent.
- Actual command line of the JVM running tests/application.
- JEP 451 warnings, agent errors, transform errors, or verifier errors.
- Test pass/fail, coverage, received traces/metrics, and execution time.
- CPU, memory, and latency with each agent enabled/disabled if evaluating overhead.

## 10. Workflow for resolving warnings or instrumentation errors

When tests or the application exhibit JEP 451 warnings, `VerifyError`, missing coverage, or missing APM traces, follow this sequence:

1. **Identify the process:** locate which JVM emits the warning and check its actual command line.
2. **Identify the agent:** read the path in warnings/logs and trace it back to the library or plugin initiating attach.
3. **Check versions:** verify tools support JDK 21, class file version 65, and the frameworks in use.
4. **Switch to startup agent if available:** add `-javaagent` or `-agentpath` to the exact JVM process.
5. **Try disabling dynamic loading:** run tests/staging with `-XX:-EnableDynamicAgentLoading` to locate remaining dependencies.
6. **Isolate agents:** run each tool separately, then add the remaining agents incrementally.
7. **Check transforms/modules/class loaders:** read agent logs to identify skipped classes or access errors.
8. **Re-measure:** confirm mocking, coverage, profiling, and telemetry functionality; measure overhead when agents operate together.

Only enable `-XX:+EnableDynamicAgentLoading` on HotSpot when dynamic attach is an intentional operational requirement and the tool cannot yet move to startup mode. This flag must be on the target JVM's command line; adding it to the JVM running the attach tool does not change the policy of the target process.

## 11. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Warning "A Java agent has been loaded dynamically" when running tests | Mocking framework or dependency self-attaches an agent | Update framework and configure startup agent if supported |
| Mockito inline mocks fail to initialize on newer JDK | Incompatible agent/Byte Buddy attach or version | Configure Mockito startup agent and update dependencies together |
| `UnsupportedClassVersionError` or class parse error | Tool does not understand Java 21 class files | Upgrade bytecode/agent tool to a version supporting class file 65 |
| JaCoCo produces no execution data | Agent missing from test JVM, task did not run, or `argLine` overwritten | Check test process, plugin execution, and command line |
| JaCoCo report reports mismatched classes | Execution data and report class files come from different builds or bytecode changed | Use class files from the exact build, clean/rebuild, and check other transformers |
| Profiler fails to attach | Dynamic loading disabled, missing OS privileges, or incompatible native library | Check JDK flags, permissions, and platform binary; consider startup agent/JFR |
| APM agent runs but produces no traces | Instrumentation module does not support framework or export misconfigured | Check agent logs, supported libraries, endpoint, and resource attributes |
| Agents work individually but fail when combined | Transformer ordering, retransformation, or class loader conflict | Test combinations incrementally and monitor transform/verifier errors |
| `-XX:-EnableDynamicAgentLoading` causes tests to fail | A tool relies on self-attach | Switch to startup agent or adjust mocking/instrumentation approach |
| Added `-javaagent` but warning persists | Flag went to wrong JVM or another agent still self-attaches | Check PID, command line, and stack trace via `jdk.instrument.traceUsage` |

## 12. Java 21 deployment checklist

- Confirm the actual JDK 21 runtime of the application process and test worker.
- Use mocking/coverage/profiler/APM versions that support Java 21 and class file version 65.
- Identify which tools use startup Java agents, JVM TI agents, dynamic attach, or JFR.
- Configure a startup agent for Mockito inline mocking when the framework requires instrumentation.
- Let the JaCoCo plugin manage its agent and preserve JVM arguments injected by the plugin.
- Prefer JFR or a startup native agent for profiling as appropriate for the tool.
- Configure the APM Java agent in the service's command line and verify telemetry end-to-end.
- Run each agent individually first and then in combination to detect transformer conflicts.
- Verify class loaders, module access, retransformation, and native OS/architecture support.
- Try `-XX:-EnableDynamicAgentLoading` in CI/staging to detect self-attach dependencies.
- Only opt in to dynamic loading when there is a clear, managed serviceability need.
- Measure overhead, latency, startup time, and stability with all agents enabled.

Compatibility of mocking, coverage, profilers, and APMs on Java 21 depends on both tool versions and how agents are loaded into the right JVM. Confirm class file 65 support, check dynamic attach under JEP 451, configure startup agents when possible, and test tools individually before combining them. This workflow catches bytecode errors, warnings, transformer conflicts, and missing telemetry early in CI or production.

## References

- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)
- [Oracle JDK 21 Release Notes — Dynamic Agent Loading](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
- [Mockito — Explicitly setting up instrumentation for inline mocking (Java 21+)](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html)
- [JaCoCo Change History](https://www.jacoco.org/jacoco/trunk/doc/changes.html)
- [OpenTelemetry Java Agent](https://opentelemetry.io/docs/zero-code/java/agent/)
- [async-profiler — Integrating async-profiler](https://github.com/async-profiler/async-profiler/blob/master/docs/IntegratingAsyncProfiler.md)
