# Console Readability When Running in an IDE, Pipeline, or Container

A Spring Shell application may run smoothly on a developer workstation with an interactive prompt yet fail to read input when launched from an IDE, CI pipeline, or container. The cause usually lies in how the Java process is launched and how the environment provides I/O streams.

To handle this properly, distinguish three concepts: the Java Console API (`System.console()`), the standard streams (`System.in`, `System.out`, `System.err`), and Spring Shell's execution mode. An IDE may show a console window without providing a real terminal; a pipeline may pass data over stdin without an interactive keyboard; a container may keep stdin open without allocating a pseudo-terminal.

This lesson belongs to the SPRING_SHELL scope: building CLIs with Spring Shell, accepting parameters, validation, help and autocompletion, as well as operating commands across development, automation, and deployment environments. The focus is determining whether the application can wait for direct user input or must receive data via command arguments, files, or standard input.

## 1. Three commonly confused concepts

| Concept | Java or Spring API | Meaning |
|---|---|---|
| Console | `System.console()` | Object accessing the character-based console device if the JVM is attached to a suitable console |
| Standard input | `System.in` | The process's standard input stream; can come from a keyboard, pipe, or file |
| Interactive mode | `ShellRunner`, `ShellContext` | Spring Shell runs a REPL so users can enter multiple commands in one session |

A process can read `System.in` even when `System.console()` returns `null`. For example, a pipeline can redirect file contents into stdin. Conversely, an IDE has an Output window that displays logs without attaching a terminal device to the Java process.

Interactive mode also does not guarantee that a keyboard or TTY is present. `ShellContext.getInteractionMode()` reports whether Spring Shell is running in interactive or non-interactive mode; it is not a direct check for whether `System.console()` exists or whether the terminal has a PTY.

You can visualize the layers as follows:

~~~mermaid
flowchart TD
    A["IDE / Terminal / CI / Container"] --> B["Java process"]
    B --> C["System.in / System.out / System.err"]
    B --> D["System.console() if console device exists"]
    B --> E["Spring Boot ApplicationArguments"]
    E --> F["Spring Shell ShellApplicationRunner"]
    F --> G["InteractiveShellRunner"]
    F --> H["NonInteractiveShellRunner"]
    F --> I["ScriptShellRunner"]
    G --> J["JLine REPL"]
    H --> K["Run command from arguments"]
    I --> L["Run commands from script file"]
~~~

Therefore, when an application cannot read input, first identify whether data is expected through the console, stdin, command arguments, or a script.

## 2. Why can System.console() return null?

Java provides `System.console()` to obtain the `java.io.Console` object attached to the JVM. This object is typically present when the application is launched from an interactive terminal and the standard streams have not been redirected.

If `console` is `null`, do not call `console.readLine()` or `console.readPassword()`. Those calls will throw `NullPointerException`.

Common scenarios:

- An IDE runs the application using its own stdout/stderr capture mechanism rather than attaching the process to a real terminal.
- The program is launched from a background job or scheduler.
- Standard input or output is redirected to a file or pipe.
- A CI runner launches the process in an environment without an interactive terminal.
- A container is started without a TTY or without keeping stdin open.
- SSH or a terminal multiplexer is configured in a way that does not provide a console device to the process.

Do not conclude that every IDE lacks a console. This capability depends on Run/Debug settings, integrated terminals, and how the IDE launches the JVM. Verify in the exact environment where the application runs.

### 2.1. Checking console and standard input at startup

You can add a short diagnostic snippet during development:

~~~java
import java.io.Console;

public class ConsoleDiagnostics {

    public static void printStatus() {
        Console console = System.console();

        System.out.println(
                "javaConsoleAvailable=" + (console != null));

        System.out.println(
                "stdinClass=" + System.in.getClass().getName());

        System.out.println(
                "stdoutClass=" + System.out.getClass().getName());
    }
}
~~~

Example output when run from a terminal:

