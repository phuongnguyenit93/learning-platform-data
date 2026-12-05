# InputReader and Reading Passwords via Context in Spring Shell 4.x

A command sometimes needs to prompt for additional information after the user has invoked it. For example, an account creation command needs to ask for a username and then read a password; a server connection command needs to ask for an authentication code; a configuration-change command may need to ask the user to re-enter the environment name for confirmation. In Spring Shell 4.x, commands can obtain an InputReader from CommandContext to read this data.

InputReader provides two groups of operations: reading a line of text and reading a password. readInput(...) returns String, whereas readPassword(...) returns char[]. This distinction matters when handling secret information: passwords should be read via the dedicated API, kept in a character array for a short period, and cleared after use.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of CommandContext in a single command execution.
- Obtain InputReader from CommandContext.inputReader().
- Distinguish readInput() from readPassword().
- Read additional data with prompts in Spring Shell 4.x commands.
- Handle passwords as char[] and limit the lifetime of sensitive data.
- Use CommandContext.outputWriter() to write messages to the shell.
- Distinguish InputReader from InputProvider.
- Understand the differences between ConsoleInputReader and JLineInputReader.
- Choose appropriate input handling for interactive mode and non-interactive mode.
- Test regular input and passwords using ShellInputProvider.
- Recognize package and annotation changes when migrating from Spring Shell 3.x to 4.x.

## 1. What Is CommandContext?

In Spring Shell 4.x, CommandContext is a record containing runtime information for the current command invocation. A command can accept the context as a parameter to access parsed data, the command registry, the output writer, and the input reader.

Core components:

| Component | Type | Role |
|---|---|---|
| parsedInput() | ParsedInput | Parsed command, option, and argument data |
| commandRegistry() | CommandRegistry | Registry containing registered commands |
| outputWriter() | PrintWriter | Writes content to the shell output |
| inputReader() | InputReader | Reads additional data from the user while the command runs |

Basic flow diagram:

~~~mermaid
flowchart TD
    A[User invokes command] --> B[Spring Shell parses command and options]
    B --> C[Create CommandContext for invocation]
    C --> D[Command receives CommandContext]
    D --> E[inputReader reads additional data]
    D --> F[outputWriter writes messages]
    E --> G[Command calls business service]
    G --> H[Return result to shell]
~~~

CommandContext belongs to a single execution. Do not store the context or input reader in static variables, singleton state, or background tasks for use after the command finishes. Read the needed data while the command is running and pass validated data to services.

## 2. Obtaining InputReader from CommandContext

The 4.x API places CommandContext in the org.springframework.shell.core.command package, while InputReader resides in org.springframework.shell.core.

Example command reading a username:

~~~java
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(name = "greeting personalize")
    public String personalize(CommandContext context) throws Exception {
        String name = context.inputReader().readInput("Your name: ");
        return "Hello, " + name + "!";
    }
}
~~~

In this example:

1. CommandContext is passed into the command by Spring Shell.
2. context.inputReader() retrieves the reader for the current invocation.
3. readInput("Your name: ") displays the prompt and waits for an input line.
4. The command uses the result to build the message returned to the shell.

Input-reading methods can throw Exception if an error occurs while reading. The command method can declare throws Exception or handle errors according to application policy.

If you need to write output directly while the command is running, use context.outputWriter():

~~~java
@Command(name = "greeting personalize")
public void personalize(CommandContext context) throws Exception {
    String name = context.inputReader().readInput("Your name: ");
    context.outputWriter().println("Hello, " + name + "!");
    context.outputWriter().flush();
}
~~~

PrintWriter in the context is the shell's output. Use this writer when a command needs to print multiple messages or update output during execution; for simple results, you can return a value for Spring Shell to handle.

## 3. InputReader Methods

Spring Shell 4.x provides four primary methods:

