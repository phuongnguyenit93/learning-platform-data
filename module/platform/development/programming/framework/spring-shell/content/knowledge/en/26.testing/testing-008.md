# sendCommand and ShellScreen in the 4.x Testing API

When testing a Spring Shell application, you need to verify that commands can be parsed, executed, and rendered with the exact content users see. Spring Shell 4.x provides **ShellTestClient** to send commands as strings or simulated inputs, and **ShellScreen** to capture the output lines once execution completes. **ShellAssertions** adds dedicated assertions to inspect screen content.

Together, these three APIs form a streamlined testing workflow:

1. Call **sendCommand(...)** to execute the command inside the test context.
2. Receive a **ShellScreen** containing the rendered lines.
3. Use **ShellAssertions.assertThat(screen).containsText(...)** or read **screen.lines()** to verify the result.

The **sendCommand(ShellInputProvider)** API was introduced in Spring Shell 4.0.2. This lesson focuses on the 4.x API, specifically version 4.0.3. When upgrading from 3.x, you must update how interactive sessions are simulated because the testing API was redesigned.

## 1. Core Testing Components

The core testing classes reside in the **org.springframework.shell.test** package; configuration annotations live in **org.springframework.shell.test.autoconfigure**.

| Component | Package | Role |
| --- | --- | --- |
| **ShellTestClient** | org.springframework.shell.test | Sends commands into the shell and returns the screen after execution |
| **ShellScreen** | org.springframework.shell.test | Record holding the list of output lines |
| **ShellAssertions** | org.springframework.shell.test | Entry point for screen assertions |
| **ShellScreenAssert** | org.springframework.shell.test | Assertions such as containsText(...) |
| **ShellInputProvider** | org.springframework.shell.test | Pre-supplies inputs and passwords to simulate interactive answers |
| **@ShellTest** | org.springframework.shell.test.autoconfigure | Configures the Spring test context for shell testing |
| **ShellTestClientAutoConfiguration** | org.springframework.shell.test.autoconfigure | Provides client support beans and command registry wiring |

**@ShellTest** is meta-annotated with **@ExtendWith(SpringExtension.class)** and imports **ShellTestClientAutoConfiguration**. Therefore, tests using this annotation can inject **ShellTestClient** without manually constructing **CommandParser** or **CommandRegistry**.

## 2. Adding Testing Dependencies

Spring Shell separates the testing API and auto-configuration into two artifacts:

- **spring-shell-test**: contains ShellTestClient, ShellScreen, ShellAssertions, and ShellInputProvider.
- **spring-shell-test-autoconfigure**: contains @ShellTest and test helper bean auto-configuration.

If the project uses the **spring-shell-dependencies** BOM, declare the dependencies using BOM-managed versions. Maven example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.shell</groupId>
            <artifactId>spring-shell-dependencies</artifactId>
            <version>4.0.3</version>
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
</dependencies>
```

If you do not use the BOM, declare matching compatible versions for both artifacts. A Spring Shell 4.x project integrating with Spring Boot must use the corresponding Spring Boot 4 and Spring Framework 7 lines; never pair 4.x test modules with a Spring Boot 3.x application.

With Maven, common test dependencies such as JUnit Jupiter, AssertJ, and Spring Boot Test can be managed through **spring-boot-starter-test** if the application already uses Spring Boot. The Spring Shell test API relies on AssertJ for **ShellAssertions**.

## 3. Setting Up the Test Context with @ShellTest

**@ShellTest** creates a test context focused on Spring Shell components. Use **@ContextConfiguration** to specify the application or configuration containing the commands under test.

Example application with a **hi** command:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.shell.core.command.annotation.Command;

@SpringBootApplication
public class ExampleShellApplication {

    @Command(name = "hi", description = "Greet the user.")
    public String hello() {
        return "Hello from Spring Shell";
    }
}
```

Test sending the command and asserting on its output:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = ExampleShellApplication.class)
class ShellCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void executesHiCommand() throws Exception {
        ShellScreen screen = client.sendCommand("hi");

