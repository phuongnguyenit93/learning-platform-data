# Role of the spring-shell-test Module and Corresponding Test Configuration

Testing a CLI application differs from testing a typical service in one key respect: input passes through a command parser and terminal, while screen output may include prompts, control characters, colors, and line breaks. Calling the command's Java method directly will not verify how Spring Shell parses the command or renders its output.

Spring Shell 3.4 provides two testing support modules. `spring-shell-test` contains the client and types for emulating a shell session, reading the screen, and asserting results. `spring-shell-test-autoconfigure` provides Spring Test integration along with the `@ShellTest` annotation to bootstrap a shell test context. Together with `spring-boot-starter-test`, they form the foundation for testing commands the way users actually invoke them.

## 1. Role of spring-shell-test

The `spring-shell-test` module provides the core APIs:

| Component | Role |
| --- | --- |
| `ShellTestClient` | Simulates a user invoking commands or interacting with the shell |
| `ShellScreen` | Represents the visible contents on the terminal |
| `ShellAssertions` | Provides assertions tailored to `ShellScreen` |
| `InteractiveShellSession` | Runs an interactive shell session and sends keys/characters to the terminal |
| `NonInteractiveShellSession` | Runs commands in non-interactive mode |
| `ShellWriteSequence` | Builds a sequence of keystrokes and terminal actions to send into a shell session |

`ShellTestClient` tests the path from command-line text through the parser, command registry, and command invocation to output. It lets you send commands, read the screen, and simulate keyboard input without requiring a tester to type into a real terminal.

## 2. Role of spring-shell-test-autoconfigure

The `spring-shell-test-autoconfigure` module adds Spring Test integration:

- The `@ShellTest` annotation initializes a test context for Spring Shell components.
- Auto-configures the shell and `ShellTestClient`.
- Exposes properties to configure the emulated terminal's width and height.
- Lets you restrict or expand the beans loaded into the test context via component filters.

`@ShellTest` is suited for tests focused on commands and shell components. If a test requires the entire application infrastructure, configure an appropriate context and consider a separate integration test.

## 3. Declaring Testing Dependencies

With Maven, import the Spring Shell BOM so all artifacts align on the same version. Example using Spring Shell 3.4.3:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.shell</groupId>
            <artifactId>spring-shell-dependencies</artifactId>
            <version>3.4.3</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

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

`spring-boot-starter-test` provides JUnit Jupiter, Spring Test, Mockito, and AssertJ. The Spring Boot version should be managed by your application's parent or BOM; do not manually mix incompatible Spring Boot and Spring Shell versions.

With Gradle:

```groovy
dependencies {
    testImplementation platform("org.springframework.shell:spring-shell-dependencies:3.4.3")
    testImplementation "org.springframework.shell:spring-shell-test"
    testImplementation "org.springframework.shell:spring-shell-test-autoconfigure"
    testImplementation "org.springframework.boot:spring-boot-starter-test"
}
```

Place these dependencies in test scope so testing utilities are not packaged into the CLI runtime artifact.

## 4. Creating a Sample Command to Test

Example application with a `greet` command taking a username:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@SpringBootApplication
@ShellComponent
public class GreetingShellApplication {

    @ShellMethod(key = "greet", value = "Greet a user")
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

The command returns a string for Spring Shell to display. During testing, we send `greet Lan` via `ShellTestClient` and verify that the screen contains `Hello, Lan!`.

The example uses the `@ShellComponent` and `@ShellMethod` programming model from Spring Shell 3.4. If your application uses a different command registration style, keep your real command and configure the test to match that registration model.

## 5. Creating a Test Context with @ShellTest

`@ShellTest` is declared in package `org.springframework.shell.test.autoconfigure`. Combine it with `@ContextConfiguration` to specify the application configuration to load:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = GreetingShellApplication.class)
class GreetingCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void greetsTheRequestedUser() {
        var session = client
                .nonInteractive("greet", "Lan")
                .run();

