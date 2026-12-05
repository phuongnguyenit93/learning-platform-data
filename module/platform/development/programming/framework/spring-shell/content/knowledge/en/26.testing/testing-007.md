# Interactive and Non-Interactive Sessions via the 3.x Testing API

A Spring Shell command can be used in two ways. Users can open the REPL, type multiple commands, and answer prompts inside an interactive session; or run a single command and exit immediately in non-interactive mode. Because these two modes behave differently, tests should create the right session type to match how the application is used.

Spring Shell 3.x provides `ShellTestClient` to spin up an emulated terminal session. This API lets tests send keystrokes and text to the shell, read the screen after a command runs, and assert on what the user sees. In a non-interactive session, the client accepts command arguments and executes once. In an interactive session, the client boots the REPL and lets you send multiple command lines within the same session.

## 1. Choosing the Right Test Type

Before writing a test, clarify what you want to verify:

| Goal | Suitable API |
|---|---|
| Command runs and returns expected output | `ShellTestClient.nonInteractive(...)` |
| Prompt appears and user enters commands repeatedly | `ShellTestClient.interactive()` |
| Command keeps prompting for input in the same session | Interactive session and `ShellWriteSequence` |
| Multiple commands inside one REPL | One interactive session sending multiple commands |
| Real app config selects the proper runner | Integration test with Spring Boot context |
| JVM/OS process exit code | Run the artifact in a child process and check exit code |

`ShellTestClient` emulates a terminal session inside tests. It excels at checking how the shell receives input and displays output, yet by itself does not replace packaging tests or OS process exit code checks.

## 2. Adding Testing Dependencies

Spring Shell splits test support into two modules:

- `spring-shell-test`: core APIs such as `ShellTestClient`, `ShellScreen`, `ShellAssertions`, and session types.
- `spring-shell-test-autoconfigure`: `@ShellTest` annotation and auto-configuration for the test context.

With Maven, add both dependencies in `test` scope:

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
</dependencies>
~~~

If the project uses Spring Boot, `spring-boot-starter-test` supplies JUnit Jupiter, Spring Test, AssertJ, and common testing utilities. Spring Shell documentation uses Awaitility to wait for screen updates; check your project's test dependencies to ensure this library is available.

Do not include test modules in the CLI application's runtime dependencies.

## 3. Creating a Shared Sample Command for Examples

The following examples use a simple command:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
class GreetingCommands {

    @ShellMethod(key = "hello", value = "Display a greeting")
    String hello() {
        return "Hello from Spring Shell";
    }
}
~~~

`@ShellComponent` registers the bean holding commands; `@ShellMethod` declares a command named `hello`. In tests, loading this class into the context is enough to run the command via `ShellTestClient`.

For commands requiring services, inject services just like in production and mock dependencies at an appropriate test boundary. Shell session tests should focus on verifying that commands are parsed, invoked, and displayed properly.

## 4. Using @ShellTest to Build the Test Context

`@ShellTest` configures a Spring test context focused on Spring Shell components. You can specify the command class via `@ContextConfiguration`:

~~~java
import org.springframework.test.context.ContextConfiguration;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = GreetingCommands.class)
class GreetingShellTests {
}
~~~

This annotation automatically registers the shell test configuration and `ShellTestClient`. In tests, inject the client:

~~~java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellTestClient;

@Autowired
ShellTestClient client;
~~~

If the command depends on other beans, include the required configuration or mock beans in the test context. When testing a large application, use a minimal test configuration sufficient to instantiate the command and its direct dependencies rather than booting unnecessary infrastructure.

## 5. Testing a Command in a Non-Interactive Session

A non-interactive session executes a single command based on the supplied argument list. Once executed, the session exposes the resulting screen:

~~~java
import static java.util.concurrent.TimeUnit.SECONDS;
import static org.awaitility.Awaitility.await;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.NonInteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.annotation.DirtiesContext;