~~~text
javaConsoleAvailable=true
stdinClass=java.io.BufferedInputStream
stdoutClass=java.io.PrintStream
~~~

Example output when run from a pipeline:

~~~text
javaConsoleAvailable=false
stdinClass=java.io.BufferedInputStream
stdoutClass=java.io.PrintStream
~~~

The stream class name alone is not enough to determine whether a TTY is present. The snippet only checks whether the Java Console API is available and identifies the stream implementations in use. To determine whether the environment has a PTY, inspect the terminal or the corresponding runner/container configuration.

Do not use `System.in.available()` as a check for whether the user can enter input. That value only reflects the number of bytes immediately readable without blocking, not a reliable TTY or EOF check.

## 3. Distinguishing System.console() and System.in

`System.console()` is for interacting with a console device. `System.in` is the standard input byte stream and can receive data from many sources.

| Execution source | `System.console()` | `System.in` |
|---|---|---|
| Standard interactive terminal | Usually present | Usually receives keyboard data |
| IDE Output console | May be `null` | May or may not be connected by the IDE |
| CI pipeline | Usually `null` | May receive a pipe, file, or EOF |
| Container run with `-it` | Likely has a console | Connected to a terminal |
| Container run with `-i` but without `-t` | Usually no console device | Can receive data via stdin |
| Input redirected from a file | No console device | Reads data from the file |

### 3.1. Reading a line from Java Console

If the application genuinely needs to ask the user directly in a terminal, you can use `Console.readLine()`:

~~~java
import java.io.Console;

public class ConfirmationReader {

    public boolean confirm() {
        Console console = System.console();

        if (console == null) {
            throw new IllegalStateException(
                    "Interactive console is unavailable. "
                    + "Pass the confirmation as a command option.");
        }

        String answer = console.readLine("Continue? [y/N] ");

        if (answer == null) {
            return false; // EOF
        }

        return "y".equalsIgnoreCase(answer.trim())
                || "yes".equalsIgnoreCase(answer.trim());
    }
}
~~~

`readLine()` returns `null` on EOF, such as when the user presses Ctrl+D on Unix or Ctrl+Z on Windows. Handle this case rather than assuming a string is always returned.

In Spring Shell, if the command already runs inside a JLine-managed REPL, prefer the shell's input mechanisms or command options. Do not create an extra `Scanner(System.in)` inside a command method if JLine is also reading the same stream, as the two readers can compete for input.

### 3.2. Reading passwords

`Console.readPassword()` reads a password without echoing characters to the terminal. The method returns `char[]`, allowing its contents to be cleared after use:

~~~java
import java.io.Console;
import java.util.Arrays;

public class PasswordReader {

    public void authenticate() {
        Console console = System.console();

        if (console == null) {
            throw new IllegalStateException(
                    "A secure interactive console is required");
        }

        char[] password = console.readPassword("Password: ");

        if (password == null) {
            throw new IllegalStateException("No password was provided");
        }

        try {
            authenticateWithService(password);
        }
        finally {
            Arrays.fill(password, '\0');
        }
    }

    private void authenticateWithService(char[] password) {
        // Call authentication service.
    }
}
~~~

Avoid converting passwords to `String` unnecessarily, because `String` contents cannot be overwritten after creation. `char[]` can be zeroed out after use, though doing so only reduces how long sensitive data lingers in memory rather than guaranteeing removal of all JVM-level copies.

In CI or automated containers, do not wait for a user to type a password. Obtain secrets from the environment's secret management mechanism, controlled environment variables, or mounted secret files with appropriate permissions. Never print secrets to logs.

### 3.3. Reading piped data via System.in

When stdin is an intentional data source, Java can read it with `BufferedReader`:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public class StdinReader {

    public String readFirstLine() throws IOException {
        BufferedReader reader = new BufferedReader(
                new InputStreamReader(
                        System.in,
                        StandardCharsets.UTF_8));

        return reader.readLine();
    }
}
~~~