| Method | Return Value | Purpose |
|---|---|---|
| readInput() | String | Reads a single line of input |
| readInput(String prompt) | String | Displays a prompt and then reads one line |
| readPassword() | char[] | Reads a password |
| readPassword(String prompt) | char[] | Displays a prompt and then reads a password |

Example:

~~~java
String projectName = context.inputReader().readInput();
String environment = context.inputReader().readInput("Deployment environment: ");

char[] password = context.inputReader().readPassword();
char[] confirmation = context.inputReader().readPassword("Re-enter password: ");
~~~

Do not use readInput() to read passwords. readInput() is designed for regular text and returns a String. For credentials, use readPassword() so the reader handles input with password-appropriate behavior and returns char[].

## 4. When to Use Prompts Instead of Command Options?

Spring Shell can receive data in two ways:

- Declare options or arguments so the user passes them directly on the command line.
- Use InputReader to ask for additional data while the command is running.

Use options/arguments for non-secret data that is known in advance and needs script support, such as report formats, resource IDs, or record limits.

Use prompts for information that can only be requested in an interactive session, information requiring runtime user confirmation, or sensitive data such as passwords.

| Data | Appropriate Input Mechanism |
|---|---|
| Report name | @Option or @Argument |
| Customer ID | @Option or @Argument |
| Username prompted in session | readInput(prompt) |
| Login password | readPassword(prompt) |
| One-time verification code | readPassword(prompt) or specialized input per policy |
| Secrets for automation jobs | Secret provider, secret store, or protected secret file |

Do not pass passwords through command options such as --password my-secret. Command-line values can appear in shell history, process listings, scheduler logs, or monitoring tools. In interactive sessions, use readPassword(). For automation, use a controlled secret-provisioning channel.

## 5. Reading Passwords via InputReader

The most important difference of readPassword() is its return type. The API returns char[], not String.

Example account creation command:

~~~java
import java.util.Arrays;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class AccountCommands {

    private final AccountService accountService;

    public AccountCommands(AccountService accountService) {
        this.accountService = accountService;
    }

    @Command(name = "account create", description = "Create a new account")
    public String create(CommandContext context) throws Exception {
        String username = context.inputReader().readInput("Username: ");
        char[] password = context.inputReader().readPassword("Password: ");

        try {
            String normalizedUsername = username.strip();
            if (normalizedUsername.isBlank()) {
                throw new IllegalArgumentException("Username cannot be empty");
            }
            if (password.length < 12) {
                throw new IllegalArgumentException("Password must be at least 12 characters");
            }

            accountService.create(normalizedUsername, password);
            return "Created account " + normalizedUsername + ".";
        }
        finally {
            Arrays.fill(password, '\0');
        }
    }
}
~~~

AccountService in the example accepts char[] and processes the password immediately during the call. The service should hash the password according to the application's security policy, never store the raw password, and not retain a reference to the character array after finishing.

The finally block runs even when validation or the service throws an exception. Thus, the command can clear the array contents after use:

~~~java
Arrays.fill(password, '\0');
~~~

Overwriting the array reduces how long sensitive data stays in memory controlled by the application. It does not guarantee wiping every copy that the JVM, terminal library, or other libraries may have created; therefore, still avoid making unnecessary copies.

### 5.1. Do Not Convert Passwords to String

Do not do this:

~~~java
char[] password = context.inputReader().readPassword("Password: ");
String passwordText = new String(password);
accountService.create(username, passwordText);
~~~

String is immutable, so the application cannot overwrite that object's contents after creation. The data may remain on the heap until the garbage collector reclaims the memory.

Keep passwords as char[] throughout the processing flow if the business API allows it. If a library strictly requires String or CharSequence, confine the conversion to a small adapter, never log the value, and never retain that string.

### 5.2. Do Not Print or Log Passwords

Do not concatenate passwords into output:

~~~java
// Do not do this.
context.outputWriter().println("Password: " + password);
~~~

Never write passwords to:

- Application logs or stack traces.
- Exception messages.
- Shell history.
- Audit events.
- Temporary files or configuration files.
- Variable names, metric labels, or tracing attributes.