        ShellAssertions.assertThat(session.screen())
                .containsText("Hello, Lan!");
    }
}
```

The test context loads the shell configuration and provides `ShellTestClient`. You do not need to launch a real terminal or manually construct `CommandParser` and `CommandRegistry` for standard cases.

`@ShellTest` supports component filters to limit which beans are loaded. If a command does not appear in a test, check the specified configuration classes, component scan packages, and `includeFilters`/`excludeFilters`.

## 6. Testing Non-Interactive Commands

Non-interactive commands fit scripts and CI. Use `nonInteractive(...)` to pass the command along with argument tokens, then call `run()`:

```java
@Test
void executesNonInteractiveCommand() {
    var session = client
            .nonInteractive("greet", "Lan")
            .run();

    ShellAssertions.assertThat(session.screen())
            .containsText("Hello, Lan!");
}
```

You can test additional inputs as well:

```java
@Test
void displaysTheResultForAnotherName() {
    var session = client
            .nonInteractive("greet", "Minh")
            .run();

    ShellAssertions.assertThat(session.screen())
            .containsText("Hello, Minh!");
}
```

`nonInteractive(String...)` is the proper method name starting in Spring Shell 3.4.2. The older misspelled API `nonInterative(...)` is deprecated; in 3.4.3, use `nonInteractive(...)`.

## 7. Reading and Asserting ShellScreen

`ShellTestClient` returns a session; call `screen()` to retrieve the `ShellScreen`. You can assert on it with `ShellAssertions.assertThat(...)`:

```java
ShellScreen screen = session.screen();

ShellAssertions.assertThat(screen)
        .containsText("Hello, Lan!");
```

`ShellScreen` represents the lines rendered on the terminal and provides `lines()` to inspect individual lines:

```java
assertThat(screen.lines())
        .anySatisfy(line -> assertThat(line).contains("Hello, Lan!"));
```

`ShellAssertions` adds shell-aware assertions such as `containsText(...)`. Prefer asserting on key content rather than matching the entire screen as an exact string when prompts, whitespace, or line wrapping are not the target of the test.

## 8. Testing Interactive Shell Sessions

For commands requiring users to type interactively, call `interactive().run()` to start an interactive session. Then send key sequences via `writeSequence()`:

```java
import static java.util.concurrent.TimeUnit.SECONDS;
import static org.awaitility.Awaitility.await;

import org.junit.jupiter.api.Test;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.annotation.DirtiesContext.ClassMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.InteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = GreetingShellApplication.class)
@DirtiesContext(classMode = ClassMode.AFTER_EACH_TEST_METHOD)
class InteractiveShellTests {

    @Autowired
    ShellTestClient client;

    @Test
    void acceptsACommandFromTheInteractiveSession() {
        InteractiveShellSession session = client.interactive().run();

        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("shell"));

        session.write(
                session.writeSequence()
                        .text("help")
                        .carriageReturn()
                        .build());

        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("AVAILABLE COMMANDS"));
    }
}
```

Interactive sessions execute asynchronously. After sending keystrokes, the terminal may need time to process the command and refresh the screen. Use Awaitility to wait for the expected condition instead of reading the screen immediately and assuming output has finished rendering.

Spring Shell's documentation uses `@DirtiesContext(classMode = AFTER_EACH_TEST_METHOD)` in interactive test examples to reset the Spring context after each test. This is helpful when the shell session or terminal state could affect subsequent tests. You do not need to apply it to every simple test that leaves context state unchanged.

## 9. Building Key Sequences with ShellWriteSequence

`ShellWriteSequence` lets you describe keyboard actions step by step:

```java
session.write(
        session.writeSequence()
                .text("greet Lan")
                .carriageReturn()
                .build());
