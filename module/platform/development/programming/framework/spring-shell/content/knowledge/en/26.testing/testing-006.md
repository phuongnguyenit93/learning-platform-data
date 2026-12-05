# ShellTestClient and ShellAssertions for Interaction and Output Verification

Testing a Spring Shell application requires simulating how a user enters commands and observes the terminal. Calling a command's Java method directly only tests Java logic; it does not verify that the command is registered, that options are parsed properly, or that output reaches the screen as expected.

Spring Shell 3.x provides test support including `ShellTestClient`, `ShellScreen`, and `ShellAssertions`. `ShellTestClient` launches an emulated shell session and accepts input; `ShellScreen` represents the screen after execution; `ShellAssertions` supplies assertions for verifying displayed content.

This lesson uses the Spring Shell 3.1.6 API. Note a specific method name in this version: `ShellTestClient.nonInterative(String...)` omits the letter `c` in `Interactive` (actually spelling `Interative`). Starting in Spring Shell 3.4.2, `nonInteractive(String...)` was added and the older method was deprecated. Use the API matching your project's dependency version.

## 1. Why Do You Need ShellTestClient?

A command might work when calling its method directly yet still fail inside the shell because:

- The command was not registered, or its registered name differs from what the test expects.
- An option fails to parse or convert into the target Java type.
- Output is formatted differently than expected.
- A prompt requests additional input, yet the test supplies none.
- The shell updates the screen asynchronously, causing assertions to run too early.
- The terminal has a different width and height than the development environment.

`ShellTestClient` emulates a terminal session so tests traverse Spring Shell's execution pipeline. Instead of calling `projectCommands.list()`, the test submits a command string to the client, waits for the shell to process it, and inspects the resulting screen.

~~~mermaid
flowchart TD
    A["JUnit test"] --> B["ShellTestClient"]
    B --> C["Emulated terminal session"]
    C --> D["Spring Shell parser"]
    D --> E["Command registration"]
    E --> F["Command method"]
    F --> G["Result handler"]
    G --> H["ShellScreen"]
    H --> I["ShellAssertions"]
    I --> J["Test passes or fails"]
~~~

This approach verifies more components than method-level unit tests, yet still runs inside an emulated terminal. Testing the real OS process, process exit codes, or physical terminal behavior requires another testing layer.

## 2. Required Test Modules

Spring Shell 3.1.6 splits test support into two modules:

| Module | Role |
|---|---|
| `spring-shell-test` | Core APIs such as `ShellTestClient`, `ShellScreen`, and `ShellAssertions` |
| `spring-shell-test-autoconfigure` | Auto-configuration for Spring Shell tests, including `@ShellTest` |

With Gradle, declare test dependencies matching your Spring Shell version:

~~~groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.shell:spring-shell-test'
    testImplementation 'org.springframework.shell:spring-shell-test-autoconfigure'
}
~~~

With Maven, add both Spring Shell artifacts with test scope:

~~~xml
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
~~~

Use the Spring Shell BOM or project dependency management to keep versions aligned. Never pair `spring-shell-test` from one version with `spring-shell-starter` from another.

`spring-boot-starter-test` normally provides JUnit Jupiter, Mockito, and AssertJ. The examples below also use Awaitility to wait for terminal updates. If Awaitility is not already on the test classpath, add `org.awaitility:awaitility` in test scope.

## 3. @ShellTest Creates the Shell Testing Environment

`@ShellTest` targets tests focused on Spring Shell components. The annotation belongs to package:

~~~java
import org.springframework.shell.test.autoconfigure.ShellTest;
~~~

The interaction and assertion APIs live in `org.springframework.shell.test`:

~~~java
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
~~~

Example test class:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class ProjectCommandsTests {

    @Autowired
    ShellTestClient client;

    @Test
    void clientCanRunShellCommand() {
        // Execute a command in the emulated terminal.
    }
}
~~~

`@ShellTest` configures the test environment for shell components and provides `ShellTestClient` for test interactions. The test still requires the application or command beans to be discovered by Spring according to project configuration.