Messages should only indicate whether the operation succeeded or failed, such as Authenticated successfully or Invalid credentials.

## 6. Reading and Confirming a Password Twice

Some credential-creation commands need to ask the user to re-enter the password to reduce typing mistakes. You can call readPassword() twice:

~~~java
char[] password = context.inputReader().readPassword("New password: ");
try {
    char[] confirmation =
            context.inputReader().readPassword("Re-enter password: ");
    try {
        if (!Arrays.equals(password, confirmation)) {
            throw new IllegalArgumentException("Passwords do not match");
        }

        accountService.changePassword(username, password);
    }
    finally {
        Arrays.fill(confirmation, '\0');
    }
}
finally {
    Arrays.fill(password, '\0');
}
~~~

Each array is cleared in its own finally block. If the second read or confirmation fails, the first array is still wiped.

Comparing two entries just typed by the same user catches typos. This is not comparing a password against a stored hash and does not replace the service's verification mechanism.

Do not re-prompt for a password indefinitely without a limit. If retries are allowed, set a maximum attempt count, report clearly, and exit the command safely when the limit is exceeded.

## 7. InputReader vs. InputProvider

These two names are easily confused, yet they serve two different input directions:

| Component | Data Direction | Role |
|---|---|---|
| InputProvider | From input source into the shell runner | Supplies command lines for the shell to parse and execute |
| InputReader | From the user into a running command | Reads additional answers or passwords after the command has been invoked |

Example:

~~~text
account create
Username: alice
Password: ********
~~~

In the example, InputProvider supplies the account create line to the shell. After the command starts, InputReader reads the username and password.

Do not use InputReader to replace the command parser or re-read options already parsed by Spring Shell. If a value is a required option and can be supplied before the command runs, declare it with @Option or @Argument.

## 8. InputReader Implementations in 4.x

The InputReader API decouples commands from how the terminal actually receives input. Spring Shell 4.0.3 has two primary implementations:

| Implementation | Reading Mechanism | Associated Runner |
|---|---|---|
| ConsoleInputReader | Uses the JDK's java.io.Console | SystemShellRunner |
| JLineInputReader | Uses JLine LineReader | JLineShellRunner |

### 8.1. ConsoleInputReader

ConsoleInputReader reads input from the system console. This implementation suits basic interactive shells based on Java Console.

Advantages:

- No JLine dependency required.
- Uses the standard JDK console API.
- Provides methods for reading normal lines and passwords.

When running inside an IDE, service process, container, or environment with redirected stdin/stdout, System.console() may be unavailable. Test in the actual target deployment environment; do not assume every way of running a JAR has an interactive terminal.

### 8.2. JLineInputReader

JLineInputReader uses JLine LineReader to receive input. It is used in JLine-based shell configurations.

JLine is appropriate when the application needs a rich terminal experience such as command history, completion, and other interactive features. Spring Shell 4.x separated JLine out of the core module. If you want to use JLine, add the spring-shell-jline dependency matching your Spring Shell version.

Command code only depends on InputReader through CommandContext, so there is no need to instantiate ConsoleInputReader or JLineInputReader inside individual commands.

### 8.3. Same Command, Multiple Terminal Readers

The command calls:

~~~java
String name = context.inputReader().readInput("Name: ");
char[] password = context.inputReader().readPassword("Password: ");
~~~

The command does not need to know whether input comes from Java Console or JLine. Spring Shell supplies the implementation matching the application's runner configuration.

Do not instantiate a new reader inside a command just to read from System.in. Doing so can cause two components to read from the same input stream, losing lines or causing inconsistent prompt behavior.

## 9. Interactive Mode and Non-Interactive Mode

Spring Shell 4.x requires the application to choose an operating mode at startup. Interactive mode is enabled by default. It can be disabled with:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

In interactive mode, commands can prompt the user using readInput() or readPassword().