```

Commonly used operations:

| Operation | Purpose |
| --- | --- |
| `text(...)` | Sends a string of characters |
| `carriageReturn()` | Presses Enter to execute the current line |
| `build()` | Finalizes the operation sequence to write into the session |

You can chain multiple operations to test command history, help, completion, or interactive prompts. When a test depends on processing time, still use Awaitility to wait until the screen reaches the expected state.

## 10. Configuring Emulated Terminal Dimensions

Terminal emulation defaults to 80 columns wide and 24 rows tall. If a command renders tables or long lines, set dimensions appropriate for the test scenario.

You can configure this directly on `@ShellTest`:

```java
@ShellTest(terminalWidth = 120, terminalHeight = 40)
@ContextConfiguration(classes = GreetingShellApplication.class)
class WideTerminalTests {
}
```

Or pass properties:

```java
@ShellTest(properties = {
        "spring.shell.test.terminal-width=120",
        "spring.shell.test.terminal-height=40"
})
class TerminalDimensionTests {
}
```

Testing multiple dimensions helps catch column overflow, unintended table wrapping, or content pushed out of view. You can write tests at 60, 80, and 120 columns depending on the layouts your application supports.

## 11. Verifying Command Parsing and Business Output

`ShellTestClient` runs commands through the shell infrastructure, allowing it to verify scenarios that direct Java method unit tests miss:

- Command names and aliases are registered properly.
- Arguments are routed to the right parameters.
- Options, default values, and data types are parsed accurately.
- The command produces the expected output.
- Validation failures or business errors are translated into appropriate messages.
- Non-existent commands or malformed invocations are handled per shell configuration.

Test both happy paths and failure paths. For errors, assert on the public message or user-visible behavior; avoid coupling tests to stack traces or internal exception details unless those are part of the CLI contract.

## 12. Testing Commands with Dependencies

Commands often invoke services to query data or execute business logic. Separating business logic into services allows independent testing:

| Layer | Testing Scope |
| --- | --- |
| Service | Business rules, validation, repository/API calls, and error handling |
| Command | Receiving parameters, invoking the right service, formatting results into output |
| Spring Shell integration | Parsing, registration, output, and terminal interaction |

In command tests, you can replace dependencies with mocks or fake beans so tests do not hit live databases, networks, or external systems. Then verify that the command passes the right parameters and renders the service's return value.

Avoid using `ShellTestClient` to exercise every internal branch of a service. Those branches belong in service unit tests; shell integration tests should focus on the contract between the user and the command.

## 13. Testing Components and Terminal UI

Components such as inputs, selectors, `ComponentFlow`, or interactive views should be tested behaviorally:

- The component renders the right prompt or title.
- When a user enters or selects data, the context receives the right result.
- Canceling an operation does not call data-mutating services.
- Branching flows advance to the expected next component.
- Narrow terminals still display essential information.

For interactive components, use an interactive session and key sequences to simulate user actions. Do not assert only on initial text; send selection keys, Enter, or cancel actions and verify the final result. For complex TUIs or behavior relying on real terminal capabilities, add integration tests using a pseudo-terminal or terminal emulator.

## 14. Distinguishing Shell Tests from Unit and End-to-End Tests

Each testing layer answers a different question:

| Layer | Tools | Question |
| --- | --- | --- |
| Unit test | JUnit, Mockito, AssertJ | Does the service or helper implement its rules properly? |
| Shell integration test | `@ShellTest`, `ShellTestClient` | Does invoking the command as a user yield the expected result? |
| Application integration test | Spring Boot Test, test database, or fake services | Do the application's beans and configurations collaborate properly? |
| Process end-to-end | Running the JAR/native executable in a separate process | Does the real artifact boot, accept args, and return the proper exit code? |

`spring-shell-test` primarily supports testing at the shell integration layer. It does not by itself prove that the JAR is packaged accurately, that OS environment variables are read properly, or that the process returns the exit code expected by CI. Those behaviors require application-level or process-level tests.

## 15. Limitations and Considerations When Testing Terminals

CLI testing can vary across operating systems and shells. Terminal output may include control characters, colors, whitespace, and asynchronous updates. What appears on a real terminal screen does not necessarily map to a single plain string.

Key principles:

- Prefer `ShellAssertions.containsText(...)` for essential content.
- Only assert on the full `lines()` list when exact line structure is an explicit requirement.
- Use Awaitility for asynchronously updated output.
- Fix terminal width and height when testing layout.
- Avoid depending on ANSI colors unless color styling is part of the verified contract.
- Never call production endpoints or shared databases from tests.
- Use fake clocks, sample data, or mocks to keep tests independent of time and environment.
- Keep emulated terminal tests separate from real OS/process tests.

## 16. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Unable to inject `ShellTestClient` | Missing `spring-shell-test-autoconfigure` or `@ShellTest` | Check dependencies and annotations |
| Command does not appear in test | Test context does not load the command class or filters it out | Check `@ContextConfiguration`, component scan, and include/exclude filters |
| Output is empty right after sending keys | Session has not finished processing input | Use Awaitility to wait for expected text |
| Interactive test affects subsequent tests | Leftover state in context/session | Use `@DirtiesContext` when tests mutate context state |
| Table wraps differently than expected | Emulated terminal size does not match | Configure `terminalWidth` and `terminalHeight` |
| Test depends on terminal colors | Assertion matches raw escape sequences | Assert on visible text rather than raw ANSI strings |
| Wrong test client API used | Copying examples from Spring Shell 4.x | In 3.4.3 use `interactive()` and `nonInteractive(...)` |
| Test invokes real external services | Command depends on real beans that were not replaced | Use mock/fake beans or dedicated test configuration |

## 17. Comprehensive Practice Exercise

Build a test suite for a project management CLI:

1. Add `spring-shell-test`, `spring-shell-test-autoconfigure`, and `spring-boot-starter-test` in test scope.
2. Import the Spring Shell 3.4.3 BOM to manage dependency versions.
3. Create a test context containing the `project status` command.
4. Use `@ShellTest` and `ShellTestClient` to invoke the command non-interactively.
5. Verify the output with `ShellAssertions`.
6. Write an interactive test that sends `help` using `ShellWriteSequence` and waits for the screen to update.
7. Set terminal widths of 60 and 120 to verify table rendering.
8. Replace the real service with a mock/fake so command tests do not call external systems.
9. Test invalid input, a non-existent project, and service errors.
10. Create a separate test that runs the packaged JAR to verify command-line arguments and the process exit code.

## 18. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Module roles | Distinguish `spring-shell-test` from `spring-shell-test-autoconfigure` |
| Dependencies | Declare test-scoped dependencies properly and manage versions with the BOM |
| Test context | Create the context using `@ShellTest` and `@ContextConfiguration` |
| Non-interactive | Invoke commands using `ShellTestClient.nonInteractive(...)` |
| Interactive | Send keystrokes via `InteractiveShellSession` and `ShellWriteSequence` |
| Assertions | Read `ShellScreen` and verify content using `ShellAssertions` |
| Async behavior | Wait for output with Awaitility when needed |
| Terminal settings | Test across multiple terminal widths and heights |
| Isolation | Manage context/session state cleanly between tests |
| Test layers | Distinguish unit, shell integration, application integration, and process E2E tests |

## References

- [Spring Shell 3.4 — Testing Basics](https://docs.spring.io/spring-shell/reference/3.4/testing/basics.html)
- [Spring Shell 3.4 — Testing Settings](https://docs.spring.io/spring-shell/reference/3.4/testing/settings.html)
- [Spring Shell 3.4.3-SNAPSHOT — ShellTest API](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/test/autoconfigure/ShellTest.html)
- [Spring Shell 3.4.3-SNAPSHOT — ShellTestClient API](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/test/ShellTestClient.html)
- [Spring Shell 3.4.3-SNAPSHOT — ShellAssertions API](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/test/ShellAssertions.html)
- [Spring Framework — DirtiesContext](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html)
