# Verifying Native Support for Annotation-Based and Programmatic Registration

Spring Shell supports two ways to declare commands: annotating methods on a Spring bean or constructing command objects in code and registering them as beans. Both approaches can be included in a GraalVM Native Image when the application structure is visible to Spring AOT at build time. What needs verification is whether commands are discovered before packaging, whether reflection/resource operations have sufficient runtime hints, and whether the native binary executes both types of commands properly.

This article uses Spring Shell 4.x as the API baseline. The focus is on verifying native compatibility of command registration, distinguishing static from dynamic registration, building AOT/native executables, adding hints only when truly needed, and verifying behavior on the binary. Spring Shell 3.x APIs differ in packages and annotations; do not mix examples across the two major versions.

## 1. "Native" Has Two Distinct Meanings

In Spring Shell documentation, the word "native" can appear in two contexts:

| Concept | Meaning | Outcome |
|---|---|---|
| GraalVM Native Image | Spring AOT prepares the application context at build time, then GraalVM compiles it into an executable for the target OS/architecture | Standalone executable running directly without a separate JVM |
| JLine native terminal provider | JLine uses native libraries or the Foreign Function & Memory API to communicate with the terminal | Selects how the terminal is accessed; does not turn the app into a GraalVM executable |

For instance, selecting a JLine starter such as `jansi`, `jni`, `jna`, or `ffm` concerns the terminal provider. Compiling Spring Shell into a GraalVM Native Image is a separate packaging step. An application can use a JLine native provider while still running on the JVM; conversely, a native executable also needs an appropriate terminal provider verified for the target environment.

## 2. Two Command Registration Models in Spring Shell 4

Spring Shell 4 supports two models:

| Model | How It Is Defined | Component Registered by Spring |
|---|---|---|
| Annotation-based | `@Command` on a method of a Spring bean | Command method discovered by Spring Shell's adapter and turned into a command |
| Programmatic | Construct a `Command` via `Command.builder()` or `AbstractCommand`, then declare it as a `@Bean` | `Command` object added to the application context |

After context initialization, `CommandRegistry` holds the commands declared in the application context. The registry also provides `registerCommand()` and `unregisterCommand()` APIs to modify the command list while the application is running.

In GraalVM Native Image, the key point is that the classpath and bean graph are fixed at build time. Therefore, statically declaring commands in Spring configuration is the easiest model to verify under AOT. A registry can mutate its command list at runtime, but doing so cannot magically make new classes or external plugin JARs appear inside a native executable.

## 3. Annotation-Based Registration

In Spring Shell 4.x, `@Command` marks a method as a command. The enclosing class must be a Spring bean, typically annotated with `@Component` and within the component scan scope.

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class DiagnosticCommands {

    @Command(name = "diagnostic-annotation",
            description = "Run the annotation-registered diagnostic command")
    public String annotationProbe() {
        return "ANNOTATION_COMMAND_OK";
    }
}
```

In a Spring Boot application using the Spring Shell starter, auto-configuration registers suitable command targets. The command class still must be discovered by component scanning. If the package containing the class is excluded from component scanning, `@Command` methods will not appear in the shell.

For Spring applications not using Spring Boot auto-configuration, command classes can be enabled via `@EnableCommand`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.annotation.EnableCommand;

@Configuration(proxyBeanMethods = false)
@EnableCommand(DiagnosticCommands.class)
public class ShellCommandConfiguration {
}
```

Do not add `@EnableCommand` merely to duplicate auto-configuration in a Spring Boot application. Choose the registration setup matching how your application boots.

### Why Can Annotation Commands Participate in AOT?

In the Spring Shell 4.0.x API, the `@Command` annotation is meta-annotated with `@Reflective`. Spring Framework uses this metadata to recognize methods invoked via reflection and generate invocation hints during AOT processing. This mechanism supports native images without requiring users to hand-write reflection hints for every `@Command` method.

Conditions for this mechanism to take effect:

