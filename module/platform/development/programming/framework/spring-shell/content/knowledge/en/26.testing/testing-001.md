# Layering Tests for Parser, Command, Service, and Process

Testing a Spring Shell application requires verifying several distinct layers: command-line syntax is parsed accurately, arguments are bound to the command, the command invokes the right service, Spring initializes all required beans, and the Java process returns the proper result to the operating system. If you only test the command method directly or only assert on displayed text, critical bugs can still slip through—such as mistyped options, missing beans, unregistered commands, or a process that always exits with code `0`.

This lesson is part of the **Testing** chapter. It builds a layered testing strategy spanning the parser, command, service, Spring context, and packaged process. Each layer has its own scope, tools, and failure modes to catch; together, these layers form a reliable test suite for terminals, scripts, and CI/CD.

After this lesson, you will be able to:

- Choose the right testing layer for the parser, command, service, and process.
- Test option, argument, quoting, and conversion syntax.
- Use `@ShellTest`, `ShellTestClient`, `ShellScreen`, and `ShellAssertions`.
- Simulate user input for commands with `ShellInputProvider`.
- Test services independently of the terminal and shell parser.
- Verify that commands, services, and configurations are registered in the Spring context.
- Execute the real JAR using `ProcessBuilder` to verify stdout, stderr, and exit codes.
- Organize layered tests in Maven/Gradle and CI.

## Why Layer Your Tests?

Spring Shell combines multiple components: the parser, command registry, argument binding, command methods, Spring beans, terminal renderer, and runners. No single test can thoroughly verify all of these components at once.

| Layer | Question to Answer | Suitable Tools |
| --- | --- | --- |
| Parser | Are the syntax and values parsed accurately? | `CommandParser`, syntax tests via the shell client. |
| Command | Does the command receive the right options, call the right service, and produce the expected output? | `@ShellTest`, `ShellTestClient`. |
| Service | Are the business rules correct when invoked independently? | JUnit, Mockito, or fake repositories. |
| Spring context | Are commands, services, configurations, and dependencies wired properly? | `@SpringBootTest`, `@ContextConfiguration`. |
| Process | Does the JAR start, terminate, and return the correct code to the OS? | `ProcessBuilder`, shell scripts, or CI jobs. |

The testing layers complement one another. Parser and service tests typically run fast; command tests verify component integration; process tests run slower but validate the real behavior of the distributable artifact.

```mermaid
flowchart TD
    A[Parser tests] --> B[Command tests]
    C[Service unit tests] --> B
    B --> D[Spring context tests]
    D --> E[Packaged process tests]
    E --> F[CI / release verification]
```

You do not need to run every edge case at the process layer. Cover most business variations in unit tests and command tests, then use a handful of representative scenarios at the process level to verify the packaged artifact and startup configuration.

## Testing Dependencies

For Spring Shell 4.x and Spring Boot, the commonly used test modules are:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-test-autoconfigure</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Manage the Spring Shell version through your project's dependency BOM or dependency management so the test modules stay aligned with the application version. `spring-shell-test` provides the core testing API; `spring-shell-test-autoconfigure` supplies `@ShellTest` and test auto-configuration for Spring Boot applications.

If your services require mocked dependencies, `spring-boot-starter-test` includes JUnit Jupiter, AssertJ, and Mockito. Only add other specialized libraries when the project genuinely needs them.

## Parser Layer: Testing Syntax and Input Parsing

The parser converts a text command line into a command name, arguments, and options. Cases to verify include:

- Long options and short options.
- `--key=value` and `--key value` forms.
- Positional arguments and option ordering.
- Values containing spaces enclosed in quotes.
- Unclosed quotes or invalid escape sequences.
- Missing required options.
- Values that cannot be converted to the target data type.

Example of semantically equivalent commands:

```text
report export --format csv --output report.csv
report export --format=csv --output=report.csv
report export --output report.csv --format csv
```

If a command accepts a description containing spaces, test the quoted syntax as well:

```text
report create --name "Monthly sales report"
```

### Testing CommandParser in Spring Shell 4.x

