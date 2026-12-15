# Organizing Tests for Bytecode, Agents, and Integration Libraries

Java 21 projects using bytecode transformation, Java agents, or integration libraries require more than ordinary unit tests. A transformer may work on simple bytecode yet fail on Java 21 class files; an agent may work when attached manually yet fail to be passed into the test JVM; a library may work standalone yet conflict when Mockito, JaCoCo, or an APM agent instruments the same class.

The right strategy is to split testing into multiple layers: testing transformer logic, verifying transformed bytecode, running the agent in a child JVM via startup configuration, integration testing against real libraries, and running an agent/runtime matrix in CI. With Java 21, note class file version 65 and JEP 451: dynamic agent loading is still allowed by default on HotSpot JDK 21 but emits a warning; long-term required agents should be tested and configured at JVM startup whenever tooling supports it.

## 1. Why Bytecode and Agents Need Dedicated Testing

Application unit tests typically verify method outputs or business rules. When instrumentation is involved, the application also depends on another processing chain:

1. The build produces class files and packages the agent/library.
2. The JVM loads the agent and invokes `premain` or `agentmain` depending on the loading mode.
3. The agent registers a `ClassFileTransformer` and may request retransformation/redefinition.
4. The transformer reads bytecode, modifies it, and returns a new byte array.
5. The JVM verifies, defines, or reloads the transformed class.
6. Frameworks and integration libraries invoke those classes in a real environment.

A failure at any step can prevent the application from starting, leave classes uninstrumented, fail tests, or cause incorrect runtime behavior. Therefore, tests must confirm all three outcomes: the agent loads properly, the bytecode is valid, and post-instrumentation behavior matches expectations.

## 2. Recommended Testing Layers

| Layer | Scope | Goal |
|---|---|---|
| Transformer unit tests | Input bytecode and output bytecode | Verify class selection criteria, transformation, and error handling |
| Bytecode verification | Transformed class files | Catch malformed bytecode or verifier failures |
| Agent startup tests | Child JVM with `-javaagent` or `-agentpath` | Confirm manifest, entry point, and transformer load properly |
| Retransformation tests | Previously loaded classes | Check capabilities and retransform/redefine constraints |
| Class loader/module tests | Custom class loaders, classpath, and module path | Verify class lookup and module accessibility |
| Library integration tests | Frameworks, JDBC, HTTP, serializers, logging, etc. | Confirm instrumentation is compatible with real libraries |
| Multi-agent tests | Two or more agents in the same JVM | Detect transformer conflicts, ordering issues, and overhead |
| CI compatibility matrix | Supported JDKs/runtimes and dependency versions | Catch environment- or upgrade-dependent failures |

Not every project needs every layer on every commit. Fast unit/bytecode tests can run on every commit, while startup, integration, and matrix tests can run on pull requests or pre-release pipelines. Critical layers must run periodically so dependency changes do not slip through.

## 3. Targeting Bytecode Properly for Java 21

Java 21 produces class files with major version **65**. If an agent uses ASM, Byte Buddy, or another bytecode analysis/transformation library, that version must be able to read class file version 65 and the bytecode constructs emitted by the compiler.

In the build, declare the release target explicitly:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

Or with Gradle Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
```

`--release 21` both selects the bytecode level and restricts allowed Java APIs when compiling for Java 21. Toolchains help the build select the appropriate compiler JDK. In CI, still verify the test runtime is the expected JDK, because compiler JDK and test runtime can be configured independently.

Create bytecode fixtures covering the constructs the agent must support, such as:

- Classes, interfaces, enums, annotations, and generic signatures.
- Records and sealed classes/interfaces.
- Lambdas, method references, and `invokedynamic`.
- Nest-based access and inner classes.
- `switch` expressions and pattern matching officially supported in Java 21.
- Runtime annotations, exception handlers, stack map frames, and debug metadata if the transformer handles these attributes.

You do not need every construct in a single fixture. Splitting fixtures by feature helps quickly identify which bytecode construct breaks the parser or transformer.

## 4. Unit Testing `ClassFileTransformer`

A transformer should separate logic that can be tested independently from the attach process. You can structure it into steps:

1. Check whether the internal class name, module, class loader, and package fall within instrumentation scope.
2. Read the input bytecode.
3. Apply modifications.
4. Return `null` if no change is needed, or return the new byte array if transformed.
5. Record errors in a way that does not unexpectedly break class loading.

Example transformer structure:

```java
import java.lang.instrument.ClassFileTransformer;
import java.security.ProtectionDomain;