@ShellTest
@ContextConfiguration(classes = GreetingCommands.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class NonInteractiveGreetingTests {

    @Autowired
    ShellTestClient client;

    @Test
    void executesCommandAndCapturesOutput() {
        NonInteractiveShellSession session =
                client.nonInteractive("hello").run();

        await().atMost(2, SECONDS).until(session::isComplete);

        ShellAssertions.assertThat(session.screen())
                .containsText("Hello from Spring Shell");
    }
}
~~~

Workflow:

1. Call `client.nonInteractive("hello")` to create a session for the command.
2. Call `run()` to execute it.
3. Wait for `session.isComplete()` because the runner and emulated terminal operate asynchronously.
4. Read `session.screen()` and assert on its content using `ShellAssertions`.

For commands with options, pass the command and option tokens in varargs matching the syntax expected by the command parser. For example, a command with a `--name` option can be invoked with arguments `hello`, `--name=Lan`.

Do not read the screen immediately after `run()` assuming all output has already rendered. Wait for the expected condition with a bounded timeout so the test does not hang if the command fails to finish.

## 6. Testing an Interactive Session

An interactive session launches the REPL. A test can wait for the prompt to appear, enter one command, and continue entering subsequent commands in the same session:

~~~java
import static java.util.concurrent.TimeUnit.SECONDS;
import static org.awaitility.Awaitility.await;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.InteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.annotation.DirtiesContext;

@ShellTest
@ContextConfiguration(classes = GreetingCommands.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class InteractiveGreetingTests {

    @Autowired
    ShellTestClient client;

    @Test
    void acceptsCommandsInOneSession() {
        InteractiveShellSession session =
                client.interactive().run();

        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("shell"));

        session.write(
                session.writeSequence()
                        .command("hello")
                        .build());

        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("Hello from Spring Shell"));
    }
}
~~~

Here:

- `interactive().run()` launches the REPL session.
- `screen()` reads the current terminal contents.
- `writeSequence()` builds key sequences understood by the terminal.
- `command("hello")` appends the command along with the Enter key.
- `write(...)` sends the key sequence into the running session.

You can send multiple commands within the same session:

~~~java
session.write(session.writeSequence().command("hello").build());
session.write(session.writeSequence().command("help").build());
~~~

After each input write, wait for the expected content to appear before sending the next action if the preceding command runs asynchronously.

## 7. Sending Individual Keystrokes and Simulating Prompt Answers

`ShellWriteSequence` builds terminal input sequences without manually encoding control characters:

| Method | Action |
|---|---|
| `text("abc")` | Sends text |
| `carriageReturn()` or `cr()` | Presses Enter |
| `command("hello")` | Sends a command followed by Enter |
| `keyUp()` / `keyDown()` | Presses up/down arrow keys |
| `keyLeft()` / `keyRight()` | Moves the cursor |
| `ctrl('C')` | Sends a Ctrl key combination |
| `space()` | Sends a space keystroke |
| `clearScreen()` | Sends a clear-screen action |
| `build()` | Produces the final character sequence |

For example, a command asking for confirmation in an interactive session:

~~~java
session.write(
        session.writeSequence()
                .text("yes")
                .carriageReturn()
                .build());
~~~

If a command prompts multiple times, send each answer in order and wait for the next prompt to appear. That lets the test verify both prompt ordering and the final outcome.

Example testing history navigation or line editing:

~~~java
session.write(session.writeSequence().command("hello").build());
session.write(session.writeSequence().keyUp().build());
~~~

Only test specific key bindings when they are an explicit product requirement. For most commands, testing command parsing and business output is far more stable than testing raw terminal control sequences.

## 8. Testing Commands That Read Input or Passwords

A command may ask for additional data while running, such as confirming an action or entering a value omitted from arguments. In Spring Shell 3.x, run the command inside an interactive session, wait for the prompt to appear, and send the answer via `ShellWriteSequence`:

~~~java
session.write(
        session.writeSequence()
                .text("yes")
                .carriageReturn()
                .build());
~~~

If the command prompts multiple times, send answers in order and wait for the next prompt before sending the subsequent input. For commands reading passwords, never write secret values into output or assertion failure messages.

The `ShellInputProvider` API for pre-supplying inputs and passwords per command appeared in Spring Shell 4.0.2 and later; do not copy that API into Spring Shell 3.x tests if your version does not provide it.

## 9. Asserting with ShellScreen and ShellAssertions

`ShellScreen` represents the visible content of the emulated terminal. You can verify content using `ShellAssertions`:

~~~java
ShellAssertions.assertThat(session.screen())
        .containsText("AVAILABLE COMMANDS")
        .containsText("hello");
~~~

When you need finer-grained inspection, `ShellScreen.lines()` returns the list of rendered lines:

~~~java
List<String> lines = session.screen().lines();

assertThat(lines)
        .anySatisfy(line -> assertThat(line).contains("Hello"));
~~~