Spring Shell 4.x provides the `CommandParser` interface with `parse(String)` returning `ParsedInput`. You can inject the default parser from the application context to verify basic syntax handling. The following example assumes the application context registers `ReportCommands` as shown in the command testing section below so the parser recognizes the corresponding commands:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.core.command.CommandParser;
import org.springframework.shell.core.command.ParsedInput;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;

@ShellTest
@ContextConfiguration(classes = {TestShellApplication.class, ReportTestConfiguration.class})
class CommandParserTests {

    @Autowired
    CommandParser commandParser;

    @Test
    void parsesLongOptions() {
        ParsedInput parsed = commandParser.parse(
            "report status --id=42");

        assertThat(parsed).isNotNull();
    }

    @Test
    void acceptsQuotedValue() {
        assertThatCode(() -> commandParser.parse(
            "report note --message \"Monthly sales report\""))
            .doesNotThrowAnyException();
    }

    @Test
    void rejectsUnclosedQuote() {
        assertThatCode(() -> commandParser.parse(
            "report note --message \"Monthly sales report"))
            .isInstanceOf(RuntimeException.class);
    }
}
```

This test verifies that the parser is wired into the context and accepts/rejects basic input forms. If your application provides a custom parser, test that parser's specific rules separately. With the default parser, avoid duplicating all of the framework's internal tests; focus on testing the syntax patterns your users actually rely on.

In Spring Shell 4.x, `CommandParser.parse(String)` processes a raw command line. The 3.3.x parser API is different: `org.springframework.shell.command.CommandParser` accepts a `String[]` array and returns the 3.x-specific parse result. Do not use 4.x `ParsedInput` imports or assertions in a 3.3.x project.

### Testing the Parser Through Command Invocation

Testing the parser directly does not replace command tests. The parser might split tokens accurately while the command still receives the wrong type, wrong default, or calls the wrong service. Add `ShellTestClient` tests for important edge cases such as missing required options, invalid enum values, and inputs with whitespace.

## Service Layer: Testing Business Rules in Isolation

Services should not depend on the terminal, prompts, ANSI colors, or how the parser tokenizes input. Service unit tests focus on business outcomes and interactions with repositories or clients.

Example report service:

```java
import org.springframework.stereotype.Service;

record Report(String id, String status) {
}

class ReportNotFoundException extends RuntimeException {
    ReportNotFoundException(String reportId) {
        super("Report not found: " + reportId);
    }
}

interface ReportRepository {
    Report findById(String id);
}

@Service
class ReportService {

    private final ReportRepository repository;

    public ReportService(ReportRepository repository) {
        this.repository = repository;
    }

    public String status(String reportId) {
        Report report = repository.findById(reportId);
        if (report == null) {
            throw new ReportNotFoundException(reportId);
        }
        return report.status();
    }
}
```

Unit test using Mockito to verify return values and business branches:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReportServiceTests {

    @Mock
    ReportRepository repository;

    @InjectMocks
    ReportService service;

    @Test
    void returnsReportStatus() {
        when(repository.findById("42"))
            .thenReturn(new Report("42", "READY"));

        assertThat(service.status("42")).isEqualTo("READY");
        verify(repository).findById("42");
    }

    @Test
    void rejectsUnknownReport() {
        when(repository.findById("missing")).thenReturn(null);

        assertThatThrownBy(() -> service.status("missing"))
            .isInstanceOf(ReportNotFoundException.class);
    }
}
```

`Report` and `ReportNotFoundException` are application-defined types and exceptions. The test focuses strictly on service behavior without booting Spring Shell or a terminal.

For services involving transactions, security, caching, or events, add appropriate integration tests to verify that Spring proxies and infrastructure behave properly. Unit tests using `new` or `@InjectMocks` do not exercise Spring-provided interceptors.

## Command Layer: Testing Binding, Service Calls, and Output

Command tests should execute through Spring Shell to verify how the parser, command registry, argument binding, and result handlers work together. Spring Shell 4.x provides:

- `@ShellTest`: creates a test context for shell components.
- `ShellTestClient`: sends commands or simulated inputs.
- `ShellScreen`: represents the rendered shell screen output.
- `ShellAssertions`: assertions tailored to the shell screen.
- `ShellInputProvider`: supplies input or passwords for commands that prompt for extra data.