        ShellAssertions.assertThat(screen)
                .containsText("Hello from Spring Shell");
    }
}
```

In this example, **@ShellTest** supplies the test infrastructure while **@ContextConfiguration** registers commands from **ExampleShellApplication**. **ShellTestClient** is injected from the Spring context without launching a real interactive terminal.

If a command depends on services, bring those services into the test context via application configuration, **@Import**, or a test configuration. You can replace services with fakes or mocks to test commands independently of external systems. Shell tests aim to verify the path from command input to rendered output; complex business logic still belongs in dedicated unit tests.

## 4. Sending Commands with sendCommand(String)

**ShellTestClient.sendCommand(String)** accepts a raw command string, executes the command, and returns the resulting **ShellScreen**:

```java
ShellScreen screen = client.sendCommand("hi");
```

The string passes through the shell test context's command parser and command registry. As a result, this test verifies far more than calling a Java method directly:

- The command name is registered accurately.
- The command syntax is parsed.
- Arguments and options are bound.
- The command executes.
- The result is rendered onto the shell screen.

Example testing a command with an option:

```java
import org.springframework.stereotype.Component;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Component
public class GreetingCommands {

    @Command(name = "greet", description = "Greet by name.")
    public String greet(@Option(longName = "name") String name) {
        return "Hello, " + name;
    }
}
```

Test sending the exact syntax a user would type:

```java
@Test
void bindsOptionAndDisplaysGreeting() throws Exception {
    ShellScreen screen = client.sendCommand("greet --name Ada");

    ShellAssertions.assertThat(screen)
            .containsText("Hello, Ada");
}
```

Write command strings the way real users type them—including command names, options, arguments, and quotes when values contain spaces. This catches parser mistakes or option configuration bugs that direct method-call unit tests cannot see.

Each call to **sendCommand(...)** returns the screen from that execution. You can call the client multiple times in the same test class to verify several commands:

```java
ShellScreen help = client.sendCommand("help");
ShellScreen greeting = client.sendCommand("hi");

ShellAssertions.assertThat(help).containsText("AVAILABLE COMMANDS");
ShellAssertions.assertThat(greeting).containsText("Hello from Spring Shell");
```

For tests mutating shared state, prepare clean fixtures and reset state between tests. Never rely on test execution order to share shell state.

## 5. How ShellScreen Stores Output

**ShellScreen** is a Java record with a **lines** component of type **List<String>**. It represents the shell screen contents captured after a command finishes:

```java
public record ShellScreen(List<String> lines) {
}
```

You can inspect the lines directly:

```java
ShellScreen screen = client.sendCommand("hi");
List<String> lines = screen.lines();
```

**lines()** is useful when verifying line-by-line structure, such as headers, tables, or a message appearing on a specific line. For general content assertions, prefer **ShellAssertions**, which searches text across the screen.

Avoid using **screen.toString()** as a test contract. **toString()** is Java's default record representation, not a terminal formatting API. Use **lines()** or **ShellAssertions.assertThat(screen)** instead.

### Asserting Content with ShellAssertions

**ShellAssertions.assertThat(screen)** returns a **ShellScreenAssert**, which provides the dedicated **containsText(String)** method:

```java
ShellAssertions.assertThat(screen)
        .containsText("Hello");
```

This method verifies that the given text appears somewhere on the screen. It works well when output includes extra prompts, padding spaces, or auxiliary text unrelated to the test's goal.

### Asserting Specific Lines with AssertJ

When you need to verify individual displayed lines:

```java
import static org.assertj.core.api.Assertions.assertThat;

assertThat(screen.lines())
        .anyMatch(line -> line.contains("Hello"));
```

If line order is an important UI contract, you can compare the list of lines or assert by index. However, reserve full snapshot comparisons for formats that represent a stable product requirement. Minor changes in padding, headings, or terminal width can make full snapshots brittle.

## 6. Testing Unknown Commands

When a command does not exist in the registry, **sendCommand(...)** can throw **CommandNotFoundException**. You can test this scenario with AssertJ:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import org.springframework.shell.core.command.CommandNotFoundException;

@Test
void reportsUnknownCommand() {
    assertThatThrownBy(() -> client.sendCommand("unknown-command"))
            .isInstanceOf(CommandNotFoundException.class);
}
```

This check is valuable when an application defines aliases or conditionally registered commands. It confirms that expected user-facing command names are actually present in the registry.

Be sure to distinguish a missing command from an existing command that fails during execution. The latter depends on how exception resolvers or command error handlers are configured. Write tests matching your application's error contract: whether failures render as messages on the screen or propagate out of **sendCommand(...)**.

## 7. Supplying Input to Commands with ShellInputProvider

Some commands read data after invocation, such as prompting for a username, confirmation, or password. **sendCommand(String)** only passes the initial command string; it does not fabricate answers for subsequent input reads.

**ShellInputProvider** solves this. Create a provider with **providerFor(command)**, add answers via **withInput(...)**, add passwords via **withPassword(...)**, and call **build()**:

```java
import org.springframework.shell.test.ShellInputProvider;

ShellInputProvider inputProvider = ShellInputProvider
        .providerFor("ask")
        .withInput("Ada")
        .build();

ShellScreen screen = client.sendCommand(inputProvider);
```

**sendCommand(ShellInputProvider)** submits the command, feeds the declared inputs and passwords as the command reads data, and returns the resulting **ShellScreen**.

**ShellInputProvider** maintains two separate queues: **inputs** for regular input strings and **passwords** for secrets. Always use the method matching how the command reads data. Do not pass a password into **withInput(...)** if the command invokes the password-reading API.

### Example Command Reading Input

Spring Shell 4.x lets you define commands using the **Command** API. A command receiving **CommandContext** can read input via **inputReader()**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
public class InputCommandConfiguration {

    @Bean
    Command ask() {
        return new AbstractCommand("ask", "Ask for the username") {
            @Override
            public ExitStatus doExecute(CommandContext commandContext) throws Exception {
                String name = commandContext.inputReader().readInput();
                commandContext.outputWriter().println("You entered: " + name);
                return ExitStatus.OK;
            }
        };
    }
}
```

Test simulating the answer:

```java
@Test
void suppliesUserInput() throws Exception {
    ShellInputProvider input = ShellInputProvider
            .providerFor("ask")
            .withInput("Ada")
            .build();

    ShellScreen screen = client.sendCommand(input);

    ShellAssertions.assertThat(screen)
            .containsText("You entered: Ada");
}
```

This tests input handling through the real command pipeline. It confirms the command invokes the input reader properly and processes the returned answer.

### Supplying Multiple Answers

If a command reads input multiple times, pass values in the exact order they are read:

```java
ShellInputProvider input = ShellInputProvider
        .providerFor("wizard")
        .withInput("workspace-demo", "staging", "yes")
        .build();
```

Values passed to **withInput(...)** are queued in order. Check the read order inside the command so answers are not bound to the wrong prompts. If the command's prompt order changes later, this test immediately catches the mismatch.

## 8. Simulating Password Input

When a command requests a password, use **withPassword(...)**:

```java
ShellInputProvider input = ShellInputProvider
        .providerFor("login")
        .withInput("ada")
        .withPassword("test-password")
        .build();

ShellScreen screen = client.sendCommand(input);

ShellAssertions.assertThat(screen)
        .containsText("Login successful");
```

In this example, **withInput("ada")** supplies the account name and **withPassword(...)** supplies the answer for the password read. Tests should assert on the business outcome, such as login success or failure—never assert that the password itself is echoed to the screen.

Never embed real user passwords or environment secrets in test sources. Use test-only dummy values, and avoid exposing passwords in logs if an assertion fails. **ShellInputProvider** simply simulates input; it is not a secret vault and does not encrypt the values passed to it.

## 9. Testing Multiple Commands in the Same Test Context

**ShellTestClient** can execute multiple commands within the same test class. Example:

```java
@Test
void verifiesSeveralCommands() throws Exception {
    ShellScreen help = client.sendCommand("help");
    ShellScreen hi = client.sendCommand("hi");
    ShellScreen bye = client.sendCommand("bye");

    ShellAssertions.assertThat(help)
            .containsText("AVAILABLE COMMANDS");
    ShellAssertions.assertThat(hi)
            .containsText("Hello world!");
    ShellAssertions.assertThat(bye)
            .containsText("Goodbye world!");
}
```

This pattern works well for verifying the application's command registry, command names, help descriptions, and output messages. Each invocation returns its own **ShellScreen**, so assertions on one command do not depend on the screen contents of the previous command.

If commands share a database or stateful bean, isolate test data and reset state after each test. **ShellScreen** is only an output snapshot; it does not isolate business state automatically.

## 10. Testing with a Full Spring Boot Application

**@ShellTest** targets tests focused on shell components. When you need to verify Spring Boot application startup and how the runner executes commands, combine **@SpringBootTest** with **OutputCaptureExtension**.

Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.NONE,
        useMainMethod = SpringBootTest.UseMainMethod.ALWAYS,
        classes = ExampleShellApplication.class,
        properties = "spring.shell.interactive.enabled=false",
        args = "hi"
)
@ExtendWith(OutputCaptureExtension.class)
class ShellApplicationEndToEndTests {

    @Test
    void printsCommandOutput(CapturedOutput output) {
        assertThat(output).contains("Hello from Spring Shell");
    }
}
```