1. The command class is a Spring bean included in the application context.
2. The `@Command`-annotated method is recognized by Spring Shell.
3. The class is not excluded from component scanning or `@EnableCommand` configuration.
4. AOT runs against the exact configuration and profile used to build the native image.

`@Reflective` does not mean every class, method, or library used inside a command is automatically included in the native image. Arbitrary reflection, dynamically named resources, or application-created proxies may still require explicit hints.

## 4. Programmatic Registration via Command Beans

The programmatic model builds a `Command` object using a builder. This is an ordinary bean in the application context:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration(proxyBeanMethods = false)
public class ProgrammaticCommandConfiguration {

    @Bean
    Command programmaticProbeCommand() {
        return Command.builder()
                .name("diagnostic-programmatic")
                .description("Run the programmatically registered diagnostic command")
                .execute(context ->
                        context.outputWriter().println("PROGRAMMATIC_COMMAND_OK"));
    }
}
```

`Command.builder()` constructs a command with a name, description, and execution logic. Because the `Command` object is declared as a `@Bean`, Spring AOT can process this configuration alongside the application context. The `execute` logic is a direct call into compiled code; reflection is not needed merely to invoke that lambda.

You can use `AbstractCommand` when finer control over `ExitStatus`, help, or complex execution logic is required:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Configuration(proxyBeanMethods = false)
public class AdvancedCommandConfiguration {

    @Bean
    AbstractCommand diagnosticStatusCommand() {
        return new AbstractCommand(
                "diagnostic-status", "Show diagnostic status") {

            @Override
            public ExitStatus doExecute(CommandContext context) {
                println("PROGRAMMATIC_STATUS_OK", context);
                return ExitStatus.OK;
            }
        };
    }
}
```

Declare commands as beans directly in Spring configuration. Avoid creating commands in runtime callbacks invisible to AOT or registering beans via `registerSingleton()` after the context has started. For complex configurations, declare concretely typed factory methods/bean definitions so AOT can analyze them.

## 5. CommandRegistry and Limitations of Dynamic Registration

`CommandRegistry` is the command catalog used by the shell to parse, complete, and execute commands. Spring Shell automatically loads command beans from the application context. The registry also exposes:

- `getCommandByName(name)` to look up a command.
- `getCommands()` to retrieve all registered commands.
- `registerCommand(command)` to add a command object.
- `unregisterCommand(command)` to remove a command object.

Dynamic registration can be used to enable or disable a command already compiled into the binary—for instance, unlocking a command only after the user connects to a remote system. However, distinguish two operations:

| Operation | Native Image |
|---|---|
| Registering command beans statically declared in `@Configuration` | AOT-friendly |
| Registering a `Command` object whose implementation is already compiled and referenced in the app | Usable at runtime; requires verifying code paths and native testing |
| Loading command classes from a new plugin JAR after the native executable is built | Not supported by standard native image model; classpath is fixed at build time |
| Arbitrarily scanning the classpath for command classes at runtime | Cannot rely on runtime classpath scanning as on a standard JVM |
| Creating beans via arbitrary callbacks or `registerSingleton()` after context startup | Not fully processed by AOT like static bean definitions |

GraalVM operates under a closed-world assumption: code and classpath must be known at build time. If plugins are needed, package known plugins into the artifact and register them with AOT-processable bean definitions; if true post-deployment external plugin loading is required, the JVM is generally a better fit.

### Profiles and Bean Creation Conditions

Decisions determining which beans exist happen at build time during AOT. `@Profile` and conditions like `@ConditionalOnProperty` have a constraint: the profiles/conditions used to generate AOT assets must match the native runtime environment. Do not rely on switching profiles at runtime to instantiate new command beans omitted from the native image.

If a command's availability needs to change based on connections or permissions, consider `AvailabilityProvider` or command-level availability logic rather than creating new command classes per runtime profile.

## 6. What Native Configuration Does Spring Shell Provide?