Example command:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    private final ReportService reportService;

    public ReportCommands(ReportService reportService) {
        this.reportService = reportService;
    }

    @Command(name = "report status", description = "View report status")
    public String status(@Option(longName = "id") String id) {
        return "Report " + id + ": " + reportService.status(id);
    }

    @Command(name = "report note", description = "Add report note")
    public String note(@Option(longName = "message") String message) {
        return "Note: " + message;
    }
}
```

Create a test application and a stub service dependency bean:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
class TestShellApplication {
}
```

Place `TestShellApplication`, `ReportCommands`, and the test classes in packages covered by the application's component scan so the command beans are discovered.

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration
class ReportTestConfiguration {

    @Bean
    ReportRepository reportRepository() {
        return id -> new Report(id, "READY");
    }
}
```

Test the command with `ShellTestClient`:

```java
import static org.springframework.shell.test.ShellAssertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = {
    TestShellApplication.class,
    ReportTestConfiguration.class
})
class ReportCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void bindsOptionAndDisplaysServiceResult() throws Exception {
        ShellScreen screen = client.sendCommand("report status --id 42");

        assertThat(screen).containsText("Report 42: READY");
    }
}
```

`ShellTestClient.sendCommand(...)` executes the command as if a user had typed it. The test simultaneously verifies command name resolution, option syntax, parameter binding, service wiring, and final output. If a command does not exist, `sendCommand(...)` may throw `CommandNotFoundException`; test that case when the command registry is an important part of your configuration.

### Simulating Additional Input

Commands may read data via `CommandContext.inputReader()` or prompts/components. In Spring Shell 4.x, `ShellInputProvider` supplies test input:

```java
import org.springframework.shell.test.ShellInputProvider;
import org.springframework.shell.test.ShellScreen;

ShellInputProvider input = ShellInputProvider
    .providerFor("report annotate")
    .withInput("Verified")
    .build();

ShellScreen screen = client.sendCommand(input);
```

The API also supports a separate password queue for testing secret prompts. Never put real passwords into test logs or committed fixtures. Use dummy test values and assert that the output does not leak the password contents.

### Testing Error Cases and Validation

Command tests should cover:

- Missing required options.
- Options that cannot be converted to the target type.
- Values failing validation constraints.
- Non-existent or currently unavailable commands.
- Business exceptions thrown by services.
- Clear error output that does not expose unintended stack traces or secrets.

Do not test only happy-path commands. Parser errors, validation errors, and business exceptions typically flow through different result handlers.

## Testing Interactive Sessions in Spring Shell 3.3.x

The Spring Shell 3.3.x test API differs from the `sendCommand(...)` API in 4.x. In 3.3.x, `ShellTestClient` provides interactive and non-interactive sessions:

```java
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.InteractiveShellSession;
import org.springframework.shell.test.ShellTestClient.NonInteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.annotation.DirtiesContext;

import static org.awaitility.Awaitility.await;

@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class InteractiveShellTests {

    @Autowired
    ShellTestClient client;

    @Test
    void sendsCommandToInteractiveSession() {
        InteractiveShellSession session = client.interactive().run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                .containsText("shell"));

        session.write(session.writeSequence()
            .text("help")
            .carriageReturn()
            .build());

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                .containsText("AVAILABLE COMMANDS"));
    }
}
```

For non-interactive commands, the 3.3.x API uses `client.nonInterative(...).run()`—note the exact spelling `nonInterative` in the API:

```java
NonInteractiveShellSession session = client
    .nonInterative("report", "status", "--id", "42")
    .run();

await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
    ShellAssertions.assertThat(session.screen())
        .containsText("Report 42: READY"));
