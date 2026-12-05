# Writing Tests for the Same Command Contract on Your Active Model

A Spring Shell command can work properly when invoked directly as a Java method and still fail when a user types the command. The parser may bind the wrong option, apply an unexpected default value, fail type conversion, or display an incorrect message. Therefore, command tests must verify the contract that users actually observe.

That contract includes command name, arguments/options, default values, data types, validation, help, output, error messages, and how the command terminates. This lesson builds a test suite for an item-lookup command by SKU, using Spring Shell 3.3.4 as the primary example. The same shell-level testing approach applies whether the project registers commands via the annotation model or the programmatic model.

## 1. Testing the Command Contract Instead of Only the Method

Suppose the application provides the command:

~~~text
inventory find --sku SKU-42 --limit 5
~~~

Users care about the following behaviors:

| Contract Element | What to Verify |
|---|---|
| Command name | `inventory find` is registered and invocable |
| Required option | `--sku` must have a value |
| Type conversion | `--limit` is converted to an integer |
| Default value | Omitting `--limit` uses `10` |
| Validation | SKU matches the format and limit is within the allowed range |
| Result | Output includes the SKU and applied limit |
| Errors | Invalid input produces a stable, clear message |
| Help | Users can view the description and options |
| Interaction | Prompts or follow-up inputs behave properly if the command needs them |
| Exit status | Process returns the specified exit code when run non-interactively |

Testing the Java method directly verifies only Java logic. It bypasses Spring Shell's parser, converters, command registry, and result handlers. A contract test suite must submit the full command string as entered by a user.

## 2. Selecting Your Project's Command Model

Spring Shell supports two ways to register commands:

- **Annotation model:** methods inside a component marked with annotations.
- **Programmatic model:** commands built and registered as beans or registrations.

In Spring Shell 3.3.x, the annotation model typically uses `@ShellComponent`, `@ShellMethod`, and `@ShellOption`. The programmatic model uses `CommandRegistration` beans. Spring Shell 4.x moves annotations to `@Command`, `@Option`, and `@Argument`, and can also register `Command` beans.

You do not need to change command registration models just to write tests. `ShellTestClient` routes command strings through the application's parser and registry; therefore, tests verify the same CLI contract whether commands are registered via annotations or programmatically.

In the main examples below, commands use Spring Shell 3.3.4's annotation model. If your project uses `CommandRegistration`, keep the command strings and assertions intact and adjust the test context configuration to import your registration beans.

## 3. Preparing Test Dependencies

For Spring Shell 3.3.4, test support is split into two modules:

- `spring-shell-test`: test APIs such as `ShellTestClient`, `ShellScreen`, and `ShellAssertions`.
- `spring-shell-test-autoconfigure`: the `@ShellTest` annotation and test auto-configuration.

Add these dependencies to Maven:

~~~xml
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
~~~

If your project uses Gradle:

~~~groovy
dependencies {
    testImplementation("org.springframework.shell:spring-shell-test")
    testImplementation("org.springframework.shell:spring-shell-test-autoconfigure")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

Use the Spring Shell BOM or existing project dependency management so test modules match the runtime version. Never set a different version manually for `spring-shell-test`.

## 4. Creating a Sample Command with a Clear Contract

The example below uses the Spring Shell 3.3.x annotation model. The command accepts a required SKU and a limit with a default value:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class InventoryCommands {

    private final InventoryQueryService queryService;

    public InventoryCommands(InventoryQueryService queryService) {
        this.queryService = queryService;
    }

    @ShellMethod(
            key = "inventory find",
            value = "Find an item by SKU code.")
    public String find(
            @ShellOption(value = "--sku", help = "SKU code to search for")
            String sku,
            @ShellOption(
                    value = "--limit",
                    defaultValue = "10",
                    help = "Maximum number of results")
            int limit) {
        try {
            return queryService.find(sku, limit);
        }
        catch (InvalidInventoryQueryException ex) {
            return "ERROR: " + ex.getMessage();
        }
    }
}
~~~

The service holds business validation:

~~~java
import org.springframework.stereotype.Service;

@Service
public class InventoryQueryService {

    public String find(String sku, int limit) {
        if (sku == null || !sku.matches("SKU-[A-Z0-9]{2,8}")) {
            throw new InvalidInventoryQueryException(
                    "SKU must start with SKU- followed by 2 to 8 uppercase letters or digits.");
        }
        if (limit < 1 || limit > 50) {
            throw new InvalidInventoryQueryException(
                    "limit must be between 1 and 50.");
        }

        return "sku=%s; limit=%d; status=ACTIVE".formatted(sku, limit);
    }
}
~~~

Business exception:

~~~java
public class InvalidInventoryQueryException extends RuntimeException {

    public InvalidInventoryQueryException(String message) {
        super(message);
    }
}
~~~

Display contract of the example:

~~~text
shell:>inventory find --sku SKU-42
sku=SKU-42; limit=10; status=ACTIVE

shell:>inventory find --sku SKU-42 --limit 5
sku=SKU-42; limit=5; status=ACTIVE

shell:>inventory find --sku bad
ERROR: SKU must start with SKU- followed by 2 to 8 uppercase letters or digits.
~~~

The command converts business exceptions into a user-facing message. For automation applications that need a non-zero exit code on failure, also define an exit-status contract in the runner/command model and test at the process level; printing an `ERROR` string in output does not automatically mean the process exited with an error code.

## 5. Using @ShellTest and ShellTestClient

`@ShellTest` sets up a test context focused on shell components. `ShellTestClient` simulates a user submitting commands and reading the screen output.

Create a test configuration importing only the beans needed for the command:

~~~java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Import;

@SpringBootConfiguration
@EnableAutoConfiguration
@Import({
        InventoryCommands.class,
        InventoryQueryService.class
})
class InventoryShellTestApplication {
}
~~~

Contract tests:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = InventoryShellTestApplication.class)
class InventoryCommandContractTests {

    @Autowired
    ShellTestClient client;

    @Test
    void usesDefaultLimitWhenOptionIsOmitted() {
        var session = client
                .nonInterative("inventory find --sku SKU-42")
                .run();

        ShellAssertions.assertThat(session.screen())
                .containsText("sku=SKU-42; limit=10; status=ACTIVE");
    }

    @Test
    void bindsExplicitLimit() {
        var session = client
                .nonInterative(
                        "inventory find --sku SKU-42 --limit 5")
                .run();

        ShellAssertions.assertThat(session.screen())
                .containsText("sku=SKU-42; limit=5; status=ACTIVE");
    }

    @Test
    void mapsDomainValidationErrorToCliMessage() {
        var session = client
                .nonInterative("inventory find --sku bad")
                .run();

        ShellAssertions.assertThat(session.screen())
                .containsText("ERROR: SKU must start with SKU-");
    }

    @Test
    void helpDescribesTheCommand() {
        var session = client
                .nonInterative("help inventory find")
                .run();

        ShellAssertions.assertThat(session.screen())
                .containsText("Find an item by SKU code");
    }
}
~~~

In the Spring Shell 3.3.x API, the non-interactive method name is `nonInterative(...)` (missing the "c" in "Interactive"). That is the API spelling in this release. `run()` executes the session, while `screen()` returns rendered contents for assertions.

If your project already has a test application configuration, use it instead of `InventoryShellTestApplication`. Import only the command, service, and required dependencies; avoid booting full production infrastructure inside contract tests unless needed.

## 6. Testing Validation Across Two Layers

Validation can occur at both the parser and business layers:

| Layer | Example | What to Test |
|---|---|---|
| Parser/binding | `--limit abc` cannot convert to `int` | Command is rejected before reaching business logic |
| Required option | Missing `--sku` | User receives a missing-input error message |
| Domain validation | Malformed SKU | Stable business error message |
| Range validation | `--limit 0` or `--limit 51` | Out-of-range values are rejected |

Testing the service directly verifies business rules:

~~~java
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

class InventoryQueryServiceTests {

    private final InventoryQueryService service =
            new InventoryQueryService();

    @Test
    void rejectsSkuWithInvalidFormat() {
        assertThatThrownBy(() -> service.find("bad", 10))
                .isInstanceOf(InvalidInventoryQueryException.class)
                .hasMessageContaining("SKU must start with SKU-");
    }

    @Test
    void rejectsLimitOutsideAllowedRange() {
        assertThatThrownBy(() -> service.find("SKU-42", 0))
                .isInstanceOf(InvalidInventoryQueryException.class)
                .hasMessageContaining("limit");
    }
}
~~~