public final class MetricsTransformer implements ClassFileTransformer {
    @Override
    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer) {

        if (className == null || !className.startsWith("com/example/service/")) {
            return null;
        }

        // Delegate bytecode processing to a separate component for easier unit testing.
        return BytecodeInstrumenter.instrument(className, classfileBuffer);
    }
}
```

`BytecodeInstrumenter` is an application component that must be implemented and tested separately. In practice, a transformer must avoid instrumenting the agent itself, bytecode libraries the agent depends on, or core platform classes if doing so could cause class-loading cycles.

Unit test cases to include:

- Classes in included packages are transformed.
- Classes out of scope or in excluded packages return `null`.
- Invalid class names or inputs are handled per defined policy.
- Bytecode with annotations, generics, records/sealed types, or lambdas is handled properly.
- Parser/transformer errors do not leave global state corrupted.
- The transformer does not unexpectedly mutate the input array if design requires keeping input untouched.

Unit tests only verify transformer logic. They do not prove the JVM can define the transformed class; add bytecode verification and tests inside a real JVM.

## 5. Verifying Transformed Bytecode

Do not merely check that the output byte array differs from the input byte array. A transformer can emit different bytecode with invalid stack map frames, descriptors, access flags, or exception tables.

Verification techniques:

- Re-read the output with the same bytecode parser to catch structural errors.
- Use a bytecode library's verifier such as ASM `CheckClassAdapter` in tests where appropriate.
- Define the class using an isolated class loader and invoke the transformed method.
- Run a child test JVM with `-Xverify:all` to instruct the verifier to check class files in the test process.
- Verify behavioral outcomes: methods return expected values, exceptions are preserved properly, and instrumentation side effects occur exactly once.

Example running a smoke main with verification enabled:

```shell
java -Xverify:all -cp build/classes/java/test com.example.BytecodeSmokeMain
```

If the test needs a startup agent, add `-javaagent` to the same command line as shown in the next section. `-Xverify:all` is useful for dedicated tests; it does not need to be enabled on every production process.

### Constraints on retransformation/redefinition

If the agent requires retransformation or redefinition, check capabilities before using them:

```java
if (!instrumentation.isRetransformClassesSupported()) {
    throw new IllegalStateException("Retransformation is not supported");
}

if (!instrumentation.isModifiableClass(targetClass)) {
    throw new IllegalStateException("Class cannot be retransformed");
}

instrumentation.retransformClasses(targetClass);
```

The agent JAR must declare `Can-Retransform-Classes: true` to register a retransformation-capable transformer; when calling `addTransformer(transformer, true)`, the JVM must also support that capability. Never assume every class is modifiable.

HotSpot and the Instrumentation API impose structural constraints on redefine/retransform: you cannot arbitrarily add/remove fields or methods, or change signatures, superclasses, or interfaces of an already-defined class. Tests should verify the transformer alters only what the JVM permits, typically method bodies or eligible metadata.

## 6. Testing Agents in a Child JVM with Startup Configuration

Testing `premain` in a child JVM is the reliable way to confirm the agent JAR, manifest, and transformer work as they do at application startup. Isolating the JVM prevents instrumentation state from leaking into other tests.

The agent JAR needs a minimal manifest declaration:

```text
Manifest-Version: 1.0
Premain-Class: com.example.agent.MetricsAgent
Can-Retransform-Classes: true
```

Entry point example:

```java
import java.lang.instrument.Instrumentation;

public final class MetricsAgent {
    public static void premain(String args, Instrumentation instrumentation) {
        instrumentation.addTransformer(new MetricsTransformer(), true);
    }
}
```

If the agent does not need retransformation, omit the capability from the manifest and register the transformer with `addTransformer(transformer)` instead of requesting an unused capability.

### Startup agent smoke test

Create a fixture class recognized by the transformer, then write a small `main` that loads the class and checks a marker set by the transformer. For example, a test transformer may set a system property upon seeing the fixture class; the test `main` checks that property after `Class.forName(...)`.

```java
public final class AgentSmokeMain {
    public static void main(String[] args) throws Exception {
        Class.forName("com.example.fixture.Target");

        if (!"seen".equals(System.getProperty("agent.test.target"))) {
            throw new IllegalStateException("Agent did not observe fixture class");
        }
    }
}
```

In the test harness, launch the child Java process via `ProcessBuilder` with arguments:

```text
<java-executable>
-Xverify:all
-javaagent:<absolute-path-to-agent.jar>
-cp
<test-classpath>
com.example.AgentSmokeMain
```

Wait for the process to exit, capture stdout/stderr, assert exit code 0, and verify the marker. During tests, set a timeout on the child process so CI does not hang if the agent or class loading deadlocks. Never use an already-running test JVM to simulate `premain` startup, because `premain` is only invoked during JVM startup.

## 7. Configuring Agents for Test Tasks in Gradle

If a project packages an agent in a dedicated module, pass that JAR into the forked test JVM. Kotlin DSL example when the project's `jar` task produces the agent JAR:

```kotlin
import org.gradle.jvm.tasks.Jar

