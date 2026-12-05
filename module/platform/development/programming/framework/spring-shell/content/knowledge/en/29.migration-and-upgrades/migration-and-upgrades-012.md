# Migrating Testing APIs and Re-Verifying Native Support

When upgrading a Spring Shell application from 3.x to 4.x, two related but non-interchangeable areas must be verified: the command testing API suite and the ability to package the application as a GraalVM Native Image. Tests passing on the JVM do not prove that a native executable can start up, register commands, and handle arguments properly.

Spring Shell 4 significantly changes the command model, packages, dependencies, and test utilities. At the same time, Spring Shell supports AOT/GraalVM, yet the migration guide currently notes a limitation with annotation-based command registration during native compilation: in the 4.0.x line, the supported approach is programmatic command registration using **Command** beans. Therefore, upgrade the test APIs first, confirm commands run properly on the JVM, and only then verify AOT and the native binary.

## 1. Scope to Verify When Upgrading

Break the upgrade into independent items:

| Area | What to verify |
| --- | --- |
| Platform | Spring Shell 4 uses Spring Framework 7; Spring Boot integration requires Spring Boot 4 or later |
| Dependencies | Use compatible 4.x starters/modules; core no longer pulls Spring Boot or JLine automatically |
| Test API | Migrate to ShellTestClient, ShellScreen, ShellAssertions, and ShellInputProvider |
| Command registration | Verify annotation model and programmatic model; use the programmatic model if native image is needed under current limitations |
| AOT | Spring AOT processes the application context and required beans |
| Native Image | GraalVM builds the binary; runtime has sufficient reachability metadata |
| Terminal | Chosen runner and JLine provider work in the native execution environment |

Before moving to 4.x, the migration guide recommends upgrading the application to the latest Spring Shell 3.4.x release. Completing that step first separates internal 3.x upgrade issues from major-version breaking changes.

## 2. Update Platform and Dependencies

Spring Shell 4 is based on Spring Framework 7. If the application integrates with Spring Boot, Spring Boot 4+ is required. Synchronize the BOM, Spring Shell starters, and test modules onto the same release line.

A key change is that **spring-shell-core** no longer depends on Spring Boot or JLine:

- Spring Boot applications should use a Spring Shell starter or explicitly add **spring-shell-core-autoconfigure**.
- If JLine is needed, add **spring-shell-jline** or the corresponding starter.
- **spring-shell-standard** and **spring-shell-standard-commands** have been merged into core.
- **spring-shell-table** has been merged into JLine.
- The old auto-configuration module is renamed to **spring-shell-core-autoconfigure**.

For testing, Spring Shell provides **spring-shell-starter-test**. Declare the dependency in test scope and let the BOM manage the version:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

If the project does not use a BOM, specify a version compatible with the active Spring Shell release. Do not mix 3.x test modules with 4.x runtime modules on the same test classpath.

## 3. New Testing APIs in Spring Shell 4

The 4.x test API focuses on sending commands and inspecting screen content:

| API | Role |
| --- | --- |
| **ShellTestClient** | Sends commands like user input and returns results |
| **ShellScreen** | Represents screen contents after a command runs |
| **ShellAssertions** | Provides dedicated assertions on ShellScreen |
| **ShellInputProvider** | Simulates commands that read input or passwords |
| **@ShellTest** | Sets up the Spring test context for shell components |

For basic testing, call **sendCommand(String)** and inspect the screen:

```java
@ShellTest
@ContextConfiguration(classes = ExampleShellApplication.class)
class ShellCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void runsCommand() throws Exception {
        ShellScreen screen = client.sendCommand("hello");

        ShellAssertions.assertThat(screen)
                .containsText("Hello");
    }
}
```

**ShellTestClient.sendCommand(String)** executes the command string through the parser and registry in the test context. That way, tests verify command name, syntax, argument/option binding, and output. Calling the Java method directly only tests method logic, not the full command pipeline.

**ShellScreen** can be read via **lines()** when line ordering or structure needs inspection. For content assertions, prefer **ShellAssertions.assertThat(screen).containsText(...)** over comparing an entire formatting string that may easily shift.

## 4. Replace Removed Test APIs

The 4.x migration guide lists several removed 3.x test APIs and annotations:

| Removed 3.x API | Migration direction in 4.x |
| --- | --- |
| **ShellWriteSequence** | Use ShellInputProvider to supply input/password answers; send commands via sendCommand(...) |
| **@AutoConfigureShellTestClient** | Use @ShellTest to load test auto-configuration |
| **@AutoConfigureShell** | Use @ShellTest combined with @ContextConfiguration or appropriate Spring Boot test configuration |
| **ShellTypeExcludeFilter** | Re-examine how the test context is scoped; use explicit context configuration instead of keeping the old filter |
| **SpringShellTestProperties** | Move needed properties to @SpringBootTest properties, test properties, or appropriate Spring configuration |

There is no one-to-one replacement for every old session helper. Review the purpose of each test:

- If a test simply sends a command and checks output, use **sendCommand(String)**.
- If a test must answer prompts, use **sendCommand(ShellInputProvider)**.
- If a test needs to boot the full application and verify runners, use **@SpringBootTest**.
- If a test needs to verify native process behavior, execute the real binary and check output and exit codes.

Do not maintain a custom adapter layer emulating the entire old session API if tests only need to send commands. The 4.x API is designed so common command test cases are written more directly and concisely.

## 5. Test Unknown Commands and Execution Errors

Commands absent from the registry are reported with **CommandNotFoundException**. This can be tested explicitly:

```java
@Test
void rejectsUnknownCommand() {
    assertThatThrownBy(() -> client.sendCommand("missing-command"))
            .isInstanceOf(CommandNotFoundException.class);
}
```

For errors inside a command, verify the application's exception contract. Spring Shell 4 changes the error handling and exit status model:

- Programmatic commands return **ExitStatus**.
- Exceptions propagate to the shell by default.
- **ExitStatusExceptionMapper** can be used to map exceptions to exit statuses.
- **ExitStatusExceptionMapper** replaces the role of **CommandExceptionResolver** in 3.x.

Do not just check for an ERROR string on the screen to infer a command failed. Verify displayed messages and command/process exit status separately at the appropriate layers.

## 6. Simulating Input and Passwords

Spring Shell 4.0.2 adds the **sendCommand(ShellInputProvider)** overload. The provider holds the command along with two separate queues for regular input and passwords.

Example command reading input:

```java
@Bean
Command ask() {
    return new AbstractCommand("ask", "Ask user name") {
        @Override
        public ExitStatus doExecute(CommandContext context) throws Exception {
            String name = context.inputReader().readInput();
            context.outputWriter().println("You entered: " + name);
            return ExitStatus.OK;
        }
    };
}
```

Test supplying the answer:

```java
ShellInputProvider input = ShellInputProvider
        .providerFor("ask")
        .withInput("Ada")
        .build();

ShellScreen screen = client.sendCommand(input);

ShellAssertions.assertThat(screen)
        .containsText("You entered: Ada");
```

For commands reading passwords, use **withPassword(...)**:

```java
ShellInputProvider input = ShellInputProvider
        .providerFor("login")
        .withInput("ada")
        .withPassword("test-only-password")
        .build();

ShellScreen screen = client.sendCommand(input);
```

Use dummy data dedicated solely to tests. Never store real passwords in source, logs, or assertions. If a command reads multiple values, enqueue them in the exact order the command calls the input reader.

## 7. Keep JVM Tests and Native Tests as Two Distinct Targets

Most unit tests and command tests should continue running on the JVM. They are fast, easy to run in an IDE, and well suited for verifying parsers, binding, validation, output, services, and exception mapping.

Passing JVM tests does not prove the native binary works. Native Image uses static analysis at build time; dynamic accesses such as reflection, resource loading, serialization, or proxies must be discovered and registered upfront. Therefore, a native pipeline should include additional steps:

1. Run the standard test suite on the JVM.
2. Run the application with AOT-generated code while still on the JVM.
3. Compile the GraalVM Native Image.
4. Launch the binary and execute representative commands.
5. Verify output, exit codes, resources, and terminal behavior.

Spring Boot recommends keeping most tests on the JVM, then focusing native testing on areas where JVM and native runtime behavior can diverge. This keeps development feedback fast while still verifying the binary before release.

## 8. Native Limitations to Check in Spring Shell 4

Spring Shell 4 has its own GraalVM configuration and relies on Spring Framework/Spring Boot AOT. However, the v4 migration guide currently documents a key limitation: **annotation-based command registration is not yet supported for native compilation with GraalVM; the programmatic model is the supported approach as stated in that guide**.