Here, the application boots through its main method with the **hi** command passed in **args**. The **spring.shell.interactive.enabled=false** property selects the non-interactive runner so the test does not block waiting for terminal input. **OutputCaptureExtension** captures stdout/stderr for verification.

This end-to-end approach is valuable for validating startup configuration, runner selection, and command execution as a Spring Boot process. However, it is inconvenient for testing many distinct commands in a single test class because commands are configured via **args** at context startup. For multiple commands, **ShellTestClient.sendCommand(...)** is much more practical.

## 11. sendCommand and Checking Exit Status

**sendCommand(...)** returns a **ShellScreen**, representing displayed output after execution. **ShellScreen** holds only **lines**; it is not an **ExitStatus** object and does not directly expose the JVM process exit code.

Choose the right verification level accordingly:

| What to Verify | Appropriate Testing Approach |
| --- | --- |
| Was the command invoked properly? | ShellTestClient.sendCommand(...) |
| What message does the user see? | ShellScreen and ShellAssertions |
| Does the command read inputs/passwords properly? | ShellInputProvider |
| Are unknown commands detected? | Assert on CommandNotFoundException |
| Which ExitStatus does the command return? | Test the command execution or dispatcher returning status |
| With what code does the application process exit? | Run the app in a separate process test and check process exit value |

Do not infer an exit code by searching for a string like ERROR on the screen. Messages can change, be localized, or be written to stderr without accurately reflecting the process exit status.

## 12. Handling Exceptions in Tests

**ShellTestClient.sendCommand(...)** declares `throws Exception` for errors occurring during execution. Depending on the failure type and resolver configuration, an error may:

- Be converted into a message and rendered inside **ShellScreen**.
- Propagate out of the **sendCommand(...)** call.
- Be handled as an error result according to the application's command conventions.

For missing commands, tests may expect **CommandNotFoundException**. For business errors, clarify whether a resolver translates exceptions into messages or lets exceptions propagate. Avoid writing a blanket assumption that all errors throw exceptions or that all errors render on screen.

Example checking an error message produced by a resolver:

```java
@Test
void displaysBusinessError() throws Exception {
    ShellScreen screen = client.sendCommand("project delete --id P404");

    ShellAssertions.assertThat(screen)
            .containsText("Project P404 not found");
}
```

If your application's resolver lets exceptions propagate, use **assertThatThrownBy(...)** and assert on the expected exception type. Avoid asserting on full stack traces, which vary by environment, library versions, and logging configuration.

## 13. Limitations of ShellScreen and Writing Resilient Assertions

**ShellScreen** records the lines received by the test client after a command finishes. It is not a chronological recording of every keypress, nor a full graphical terminal snapshot capturing every interactive state.

Therefore:

- Use **containsText(...)** for content users must see.
- Use **lines()** when line ordering or structure is an explicit requirement.
- Never assert on the record's **toString()** as terminal output.
- Avoid coupling tests to whitespace or alignment unless it is part of the UI contract.
- Never use **ShellScreen** to infer a process exit code.
- For dynamic terminal UIs or TUIs, test navigation and view logic using view/event-appropriate tests; **sendCommand** primarily verifies command outcomes.

When a command prints a table, verify column headers and key sample values. Only snapshot-test the full table when its layout is a stable contract and the test's terminal width is controlled.

## 14. Testing API Differences Between Spring Shell 3.x and 4.x

Spring Shell 4.0 redesigned the testing utilities. Do not copy 3.x examples verbatim and merely bump the dependency version.

| Topic | Spring Shell 3.x | Spring Shell 4.x |
| --- | --- | --- |
| Simulating interactive sessions | ShellTestClient.interactive().run() and session/write sequences in 3.x docs | Use sendCommand(...) for commands; supply read data via ShellInputProvider |
| Sending commands | Session-based client API from 3.x test model | sendCommand(String) |
| Supplying inputs/passwords | Session simulation or 3.x input mechanisms | sendCommand(ShellInputProvider) |
| Results | Session/screen API from 3.x test model | ShellScreen record exposing lines() |
| Assertions | ShellAssertions and screen assertions | ShellAssertions.assertThat(screen).containsText(...) |
| Test configuration | 3.x test annotations and utilities | @ShellTest from spring-shell-test-autoconfigure |

The 4.x migration guide explicitly notes several legacy test APIs and annotations that were removed, including **ShellWriteSequence**, **ShellTypeExcludeFilter**, **SpringShellTestProperties**, **@AutoConfigureShell**, and **@AutoConfigureShellTestClient**. **ShellInputProvider** and the **sendCommand(ShellInputProvider)** overload were introduced in 4.0.2.