If a command depends on a service or repository, you can import the required bean or replace dependencies with mocks. For example, use `@MockBean` to test commands without initializing a live database.

~~~java
@ShellTest
class ProjectCommandsTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    ProjectService projectService;
}
~~~

In Spring Boot 3.1, `@MockBean` comes from Spring Boot test. Newer Spring Boot versions may provide replacement APIs; follow the exact Spring Boot version used by your application.

## 4. Running Non-Interactive Commands

`ShellTestClient.nonInterative(String... args)` creates a non-interactive command execution session. Each varargs element represents a command-line token.

For example, when a user runs:

~~~text
project list
~~~

Corresponding test:

~~~java
import static org.awaitility.Awaitility.await;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.NonInteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class ProjectListTests {

    @Autowired
    ShellTestClient client;

    @Test
    void listCommandDisplaysProjects() {
        NonInteractiveShellSession session =
                client.nonInterative("project", "list").run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("inventory-api"));
    }
}
~~~

`run()` starts the test session and returns a session handle for reading the screen. `session.screen()` retrieves the current terminal state.

In this example, the test waits up to two seconds for `inventory-api` to appear. Waiting is necessary because the shell may process commands and render output asynchronously.

### 4.1. Passing Options and Arguments

If a command accepts options:

~~~text
project show --id 101
~~~

Pass each token into the client:

~~~java
NonInteractiveShellSession session = client
        .nonInterative(
                "project", "show",
                "--id", "101")
        .run();

await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
        ShellAssertions.assertThat(session.screen())
                .containsText("Project 101"));
~~~

Do not pass the entire command line as a single string when the API expects varargs tokens. Splitting commands, subcommands, option names, and values into individual elements lets the test simulate parser input accurately.

| User Command | Tokens Passed |
|---|---|
| `project list` | `"project", "list"` |
| `project show --id 101` | `"project", "show", "--id", "101"` |
| `project create --name inventory-api` | `"project", "create", "--name", "inventory-api"` |

For an option value containing spaces, pass the entire value as a single element:

~~~java
client.nonInterative(
        "project", "create",
        "--name", "inventory api")
        .run();
~~~

Do not manually add OS shell quotes inside a varargs element when the goal is passing a single literal value. Quoting and escaping inside a real OS shell differ from passing discrete string tokens directly to the test client.

## 5. ShellScreen and ShellAssertions

`ShellTestClient` returns a session; the session exposes `screen()` to read the screen. Its return type is `ShellScreen`.

`ShellAssertions.assertThat(ShellScreen)` creates a `ShellScreenAssert` assertion object. The most commonly used API is `containsText(String)` to assert that a piece of text appears on screen.

~~~java
ShellAssertions.assertThat(session.screen())
        .containsText("inventory-api");
~~~

You can assert on multiple pieces of content:

~~~java
await().atMost(2, TimeUnit.SECONDS).untilAsserted(() -> {
    ShellAssertions.assertThat(session.screen())
            .containsText("ID")
            .containsText("Project")
            .containsText("inventory-api")
            .containsText("ACTIVE");
});
~~~

Focus assertions on content that matters to users:

- Command names or output headings.
- Key business values.
- Success or error messages.
- Table or list contents.
- Prompts required for subsequent steps.

Avoid asserting on the entire screen as a rigid fixed string if output contains prompts, cursors, timestamps, or environment-dependent text.

## 6. Why Do You Need Awaitility?

A terminal may look synchronous, yet reading input, running commands, and updating the screen can occur asynchronously. Spring Shell 3.1.6 recommends waiting for an output condition instead of assuming the screen has settled immediately after `run()` or `write()`.

Avoid writing:

~~~java
var session = client.nonInterative("project", "list").run();

ShellAssertions.assertThat(session.screen())
        .containsText("inventory-api");
~~~

That assertion may read the screen before the command finishes writing its output.

Use Awaitility instead:

~~~java
await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
        ShellAssertions.assertThat(session.screen())
                .containsText("inventory-api"));