This does not mean Spring Shell cannot run natively at all. Distinguish carefully:

| Component | Status and handling |
| --- | --- |
| Spring AOT and GraalVM Native Image | Native build guides exist in Spring Shell 4 |
| Spring Shell core | Includes GraalVM configuration/reachability hints |
| Commands registered via annotations | Migration guide currently notes native compilation is not supported |
| Commands registered via **Command** beans | Recommended model for native per the migration guide |
| Third-party dependencies | May require additional reachability metadata |
| JLine terminal provider | Contains native code; verify provider and JDK native access permissions |

This limitation may change across releases. Before finalizing architecture, re-check the migration guide and issue **spring-projects/spring-shell#1229** for your exact target version. Do not conclude a newer 4.x release fixed the limitation just because a native image build succeeds.

## 9. Migrating Annotated Commands to Programmatic Beans

An annotated command typically looks like:

```java
@Component
class GreetingCommands {

    @Command(name = "hello")
    public String hello() {
        return "Hello";
    }
}
```

If the application needs GraalVM native under current limitations, move command registration to **Command** beans:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class NativeCommandConfiguration {

    @Bean
    Command helloCommand(GreetingService greetingService) {
        return Command.builder()
                .name("hello")
                .description("Greet user")
                .execute(context -> {
                    context.outputWriter().println(greetingService.greeting());
                });
    }
}
```

Spring Shell 4 automatically registers **Command** beans in the application context. The builder lets you set name, description, group, help, aliases, options, arguments, completion provider, availability provider, and exception mapper.

If you need to explicitly return an exit status, you can use **AbstractCommand**:

```java
@Bean
Command healthCommand(HealthService healthService) {
    return new AbstractCommand("health", "Check application status") {
        @Override
        public ExitStatus doExecute(CommandContext context) {
            HealthResult result = healthService.check();
            context.outputWriter().println(result.message());
            return result.healthy() ? ExitStatus.OK : ExitStatus.EXECUTION_ERROR;
        }
    };
}
```

In these examples, business services are still injected in the usual Spring way. Only command definition and registration change; there is no need to put all business logic inside the command bean.

### Preserving Testability After Switching

Programmatic commands can still be tested with **@ShellTest** and **ShellTestClient** on the JVM:

```java
@ShellTest
@ContextConfiguration(classes = {
        ExampleShellApplication.class,
        NativeCommandConfiguration.class
})
class NativeReadyCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void executesProgrammaticCommand() throws Exception {
        ShellScreen screen = client.sendCommand("hello");
        ShellAssertions.assertThat(screen).containsText("Hello");
    }
}
```

This tests the exact same command bean before running a native build. However, the JVM test client still does not replace running the real native executable.

## 10. Configuring GraalVM Native Image

Spring Shell requires GraalVM to be installed with **JAVA_HOME** pointing to a matching GraalVM distribution. Spring Shell recommends enabling the GraalVM Reachability Metadata Repository to supply hints for third-party dependencies lacking built-in metadata.

### Gradle

Add the Native Build Tools plugin and enable the metadata repository:

```groovy
plugins {
    id 'org.graalvm.buildtools.native' version '<appropriate-version>'
}

graalvmNative {
    metadataRepository {
        enabled = true
    }
}
```

Build the binary:

```bash
./gradlew nativeCompile
```

Spring Shell notes that the Gradle binary is created under **build/native/nativeCompile/**.

### Maven

If using **spring-boot-starter-parent**, you can activate the native profile provided by Spring Boot. Enable the metadata repository for Native Build Tools:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.graalvm.buildtools</groupId>
                <artifactId>native-maven-plugin</artifactId>
                <configuration>
                    <metadataRepository>
                        <enabled>true</enabled>
                    </metadataRepository>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

Compile:

```bash
./mvnw native:compile -Pnative
```

Spring Shell notes that the Maven binary is generated in **target/**. The actual filename depends on artifact and build configuration.

If not using the Spring Boot parent, configure the AOT and Native Build Tools executions matching your Spring Boot version yourself. Do not copy old plugin versions mechanically; use managed versions compatible with your project's JDK, Spring Boot, and GraalVM.

## 11. Test AOT Before Native Compilation

Native compilation can take a long time. You can run the application on the JVM while using AOT-generated initialization code to catch some errors earlier:

```bash
java -Dspring.aot.enabled=true -jar target/spring-shell-cli.jar hello
```

The JAR must contain AOT-generated code. With Maven, build with the **native** profile; with Gradle, enable the Native Image plugin so AOT tasks are configured.

If the application starts with **spring.aot.enabled=true**, confidence in AOT increases. However, it is still a JVM process; it does not prove a native image builds and runs successfully.

## 12. Native Tests and Verifying the Real Binary

Spring Boot Native Build Tools supports running tests inside a native image. For Spring Boot versions configured with native testing:

```bash
# Maven
./mvnw -PnativeTest test