Bash example:

~~~bash
printf 'inventory-api\n' | java -jar customer-cli.jar project import-from-stdin
~~~

If the command is designed to read stdin, it can receive `inventory-api` from the pipe even without a Java Console.

Notes:

- `readLine()` returns `null` when the stream reaches end-of-stream.
- Do not close `System.in` inside a command if the process still needs that stream.
- Create one shared reader if multiple lines must be read; do not create multiple independent readers on the same stream.
- Specify the data encoding, such as UTF-8.
- When running interactive Spring Shell, JLine normally already owns the terminal input stream. Only read `System.in` directly when the command is explicitly designed for batch stdin input and does not compete with a REPL.

## 4. Execution modes in Spring Shell 3.x

Spring Shell 3.x uses `ShellApplicationRunner` to receive Spring Boot's `ApplicationArguments` and choose an appropriate `ShellRunner`.

The three primary runners:

| Runner | Function | Use case |
|---|---|---|
| `InteractiveShellRunner` | Opens REPL, waits for user to enter multiple commands | Development terminal, operator terminal |
| `NonInteractiveShellRunner` | Runs command from startup arguments and exits | CI pipeline, automation, container job |
| `ScriptShellRunner` | Reads and runs a script file specified by an `@`-prefixed argument | Sequential batch commands |

In Spring Shell 3.1.x and 3.2.x, all three runners are enabled by default. From 3.3.x onward, only `NonInteractiveShellRunner` is enabled by default. Thus, an application upgraded from 3.2 to 3.3 may no longer open a prompt automatically unless the interactive runner is enabled.

Runner control properties:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true
~~~

For Spring Shell 3.3.x applications needing a REPL, you must set `spring.shell.interactive.enabled=true`. This can be configured in `application.yml`, a dedicated profile, or an environment variable:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=true
~~~

In pipelines running only automated commands, you can disable the interactive runner:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: true
~~~

Do not infer that a process has a terminal solely from the presence or absence of command arguments. Runner selection and the existence of a console/PTY are two separate pieces of information.

## 5. Choosing commands suited for interactive and non-interactive modes

Some commands only make sense when an active REPL session exists, such as a command that opens a wizard or asks the user through multiple steps. Legacy Spring Shell 3.x allows specifying `InteractionMode` on `@ShellMethod`.

~~~java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class SetupCommands {

    @ShellMethod(
            value = "Open the interactive setup wizard.",
            interactionMode = InteractionMode.INTERACTIVE)
    public String setupWizard() {
        return "Starting setup wizard";
    }

    @ShellMethod(
            value = "Run a setup using supplied values.",
            interactionMode = InteractionMode.NONINTERACTIVE)
    public String setup(
            @ShellOption("--environment") String environment,
            @ShellOption("--project") String project) {
        return "Setting up " + project + " in " + environment;
    }
}
~~~

`InteractionMode` has three values:

- `ALL`: command works in both modes.
- `INTERACTIVE`: command only makes sense in the REPL.
- `NONINTERACTIVE`: command is suited for automated single runs.

If omitted, `@ShellMethod` defaults to `InteractionMode.ALL`.

### 5.1. Reading the current mode via ShellContext

If you need to know which mode the shell is running in, you can inject `ShellContext`:

~~~java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.context.ShellContext;
import org.springframework.stereotype.Component;

@Component
public class ExecutionModeInspector {

    private final ShellContext shellContext;

    public ExecutionModeInspector(ShellContext shellContext) {
        this.shellContext = shellContext;
    }

    public boolean isInteractive() {
        return shellContext.getInteractionMode()
                == InteractionMode.INTERACTIVE;
    }
}
~~~

`getInteractionMode()` reports Spring Shell's mode. It does not prove that the JVM has `System.console()` or that the terminal has a PTY. If a command requires genuine interactivity, it must still handle the absence of a console or premature end of input.