Spring Shell builds native support on Spring Framework AOT and Spring Boot Native Image. Spring Shell ships GraalVM configuration/hints for its own framework components. This reduces the need to manually declare reflection/resource hints for integrations already supported by Spring Shell.

However, an application may still include third-party libraries or custom code that use:

- Reflection to invoke methods/constructors by name.
- Resources loaded via dynamically constructed paths.
- Java serialization or JSON binding that AOT cannot infer.
- JDK dynamic proxies or JNI.
- Plugins/drivers requiring dedicated native configuration files.

Spring Boot recommends using the GraalVM Reachability Metadata Repository for third-party libraries that do not yet bundle complete metadata. A native build may succeed while an untested command branch still fails at runtime due to missing hints or resources.

## 7. Configuring the GraalVM Native Image Build

To produce a native executable, you need a GraalVM distribution with the Native Image compiler or to build using Cloud Native Buildpacks. The JDK/GraalVM version must be compatible with your project's Spring Boot, Spring Framework, Spring Shell, and Native Build Tools versions. Do not grab plugin versions from outdated tutorials and mix them arbitrarily with current dependencies.

### Maven

If using `spring-boot-starter-parent`, the parent manages the `native` profile and Native Build Tools version. Add the plugin:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.graalvm.buildtools</groupId>
            <artifactId>native-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

When metadata is needed for third-party libraries, enable the Reachability Metadata Repository in the plugin configuration following the instructions for your Spring Boot/Spring Shell version. Then build:

```bash
./mvnw -Pnative native:compile
```

The native executable is generated under `target`. If not using `spring-boot-starter-parent`, you must configure the `process-aot` and `add-reachability-metadata` steps accordingly; adding the native plugin alone does not guarantee Spring AOT ran.

### Gradle

Apply the Native Build Tools plugin with a compatible version managed by the project:

```groovy
plugins {
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'org.graalvm.buildtools.native' version '<native-build-tools-version>'
}

graalvmNative {
    metadataRepository {
        enabled = true
    }
}
```

Run:

```bash
./gradlew nativeCompile
```

The native executable is generated in `build/native/nativeCompile`. The Spring Boot Gradle plugin configures AOT tasks when the Native Image plugin is applied.

### Native Container Image

To distribute a container holding the native executable, you can use Cloud Native Buildpacks:

```bash
# Maven
./mvnw -Pnative spring-boot:build-image

# Gradle
./gradlew bootBuildImage
```

Buildpacks require a Docker daemon and sufficient build resources. Native binaries/containers are platform-specific; building on Linux x64 does not produce an executable for Windows ARM64.

## 8. Testing AOT on the JVM Before Native Compilation

Native Image compilation takes time. You can test AOT-generated initialization on the JVM first to catch bean definition or code generation errors earlier.

With Maven, generate AOT assets via the `native` profile and run the JAR with `spring.aot.enabled=true`:

```bash
./mvnw -Pnative package
SPRING_SHELL_INTERACTIVE_ENABLED=false java -Dspring.aot.enabled=true -jar target/catalog-cli.jar diagnostic-annotation
SPRING_SHELL_INTERACTIVE_ENABLED=false java -Dspring.aot.enabled=true -jar target/catalog-cli.jar diagnostic-programmatic
```

Adjust the JAR name to match your actual artifact. Spring Shell 4 enables interactive mode by default even when command-line arguments are present; to execute a command passed via process arguments, set `spring.shell.interactive.enabled=false`. The example above uses the `SPRING_SHELL_INTERACTIVE_ENABLED=false` environment variable. If invoking commands from a running REPL, type the command name directly instead of changing runner mode.

Running in AOT mode on the JVM verifies that beans and commands were prepared at build time. It does not prove the native executable runs; you still need to build and run the native binary.

## 9. Verifying Both Models in CommandRegistry