```

Sessions perform asynchronous terminal operations. Wait for a specific condition using Awaitility or an equivalent synchronization mechanism; avoid fixed `Thread.sleep(...)` calls. `@DirtiesContext` after each test method is helpful when tests create interactive sessions with their own terminal state.

Do not copy 3.3.x session APIs directly into 4.x tests. Spring Shell 4.x uses `ShellTestClient.sendCommand(...)` for commands and `ShellInputProvider` for additional input.

## Spring Context Layer: Verifying Wiring and Configuration

Unit tests can instantiate services successfully even when the Spring application context fails to start. Context tests verify that components are registered properly:

- Command beans are discovered and registered.
- Services, repositories, and clients are injected.
- Configuration properties are bound.
- Profile-specific beans are selected accurately.
- Configuration validation is enabled.
- No beans are missing or have conflicting implementations.

Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest(
    classes = {TestShellApplication.class, ReportTestConfiguration.class},
    properties = "spring.shell.interactive.enabled=false")
class ApplicationContextTests {

    @Autowired
    ApplicationContext context;

    @Test
    void registersCommandAndServiceBeans() {
        assertThat(context.getBean(ReportCommands.class)).isNotNull();
        assertThat(context.getBean(ReportService.class)).isNotNull();
    }
}
```

Setting `spring.shell.interactive.enabled=false` prevents opening an interactive REPL during application startup tests. If you only need to test shell components, `@ShellTest` is typically lighter than a full `@SpringBootTest`. When you need to verify full auto-configuration, profiles, and external configuration, use a full context test.

## End-to-End Testing with Spring Boot

Spring Shell can be tested end-to-end inside a Spring Boot test context using `@SpringBootTest` and `OutputCaptureExtension`. This approach is useful when you want to launch a command via the application runner and inspect console output.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.junit.jupiter.api.extension.ExtendWith;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE,
    useMainMethod = SpringBootTest.UseMainMethod.ALWAYS,
    classes = MyShellApplication.class,
    properties = "spring.shell.interactive.enabled=false",
    args = {"report", "status", "--id", "42"})
@ExtendWith(OutputCaptureExtension.class)
class ShellStartupTests {

    @Test
    void executesStartupCommand(CapturedOutput output) {
        assertThat(output).contains("Report 42: READY");
    }
}
```

Because the command is passed in `@SpringBootTest`'s `args`, this approach is inconvenient when running many different commands within the same test class. Use `ShellTestClient` for testing multiple commands; use `@SpringBootTest` with `OutputCaptureExtension` for a representative startup scenario.

## Process Layer: Testing the Real JAR and Exit Codes

The shell test client executes commands inside a test context. It does not replace testing an independent Java process. Process tests verify that the packaged artifact runs properly in an environment close to production:

- The JAR launches with the target JVM and deployment configuration.
- The runner selects interactive or non-interactive mode properly.
- Commands execute via process arguments.
- stdout contains result data and stderr contains logs/errors as designed.
- The process terminates within the allowed timeout.
- The exit code reflects success or failure.

Example testing the JAR with `ProcessBuilder`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportCliProcessTests {

    @Test
    void runsStatusCommandAndReturnsSuccess(@TempDir Path tempDir) throws Exception {
        Path stdout = tempDir.resolve("report-cli.out");
        Path stderr = tempDir.resolve("report-cli.err");
        String javaExecutable = Path.of(
            System.getProperty("java.home"),
            "bin",
            System.getProperty("os.name").startsWith("Windows") ? "java.exe" : "java")
            .toString();

        Process process = new ProcessBuilder(
                javaExecutable,
                "-Dspring.shell.interactive.enabled=false",
                "-jar", "target/report-cli.jar",
                "report", "status", "--id", "42")
            .redirectOutput(stdout.toFile())
            .redirectError(stderr.toFile())
            .start();

        boolean finished = process.waitFor(30, TimeUnit.SECONDS);
        if (!finished) {
            process.destroyForcibly();
            process.waitFor();
        }

        assertThat(finished).isTrue();
        assertThat(process.exitValue()).isZero();
        assertThat(Files.readString(stdout)).contains("Report 42: READY");
    }
}
```

Place system properties before `-jar` so the JVM picks them up. Command tokens placed after the JAR filename are passed as application arguments. `ProcessBuilder` takes individual tokens directly, so you do not need to manually add Bash or PowerShell quotes around each argument. If a value contains spaces, pass it as a single string element in the arguments list.