~~~

Awaitility retries the assertion until it succeeds or the timeout expires. If the expected output never appears, the test fails with an assertion error rather than relying on an arbitrary fixed sleep.

Avoid `Thread.sleep(2000);`. Fixed sleeps slow down tests even when output finishes early and can still be too short on slower machines. Condition-based waiting reflects actual runtime state.

## 7. Running Interactive Sessions

To test the REPL, use `interactive()`:

~~~java
import org.springframework.shell.test.ShellTestClient.InteractiveShellSession;

InteractiveShellSession session = client.interactive().run();
~~~

After starting, wait for the prompt or initial screen text to appear:

~~~java
await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
        ShellAssertions.assertThat(session.screen())
                .containsText("shell"));
~~~

Send the `help` command as a user would type it:

~~~java
session.write(
        session.writeSequence()
                .text("help")
                .carriageReturn()
                .build());
~~~

Then wait for the screen to display the command list:

~~~java
await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
        ShellAssertions.assertThat(session.screen())
                .containsText("AVAILABLE COMMANDS"));
~~~

This is the flow described in the Spring Shell 3.1.6 documentation: open an interactive session, wait for the shell prompt, send a key sequence, and wait for the updated screen.

### 7.1. Complete Interactive Test Example

~~~java
import static org.awaitility.Awaitility.await;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.InteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.annotation.DirtiesContext;

@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class InteractiveShellTests {

    @Autowired
    ShellTestClient client;

    @Test
    void userCanOpenHelpFromInteractiveShell() {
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
~~~

`@DirtiesContext` instructs Spring to close and rebuild the ApplicationContext after each test method. This is helpful when an interactive session mutates shell state, history, command state, or singleton beans.

Do not add `@DirtiesContext` to every test out of habit. Only enable it when test state could leak into subsequent tests or when each method requires closing and resetting the shell session.

## 8. ShellWriteSequence Simulates Keyboard Input

`session.writeSequence()` returns a `ShellWriteSequence`. This interface constructs sequences of characters and terminal keys to write into the session.

| Method | Simulates |
|---|---|
| `text(String)` | Typing text |
| `carriageReturn()` | Pressing Enter |
| `command(String)` | Sending a command followed by Enter |
| `space()` | Pressing Space |
| `keyDown()` | Down arrow key |
| `keyUp()` | Up arrow key |
| `keyLeft()` | Left arrow key |
| `keyRight()` | Right arrow key |
| `ctrl(char)` | Ctrl key combination with a character |
| `clearScreen()` | Sending a clear-screen action |
| `build()` | Building the completed input sequence |

You can send a command more concisely using `command`:

~~~java
session.write(
        session.writeSequence()
                .command("help")
                .build());
~~~

Equivalent to:

~~~java
session.write(
        session.writeSequence()
                .text("help")
                .carriageReturn()
                .build());
~~~

For selector-style components, tests can simulate arrow keys and Enter:

~~~java
session.write(
        session.writeSequence()
                .keyDown()
                .carriageReturn()
                .build());
~~~

The number of key presses depends on the default selected item and how the component is configured. Verify screen state after each step so tests do not accidentally pick the wrong option.

You can chain multiple actions in one sequence, but only when the flow is already ready to receive them in order. If the next prompt appears after an asynchronous task, send one action at a time and wait for the corresponding prompt before continuing.

## 9. Verifying Command Output with Mock Services

A shell test often needs to verify only the command adapter without a live database. Use a mock service to return deterministic data:

~~~java
import static org.awaitility.Awaitility.await;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.NonInteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class ProjectListCommandTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    ProjectService projectService;

    @Test
    void listCommandDisplaysProjectSummary() {
        when(projectService.listProjects())
                .thenReturn(List.of(
                        new ProjectSummary("inventory-api", "ACTIVE")));

        NonInteractiveShellSession session =
                client.nonInterative("project", "list").run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("inventory-api")
                        .containsText("ACTIVE"));
    }
}
~~~