### 5.2. Distinguishing interaction mode from PTY

A PTY (pseudo-terminal) emulates a terminal device for a process. It provides terminal characteristics such as echo control, key handling, and line-oriented interaction.

In Spring Shell 3.1.x, `ShellContext` provides `getInteractionMode()` and has no `hasPty()` method. The 3.4.x API docs add `hasPty()` to indicate whether the shell has a suitable PTY terminal. Do not call `hasPty()` in applications compiled against the 3.1.x API.

Note: information about `hasPty()` here is based on the 3.4-SNAPSHOT branch API; verify the Javadoc for your exact 3.4.x release before relying on this method.

Even when a PTY is present, commands must still validate input and handle EOF. Conversely, a process without a PTY can still read stdin from a pipe or file.

## 6. Running the application in an IDE

IDEs typically offer two distinct ways of running an application:

- Run/Debug console: the IDE captures output and may provide its own input box.
- Integrated terminal: the IDE opens a real OS shell, such as PowerShell, Bash, or zsh.

The Run/Debug console is not always a TTY. Therefore, an application may print logs while `System.console()` remains `null`.

### 6.1. When an interactive REPL is needed

If you want to work with Spring Shell like a terminal:

1. Enable `spring.shell.interactive.enabled=true` if your version or project configuration disables the runner.
2. Check whether the IDE offers terminal emulation or terminal integration options in its Run/Debug configuration.
3. If JLine does not behave properly in the Run console, run the JAR from the IDE's Integrated Terminal.
4. Check `System.console()` if Java code directly uses the Java Console API.
5. Do not treat visible log output as proof that the process can read interactive input.

Example running in the integrated terminal:

~~~bash
java -jar customer-cli.jar
~~~

The Spring Shell prompt appears and the user can enter commands:

~~~text
shell:> help
shell:> project list
shell:> exit
~~~

### 6.2. When you only want to run a single command in the IDE

You can configure Program arguments in the Run/Debug configuration:

~~~text
project show --id 1042
~~~

Spring Shell processes the command via the non-interactive runner and the process exits after execution. This is easy to repeat in the debugger and works well for integration tests or smoke tests.

Do not call `System.console().readLine()` inside a command to collect data that can be declared as a `@ShellOption` or argument. Doing so allows the same command to run cleanly in IDEs, terminals, and pipelines.

## 7. Running in a CI pipeline

CI pipelines typically run in processes without a human operator present. Standard input may be closed, connected to a pipe, or unavailable. Therefore, commands must not wait indefinitely for input.

### 7.1. Passing data via command arguments

Example:

~~~bash
java -jar customer-cli.jar deploy \
  --environment staging \
  --project inventory-api
~~~

The command receives data via parameters:

~~~java
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class DeploymentCommands {

    @ShellMethod("Deploy a project.")
    public String deploy(
            @ShellOption("--environment") String environment,
            @ShellOption("--project") String project) {

        return "Deploying " + project + " to " + environment;
    }
}
~~~

Values are available immediately at startup. No prompt needs to be opened to ask again.

### 7.2. Passing configuration via environment

Pipelines can supply values from environment variables:

~~~bash
export DEPLOY_ENV=staging
export PROJECT_NAME=inventory-api

java -jar customer-cli.jar deploy \
  --environment "$DEPLOY_ENV" \
  --project "$PROJECT_NAME"
~~~

Do not place secrets on the command line if the OS or CI tool might record process arguments. For sensitive data, prefer a secret store and the CI runner's proper injection mechanism.

### 7.3. Avoid waiting for interactive confirmation

Do not write commands like this for pipelines:

~~~java
Console console = System.console();
String answer = console.readLine("Continue? [y/N] ");
~~~

In CI, `console` may be `null`, or the process may hang indefinitely waiting for a user response. Instead, provide an explicit option:

~~~text
deploy --environment production --confirm true
~~~