In real tests, resolve the JAR path from the build output or a system property instead of relying on a fixed working directory. Clean up temporary files using `@TempDir` or `Files.deleteIfExists(...)` after the test.

### Testing Failure Cases

Add a test that runs the command with invalid data or a non-existent resource. Verify that the process returns a non-zero exit code, stderr contains an appropriate error message, and no accidental success output file is created. If the application uses custom exit codes, assert on the exact documented code.

Do not check only the output text. A command can print an error message while the process still exits with `0`; pipelines will treat that as success. Similarly, do not assume the process exit code matches a command's `ExitStatus` unless you have verified the runner/exception mapper bridge in the application.

### Running Process Tests After Packaging

Process tests require the JAR to already be built. With Maven, place these tests in the integration-test phase using Maven Failsafe and run `mvn verify`. With Gradle, create an `integrationTest` source set/task depending on `bootJar` or `jar`, and wire that task into `check` when needed in CI.

Do not run JAR-dependent process tests during the unit test phase before the artifact is packaged, unless the build explicitly prepares the JAR beforehand.

## Testing Terminal Output and Asynchronous Input

A terminal differs from a plain text string. Visible content may include ANSI escape sequences, cursor controls, in-place line updates, and terminal resizing. Therefore:

- Prefer assertions on meaningful text content over exact matching of raw strings containing ANSI codes.
- Test tables or TUI views across several representative terminal sizes.
- Wait for screen update conditions rather than assuming input writes are synchronous.
- Test Unicode characters, line endings, and long content on the target operating systems.
- Use emulated terminals for automated tests, and still run smoke tests on real terminals before release.

Spring Shell test auto-configuration lets you configure the emulated terminal dimensions via `spring.shell.test.terminal-width` and `spring.shell.test.terminal-height` in 3.x releases. For example:

```java
@ShellTest(properties = {
    "spring.shell.test.terminal-width=120",
    "spring.shell.test.terminal-height=40"
})
class WideTerminalTests {
}
```

These terminal test properties belong to the 3.x test auto-configuration. Verify the exact annotation API and properties for your target version before reusing this configuration in a 4.x project.

## Recommended Testing Matrix

| Area | Happy Path Cases | Failure Cases |
| --- | --- | --- |
| Parser | Valid options, valid quoting, varied option order. | Missing options, wrong types, unclosed quotes. |
| Command | Proper binding, right service call, expected output. | Unknown command, unavailable command, handled exceptions. |
| Service | Correct business result, expected dependency calls. | Missing data, rule violations, dependency failures. |
| Context | Beans and profiles registered properly. | Missing beans, misconfiguration, validation failure. |
| Process | JAR boots, expected stdout, exit code `0`. | Timeout, error on stderr, non-zero exit code. |
| Terminal | Prompts, tables, selectors, and TUI render properly. | Narrow terminal, invalid input, missing TTY. |

You do not need to test every combination at every layer. Put most data variations and business rules into service unit tests; test primary wiring paths in command/context tests; and choose representative scenarios for process tests.

## Organizing Tests in CI

A typical pipeline is structured into the following stages:

1. **Unit tests:** custom parsers, services, mappers, and validators running fast.
2. **Shell component tests:** command binding, output, prompts, and input providers.
3. **Context tests:** Spring wiring, configuration properties, profiles, and security.
4. **Package:** build the distributable JAR/application.
5. **Process integration tests:** run the artifact with both succeeding and failing commands; verify stdout, stderr, timeout, and exit codes.
6. **Cross-platform smoke tests:** run a small command suite on both Linux and Windows if the CLI supports both.

When tests depend on the environment, use dedicated profiles or test configurations. Never call production APIs, never use real credentials, and never depend on mutable external data. If you need to test HTTP clients, use a mock server or deterministic stubs.

## Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Context test hangs at a prompt | The interactive runner is enabled and the test sends no exit command. | Use `@ShellTest` or disable interactive mode in context tests. |
| Command test misses option errors | Calling the Java method directly, bypassing the parser and argument binding. | Invoke commands via `ShellTestClient`. |
| Service test requires booting a terminal | The service depends directly on command/UI classes. | Extract business logic into an independent service and mock repositories/clients. |
| Flaky interactive tests | Screen updates occur asynchronously. | Use Awaitility or a bounded wait condition instead of fixed sleeps. |
| Output assertions fail due to colors | Asserting exact ANSI escape codes or terminal whitespace. | Assert on meaningful text content and control theme/terminal settings as needed. |
| `@ShellTest` cannot find beans | Missing test auto-configuration or configuration class not imported. | Add the proper test module and `@ContextConfiguration`/`@Import`. |
| Process test always returns `0` | Test only checks output or error-to-exit-code mapping is unconfigured. | Assert on `Process.exitValue()` and test failure paths explicitly. |
| Process test times out | Runner waits for input, background thread keeps JVM alive, or command blocks. | Disable interactive mode, add timeouts, and capture logs/thread dumps if needed. |
| JAR missing during test | Process test runs before the packaging phase. | Move to `integration-test`/`verify` or a task depending on `bootJar`. |
| Tests pass on Linux but fail on Windows | Differences in quoting, line endings, paths, Unicode, or shell redirection. | Pass discrete tokens to `ProcessBuilder`, use the `Path` API, and run cross-platform CI. |
| 3.3.x test fails to compile against 4.x API | Test client/parser APIs changed between major versions. | Use the test API matching your project's Spring Shell dependency version. |

## Pre-Release Checklist

- [ ] Parser is tested with key options, arguments, quoting, and type conversions.
- [ ] Commands are invoked via `ShellTestClient`, not only by calling methods directly.
- [ ] Additional input and password prompts are simulated with test data.
- [ ] Services have unit tests covering both success paths and business exceptions.
- [ ] Spring context tests verify command, service, and configuration wiring.
- [ ] Interactive tests specify timeouts and synchronize on screen updates.
- [ ] Terminal output is verified at appropriate terminal dimensions.
- [ ] Process tests run the packaged JAR and verify real exit codes.
- [ ] stdout and stderr are verified separately if the CLI separates streams.
- [ ] Process tests enforce timeouts and destroy hanging processes.
- [ ] CI tests at least one succeeding and one failing scenario at the process level.
- [ ] Test APIs match the project's Spring Shell version (3.3.x or 4.x).

## Key Takeaways

Layered testing helps pinpoint bugs where they happen: parser tests verify syntax; command tests verify binding, service calls, and output; service tests verify business rules; context tests verify Spring wiring; and process tests verify the real JAR, stdout/stderr, and exit codes. In Spring Shell 4.x, use `@ShellTest`, `ShellTestClient.sendCommand(...)`, `ShellScreen`, `ShellAssertions`, and `ShellInputProvider`. In 3.3.x, `ShellTestClient` uses interactive and non-interactive sessions. Always test the packaged artifact at the process level before shipping a CLI into CI/CD.

## References

- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html): `@ShellTest`, `ShellTestClient`, `ShellScreen`, `ShellAssertions`, `ShellInputProvider`, and end-to-end tests.
- [Spring Shell 4.0.3 API — `ShellTestClient`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellTestClient.html): sending commands and input providers into the shell.
- [Spring Shell 4.0.3 API — `ShellInputProvider`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.html): simulating user input and passwords for commands.
- [Spring Shell 4.0.3 API — `CommandParser`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html): parsing raw input into `ParsedInput`.
- [Spring Shell 4.0.3 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): options, arguments, quoting, and escaping.
- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): interactive and non-interactive runners in the 3.3.x line.
- [Spring Shell 3.3.0 API — `ShellTestClient`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.html): interactive and non-interactive session API in the 3.x line.
- [Spring Shell 3.3.0 API — `ShellAssertions`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellAssertions.html): assertions for `ShellScreen` content.
- [Spring Shell 3.3.0 API — `@ShellTest`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/autoconfigure/ShellTest.html): bootstrapping the test context and configuring the test terminal.
- [Spring Shell 4.0.4 Release](https://spring.io/blog/2026/11/19/spring-shell-4-0-4-available-now/): the 4.0.4 release and maintenance status of the 4.x line.