# Gradle
./gradlew nativeTest
```

Native tests are typically slower than JVM tests because they must build an image containing the test engine and discovered tests. They can run on a CI schedule or release stage rather than after every small edit. Check documentation for your exact Spring Boot minor version to confirm supported profiles, plugins, and tasks.

For CLI applications, add smoke tests running the native executable directly:

```bash
# Replace path with the binary generated in build/native/nativeCompile or target.
./spring-shell-cli hello
status=$?
test "$status" -eq 0
```

A process test can use **ProcessBuilder** to run the binary, capture stdout/stderr, and assert the exit value:

```java
Process process = new ProcessBuilder(
        nativeBinary.toString(),
        "hello"
).redirectErrorStream(true).start();

String output = new String(
        process.getInputStream().readAllBytes(),
        StandardCharsets.UTF_8
);
int exitCode = process.waitFor();

assertThat(exitCode).isZero();
assertThat(output).contains("Hello");
```

The **nativeBinary** path should be passed from build configuration or a test environment variable. Do not hard-code developer-specific paths in test source code.

Minimum checks:

- Application starts up.
- Main commands are registered and execute.
- Arguments/options are parsed properly.
- Help and version commands work.
- Output contains expected content.
- Failing commands return status or exit codes matching the contract.
- Needed resources, configurations, and files are present inside the native image.
- No missing reflection/resource/proxy metadata errors occur at runtime.

## 13. Distinguish GraalVM Native Image from Native Terminal Providers

In Spring Shell, the word **native** can refer to two different things:

**GraalVM Native Image** compiles a Java application into a JVM-independent executable. It relies on AOT and reachability metadata, and is subject to the annotation-based command registration limitation noted above.

**JLine native terminal providers** use native code to communicate with the terminal. Spring Shell offers provider choices such as JANSI, JNI, JNA, and FFM. These are terminal runtime choices, not a way to compile the whole application into a GraalVM binary.

| Provider | Notes |
| --- | --- |
| JANSI | Supports terminal/ANSI handling via a dedicated provider |
| JNI | Uses Java Native Interface |
| JNA | Uses Java Native Access |
| FFM | Uses Foreign Function and Memory API; supported by Spring Shell from 3.4.x and requires JDK 22+ |

With FFM, JLine requires enabling native access:

```bash
java --enable-native-access=ALL-UNNAMED -jar spring-shell-cli.jar
```

Or add the attribute to the JAR manifest:

```text
Enable-Native-Access: ALL-UNNAMED
```

When using Gradle:

```groovy
tasks.named("bootJar") {
    manifest {
        attributes 'Enable-Native-Access': 'ALL-UNNAMED'
    }
}
```

If a basic shell suffices, **SystemShellRunner** uses Java Console and does not require JLine. This runner does not provide advanced features such as history, tab completion, and rich text formatting. If JLine is needed, add the corresponding module or starter and test the native provider on the target OS.

## 14. Check Dependencies and Reachability Metadata

Native Image performs static analysis to determine which code and resources to retain. Dynamically accessed elements may go undetected without hints:

- Reflection on classes, constructors, methods, or fields.
- Resources loaded by name or pattern.
- Serialization/deserialization.
- Dynamic proxies.
- JNI or native libraries.
- Dependencies loading resources or classes from runtime configuration.

Spring Shell provides its own GraalVM configuration, but cannot automatically supply metadata for every third-party dependency. If native image building or execution fails:

1. Identify missing classes/resources from the native runtime error.
2. Check whether the dependency already has reachability metadata.
3. Enable the GraalVM Reachability Metadata Repository in the build.
4. Add custom `RuntimeHints` or metadata if the application performs dynamic access.
5. Rebuild the native image and re-run smoke tests.

Do not add broad hints for all classes just to make the build pass. Hints should describe the exact reflection/resource/proxy usage your application actually needs; excessive metadata inflates binary size and obscures real root causes.

## 15. Recommended CI Pipeline

An upgrade pipeline can be split into stages:

| Stage | Content | Goal |
| --- | --- | --- |
| JVM tests | Service unit tests, `@ShellTest`, and parser/output tests | Catch business and command errors |
| Migration checks | Check dependencies, packages, and leftover 3.x APIs | Verify source/test migration |
| AOT-on-JVM | Run application with `spring.aot.enabled=true` | Verify AOT-generated code |
| Native compile | Build GraalVM image with metadata repository | Verify native build |
| Native smoke test | Run binary with representative commands and arguments | Verify real behavior |
| Native test suite | Run `nativeTest` on a schedule or before release | Deep verification on native runtime |

You do not need to run native image builds on every development iteration if build times are too long. However, every release must have evidence that the binary runs on the target OS/architecture.

## 16. Common Errors When Migrating Tests and Native

| Symptom | Cause | Fix |
| --- | --- | --- |
| Tests fail to compile after upgrade | 3.x test APIs were removed | Migrate to ShellTestClient, ShellScreen, ShellAssertions |
| Cannot inject ShellTestClient | Missing `spring-shell-starter-test` or `@ShellTest` | Add test starter and annotation |
| Command test hangs waiting for input | Command reads input while test only sends string | Use ShellInputProvider |
| Native build succeeds but has no commands | Using annotation-based command registration | Migrate commands to Command beans per current native limitation |
| JVM tests pass but native binary throws reflection errors | Missing reachability metadata | Enable metadata repository and add needed RuntimeHints |
| Resource present on JVM is missing in native | Resource not registered during AOT/native build | Declare resource hints |
| FFM provider reports missing native access | Native access permission not enabled | Use `--enable-native-access=ALL-UNNAMED` or manifest attribute |
| JLine features do not work | App uses SystemShellRunner or lacks `spring-shell-jline` | Select appropriate runner/provider and dependencies |
| Native tests take too long | Native test builds an image containing test engine | Keep most tests on JVM; run native tests in scheduled/release CI |
| Binary only runs on build machine | Native executable is tied to OS/architecture and system libraries | Build/test on an environment matching the target machine |

## 17. Upgrade Completion Checklist

- Upgrade Spring Shell 3.x to the latest 3.4.x release before moving major versions.
- Synchronize Spring Shell 4 with Spring Framework 7 and Spring Boot 4+.
- Update starters/modules, especially core-autoconfigure, JLine, and starter-test.
- Remove deleted test APIs such as ShellWriteSequence and @AutoConfigureShellTestClient.
- Migrate command tests to ShellTestClient and ShellScreen.
- Use ShellInputProvider for input/passwords; this overload is available since 4.0.2.
- Verify command output, unknown commands, and exception mapping on the JVM.
- Re-check native limitations of annotation-based command registration in the migration guide/issue #1229.
- Use Command or AbstractCommand beans if a native image is required under current support.
- Enable the GraalVM Reachability Metadata Repository.
- Run JVM tests, AOT-on-JVM checks, and native compilation.
- Execute the real native binary with representative commands, arguments, and error cases.
- Distinguish GraalVM Native Image from JLine native terminal providers.
- Check native access if choosing JLine FFM on JDK 22+.
- Run native smoke tests on the exact OS/architecture to be distributed.

## References

- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Shell 4.0.3 — Building and Native Support](https://docs.spring.io/spring-shell/reference/building.html)
- [Spring Shell 4.0.3 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.0.3 — ShellTestClient API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellTestClient.html)
- [Spring Shell 4.0.3 — ShellInputProvider API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.html)
- [Spring Shell — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Boot — Developing a Native Application](https://docs.spring.io/spring-boot/how-to/native-image/developing-your-first-application.html)
- [Spring Boot — Testing Native Images](https://docs.spring.io/spring-boot/how-to/native-image/testing-native-applications.html)
- [GraalVM — Reachability Metadata](https://www.graalvm.org/latest/reference-manual/native-image/metadata/)