The command should verify `--confirm` and business preconditions before performing critical operations. Never automatically treat EOF or missing input as affirmative confirmation.

### 7.4. Using script files

Spring Shell 3.x has `ScriptShellRunner`, which accepts an `@`-prefixed argument and runs the commands inside the file:

~~~bash
java -jar customer-cli.jar @deploy-steps.txt
~~~

Example `deploy-steps.txt`:

~~~text
project select --name inventory-api
environment select --name staging
deploy --confirm true
~~~

In addition, when already in the REPL, you can use the built-in `script` command to read a command file:

~~~text
shell:> script --file deploy-steps.txt
~~~

Script files are suitable when running multiple commands in sequence. Each line should be a reproducible command requiring no keyboard interaction.

## 8. Running in a container

Containers do not automatically have an interactive console. Whether terminal input works depends on how the container is launched and how stdin/TTY are wired to the process.

Docker distinguishes two options:

| Option | Meaning |
|---|---|
| `-i` / `--interactive` | Keeps stdin open so data can be sent into the container |
| `-t` / `--tty` | Allocates a pseudo-terminal for the container |

### 8.1. Running a container for an interactive user

Use `-it` to keep stdin open and allocate a PTY:

~~~bash
docker run --rm -it customer-cli:latest
~~~

The application can open a REPL and read input directly from the terminal:

~~~text
shell:> help
shell:> project list
~~~

If a container runs a command requiring password input without a TTY, masking typed characters may not work as expected. For interactive tasks, allocate a PTY and verify the Java Console API in practice.

### 8.2. Running a container in a pipeline

For automated jobs, `-t` is unnecessary:

~~~bash
docker run --rm customer-cli:latest \
  deploy --environment production \
  --project inventory-api
~~~

If the command is designed to read piped data from stdin, you can use `-i`:

~~~bash
cat projects.txt | docker run --rm -i customer-cli:latest \
  project import-from-stdin
~~~

`-i` keeps stdin open without allocating a PTY. As a result, data can be read from a pipe even though the Java Console API is unavailable. Do not add `-t` in a pipeline solely to make `System.console()` non-null, because a fake TTY can corrupt redirected output or signal handling.

### 8.3. When using Kubernetes or other container platforms

Other container platforms likewise distinguish stdin and TTY. When a manual session is needed, configure the equivalent of keeping stdin open and allocating a TTY. When running a Job or pipeline, pass command arguments, environment variables, and volumes containing input files.

Do not assume a running pod has a terminal just because you can view its logs. Logs are process output; they do not indicate that the process has an interactive input device.

## 9. Avoiding conflicts when reading System.in in Spring Shell

Spring Shell with JLine needs to read command lines, handle keystrokes, history, and completion. If a command method creates another reader on the same `System.in`, both components can end up consuming the same data.

Example to avoid in commands running inside the REPL:

~~~java
@ShellMethod("Import data.")
public void importData() {
    Scanner scanner = new Scanner(System.in);
    String value = scanner.nextLine();
    // ...
}
~~~

JLine may have already buffered incoming data. The second reader is unaware of JLine's buffer state and can receive incomplete data or hang.

Prefer one of the following approaches:

- Declare inputs as `@ShellOption` or arguments so Spring Shell handles parsing and binding.
- Use files or resources as the data source for batch commands.
- If a secondary prompt is needed inside the REPL, use Spring Shell's terminal/JLine mechanisms or interactive components instead of opening a new reader.
- If a command is explicitly designed to process stdin in non-interactive mode, ensure no REPL is simultaneously reading the same stream.

## 10. Separating output, logs, and errors

In pipelines, stdout is often used as the primary output and may be piped to another command. If startup logs or debug logs mix with data output, downstream scripts may parse invalid data.

Spring Boot logs to the console by default. Spring Shell 3.1.x documentation recommends disabling console logging or redirecting logs to a file to avoid mixing them with command output.