In non-interactive mode, NonInteractiveShellRunner executes commands passed via process arguments or scripts and then exits. These environments usually have no user available to answer prompts. Therefore, do not design an automation command that relies on interactive user input.

Example interactive command:

~~~text
account create
Username: alice
Password: [entered at terminal]
~~~

Example command run in batch:

~~~bash
java -Dspring.shell.interactive.enabled=false -jar support-cli.jar report export --format csv
~~~

The report export command should receive all non-sensitive data through options/arguments and configuration. If an automated task needs a secret, obtain it from a secret manager, a secret file mounted with proper permissions, or a secure provider managed by the application. Never pass passwords directly on the command line.

If a command calls readPassword() in non-interactive mode, do not rely on it behaving like a terminal prompt. Depending on the runner and environment, reading may be unavailable or have no one providing input. Separate interactive and automation execution paths according to an explicit input contract.

## 10. Handling Empty Input, Read Errors, and Cancellation

Terminal input is still untrusted data. Validate it before calling services:

- Required strings must not be empty or whitespace-only.
- Environment codes must belong to the allowed list.
- Retry counts must have an upper bound.
- Passwords must be checked against the application's credential policy.
- Input read errors must be treated as a failed entry, never as successful confirmation.

Example name check:

~~~java
String username = context.inputReader().readInput("Username: ").strip();
if (username.isBlank()) {
    throw new IllegalArgumentException("Username cannot be empty");
}
~~~

If a command supports cancellation, agree on a clear representation, such as typing cancel at a text prompt or using the terminal's exit gesture. Do not interpret empty input, EOF, or read errors as a default value that might trigger data modifications.

For passwords, avoid allowing empty input if the business rules do not support blank credentials. If reading the password succeeds but validation fails, still clear the array in finally.

## 11. Do Not Store CommandContext or InputReader for Later Use

CommandContext represents a single command invocation. InputReader is provided within that context to read input during execution.

Do not do this:

~~~java
@Component
public class BadCommandState {
    private InputReader savedReader;

    @Command(name = "bad command")
    public void run(CommandContext context) {
        savedReader = context.inputReader();
    }
}
~~~

Do not hold the reader in a singleton, do not pass it into a background executor, and do not invoke it after the command has ended. If data is needed for a background task, finish reading, validate, transfer the needed data into a business object, and conclude terminal interaction.

In particular, do not pass passwords into events, queues, or background tasks unless the workflow truly requires it. If asynchronous authentication must occur, design a dedicated credential-provisioning mechanism and secret lifecycle instead of keeping char[] indefinitely.

## 12. Testing Input and Passwords with Spring Shell 4.0.3

Spring Shell 4.0.3 provides ShellInputProvider to simulate commands along with input lines and passwords. ShellTestClient.sendCommand(ShellInputProvider) sends the command, feeds input in order, and returns ShellScreen.

Example command:

~~~java
@Component
public class AccountCommands {

    private final AccountService accountService;

    public AccountCommands(AccountService accountService) {
        this.accountService = accountService;
    }

    @Command(name = "account create")
    public String create(CommandContext context) throws Exception {
        String username = context.inputReader().readInput("Username: ").strip();
        char[] password = context.inputReader().readPassword("Password: ");

        try {
            accountService.create(username, password);
            return "Account created";
        }
        finally {
            Arrays.fill(password, '\0');
        }
    }
}
~~~

Test providing input:

~~~java
@ShellTest
@ContextConfiguration(classes = SupportCliApplication.class)
class AccountCommandsTests {

    @Autowired
    ShellTestClient client;

    @Test
    void readsUsernameAndPassword() throws Exception {
        ShellInputProvider input = ShellInputProvider
                .providerFor("account create")
                .withInput("alice")
                .withPassword("test-only-password")
                .build();

        ShellScreen screen = client.sendCommand(input);

        ShellAssertions.assertThat(screen)
                .containsText("Account created");
    }
}
~~~