Mocking the service focuses the test on three things:

1. The command is registered.
2. User input reaches the command.
3. The service result is rendered on screen.

Service business rules should have their own unit tests. Do not use a single shell test to prove parsing, business rules, database queries, and terminal behavior all at once.

## 10. Testing Options and Parse Errors

Spring Shell parses options before invoking the command method. Consider a method accepting a `Long` ID:

~~~java
@ShellMethod(key = "project show", value = "Show a project.")
public String show(@ShellOption("--id") Long id) {
    return projectService.show(id);
}
~~~

Valid input:

~~~java
NonInteractiveShellSession session = client
        .nonInterative(
                "project", "show",
                "--id", "101")
        .run();
~~~

Invalid type input:

~~~java
NonInteractiveShellSession session = client
        .nonInterative(
                "project", "show",
                "--id", "abc")
        .run();
~~~

When `abc` cannot be converted to `Long`, the failure happens at the parse/conversion stage and the command method may never be invoked.

When testing parse errors:

- Verify that the screen shows a helpful error message.
- Verify that the service is not invoked when the parser rejects input prior to command invocation.
- Avoid tying tests to an entire long sentence if framework wording might change across versions.
- Assert on a stable message fragment or verify behavior at the right boundary.

For example, when the service is mocked:

~~~java
verifyNoInteractions(projectService);
~~~

Place this assertion after the non-interactive session finishes. When asserting on error output, use `ShellAssertions` with stable text confirmed for your application version.

## 11. Testing Exceptions and Missing Commands

When a command throws an exception, Spring Shell routes the failure through result handling and exception resolvers. Tests can verify that the message is displayed:

~~~java
NonInteractiveShellSession session = client
        .nonInterative("project", "show", "--id", "999")
        .run();

await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
        ShellAssertions.assertThat(session.screen())
                .containsText("Project 999 was not found"));
~~~

This example assumes the application configures a resolver producing that exact message. If you implement a custom resolver, unit test the resolver itself and run a command integration test to confirm the message reaches the screen.

Spring Shell 3.1.6 provides a default result handler for missing commands:

~~~java
NonInteractiveShellSession session =
        client.nonInterative("missing-command").run();

await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
        ShellAssertions.assertThat(session.screen())
                .containsText("No command found"));
~~~

If your application customizes `CommandNotFoundMessageProvider`, assert on your application's custom message instead of hardcoding the default wording.

### 11.1. Distinguishing Messages from Exit Codes

`ShellAssertions` verifies content on the screen. `ShellTestClient` emulates a shell session and exposes the screen/session. The 3.1.x session API is not an OS process runner for checking the JVM's real exit code or an executable's return status.

When the requirement is verifying exit codes, run the application in a separate process using a process testing utility such as `ProcessBuilder`, then inspect `Process.exitValue()`. Never infer a process exit code merely from an error message appearing on screen.

## 12. Testing Tables and Terminal-Width-Dependent Output

Spring Shell 3.1.6's emulated terminal defaults to:

- Width: 80 columns.
- Height: 24 rows.

You can override these via properties:

- `spring.shell.test.terminal-width`
- `spring.shell.test.terminal-height`

Or declare them directly on `@ShellTest`:

~~~java
@ShellTest(terminalWidth = 120, terminalHeight = 40)
class WideTerminalTests {
}
~~~

You can also use `properties`:

~~~java
@ShellTest(properties = {
        "spring.shell.test.terminal-width=120",
        "spring.shell.test.terminal-height=40"
})
class WideTerminalTests {
}
~~~

This is how you test table output, line wrapping, and multi-line layouts.

Example:

~~~java
@ShellTest(terminalWidth = 60, terminalHeight = 20)
class NarrowTerminalTests {

    @Autowired
    ShellTestClient client;

    @Test
    void projectListRemainsReadableOnNarrowTerminal() {
        NonInteractiveShellSession session =
                client.nonInterative("project", "list").run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("Project")
                        .containsText("inventory-api"));
    }
}
~~~