Example configuration:

~~~yaml
logging:
  file:
    name: customer-cli.log
~~~

Or to silence console logging:

~~~yaml
logging:
  pattern:
    console:
~~~

Recommended conventions:

- stdout: command results intended for scripts or users.
- stderr: error messages and diagnostics.
- log file: application logs, debug info, and operational telemetry.
- Never print secrets or sensitive data to any stream.

If a command returns JSON or CSV, keep stdout strictly in that format. Spring Boot startup banners or log lines must not appear interleaved with data lines.

## 11. Closing the application after a non-interactive command

A command running in CI usually needs the process to exit upon completion. Spring Boot normally closes the `ApplicationContext` after all `ApplicationRunner` beans finish if no non-daemon threads keep the JVM alive.

If the application has schedulers, workers, or background threads preventing process exit, Spring Shell 3.1.x provides the property:

~~~yaml
spring:
  shell:
    context:
      close: true
~~~

This property registers a listener requesting the context to close after shell execution logic finishes. Do not enable it indiscriminately for applications that must continue running background tasks; use it only when the shell command is a job meant to terminate with the process.

Pipelines should also check the process exit code instead of merely checking output for the word "success". Exit codes are the signal that OS shells and CI runners rely on to decide the next step.

## 12. Execution runner differences across Spring Shell versions

Runner configuration varies by version:

| Version | Default runners | Notes |
|---|---|---|
| 3.1.x–3.2.x | `InteractiveShellRunner`, `NonInteractiveShellRunner`, `ScriptShellRunner` all enabled | Check `ApplicationArguments` and runner precedence to see which runner executes |
| 3.3.x and later in 3.x | Only `NonInteractiveShellRunner` enabled by default | Set `spring.shell.interactive.enabled=true` if a REPL is wanted |
| 4.x | Runner model chosen at startup | Individual commands are no longer marked with `InteractionMode`; disable interactive to run commands from process arguments |

Spring Shell 4.x also changes interactive runner names: `SystemShellRunner` uses the Java Console API, while `JLineShellRunner` uses JLine when the corresponding dependency is present. `NonInteractiveShellRunner` handles scripts and automation. When upgrading from 3.x to 4.x, consult the migration guide and recheck terminal configuration.

Do not apply Spring Shell 3.1.x defaults to 3.3.x or 4.x. Document the exact Spring Shell version in deployment docs and test runners on the packaged version.

## 13. Testing interactive and non-interactive modes

Spring Shell 3.1.x provides `spring-shell-test` and `ShellTestClient` to test both session types.

Interactive tests should verify:

- The shell opens a REPL.
- The prompt appears.
- Users can submit commands and receive output.
- Multi-step input works properly.
- Commands not requiring a console still work when run in another mode.

Non-interactive tests should verify:

- The command is received from application arguments.
- Output matches the expected format.
- The command finishes without waiting for keyboard input.
- Errors return appropriate exit codes.
- EOF or empty stdin is handled cleanly.
- Scripts execute in the proper order.

Example interactive test from the Spring Shell 3.1.x docs:

~~~java
@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class InteractiveShellTests {

    @Autowired
    ShellTestClient client;

    @Test
    void opensInteractiveSession() {
        InteractiveShellSession session = client
                .interactive()
                .run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("shell"));
    }
}
~~~

`ShellTestClient` also provides non-interactive sessions to send command arguments and inspect screen/output. Use the exact API of your installed version because method names and test support can change across releases.

Beyond tests in the terminal emulator, run real smoke tests in each target environment: Run/Debug console, integrated terminal, CI job, and container. Unit tests cannot verify whether the runner receives a TTY or stdin from the OS.

## 14. Environment verification matrix