Before building natively, write an integration test confirming that both annotation-based and programmatic commands exist in the registry:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.shell.core.command.CommandRegistry;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class CommandRegistrationTests {

    @Autowired
    CommandRegistry commandRegistry;

    @Test
    void registersAnnotationAndProgrammaticCommands() {
        assertThat(commandRegistry.getCommandByName("diagnostic-annotation"))
                .isNotNull();
        assertThat(commandRegistry.getCommandByName("diagnostic-programmatic"))
                .isNotNull();
    }
}
```

This test confirms that Spring/JVM configuration registered the commands properly. It does not replace a native build. When tests use profiles or conditions, ensure tests use the same configuration selected for AOT.

## 10. Verifying the Native Executable Command by Command

After building, run the binary directly and verify the registered commands:

```bash
# Linux/macOS, illustrative executable name
SPRING_SHELL_INTERACTIVE_ENABLED=false ./target/catalog-cli --help
SPRING_SHELL_INTERACTIVE_ENABLED=false ./target/catalog-cli diagnostic-annotation
SPRING_SHELL_INTERACTIVE_ENABLED=false ./target/catalog-cli diagnostic-programmatic
```

With Gradle, the executable is in `build/native/nativeCompile`. In PowerShell, use appropriate paths and quoting, for example:

```powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
& .\build\native\nativeCompile\catalog-cli.exe --help
& .\build\native\nativeCompile\catalog-cli.exe diagnostic-annotation
& .\build\native\nativeCompile\catalog-cli.exe diagnostic-programmatic
```

Verification matrix to cover:

| Check | Annotation Command | Programmatic Command |
|---|---:|---:|
| Appears in help/list commands | Yes | Yes |
| Lookup in `CommandRegistry` | Yes | Yes |
| Runs on standard JVM | Yes | Yes |
| Runs with AOT-generated code on JVM | Yes | Yes |
| Runs from native executable | Yes | Yes |
| Arguments/options and validation | Per command declaration | Per `Command.Builder` |
| Exit status and errors | Matches policy | Matches policy |
| Availability/completion if present | Verified | Verified |

Do not just verify that the binary starts up. Invoke every command, test valid/invalid options, error paths, and branches using reflection/resources. A command can be registered yet still fail when executing a branch lacking a runtime hint.

## 11. Adding RuntimeHints for Custom Application Code

If a command reads resources by dynamic names, uses custom reflection, or creates proxies, register hints close to the component needing them using `RuntimeHintsRegistrar` and `@ImportRuntimeHints`.

Example of a command using template files packaged on the classpath:

```java
import org.springframework.aot.hint.RuntimeHints;
import org.springframework.aot.hint.RuntimeHintsRegistrar;

public class DiagnosticCommandRuntimeHints implements RuntimeHintsRegistrar {

    @Override
    public void registerHints(RuntimeHints hints, ClassLoader classLoader) {
        hints.resources().registerPattern("diagnostic/templates/*.txt");
    }
}
```

Register the hints:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.ImportRuntimeHints;

@Configuration(proxyBeanMethods = false)
@ImportRuntimeHints(DiagnosticCommandRuntimeHints.class)
public class DiagnosticNativeConfiguration {
}
```

If invoking a method via reflection is genuinely required, register an explicit invocation hint:

```java
import java.lang.reflect.Method;

import org.springframework.aot.hint.ExecutableMode;
import org.springframework.aot.hint.RuntimeHints;
import org.springframework.aot.hint.RuntimeHintsRegistrar;
import org.springframework.util.ReflectionUtils;

public class PluginHandlerRuntimeHints implements RuntimeHintsRegistrar {

    @Override
    public void registerHints(RuntimeHints hints, ClassLoader classLoader) {
        Method method = ReflectionUtils.findMethod(
                PluginHandler.class, "handle", String.class);
        if (method != null) {
            hints.reflection().registerMethod(method, ExecutableMode.INVOKE);
        }
    }
}
```