val agentJar = tasks.named<Jar>("jar")

tasks.test {
    dependsOn(agentJar)
    doFirst {
        jvmArgs("-javaagent:${agentJar.get().archiveFile.get().asFile.absolutePath}")
    }
}
```

The JAR manifest must declare `Premain-Class` and required capabilities. In multi-module builds, reference the exact agent module's artifact/task rather than mistaking it for the application or test JAR. If the test task includes JaCoCo, Mockito, or other agents, combine all JVM arguments intentionally without clobbering agents auto-configured by plugins.

With Maven Surefire/Failsafe, configure `-javaagent` on the forked test JVM via `argLine`. If JaCoCo also manages `argLine`, use late property evaluation/merging per plugin documentation to preserve both agents; do not overwrite the `argLine` set by JaCoCo.

## 8. Testing Dynamic Attach and JEP 451 Separately

Startup agents and dynamic attach are two distinct loading paths, so tests must separate them as well.

On HotSpot JDK 21:

- Dynamic loading is permitted by default, emitting a warning when an agent is loaded into a running JVM.
- `-XX:+EnableDynamicAgentLoading` opts in explicitly and suppresses the warning.
- `-XX:-EnableDynamicAgentLoading` disallows dynamic agent loading, useful for finding tools relying on self-attach.
- `-Djdk.instrument.traceUsage` helps trace usage of the Java Instrumentation API.

In CI, you can run startup-agent smoke tests with `-XX:-EnableDynamicAgentLoading`. If the agent is loaded via `-javaagent`, tests must still pass; this confirms the agent does not inadvertently rely on dynamic attach after startup.

If the product genuinely supports dynamic attach, write dedicated tests with the target JVM explicitly launched under the policy being tested. The Attach API must connect to the target process; setting flags on the controlling JVM does not alter flags on the target JVM. Avoid asserting the exact full warning text, since wording can change across JDK updates and vendors. Verify behavior, attach status, and logs at an appropriate level.

Do not add `-XX:+EnableDynamicAgentLoading` to every CI job just to silence warnings. If tests only pass when that flag is enabled, identify which tool self-attaches and evaluate switching to a startup agent.

## 9. Testing Class Loaders and the Java Module System

Instrumentation often runs into class-loader issues because the same class name can be defined by multiple loaders. Transformers should inspect class names, loaders, and protection domains as required, avoiding the assumption that all application classes are defined by the system class loader.

Include tests for:

- Classes loaded by the application class loader.
- Classes loaded by custom class loaders or plugin loaders.
- Two class loaders defining two classes with the same name but distinct identities.
- Classes belonging to named modules and classes on the classpath/unnamed module.
- Packages not opened for deep reflection.
- Bootstrap/platform classes the agent must observe, if within product scope.

Java 21 enforces strong encapsulation of JDK modules. If an agent needs reflective access to non-exported/unopened packages, prefer public APIs or appropriate instrumentation/module mechanisms. Only add `--add-opens` for the exact required module/package when justified and scoped; avoid opening entire JDK modules just to make tests pass.

## 10. Testing Integration Libraries with Real Dependencies

Mocks are helpful for unit tests but do not replace integration tests. Agents often rely on bytecode details or library extension points; a handcrafted mock does not reflect real class loaders, proxies, generated classes, or call paths.

Select critical libraries based on product architecture, for example:

| Library group | What to confirm |
|---|---|
| HTTP server/framework | Request handlers are instrumented properly; traces/metrics are not duplicated |
| HTTP client | Outbound calls are recognized; context propagation works across callbacks/executors |
| JDBC driver/connection pool | Query spans/metrics are accurate; connection lifecycle is unaltered |
| Messaging client | Producer/consumer instrumentation and context propagation work |
| JSON/serialization | Generated accessors/records/reflective access are not broken |
| Logging | Correlation IDs/trace context propagate properly; no instrumentation loops occur |
| Dependency injection/proxies | Proxies or generated classes are handled across class loaders and modules |
| Mocking/coverage | Mockito, Byte Buddy, and JaCoCo work together under test configuration |

Integration tests should run against actual library versions supported by the application. Use test databases/servers or isolated containers when verifying real communication; keep tests deterministic, set timeouts, and collect diagnostic logs. Never rely solely on a mock to claim agent compatibility with an entire library.

## 11. Testing Multi-Agent Interactions

Mockito inline mocking, JaCoCo, APMs, and profilers may all register transformers in a single JVM. Each transformer working standalone does not guarantee the combination works.

Possible conflict causes:

- An earlier transformer emits bytecode a subsequent transformer cannot parse.
- An agent assumes method bodies have not yet been instrumented by another agent.
- Different retransformation capabilities or transformers failing on previously transformed bytecode.
- Multiple agents instrumenting the same method, causing duplicate spans, metrics, or probes.
- An agent altering class loader/module visibility in ways affecting another agent.
- Combined overhead causing test timeouts or flakiness.

The JVM processes transformers by capability group and registration order within each group. `-javaagent` order can influence `premain` order and transformer registration, though reordering is not a general fix. Read logs and identify which transformer produces invalid bytecode.

Minimum combination matrix:

1. No agents (baseline).
2. Product agent only.
3. Mocking agent only.
4. Coverage agent only.
5. APM/profiler only, if used in test environments.
6. Real combinations deployed together.

Run only necessary combinations to avoid excessive CI times, while ensuring at least one job validates real-world combinations before release.

## 12. Checking Bytecode Libraries and Dependency Trees

An agent may bundle ASM, Byte Buddy, or another bytecode library. Transitive dependencies forced onto older versions can break the agent even when direct dependencies were upgraded.

In CI:

- Print or archive the dependency tree of the agent and test runtime on compatibility failures.
- Check dependency convergence and version conflicts via the build tool.
- Avoid having two different versions of a bytecode library on the same class loader with overlapping packages/classes.
- If shading/relocating a bytecode library, inspect the manifest, service metadata, and package relocation in the packaged artifact.
- Confirm the library version supports class file 65 and the Java 21 constructs exercised by fixtures.
- Update dependencies to project-tested releases; never pick a version merely because its version number is higher.

Do not test only on class files compiled inside the same agent module. Maintain fixtures compiled independently or from application modules to catch failures when encountering bytecode from different compilers/plugins.

## 13. CI Matrix for Java 21

A pipeline can be split by execution time and risk level:

| Job | Content | When to run |
|---|---|---|
| Compile/static checks | Compile with `--release 21`, lint, dependency checks | Every commit/PR |
| Transformer unit tests | Include/exclude rules, input edge cases, bytecode fixtures | Every commit/PR |
| Bytecode verification | Verify output and load transformed classes with `-Xverify:all` | Every commit/PR |
| Startup agent integration | Fork child JVM with `-javaagent` and assert behavior | Every PR |
| Dynamic loading policy | Compatibility tests with dynamic loading disabled or opt-in if product requires attach | PR/release |
| Library integration | Real HTTP/JDBC/messaging/frameworks per architecture | PR or nightly |
| Multi-agent compatibility | Mocking + coverage + APM/profiler per real configuration | PR/release |
| Runtime compatibility | JDK 21 baseline and newer runtimes supported by the product | Nightly/release |
| Packaging smoke test | Inspect agent JAR, manifest, and final artifact | Release |

JDK 21 is the baseline for this module. If the product commits to running on newer JDKs, add those runtimes to the matrix to catch changes in the verifier, module system, attach policy, or JIT. Never assume building with JDK 21 means newer runtimes are tested.

## 14. High-Level CI Workflow Example

A pipeline can execute the following steps:

```text
Checkout source
      |
      v