| Environment | Console API | stdin | Configuration/checks required |
|---|---|---|---|
| Local terminal | Usually present | Keyboard | Run interactive runner, verify JLine |
| IDE Run console | May be `null` | Depends on IDE | Check terminal emulation; do not rely on `System.console()` |
| IDE integrated terminal | Likely present | Keyboard | Run the application from the integrated terminal |
| CI pipeline | Usually `null` | Pipe, file, or EOF | Run non-interactive; pass args/env/files |
| Docker `-it` | Likely present | Terminal | Use for manual interactive operations |
| Docker `-i` | Usually `null` | Keeps stdin open | Use for piping batch data |
| Docker without `-i`/`-t` | Usually `null` | May be EOF | Use command arguments and files |
| Script runner | Console not required | Script file | Check script, command order, and exit status |

When verifying, record:

1. Spring Shell and Spring Boot versions.
2. How the process is launched.
3. Which runner is enabled.
4. Whether `System.console()` is `null`.
5. Whether stdin comes from a keyboard, pipe, file, or EOF.
6. Whether a PTY/TTY is present.
7. Whether the command uses interactive prompts.
8. Whether output and exit code match expectations.

## 15. Diagnostic workflow when the application cannot read input

When the application shows a prompt but fails to accept input, or works in an IDE yet hangs in CI, check in order:

### Step 1: Identify the expected input source

- If it is a Spring Shell prompt, check the interactive runner and terminal/JLine.
- If it is piped data, check whether stdin is connected to the process.
- If it is command arguments, check how arguments are passed by the IDE or CI.
- If it is a script file, check `ScriptShellRunner` or the `script` command.

### Step 2: Check the Java Console API

Log the result of `System.console()`. If it is `null`, do not call `readLine()` or `readPassword()` on the console.

### Step 3: Check stdin and EOF

If using stdin, send a sample line of input. Handle the case where `readLine()` returns `null` and do not wait for more data once the pipe ends.

### Step 4: Check Spring Shell runners

Inspect `spring.shell.interactive.enabled`, `spring.shell.noninteractive.enabled`, and `spring.shell.script.enabled`. Verify version-specific defaults: 3.1–3.2 differs from 3.3+.

### Step 5: Check the environment's TTY/PTY

For Docker, confirm `-i` and `-t` are enabled appropriately for the goal. For CI, verify whether the job allocates a pseudo-terminal; if not, design the job without prompts.

### Step 6: Remove competing readers

Search command methods for places creating `Scanner(System.in)`, `BufferedReader(System.in)`, or calling `System.console()`. If JLine owns input, convert inputs to options or use the shell's interactive API.

### Step 7: Check output and process termination

Ensure logs are not mixed into stdout, commands return a clear exit status, and the application context is not kept alive unintentionally by background threads.

## 16. Common issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| `System.console()` is `null` in IDE | IDE captures output or does not attach a console device | Use the integrated terminal or avoid relying on the Java Console API |
| Command throws `NullPointerException` reading console | Calling `readLine()` when console is `null` | Check `console != null` before reading |
| Pipeline hangs | Command is waiting for interactive input | Pass arguments, environment variables, or files |
| `System.in` works in container yet console is `null` | Stdin is open without a PTY | Use stdin for batch input; do not call the Console API |
| Spring Shell does not open prompt after upgrade | Spring Shell 3.3 enables only the non-interactive runner by default | Set `spring.shell.interactive.enabled=true` |
| Keystrokes in REPL do not respond | JLine lacks a suitable terminal or another reader is consuming stdin | Inspect terminal setup and remove competing readers |
| Password echoes in logs | Read via `readLine()` or stdin without TTY echo control | Use secure terminal prompt or secret injection |
| JSON output contains log lines | Spring Boot logging writes to console | Redirect logs to a file/stderr and keep stdout clean |
| Container ignores keyboard input | Stdin not kept open | Use `-i`; add `-t` if an interactive terminal is needed |
| Command completes yet JVM does not exit | Background threads remain alive | Inspect thread lifecycle and consider `spring.shell.context.close` |