withInput(...) supplies text responses; withPassword(...) supplies values for readPassword() calls. The two input groups are managed separately, so declare the exact count and order requested by the command.

Passwords in tests must be dummy values. ShellInputProvider holds password data as strings for testing; never put real passwords, real tokens, or production data into fixtures, snapshots, or CI logs.

### 12.1. Cases to Test

| Scenario | Expected Outcome |
|---|---|
| Valid name input and valid password | Service is called with validated data |
| Empty name | Command rejects before calling the service |
| Empty password | Command rejects if policy requires a password |
| Password fails policy | Command reports error and does not create credential |
| Two password entries do not match | Command rejects and clears both arrays |
| Reader throws exception | Command does not treat operation as successful |
| Service throws exception | Password array is still cleared in finally |
| Non-interactive command | Does not depend on terminal prompts |
| Password supplied in test | Does not appear in output or logs |

### 12.2. Verifying No Password Leakage

In addition to checking command success, verify:

- Output does not contain the password.
- Logs do not contain the password.
- Exception messages do not contain the password.
- The service does not store the raw password.
- The character array is cleared after processing.
- Test fixtures use only dummy data.

Do not inspect only the final screen. Passwords can be logged in another layer or appear in an exception before the shell renders the result.

## 13. API Changes from Spring Shell 3.x to 4.x

Spring Shell 4.x reorganized packages and removed legacy annotations. When migrating input-reading code from 3.x, update command declarations and how the context is obtained.

| Aspect | Spring Shell 3.x | Spring Shell 4.x |
|---|---|---|
| Context | Context API of the 3.x model | org.springframework.shell.core.command.CommandContext |
| Input reader | Does not use this new package/API | org.springframework.shell.core.InputReader |
| Password input | Depends on 3.x API and component model | readPassword() returns char[] |
| Command annotations | Legacy @ShellComponent, @ShellMethod | Use @Component together with @Command |
| Command name | command attribute in some older APIs | name attribute |
| JLine | Typically included in default app dependencies | Extracted into module spring-shell-jline |

Example 4.x command declaration:

~~~java
@Component
class LoginCommands {

    @Command(name = "login")
    public String login(CommandContext context) throws Exception {
        String username = context.inputReader().readInput("Username: ");
        char[] password = context.inputReader().readPassword("Password: ");
        try {
            authenticationService.login(username, password);
            return "Authenticated";
        }
        finally {
            Arrays.fill(password, '\0');
        }
    }
}
~~~

Do not copy 3.x imports into 4.x and merely rename methods. Use the org.springframework.shell.core... packages and the new annotations in org.springframework.shell.core.command.annotation.

## 14. Common Pitfalls

### Using readInput() to Read a Password

readInput() returns String and is intended for plain text. Use readPassword() to obtain char[] and apply proper password handling.

### Converting Passwords to String

String is immutable, so contents cannot be actively overwritten. Keep passwords as char[] and clear them in finally.

### Not Clearing the Array When the Service Fails

If you only wipe after the service call, an exception can skip the cleanup step. Use try/finally.

### Passing Passwords via Command Options

Values can appear in shell history, process lists, or logs. Use password prompts for interactive mode and secret providers for automation.

### Reading System.in Directly Alongside InputReader

Two readers can compete for the same input stream. Use context.inputReader() to read data inside commands.

### Confusing InputProvider with InputReader

InputProvider supplies command lines to the shell runner; InputReader reads additional data inside a running command.

### Retaining InputReader After the Command Finishes

Context belongs to a single execution. Read input during the command, pass needed data to services, and finish.

### Using Prompts in Batch Jobs

Lacking an interactive terminal can cause the command to hang or fail. Separate interactive and automation paths, or use a protected secret provider.

### Assuming Core Always Includes JLine

Spring Shell 4.x separated JLine out of core. Add spring-shell-jline if you need the JLine runner and corresponding terminal features.

### Testing Only Successful Output