Prioritize asserting on user-meaningful content such as results, validation errors, help text, and command status. Avoid matching the entire screen as a fixed string if output contains prompts, padding spaces, ANSI colors, or layout that changes with terminal size.

## 10. Waiting for Shell Completion Instead of Fixed Delays

Terminal tests are asynchronous. After receiving input, the shell may take time to parse the command, invoke services, write output, and refresh the screen.

Use Awaitility to wait for a condition:

~~~java
await().atMost(2, SECONDS).untilAsserted(() ->
        ShellAssertions.assertThat(session.screen())
                .containsText("Completed"));
~~~

For non-interactive sessions, wait on:

~~~java
await().atMost(2, SECONDS).until(session::isComplete);
~~~

For interactive sessions, the shell does not terminate after one command; wait for expected screen text rather than waiting for `isComplete()` to become `true`.

Never use `Thread.sleep(...)` with an arbitrary duration to synchronize tests. CI runners may be slower or faster than development machines, causing tests to either flake or waste time unnecessarily.

## 11. Isolating Interactive Sessions Between Tests

An interactive shell keeps a runner alive waiting for input. If a test finishes and its context is reused, the leftover session can interfere with subsequent tests or retain resources.

Spring Shell documentation uses:

~~~java
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
~~~

This annotation marks the context to be closed and recreated after each test method. It is appropriate when a test starts an interactive session and needs strict lifecycle isolation for the shell.

You do not have to apply `@DirtiesContext` to every unit test that does not start a session. Reserve it for tests needing context teardown to clean up runners or session-bound resources.

## 12. Configuring Emulated Terminal Dimensions

The test terminal defaults to 80 columns wide and 24 rows tall. If a command prints wide tables or wraps output, configure suitable dimensions:

~~~java
@ShellTest(terminalWidth = 120, terminalHeight = 40)
@ContextConfiguration(classes = GreetingCommands.class)
class WideTerminalTests {
}
~~~

Or set properties:

~~~java
@ShellTest(properties = {
        "spring.shell.test.terminal-width=120",
        "spring.shell.test.terminal-height=40"
})
class WideTerminalTests {
}
~~~

Only enlarge dimensions when the test specifically verifies layout at that width. Otherwise, keep default dimensions to catch wrapping issues on standard terminals early.

## 13. Distinguishing nonInteractive Sessions from Real Runner Configuration

These two APIs serve related goals with different scopes:

| Approach | Scope |
|---|---|
| `client.nonInteractive("hello").run()` | Creates a non-interactive test session via `ShellTestClient` |
| `spring.shell.interactive.enabled=false` | Configures the Spring Boot application to select `NonInteractiveShellRunner` at startup |

When you need to verify that the real application picks the non-interactive runner from configuration, use an integration test with a Spring Boot context and the matching property. Example configuration:

~~~properties
spring.shell.interactive.enabled=false
~~~

`@ShellTest` fits testing commands and terminal sessions inside the test harness. When you need to verify the full startup path, add a test that boots the application with production-like configuration and arguments.

## 14. Verifying Real Process Exit Codes

`ShellTestClient.NonInteractiveShellSession` verifies command completion and screen output. It does not replace testing the exit code of a JVM process launched as a standalone program.

When exit codes are part of the contract with scripts or CI, run the built artifact in a child process:

~~~java
import java.nio.charset.StandardCharsets;

import static org.assertj.core.api.Assertions.assertThat;

Process process = new ProcessBuilder(
        "java",
        "-jar",
        "build/libs/admin-cli.jar",
        "hello"
).redirectErrorStream(true).start();

String output;
try (var input = process.getInputStream()) {
    output = new String(input.readAllBytes(), StandardCharsets.UTF_8);
}

int exitCode = process.waitFor();

assertThat(exitCode).isZero();
assertThat(output).contains("Hello");
~~~

This example is a process-level test. To test failure paths, run a failing command and assert on the expected non-zero code per application convention. Ensure non-interactive mode is configured in the application when commands are supplied as startup arguments.

## 15. Test Slices, Integration Tests, and End-to-End Tests

Choose the test scope based on the question you need to answer:

| Test Type | How It Is Built | Best Suited For |
|---|---|---|
| Service unit test | JUnit and mock dependencies | Business rules, validation, error handling |
| Shell test | `@ShellTest` and `ShellTestClient` | Command registration, parsing, prompts, output |
| Spring Boot integration test | `@SpringBootTest` | Auto-configuration, properties, full application wiring |
| Process-level end-to-end | `ProcessBuilder` running the JAR | Startup, command arguments, output streams, exit codes |