Setup JDK 21 + dependency cache
      |
      v
Compile with --release 21
      |
      v
Transformer unit tests
      |
      v
Bytecode verification (-Xverify:all)
      |
      v
Build agent JAR + validate manifest
      |
      v
Forked JVM startup-agent tests
      |
      v
Library integration + multi-agent tests
      |
      v
Package artifacts + publish test reports
```

With Gradle, you can run:

```shell
./gradlew --no-daemon clean check
```

With Maven, you can run:

```shell
./mvnw -B -ntp clean verify
```

These are general commands; exact tasks/phases depend on project configuration. Ensure integration tests and forked JVM tests are genuinely wired into the CI lifecycle rather than creating test classes that no task executes.

## 15. Making CI Reproducible

Instrumentation tests are sensitive to test ordering, JVM state, and shifting dependencies. For reliable results:

- Pin JDK vendor/update and plugin/dependency versions in the pipeline.
- Use a committed Maven Wrapper or Gradle Wrapper with verified wrapper configuration.
- Use lockfiles or dependency constraints if the project requires reproducible dependency resolution.
- Save the test worker JVM command line, agent list, and build metadata when tests fail.
- Use dedicated child JVMs for tests needing a startup agent or isolated instrumentation state.
- Avoid order-dependent global tests in the same JVM when fork isolation is possible.
- Set timeouts on subprocess, attach, network, and database tests.
- Keep fixtures and test data stable; clean up processes, ports, and containers after tests.
- Cache downloaded dependencies, but avoid reusing stale build outputs that compromise clean builds.
- Save test reports, agent logs, and GC/JFR recordings when diagnostic jobs fail and deep investigation is needed.

Do not cache runtime state files or instrumented outputs across incompatible builds. When bytecode is instrumented in a build directory, clean/rebuild when compilers, JDKs, transformers, or related dependencies change.

## 16. Common Errors and Troubleshooting

| Symptom | Possible cause | Troubleshooting action |
|---|---|---|
| Agent does not run in tests | `-javaagent` passed to Gradle/Maven daemon instead of forked test JVM | Check the test worker command line |
| `premain` is not invoked | Missing/wrong `Premain-Class` in manifest or wrong JAR | Inspect packaged artifact manifest |
| `UnsupportedClassVersionError` or bytecode parser error | Bytecode tool does not yet support class file 65 | Upgrade parser/agent to a Java 21-compatible release |
| `VerifyError` after transformation | Invalid stack map frame, descriptor, or bytecode | Verify output, load fixture in child JVM, and inspect transformer |
| Retransformation fails | Capability not enabled or class is unmodifiable | Check manifest, `isRetransformClassesSupported()`, and `isModifiableClass()` |
| Tests pass only when dynamic attach is enabled | Framework or agent is self-attaching | Configure startup agent or manage opt-in explicitly for attach-required environments |
| Tests pass alone but fail with JaCoCo + Mockito | Transformer interaction or instrumentation ordering | Isolate each agent, check logs, and test synchronized startup configs |
| Class is not instrumented | Wrong exclude rule, class loader, or module | Log class name/loader/module and check filters |
| `InaccessibleObjectException` | Agent or library reflects into a closed package | Update library, use public APIs; open specific packages only when justified |
| Flaky integration tests | Shared JVM state, ports, external dependencies, or race conditions | Fork/isolate tests, use controlled test dependencies and timeouts |
| CI differs from local | Different JDK, flags, OS, dependencies, or test JVM process | Save metadata and reproduce exact CI command line |

## 17. Test Organization Checklist

- Compile application and fixtures targeting Java 21 (`--release 21`).
- Confirm bytecode libraries support class file version 65.
- Unit test transformers with representative fixtures and non-instrumented cases.
- Verify transformed bytecode and load transformed classes in a real JVM.
- Check retransform/redefine constraints and modifiable classes if the agent uses those APIs.
- Build the agent JAR and verify the manifest has the right entry point/capabilities.
- Run startup agent tests in a child JVM rather than reusing the test JVM.
- Test dynamic attach separately per JEP 451; test disabling it to find self-attach dependencies.
- Test class loaders, module path, and package access per the real architecture.
- Run integration tests against real library versions, not only mocks.
- Test combinations of mocking, coverage, APM, and profilers if they coexist in one JVM.
- Keep agent ordering and JVM arguments consistent across local, CI, and production.
- Use timeouts, logs, and test reports to diagnose agent/process failures.
- Pin toolchains/dependencies and run clean builds in release pipelines.
- Maintain a runtime matrix for JDK 21 and newer JDKs supported by the product.

Testing bytecode, agents, and integration libraries requires verifying the artifact, agent loading mechanism, transformed bytecode, and application behavior in a real JVM. Separating unit tests from forked startup tests, verifying dynamic attach under JEP 451, and running agent/dependency combinations in CI help catch class file, verifier, class loader, and instrumentation conflicts early on Java 21.