## 17. Hands-on exercise: running the same command in three environments

Create a `project import` command accepting a `--file` option and a `project import-from-stdin` command reading data from stdin in batch mode.

Requirements:

1. Run the application in a local terminal and verify the REPL works.
2. Run from the IDE Run console, noting that `System.console()` may differ from the local terminal.
3. Run from the IDE integrated terminal and compare results.
4. Run `project import --file projects.csv` using the non-interactive runner.
5. Pipe a line of data into `project import-from-stdin`.
6. Run the command in Docker with `-it`.
7. Run the command in Docker with `-i` but without `-t`.
8. Run the same command in a CI job without a TTY.
9. Verify that no command waits indefinitely for input in the pipeline.
10. Compare stdout, stderr, logs, and exit code.

Example:

~~~bash
java -jar customer-cli.jar project import --file projects.csv

printf 'inventory-api\n' \
  | java -jar customer-cli.jar project import-from-stdin

docker run --rm -it customer-cli:latest

docker run --rm customer-cli:latest \
  project import --file /workspace/projects.csv
~~~

Record the environment, runner, console availability, stdin source, and results. The goal is to make the command operate reliably both when a human enters input directly and when run automatically.

## 18. Pre-deployment checklist

- [ ] Distinguished Java Console API, standard input, and Spring Shell execution mode.
- [ ] Did not assume `System.console()` is always present.
- [ ] Handled the case where `System.console()` returns `null`.
- [ ] Handled EOF when reading console or stdin.
- [ ] Avoided creating readers competing with JLine in the REPL.
- [ ] Identified the right runner: interactive, non-interactive, or script.
- [ ] Checked runner defaults for the exact Spring Shell version.
- [ ] Passed data via arguments, environment variables, or files in CI.
- [ ] Configured Docker `-i` and `-t` according to actual needs.
- [ ] Avoided requiring password entry or manual confirmation in pipelines.
- [ ] Separated stdout, stderr, and logs.
- [ ] Verified exit codes and when ApplicationContext closes.
- [ ] Tested interactive and non-interactive modes with test support.
- [ ] Smoke-tested in the target IDE, CI, and container.

## 19. Conclusion

Console readability depends on how the JVM and process are launched. `System.console()` is only available when the JVM is attached to a console device; `System.in` can still receive data from pipes or files even when the Java Console API is absent. Spring Shell has its own execution modes controlled by `ShellRunner` implementations and version-specific configuration.

In an IDE, verify terminal integration and runner configuration. In pipelines, pass input via command arguments, environment variables, or files and avoid waiting on user prompts. In containers, use `-it` for interactive sessions, `-i` for piped stdin, and omit TTY allocation for batch jobs. When Spring Shell uses JLine, let the shell manage REPL input rather than creating additional readers on `System.in`.

Designing commands with explicit data inputs, handling EOF, separating logs from output, and testing each execution mode will keep the same application running reliably across development, automation, and deployment environments.

## References

- [Spring Shell 3.1.6 Reference: Execution and Shell Runners](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1.6 Reference: Testing](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1 API: `ShellRunner`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/ShellRunner.html)
- [Spring Shell 3.1 API: `ShellContext`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/context/ShellContext.html)
- [Spring Shell 3.1 API: `InteractionMode`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/context/InteractionMode.html)
- [Spring Shell 3.1 API: `ScriptShellRunner`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/jline/ScriptShellRunner.html)
- [Spring Shell 3.3 Reference: Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html)
- [Spring Shell 3.4-SNAPSHOT API: `ShellContext` and PTY detection](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/context/ShellContext.html)
- [Spring Shell v4 Migration Guide: Shell interactivity](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Java 17 API: `java.io.Console`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Console.html)
- [Java 17 API: `System.in`, `System.out`, and `System.err`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html)
- [Docker Docs: `docker run`, stdin and TTY options](https://docs.docker.com/reference/cli/docker/container/run/)