When upgrading:

1. Switch test dependencies to the 4.x artifacts.
2. Update test contexts to **@ShellTest** with appropriate **@ContextConfiguration**.
3. Replace legacy session and write-sequence calls with **sendCommand(...)**.
4. Use **ShellInputProvider** to simulate input and passwords.
5. Update assertions to **ShellScreen** and **ShellAssertions**.
6. Separate command output tests from process exit-code tests or interactive TUI tests.

## 15. Organizing Tests by Layer

A maintainable CLI test suite spans multiple layers:

| Layer | Goal | Tools |
| --- | --- | --- |
| Service unit tests | Business rules, validation, and side effects | JUnit, Mockito, or fakes |
| Command tests | Parsing, binding, and command output | @ShellTest, ShellTestClient, ShellScreen |
| Input tests | Input and password prompts | ShellInputProvider |
| Application integration | Context boot, runner, and startup command execution | @SpringBootTest, OutputCaptureExtension |
| Process tests | JVM exit codes and real process behavior | Separate process execution tests |

Do not use shell tests to replace all unit tests. If a service miscalculates totals or deletes the wrong record, a command test merely checking for a success word will miss the underlying business defect.

Conversely, tests calling command methods directly cannot confirm that the parser binds options accurately or that the command is registered. **sendCommand(...)** fills that integration gap at much lower cost than spawning a real OS process.

## 16. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Unable to inject ShellTestClient | Missing @ShellTest or test auto-configuration dependency | Add spring-shell-test-autoconfigure and the annotation |
| ShellAssertions not found | Missing spring-shell-test | Add the core test API dependency |
| Command not found | Command bean is outside the test context or misspelled | Check @ContextConfiguration and the command registry |
| sendCommand blocks awaiting input | Command reads input while test passes only a command string | Use ShellInputProvider |
| Password is not received | Password passed to withInput instead of withPassword | Feed the right queue |
| Flaky assertions | Comparing full lines with variable spacing or formatting | Use containsText or assert on essential fragments |
| Multiple commands interfere with one another | Shared stateful services or unreset test data | Isolate fixtures and clean up state |
| End-to-end test hangs | Interactive runner remains active waiting for input | Set spring.shell.interactive.enabled=false |
| 3.x test examples fail to compile | Legacy session/write sequence APIs changed or were removed | Migrate to sendCommand and ShellInputProvider |
| Using screen to check exit codes | Confusing screen output with process termination status | Test exit status/process at the right layer |

## 17. Checklist for Writing Tests with sendCommand and ShellScreen

- Add spring-shell-test and spring-shell-test-autoconfigure in test scope.
- Use dependency versions compatible with Spring Shell 4.x and Spring Boot 4.
- Annotate with @ShellTest and declare the context containing the commands.
- Inject ShellTestClient from the Spring context.
- Send commands via sendCommand(String) using real user-facing syntax.
- Capture ShellScreen and assert using ShellAssertions.
- Use screen.lines() when verifying line-by-line structure.
- Use ShellInputProvider whenever a command reads input or passwords.
- Test unknown commands and business errors matching the exception resolver.
- Never infer process exit codes from screen text.
- Use a separate @SpringBootTest when verifying the runner and application boot.
- Disable interactive mode in end-to-end tests that do not require input.
- Separate business unit tests from shell parsing/output tests.
- Do not use removed 3.x test APIs in Spring Shell 4.x.

## References

- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Shell 4.0.3 — ShellTestClient API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellTestClient.html)
- [Spring Shell 4.0.3 — ShellScreen API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellScreen.html)
- [Spring Shell 4.0.3 — ShellAssertions API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellAssertions.html)
- [Spring Shell 4.0.3 — ShellScreenAssert API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellScreenAssert.html)
- [Spring Shell 4.0.3 — ShellInputProvider API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.html)
- [Spring Shell 4.0.3 — ShellInputProvider.Builder API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.Builder.html)
- [Spring Shell 4.0.3 — @ShellTest API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/autoconfigure/ShellTest.html)
- [Spring Shell 4.0.3 — ShellTestClientAutoConfiguration API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/autoconfigure/ShellTestClientAutoConfiguration.html)
- [Spring Shell — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell 4.0.3 — spring-shell-test artifact](https://central.sonatype.com/artifact/org.springframework.shell/spring-shell-test)
- [Spring Shell 4.0.3 — spring-shell-dependencies BOM](https://central.sonatype.com/artifact/org.springframework.shell/spring-shell-dependencies)