Register hints only for operations that genuinely need them. Avoid broadly enabling reflection on all methods/constructors, as it enlarges the native image surface and obscures dynamic dependencies.

### Testing Custom Hints

`RuntimeHintsPredicates` can verify that a registrar registers the expected resource or reflection hints. Resource verification example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.aot.hint.RuntimeHints;
import org.springframework.aot.hint.predicate.RuntimeHintsPredicates;

import static org.assertj.core.api.Assertions.assertThat;

class DiagnosticCommandRuntimeHintsTests {

    @Test
    void registersCommandTemplateResources() {
        RuntimeHints hints = new RuntimeHints();
        new DiagnosticCommandRuntimeHints()
                .registerHints(hints, getClass().getClassLoader());

        assertThat(RuntimeHintsPredicates.resource()
                .forResource("diagnostic/templates/help.txt"))
                .accepts(hints);
    }
}
```

A hint test only proves the registrar declares the metadata correctly. It does not prove the command is registered in the registry or that the native executable runs cleanly. Keep three test layers distinct: registration tests, hint tests, and native executable tests.

## 12. Using the Tracing Agent When Hints Are Missing

The GraalVM Native Image tracing agent records reflection, resource, serialization, or proxy usage while running the application on the JVM. You can launch the AOT-processed JAR with the agent:

```bash
java \
  -Dspring.aot.enabled=true \
  -agentlib:native-image-agent=config-output-dir=target/native-agent-config \
  -jar target/catalog-cli.jar