Also test empty input, invalid passwords, read errors, service errors, cleanup, and absence of secret leakage.

## 15. Implementation Checklist

- [ ] Command receives CommandContext from Spring Shell.
- [ ] Additional input is read via context.inputReader().
- [ ] Use readInput() for plain text.
- [ ] Use readPassword() for passwords.
- [ ] Handle passwords as char[].
- [ ] Clear the password array in finally.
- [ ] Do not convert passwords to String unless necessary.
- [ ] Do not print or log passwords.
- [ ] Do not pass secrets on the command line or in shell history.
- [ ] Do not retain CommandContext or InputReader after the command ends.
- [ ] Distinguish InputReader and InputProvider.
- [ ] Choose SystemShellRunner or JLineShellRunner based on terminal needs.
- [ ] Added the JLine module if the application requires JLine.
- [ ] Automation commands do not depend on interactive prompts.
- [ ] Tested with ShellInputProvider.withInput() and withPassword().
- [ ] Tests use dummy passwords only.
- [ ] Verified output, logs, and exceptions do not leak secrets.

## 16. Self-Check

**Question 1.** Which components does CommandContext provide so a command can interact with the shell?

**Answer hint:** parsedInput, commandRegistry, outputWriter, and inputReader.

**Question 2.** What is the main difference between readInput() and readPassword()?

**Answer hint:** readInput() returns String for plain text; readPassword() returns char[] for password data.

**Question 3.** Why should passwords be kept in char[]?

**Answer hint:** Character arrays can be overwritten after use, reducing how long secrets remain in application-controlled memory. String is immutable.

**Question 4.** Why should passwords be cleared inside finally?

**Answer hint:** finally still runs when validation or a service throws an exception, ensuring cleanup is not skipped.

**Question 5.** How does InputReader differ from InputProvider?

**Answer hint:** InputProvider feeds command lines into the shell runner; InputReader reads additional data while a command is running.

**Question 6.** Which InputReader implementations can Spring Shell 4.x use?

**Answer hint:** ConsoleInputReader using Java Console and JLineInputReader using JLine LineReader.

**Question 7.** How do you simulate password input in Spring Shell 4.0.3 tests?

**Answer hint:** Build a ShellInputProvider with providerFor(command).withInput(...).withPassword(...).build(), then call ShellTestClient.sendCommand(provider).

**Question 8.** Should readPassword() be used in commands executed by a non-interactive runner?

**Answer hint:** Do not rely on interactive prompts in batch. Retrieve secrets from a secret provider or protected source suitable for automation.

## Conclusion

In Spring Shell 4.x, CommandContext provides InputReader for commands to read additional data during execution. readInput() is for regular text and returns String; readPassword() is for passwords and returns char[]. When handling passwords, keep the data in a character array, limit its lifetime, clear it in finally, and never print or log secrets.

InputReader differs from InputProvider: one reads additional data inside a command, while the other supplies command lines to the shell runner. ConsoleInputReader and JLineInputReader enable the same command to work across different terminal types without managing System.in manually. For automation, do not depend on interactive prompts; use a protected secret source. Finally, test both regular input and passwords with ShellInputProvider to verify command flow, cleanup, and sensitive-data protection.

## References

- [Spring Shell 4.0.3 — Reading Input](https://docs.spring.io/spring-shell/reference/commands/reading.html)
- [Spring Shell 4.0.3 — Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html)
- [Spring Shell 4.0.3 — InputReader API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/InputReader.html)
- [Spring Shell 4.0.3 — CommandContext API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html)
- [Spring Shell 4.0.3 — ConsoleInputReader API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/ConsoleInputReader.html)
- [Spring Shell 4.0.3 — JLineInputReader API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/JLineInputReader.html)
- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Shell 4.0.3 — ShellInputProvider API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.html)
- [Spring Shell 4.0.3 — ShellInputProvider.Builder API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellInputProvider.Builder.html)
- [Spring Shell 4.x — Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