Shell contract tests verify the message after the command formats it into output. The two test layers answer different questions: does the service enforce rules properly, and does the user receive the right message?

For type conversion errors or missing options, inspect parser output with `ShellTestClient` and assert the application's public error text. Avoid coupling to exact internal Spring exception wording, which can change across versions. If your application has a custom exception handler, assert the exact message that handler promises to users.

## 7. Testing Help and Option Names as Part of the API

Help is part of the CLI contract. Renaming a command, option, or description can affect script authors and operations documentation.

Verify these points:

- The command appears under the exact expected name.
- The short description explains what the command does.
- Required options are marked as mandatory.
- Default values are described accurately.
- Option names and aliases have not changed unexpectedly.
- Usage examples in help match the real command.

You can invoke the help command inside `ShellTestClient`:

~~~java
@Test
void helpListsThePublicOptions() {
    var session = client
            .nonInterative("help inventory find")
            .run();

    var screen = session.screen();
    ShellAssertions.assertThat(screen)
            .containsText("inventory find")
            .containsText("--sku")
            .containsText("--limit");
}
~~~

Avoid comparing the entire help output as a single long string whenever possible. Spacing, option order, or column alignment can change across terminal widths and versions. Assert only the elements that belong to the contract.

## 8. Testing Commands Registered via the Programmatic Model

If a Spring Shell 3.3.x project uses `CommandRegistration` beans, commands still appear in `CommandRegistry`. Shell-level tests do not need to care whether a command came from `@ShellMethod` or `CommandRegistration`.

Once the registration declares its target and bindings, keep the same contract tests:

~~~java
var session = client
        .nonInterative("inventory find --sku SKU-42 --limit 5")
        .run();

ShellAssertions.assertThat(session.screen())
        .containsText("sku=SKU-42; limit=5");
~~~

What matters is sending public command syntax through the parser/registry. Never write tests that only invoke the registration's handler lambda directly, because that bypasses command names, options, and type conversion.

In Spring Shell 3.3.x, `CommandRegistration` beans are auto-registered. If your project constructs a custom `CommandCatalog` or registers commands dynamically, ensure tests load that registry before sending commands.

## 9. Testing Interactive Sessions and Prompts

If a command prompts for additional input, test interactive sessions separately from non-interactive tests. Spring Shell 3.3.x lets you create an `InteractiveShellSession` via `ShellTestClient`.

~~~java
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

import static org.awaitility.Awaitility.await;
import static org.springframework.test.annotation.DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD;

@ShellTest
@DirtiesContext(classMode = AFTER_EACH_TEST_METHOD)
class InventoryInteractiveTests {

    @Autowired
    ShellTestClient client;

    @Test
    void opensPromptAndAcceptsHelpCommand() {
        var session = client.interactive().run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("shell"));

        session.write(
                session.writeSequence()
                        .text("help")
                        .carriageReturn()
                        .build());

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("AVAILABLE COMMANDS"));
    }
}
~~~

Interactive sessions hold terminal and runner state. Use isolated contexts or `@DirtiesContext` when each test needs a clean session so history, prompts, or screen contents from one test do not leak into the next.

If a command reads additional input, feed answers through the session's write sequence or use `ShellInputProvider` in versions that support it. Tests should verify both the displayed prompt and how the application handles the response.

## 10. Testing Completion

Completion consists of a provider generating candidates and a terminal rendering them. Verify these two parts separately:

1. **Provider tests:** invoke provider logic with an appropriate context and assert the candidate list.
2. **Interactive smoke tests:** run the application with JLine in a terminal/pseudo-terminal, type a partial command, and send a Tab key to inspect real suggestions.

Spring Shell 3.3's `ShellWriteSequence` supports text, carriage return, and several navigation keys. It does not offer a dedicated Tab action in write sequences. Therefore, do not claim `ShellTestClient` tested Tab completion merely because command tests passed.

If completion is an important feature, add a separate smoke test in a real terminal or pseudo-terminal. Verify:

- Candidates match the current context and cursor position.
- Candidates exclude disabled values or unauthorized data.
- Tab completes a unique candidate as expected.
- Multiple candidates are displayed when multiple matches exist.
- A failing provider or empty dataset does not break the shell session.

## 11. Testing Output and Formatting

Output is also part of the CLI contract, especially when a command is invoked from scripts and piped into other tools.

For text output:

- Verify key fields appear.
- Verify units, date formats, and decimal separators if users depend on them.
- Avoid asserting ANSI color codes in business tests.
- Avoid asserting exact padding/column alignment unless layout is a fixed contract.

For JSON or CSV output:

- Parse the output with a matching parser and compare structured values.
- Verify headers, column order, and encoding if part of the command's promise.
- Test quoting, delimiters, newlines, and Unicode data.
- Verify stdout contains only the payload if users pipe it; send diagnostics to stderr.

For example, instead of asserting an entire table:

~~~java
ShellAssertions.assertThat(session.screen())
        .containsText("SKU-42")
        .containsText("ACTIVE");
~~~

If a command emits JSON, extract the output according to the application's convention and parse it as JSON before asserting. Never verify JSON by searching for a substring that might match in multiple places.

## 12. Testing Exit Codes at the Process Level

`ShellTestClient` sends commands and inspects the screen. It does not replace testing the packaged artifact and does not always expose the Java process's exit code.

If your application's contract includes exit codes, launch the JAR as a child process:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.assertj.core.api.Assertions.assertThat;

class InventoryProcessTests {

    @Test
    void successfulCommandReturnsZero(
            @TempDir Path directory) throws Exception {

        Path output = directory.resolve("stdout.txt");
        Process process = new ProcessBuilder(
                "java",
                "-jar",
                "build/libs/inventory-shell.jar",
                "inventory",
                "find",
                "--sku",
                "SKU-42")
                .redirectErrorStream(true)
                .redirectOutput(output.toFile())
                .start();

        boolean finished = process.waitFor(15, TimeUnit.SECONDS);
        if (!finished) {
            process.destroyForcibly();
        }
        assertThat(finished).isTrue();
        assertThat(process.exitValue()).isZero();

        String text = Files.readString(output, StandardCharsets.UTF_8);
        assertThat(text).contains("sku=SKU-42");
    }
}
~~~

The JAR path and Java executable should come from your project's build/test configuration. The example illustrates the test boundary; do not hard-code a build path if your project has multiple modules or classifiers.

Add tests for invalid inputs to confirm promised exit codes:

~~~java
assertThat(process.exitValue()).isEqualTo(expectedFailureCode);
~~~

`expectedFailureCode` must follow the convention chosen by your application. Never assume every exception in an annotated command automatically produces the same exit code across every runner. Run the exact command in the exact non-interactive mode used by automation.

## 13. Distinguishing Logic Tests, Shell Tests, and Process Tests

The three test layers complement each other:

| Layer | Tools | Primary Verification |
|---|---|---|
| Unit tests | JUnit, Mockito/AssertJ | Business rules, validation, data mapping |
| Shell contract tests | `@ShellTest`, `ShellTestClient`, `ShellAssertions` | Parser, binding, command registry, help, and output |
| Process/terminal tests | `ProcessBuilder`, terminal or pseudo-terminal | Startup, runners, exit codes, signals, Tab, and process shutdown |

Do not push every test up to the process layer. That layer is slower and more environment-dependent. Use unit tests for broad input combinations; use shell contract tests for representative command flows; use process/terminal tests for behaviors that only exist at the process boundary.

## 14. Testing Spring Shell 4.x

Spring Shell 4.x provides its own test starter:

~~~groovy
dependencies {
    testImplementation("org.springframework.shell:spring-shell-starter-test")
}
~~~

In the 4.x API, `ShellTestClient` provides `sendCommand(String)` and returns `ShellScreen`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = InventoryShellApplication.class)
class InventoryCommandContractTests {

    @Autowired
    ShellTestClient client;

    @Test
    void preservesThePublicCommandContract() throws Exception {
        var screen = client.sendCommand(
                "inventory find --sku SKU-42 --limit 5");

        ShellAssertions.assertThat(screen)
                .containsText("sku=SKU-42; limit=5");
    }
}
~~~

In Spring Shell 4, command annotations use `@Command`, `@Option`, and `@Argument`; the programmatic model uses `Command` beans. How commands are written differs, yet the command string users type and assertions on output remain the contract to preserve.

Never mix 3.3 and 4.x imports or test APIs in the same test source. When upgrading major versions, update test dependencies, annotations, and command-sending calls according to the new version's API.

## 15. Common Pitfalls When Writing Contract Tests