You do not need process-level tests for every command. Use `ShellTestClient` to test many commands rapidly within the test suite, and reserve process-level tests for requirements tied to how the application boots or exits.

Spring Shell 3.4 documentation notes that test support is still evolving and some parts may remain subject to change. Keep tests focused on command behavior and meaningful content, and avoid coupling tightly to every character or exact emulated screen layout.

## 16. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Test reads screen before output arrives | Runner processes asynchronously | Wait using Awaitility |
| Interactive session affects next test | Context or runner was not closed | Use `@DirtiesContext` on tests needing session isolation |
| Non-interactive session never finishes | Command awaits input or task never completes | Supply required input and check completion conditions |
| Prompt differs from expected string | Prompt provider or app configuration changed | Assert on stable prompt text or configure prompt explicitly |
| Output wraps unexpectedly | Test terminal dimensions differ from environment | Configure `terminalWidth`/`terminalHeight` appropriately |
| Screen comparison fails despite right content | Control characters, ANSI codes, or spaces | Use `ShellAssertions.containsText` or inspect lines individually |
| `nonInterative` triggers deprecation warning | Using older misspelled method name | Use `nonInteractive` starting from Spring Shell 3.4.2 |
| Test needs `ShellInputProvider` but API is missing | Copying 4.x APIs into a 3.x project | Use an interactive session with `ShellWriteSequence` |
| Shell tests pass yet real app runs wrong mode | Startup runner configuration untested | Add an integration test with real startup properties |
| Shell tests pass yet CI receives wrong exit code | JVM process behavior untested | Add a process-level test for the packaged artifact |
| Tests behave inconsistently across OSes | Relying on terminal keys or exact screen formatting | Test essential terminal behavior and avoid brittle snapshots |

## 17. Two-Mode Testing Checklist

Before finalizing tests for a command, verify:

1. The test context has `@ShellTest` and loads the required command beans.
2. Non-interactive tests call `nonInteractive(...)`, wait for completion, and assert on output.
3. Interactive tests start the REPL, wait for the prompt, send commands via `ShellWriteSequence`, and assert on output.
4. When a command prompts for input, the test provides responses in the proper sequence.
5. When a command executes asynchronously, the test waits on a condition rather than fixed sleeps.
6. Interactive sessions are isolated from subsequent test methods.
7. Terminal dimensions are configured explicitly when tests depend on layout.
8. Test sessions are never used to draw conclusions about JVM exit codes.
9. Integration tests exist when startup property runner selection must be verified.
10. Process-level tests exist when exit codes are part of a script or CI contract.

## 18. Practice Exercise

Create two commands:

- `hello`: prints a greeting and accepts a `--name` option.
- `confirm-delete`: prompts the user to confirm before deleting mock data.

Write tests:

1. Use `@ShellTest` to load the command beans.
2. Use `nonInteractive("hello", "--name=Lan")` to verify single-shot output.
3. Use `interactive().run()` to verify the prompt and send the `hello` command.
4. Send a confirmation answer via `ShellWriteSequence` and test the accepted branch.
5. Send a rejection answer and verify the delete service is not invoked.
6. Use Awaitility to wait for output after command processing.
7. Isolate interactive sessions using `@DirtiesContext`.
8. If the application runs in CI, execute the JAR in non-interactive mode and verify exit codes for both success and failure cases.

Once complete, be able to explain the differences between `ShellTestClient`'s interactive sessions, non-interactive sessions, startup-configured runners, and a real JVM process.

## References

- [Spring Shell 3.4 – Testing Basics](https://docs.spring.io/spring-shell/reference/3.4/testing/basics.html)
- [Spring Shell 3.4 – Testing Settings](https://docs.spring.io/spring-shell/reference/3.4/testing/settings.html)
- [Spring Shell 3.4.3 API – ShellTestClient](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/test/ShellTestClient.html)
- [Spring Shell 3.4.3 API – InteractiveShellSession](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/test/ShellTestClient.InteractiveShellSession.html)
- [Spring Shell 3.4.3 API – NonInteractiveShellSession](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/test/ShellTestClient.NonInteractiveShellSession.html)
- [Spring Shell 3.4 API – ShellWriteSequence](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/test/ShellWriteSequence.html)
- [Spring Shell 3.4 API – ShellAssertions](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/test/ShellAssertions.html)
- [Spring Shell 3.4 – Execution Modes](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