```

Exercise every command and business branch to be packaged, then exit the application so the agent flushes metadata. Inspect the generated JSON files before placing them into `src/main/resources/META-INF/native-image/`.

The agent only records code paths that were actually executed. If a programmatic command, annotation command, or error branch was never exercised, the generated metadata may miss entries for that branch. When running the agent on a test suite, filter out hints belonging solely to test infrastructure so unnecessary metadata is not shipped in the runtime artifact.

## 13. Running Native Tests in CI

Spring Boot recommends developing and running most unit/integration tests on the JVM for fast feedback loops. Native tests can run periodically or in CI to catch discrepancies specific to GraalVM.

With Maven, if the project uses `spring-boot-starter-parent` and has Native Build Tools configured, you can activate the `nativeTest` profile:

```bash
./mvnw -PnativeTest test
```

With Gradle:

```bash
./gradlew nativeTest
```

Native tests build an executable containing the test engine and AOT-processed tests; this process usually consumes more time and resources than JVM tests. Select a focused set of integration tests covering command registration, parsing, resources/hints, and critical paths instead of defaulting to running the entire test suite natively.

## 14. Distinguishing JLine Native Terminal Providers

Spring Shell provides starters to select JLine terminal providers such as `jansi`, `jni`, `jna`, and `ffm`. These providers govern how the terminal is accessed. Native Image, by contrast, is about compiling the entire application into an executable.

Starting from Spring Shell 3.4.x, the `ffm` provider is supported and requires JDK 22 or later. FFM uses the JDK's native access; depending on the runtime, native access may need to be enabled:

```bash
java --enable-native-access=ALL-UNNAMED -jar catalog-cli.jar
```

Or add the `Enable-Native-Access: ALL-UNNAMED` manifest attribute according to your project's build setup. This configuration does not replace AOT, runtime hints, or native image compilation. When releasing native binaries, verify the JLine provider on each target OS/architecture.

## 15. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Annotation command missing from help | Class is not a Spring bean or excluded from component scan | Check `@Component`, package scanning, and `@EnableCommand` if not using Boot |
| Programmatic command missing | `Command` object not declared as a bean or configuration not loaded | Declare `@Bean Command` in a scanned/imported `@Configuration` |
| Works on JVM, missing in native image | Bean/target configuration created dynamically at runtime | Move command declaration to static AOT-processed configuration |
| Command in registry fails with reflection error | Missing invocation/runtime hint for custom code | Use `RuntimeHintsRegistrar`, appropriate `@Reflective`, or the tracing agent |
| Resource exists on JVM, missing in native image | Resource name constructed dynamically or unregistered | Register resource pattern and verify file in artifact |
| Plugin JAR fails to load in native image | Native image has a fixed classpath | Bundle known plugins at build time or stick to JVM if dynamic plugin loading is required |
| Changing profile at runtime does not add command | Bean graph was selected during AOT build | Build per target release profile or use runtime availability |
| Native build fails on third-party library | Missing reachability metadata or unsupported library | Enable metadata repository, verify versions, and supply needed hints |
| Build succeeds yet commands are untested | Only tested startup or help | Run each command on the binary; test options, error paths, and resources |
| Native executable runs on build machine but fails elsewhere | Different OS, CPU architecture, or system libraries | Build/test per target platform and verify native dependencies |
| Assuming FFM/JNI means GraalVM native | Confusing terminal provider with native image | Verify JLine provider and AOT/GraalVM workflow separately |

## 16. Checklist for Verifying Native Command Registration

- [ ] Identified the exact Spring Shell major version and used matching packages/APIs.
- [ ] Annotation commands are methods on Spring beans discovered at build time.
- [ ] If not using Spring Boot, configured `@EnableCommand` for target classes.
- [ ] Programmatic commands are declared as `@Bean Command` in static Spring configuration.
- [ ] Confirmed both command types appear in `CommandRegistry` on the JVM.
- [ ] No reliance on runtime classpath scanning or loading new plugin JARs.
- [ ] Verified profiles/conditions selected during AOT processing.
- [ ] Enabled Spring AOT and Native Build Tools matching dependency versions.
- [ ] Enabled Reachability Metadata Repository if needed for third-party libraries.
- [ ] Audited custom reflection, resource, serialization, and proxy hints.
- [ ] Tested custom `RuntimeHintsRegistrar` with `RuntimeHintsPredicates`.
- [ ] Executed on the JVM with `spring.aot.enabled=true`.
- [ ] Built and executed the native executable.
- [ ] Invoked each annotation/programmatic command and tested options/error paths.
- [ ] Ran native tests or a native smoke-test suite in CI.
- [ ] Verified the JLine terminal provider on target OS/architectures.

## References

1. [Spring Shell 4 – Building](https://docs.spring.io/spring-shell/reference/building.html) – Native Support, Spring Shell GraalVM configuration, Reachability Metadata Repository, and native builds.
2. [Spring Shell 4 – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) – annotation-based and programmatic registration, and `CommandRegistry`.
3. [Spring Shell 4 – `@Command` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html) – annotation marking command methods and reflection metadata.
4. [Spring Shell 4 – `Command` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html) and [`CommandRegistry` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html) – command objects and runtime registration/unregistration.
5. [Spring Boot – Introducing GraalVM Native Images](https://docs.spring.io/spring-boot/reference/packaging/native-image/introducing-graalvm-native-images.html) – closed-world model, AOT, and runtime hint types.
6. [Spring Boot – Advanced Native Images Topics](https://docs.spring.io/spring-boot/reference/packaging/native-image/advanced-topics.html) – tracing agent, `RuntimeHintsRegistrar`, JSON hints, and hint testing.
7. [Spring Boot – Testing GraalVM Native Images](https://docs.spring.io/spring-boot/how-to/native-image/testing-native-applications.html) – AOT on JVM, Maven/Gradle native tests.
8. [Spring Framework – Ahead-of-Time Optimizations](https://docs.spring.io/spring-framework/reference/core/aot.html) – `@Reflective`, fixed classpath, bean definitions, and runtime hints.

Native support for command registration depends on whether Spring AOT sees the command targets and bean configuration at build time. Both annotation-based and programmatic `Command` beans can be verified in a native image when statically declared with the required runtime hints in place. Verify commands in the registry, run AOT on the JVM, build the native executable, and exercise each command individually on the released binary.