| Pitfall | Consequence | Fix |
|---|---|---|
| Calling command methods directly | Bypasses parser and binding | Send command strings via `ShellTestClient` |
| Testing only the service | Command may bind the wrong option while tests pass | Add shell contract tests |
| Asserting the entire terminal screen | Fragile tests due to padding, colors, or terminal width | Assert only contract elements |
| Using `@SpringBootTest` for every shell test | Heavy context; runner may wait for input | Use `@ShellTest` for shell-focused tests |
| Concluding Tab works from non-interactive tests | Does not test JLine line editor | Add interactive terminal smoke tests |
| Checking `ERROR` text and assuming non-zero exit code | Output text and exit codes are separate contracts | Run the process and assert `exitValue()` |
| Merging parser and business error checks | Unclear which layer failed | Test parser/binding and service validation separately |
| Depending on production data in tests | Results vary across environments | Use fixtures or deterministic stub services |
| Mixing 3.3 and 4.x APIs | Tests fail to compile or misbehave | Align test dependencies via the version BOM |
| Failing to isolate interactive sessions | History/screen leaks between tests | Use fresh contexts/sessions as needed |

## 16. Suggested Contract Test Matrix

For each important command, build a matrix derived from its public contract:

| Category | Minimum Test Cases |
|---|---|
| Registration | Command name appears in help |
| Binding | Positional arguments and named options bind properly |
| Defaults | Omitting optional options applies default values |
| Conversion | Strings convert to expected target types |
| Required | Missing required options are rejected |
| Validation | Malformed or out-of-range values are rejected |
| Business result | Valid inputs produce expected output |
| Error message | Users receive stable messages without stack traces |
| Help | Description, usage, and options are accurate |
| Completion | Provider returns expected candidates; Tab smoke-tested in terminal |
| Interactive input | Prompts accept answers and process them properly |
| Output format | Text/JSON/CSV matches the contract |
| Exit code | Process returns expected success and failure codes |
| Automation | Non-interactive command exits without waiting for REPL |

Not every command needs every row. Select cases matching the command's features and audience, while preserving every behavior promised in documentation or operational scripts.

## 17. Workflow When Changing a Command

When renaming a command, adding options, or changing output, follow this sequence:

1. Record the current public command syntax.
2. Specify defaults, required options, data types, and validation.
3. Update unit tests for business logic.
4. Update shell contract tests with real command strings.
5. Check help output and user-facing error messages.
6. If prompts or completion exist, test interactive sessions.
7. If the command runs in scripts/CI, verify exit codes and non-interactive process runs.
8. Run the project's test suite against the exact Spring Shell version.
9. Update usage documentation if the CLI contract changed.

If a change is purely internal to a service and preserves the command contract, shell contract tests should continue passing without modifying assertions. That is a strong signal that the CLI surface remained stable.

## 18. Summary

A Spring Shell command has two sides to test: internal processing logic and the CLI contract users invoke. Unit tests verify business logic; `ShellTestClient` verifies parsing, binding, command registration, help, and output; process/terminal tests verify startup, exit codes, and real interactive behavior.

Spring Shell 3.3.4 uses `@ShellTest` with `ShellTestClient.nonInterative(...).run().screen()`. Projects using either the annotation model or `CommandRegistration` can submit the exact same command strings to test the public interface. Spring Shell 4.x uses its test starter and `ShellTestClient.sendCommand(...)` while preserving the same contract-testing principles.

When you test at the right boundaries, the project can refactor command registration or reorganize services while preserving the syntax, defaults, validation, help, and output that users rely on.

## References

- [Spring Shell 3.3.4 — Testing Basics](https://docs.spring.io/spring-shell/reference/3.3/testing/basics.html) — `@ShellTest`, `ShellTestClient`, interactive and non-interactive sessions.
- [Spring Shell 3.3.0 — ShellTestClient API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.html) — session API and `nonInterative(...)`.
- [Spring Shell 3.3.0 — ShellAssertions API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellAssertions.html) — assertions for shell screens.
- [Spring Shell 3.3.4 — Programmatic Command Registration](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/programmatic.html) — registering `CommandRegistration` as beans.
- [Spring Shell 4.0.4 — Testing](https://docs.spring.io/spring-shell/reference/testing.html) — test starter, `ShellScreen`, `ShellAssertions`, `ShellTestClient`, and `ShellInputProvider`.
- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) — annotation model and programmatic model.