Verify the parts of output that must remain visible at narrow widths. If you need to verify exact line wrapping, write a dedicated test with fixed data and fixed dimensions.

Never assume an emulated terminal matches every physical terminal. Fonts, Unicode character widths, colors, key bindings, and control sequence handling can still vary across operating systems and terminal emulators.

## 13. Managing Test State and Session Lifecycle

An interactive session preserves state across commands. For instance:

- A previous command connected to a server.
- History recorded earlier commands.
- A component flow is mid-way through an input step.
- A singleton bean holds selection state.
- The screen already holds output from prior actions.

If tests share an ApplicationContext, state from an earlier test can affect a later one.

You can use:

~~~java
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
~~~

to close the context after each test method. Spring will construct a fresh context for the next test when needed.

Do not apply this annotation mechanically to every test, since rebuilding contexts incurs startup overhead. When tests do not mutate shared state, share the context and reset state through fixtures or setup methods.

`ShellTestClient` implements `Closeable`/`AutoCloseable`. When constructing a client manually via its builder instead of injecting the auto-configured bean, manage closing the client and terminal session cleanly. For Spring-injected clients in tests, let the test context manage the bean lifecycle.

## 14. Asserting Screen Content Instead of Raw Terminal Strings

Terminal output can contain ANSI color codes, cursor movements, screen-clearing sequences, dynamic prompts, and line wrapping sized to the terminal.

Asserting on raw output as one long string makes tests brittle and environment-dependent.

Use:

~~~java
ShellAssertions.assertThat(session.screen())
        .containsText("inventory-api");
~~~

This expresses the test's intent clearly: the user can see the required content on the screen.

Avoid:

- Comparing the entire screen against an oversized snapshot file.
- Asserting on escape sequences that are not guaranteed product behavior.
- Asserting on dynamic prompts or timestamps.
- Writing brittle assertions on insignificant whitespace.
- Asserting on display order when the command does not guarantee ordering.

If row ordering is a product requirement, verify ordering in the service or returned data, alongside spot-checking key parts of the CLI output.

## 15. Verifying Command Registration and Test Slice Configuration

A shell test is only meaningful when the command is actually registered in the context. If a test reports a missing command, check:

1. Is the command bean picked up by component scanning?
2. Does the class carry annotations or registrations matching the active Spring Shell model?
3. Does the test context import the application configuration or required command beans?
4. Does the command name in the test match the registered key?
5. Is an availability condition disabling the command?
6. Is an interaction mode restricting the command to interactive or non-interactive only?

Example using legacy annotations:

~~~java
@ShellComponent
public class ProjectCommands {

    @ShellMethod(
            key = "project list",
            value = "List projects.")
    public String list() {
        return "inventory-api";
    }
}
~~~

With the newer command annotation model or programmatic registration, tests still use `ShellTestClient` to interact. Only the command registration style and test context configuration differ.

Do not switch command registration models just to make testing easier. Configure tests to match how the production application registers commands.

## 16. Distinguishing Testing Levels

`ShellTestClient` fits shell-interface integration tests. It does not replace all other test levels.

| Test Type | Goal | Suitable Tools |
|---|---|---|
| Command helper unit test | Small Java logic inside a command | JUnit |
| Service unit test | Business rules | JUnit, Mockito |
| Non-interactive shell test | Command parsing, invocation, output | `ShellTestClient` |
| Interactive shell test | Prompts, keystrokes, flows, REPL | `ShellTestClient` + `ShellWriteSequence` |
| Repository test | Data mapping and queries | `@DataJpaTest` |
| Process integration test | Exit codes, startup, shutdown, JVM args | `ProcessBuilder` or process tests |
| Packaging/native test | Packaged artifact and target environment | CI or matching runtime environment |

A well-balanced suite has many fast unit tests for business logic and a focused set of shell tests for critical commands.

Avoid booting the full application and a real terminal for every small test. That slows down feedback and makes failures harder to isolate.

## 17. Comprehensive Example: Testing a Project Command

Suppose we have the command:

~~~java
@ShellComponent
public class ProjectCommands {

    private final ProjectService projectService;

    public ProjectCommands(ProjectService projectService) {
        this.projectService = projectService;
    }

    @ShellMethod(
            key = "project list",
            value = "List projects.")
    public String list() {
        return projectService.listProjects().stream()
                .map(ProjectSummary::name)
                .collect(Collectors.joining("\n"));
    }
}
~~~

Test using a mock service to supply test data:

~~~java
import static org.awaitility.Awaitility.await;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.NonInteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.annotation.DirtiesContext;

@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class ProjectCommandsTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    ProjectService projectService;

    @Test
    void listCommandDisplaysServiceResults() {
        when(projectService.listProjects())
                .thenReturn(List.of(
                        new ProjectSummary("inventory-api", "ACTIVE"),
                        new ProjectSummary("billing-worker", "PAUSED")));

        NonInteractiveShellSession session =
                client.nonInterative("project", "list").run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() -> {
            ShellAssertions.assertThat(session.screen())
                    .containsText("inventory-api")
                    .containsText("billing-worker");
        });
    }
}
~~~

This test verifies command registration, non-interactive command execution, service invocation, and rendering of both project names.

If the test fails:

- Command not found: inspect registration and test context.
- Service not invoked: inspect command key, parser, or interaction mode.
- Missing name in output: inspect mock data and formatting logic.
- Assertion timeout: verify the command finished and updated the screen.

## 18. Common Pitfalls When Using ShellTestClient

| Symptom | Cause | Resolution |
|---|---|---|
| `@ShellTest` not found | Missing `spring-shell-test-autoconfigure` | Add the test dependency with matching version |
| Unable to inject `ShellTestClient` | Test is not running in a Shell test context | Use `@ShellTest` and verify auto-configuration |
| Command does not exist | Bean or registration was not loaded | Check component scan, imports, and command key |
| Assertion runs too early | Shell updates asynchronously | Use Awaitility |
| Output lacks text even though command ran | Test reads wrong session or output differs | Inspect `session.screen()` and command output |
| Interactive test affects subsequent test | Context or singleton retains state | Use `@DirtiesContext` when needed |
| Table test fails on another machine | Different terminal width | Configure `terminalWidth` and `terminalHeight` |
| Test depends on ANSI colors | Comparing raw control sequences | Use `ShellAssertions.containsText()` |
| `nonInteractive` fails to compile on 3.1.x | 3.1.x API uses the name `nonInterative` | Use the exact method name for your version |
| Prompt test hangs | Missing Enter or next input | Use `ShellWriteSequence.carriageReturn()` |
| Test cannot verify process exit code | Session tests do not represent an OS process | Run the executable in a separate process test |
| Context test starts REPL unexpectedly | Inappropriate `@SpringBootTest` or unconfigured runner | Prefer `@ShellTest` for shell component tests |

## 19. API Naming Differences Between Spring Shell 3.1.x and 3.4.2+

The non-interactive method name is the most common surprise when reading examples across versions:

| Version | Method | Status |
|---|---|---|
| Spring Shell 3.1.x | `nonInterative(String...)` | Supplied API name |
| Spring Shell 3.4.2 and later | `nonInteractive(String...)` | Corrected name |
| Spring Shell 3.4.2 and later | `nonInterative(String...)` | Deprecated, replaced by `nonInteractive` |

Do not copy the newer method name from recent docs into a 3.1.x project if the IDE reports it does not exist. Likewise, once a project upgrades to a version with the fixed spelling, switch to the newer API and clear deprecation warnings.

The remaining core pieces keep the same roles: the client runs sessions, the session exposes the screen, and the write sequence sends input. Still, always check the Javadoc matching your exact version for method signatures and imports.

## 20. Practice Exercise: Testing a Project Creation Wizard

Build a command or flow with the following steps:

- Run `project create`.
- Enter the project name.
- Confirm the action.
- Display a creation success message.

Requirements:

1. Annotate the test class with `@ShellTest`.
2. Inject `ShellTestClient`.
3. Write a non-interactive test for the command receiving all options.
4. Write an interactive test sending input with `ShellWriteSequence`.
5. Use `ShellAssertions.assertThat(session.screen())` to assert on the message.
6. Use Awaitility to wait for output.
7. Test an invalid option type or invalid input data.
8. Test the case where the service throws an exception and the resolver renders a message.
9. Test terminal widths of 60 and 120 columns.
10. Use `@DirtiesContext` if the test mutates session state.

Expected scenario:

~~~text
shell:> project create --name inventory-api --owner platform
Created project inventory-api

shell:> project list
ID    Project
101   inventory-api
~~~

The test should confirm the user sees the project name and success message. If requirements also cover the process exit code, add a separate process integration test.

## 21. Pre-Completion Test Checklist

- [ ] Correct versions of `spring-shell-test` and `spring-shell-test-autoconfigure` are present.
- [ ] `@ShellTest` is used for tests focused on shell commands.
- [ ] `ShellTestClient` is injected from the test context.
- [ ] Interactive or non-interactive mode matches the command being tested.
- [ ] Spring Shell 3.1.x uses `nonInterative(...)`.
- [ ] Interactive input is sent via `ShellWriteSequence`.
- [ ] Output is read through `session.screen()`.
- [ ] Assertions use `ShellAssertions.assertThat(...).containsText(...)`.
- [ ] Asynchronous output waits with Awaitility.
- [ ] Terminal width and height are configured explicitly for layout tests.
- [ ] `@DirtiesContext` is applied when session state must be isolated.
- [ ] Tests do not rely on raw ANSI codes or dynamic prompts.
- [ ] Parser errors and exceptions are asserted against stable messages.
- [ ] Service/domain rules are tested in dedicated unit tests.
- [ ] Separate process tests are used when real exit codes must be verified.
- [ ] Tests pass against the exact dependency version before upgrading Spring Shell.

## 22. Conclusion

`ShellTestClient` lets tests interact with Spring Shell like a terminal user: opening interactive sessions, running non-interactive commands, sending keystrokes, and reading the screen. `ShellScreen` models the output; `ShellAssertions.assertThat(screen).containsText(...)` verifies essential content without comparing raw terminal strings.

In Spring Shell 3.1.x, use `@ShellTest` from `org.springframework.shell.test.autoconfigure` along with `ShellTestClient` and `ShellAssertions` from `org.springframework.shell.test`. Wait for output using Awaitility because the shell updates asynchronously, and set terminal width and height explicitly when testing tables or line wrapping.

Remember that `nonInterative` is the method name in the 3.1.x branch; `nonInteractive` only arrived in 3.4.2. Because the test client emulates a session rather than spawning an OS process, add separate process integration tests for exit codes, startup, and packaged artifact behavior.

## References

- [Spring Shell 3.1.6 Reference: Testing](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1 API: ShellTestClient](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellTestClient.html)
- [Spring Shell 3.1 API: ShellTestClient.InteractiveShellSession](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellTestClient.InteractiveShellSession.html)
- [Spring Shell 3.1 API: ShellTestClient.NonInteractiveShellSession](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellTestClient.NonInteractiveShellSession.html)
- [Spring Shell 3.1 API: ShellTestClient.BaseShellSession](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellTestClient.BaseShellSession.html)
- [Spring Shell 3.1 API: ShellWriteSequence](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellWriteSequence.html)
- [Spring Shell 3.1 API: ShellScreen](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellScreen.html)
- [Spring Shell 3.1 API: ShellAssertions](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellAssertions.html)
- [Spring Shell 3.1 API: ShellScreenAssert](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellScreenAssert.html)
- [Spring Shell 3.1 API: ShellTest annotation](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/autoconfigure/ShellTest.html)
- [Spring Shell 3.1 API: test package summary](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/package-summary.html)
- [Spring Shell 3.4.3 API: ShellTestClient](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/test/ShellTestClient.html)
