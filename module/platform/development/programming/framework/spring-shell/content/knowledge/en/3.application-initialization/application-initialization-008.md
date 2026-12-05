# Running from an IDE Compared to Running in a Real Terminal

A Spring Shell application can be launched from an IDE during development or run as a standalone Java process from a terminal. Both approaches can use the same source code and the same Spring Application Context, yet the runtime environments differ in many ways: classpath, working directory, environment variables, arguments, I/O streams, and terminal capabilities. Consequently, a command that works inside an IDE's Run window is not guaranteed to behave identically when users run the JAR on their machines.

The goal of this lesson is to understand those differences, establish two reproducible ways to run the application, and verify the application using the exact artifact that will be distributed. This is an essential step when building a CLI with Spring Shell: the application must serve both developers debugging code and users running commands in terminals and scripts.

## 1. Two Ways to Run Using the Same Entry Point

A Spring Shell application is typically started like a Spring Boot application. The main class may look like:

```java
@SpringBootApplication
public class TaskCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(TaskCliApplication.class, args);
    }
}
```

Spring Boot creates the application context, loads configuration, and initializes beans. Spring Shell discovers command classes—such as classes annotated with `@ShellComponent`—and registers `@ShellMethod` methods for users to invoke.

When running from an IDE, the IDE invokes the `main` method using a Run/Debug configuration. The IDE typically prepares the classpath from the project's modules and dependencies, then displays output streams in its built-in console window.

When running from a terminal, users or scripts start the application via Maven/Gradle during development, or run the executable JAR after packaging. For example, with Maven Wrapper:

```bash
# Run the application from the project during development
./mvnw spring-boot:run

# Package the application
./mvnw clean package

# Run the executable JAR after packaging
java -jar target/task-cli-0.0.1-SNAPSHOT.jar
```

On Windows PowerShell, Maven Wrapper is typically invoked with `.\mvnw.cmd`:

```powershell
.\mvnw.cmd spring-boot:run
.\mvnw.cmd clean package
java -jar target\task-cli-0.0.1-SNAPSHOT.jar
```

The JAR name depends on `artifactId`, `version`, and the project's build configuration. Use the actual artifact name generated in `target` or `build/libs`. Running `java -jar` only works when the project is configured to package as an executable Spring Boot JAR.

The key point is that both execution methods should initialize the same application and the same set of commands. The difference lies in the process environment and how the user interacts with it. If the IDE runs with a different profile, arguments, or classpath, the results are no longer a fair comparison.

## 2. Run/Debug Configuration in an IDE

Create a dedicated run configuration for the CLI application. Depending on the IDE, field names may vary, yet you generally need to specify the following settings:

| Setting | Meaning | Example |
| --- | --- | --- |
| Main class | Class containing `main` | `com.example.taskcli.TaskCliApplication` |
| Use classpath of module | Module providing classes and dependencies | `task-cli` |
| Working directory | Current working directory of the process | Project root directory |
| Program arguments | Arguments passed to the application | `--spring.profiles.active=dev` or command arguments per configured run mode |
| VM options | Arguments for the JVM | `-Dfile.encoding=UTF-8`, `-Xmx512m` |
| Environment variables | Environment variables | `SPRING_PROFILES_ACTIVE=dev` |

Distinguish **Program arguments** from **VM options**. Program arguments are passed to `main(String[] args)` and can be processed by Spring Boot or Spring Shell. VM options are read by the JVM before the application starts, such as `-Duser.timezone=UTC`. Putting a JVM property into Program arguments by mistake, or vice versa, can keep the setting from taking effect as intended.

The working directory affects all relative paths. For example, if the application reads `config/task-cli.yml`, that path is resolved relative to the process's working directory, not necessarily relative to the Java source file or JAR location. Set the working directory explicitly in the IDE and document this convention in the run guide.

When debugging, set breakpoints in commands and services, execute the command under test, and inspect arguments, return values, and exceptions. You can use the IDE console to enter commands, keeping in mind that the Run/Debug window does not always provide the full behavior of an interactive terminal.

## 3. Environment Configuration When Running from a Terminal

A terminal launches a process with an environment inherited from the current shell. Values that may differ from the IDE include environment variables, working directory, PATH, selected Java installation, locale, timezone, and file permissions.

For example, setting a Spring profile before running the application.

On macOS/Linux:

```bash
SPRING_PROFILES_ACTIVE=dev java -jar target/task-cli.jar
```

On Windows PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "dev"
java -jar target\task-cli.jar
```

You can pass system properties directly to the JVM. JVM options must be placed before `-jar`:

```bash
java -Dfile.encoding=UTF-8 -Duser.timezone=UTC -jar target/task-cli.jar
```

Spring Boot application configuration arguments, such as `--spring.profiles.active=dev`, are application arguments and are placed after the JAR name:

```bash
java -jar target/task-cli.jar --spring.profiles.active=dev
```

Spring Shell can also accept arguments to execute commands non-interactively. How Spring Boot configuration arguments are separated from Spring Shell command names and options, along with the properties that enable/disable interactive or non-interactive mode, depends on the Spring Shell version. Follow the exact syntax specified in the documentation for your project's version and test it with an actual JAR process. Do not copy command-line configuration verbatim from another version without verifying it.

Do not store passwords, access tokens, or private keys in Run/Debug configurations committed to the repository or in terminal history. Use your environment's secret provisioning mechanism, securely managed environment variables, or an appropriate secret store. Sample configuration files should contain only dummy values and required variable names.

## 4. Working Directory, Classpath, and Resources

A common reason an application works in an IDE yet fails from a terminal is that the two environments look for resources in different places.

**The classpath in an IDE** usually includes compiled class directories, resources in `src/main/resources`, and module dependencies. When running a JAR, Spring Boot packages classes and resources into its own archive structure. Do not read packaged configuration files by assuming every classpath resource is a physical `File`. For read-only resources, use `ClassPathResource` or Spring's resource abstraction; for files users need to edit, use an explicitly configured path outside the JAR.

Example of reading a classpath resource through Spring:

```java
@Component
public class BannerLoader {

    private final Resource banner;

    public BannerLoader(ResourceLoader resourceLoader) {
        this.banner = resourceLoader.getResource("classpath:banner.txt");
    }

    public String load() throws IOException {
        try (InputStream input = banner.getInputStream()) {
            return new String(input.readAllBytes(), StandardCharsets.UTF_8);
        }
    }
}
```

For user-supplied files, allow passing a path or configuring a data directory. Normalize and validate paths before reading/writing, handle missing files gracefully, and report required access permissions.

For a fair comparison, run the IDE with a working directory matching the directory users will use when launching from a terminal, or make the application independent of any specific working directory. Test at least these scenarios: running from the project root directory, running from a different directory, and running the JAR using an absolute path.

## 5. How an IDE Console Differs from a Real Terminal

An IDE console window mainly displays output and forwards input to the process. A real terminal also provides a terminal device (TTY or pseudo-terminal) with capabilities such as cursor control, keystroke handling, window resizing, ANSI colors, input modes, and operating system signals.

| Aspect | IDE Console | Real Terminal |
| --- | --- | --- |
| Command input | Allows typing text via the Run window | Supports line editing, shortcuts, and terminal/shell history |
| Tab completion | May not forward Tab or control keys properly | Can use Spring Shell/JLine completion when the terminal is properly recognized |
| Colors and cursor control | Depends on how the IDE emulates a console | Supported according to the terminal emulator and color configuration |
| Screen size | May not reflect real terminal width | Provides column count, row count, and resize events |
| Input/output | IDE captures and displays streams | Can connect to a TTY, pipes, or redirect to files |
| Process interruption | IDE Stop button | Ctrl+C or OS process management mechanisms |

Spring Shell relies on terminal infrastructure in which JLine handles many interactive features. When the terminal is recognized as a TTY, users get a better experience with command input, completion, colors, and line control. If input or output is redirected, or if the IDE only provides a basic console, some interactive features may be limited or disabled.

Do not rely on `System.console() != null` alone to conclude whether the whole application can run interactively. IDEs, terminal emulators, and pipes expose consoles differently; verify the actual behavior of Spring Shell/JLine in the target environment. For commands intended for scripts, design them to accept all required parameters without waiting for keypresses.

## 6. Standard Input, Output, Error, and Exit Codes

A command-line process communicates through three standard streams:

- **stdin:** input data, which may come from a keyboard or be piped from another process.
- **stdout:** primary command output, which may display on the terminal or be forwarded to another program.
- **stderr:** error and diagnostic messages.

In an IDE's Run window, these streams are often combined into one console pane for convenience. In a terminal, users can separate or redirect them:

```bash
java -jar target/task-cli.jar > task-output.txt 2> task-error.txt
```

If a command outputs JSON or CSV for a pipeline, do not write banners, prompts, logs, or debug messages to stdout because they corrupt the output data. Route diagnostics to a logger/stderr using appropriate configuration. When the shell is in interactive mode, user-facing messages can be displayed; script mode requires output with a stable contract.

The exit code signals to a shell or script whether the process completed successfully or failed. Typically `0` indicates success and a non-zero value indicates an error. Check the exit code immediately after the process terminates.

In PowerShell:

```powershell
java -jar target\task-cli.jar
$LASTEXITCODE
```

In Bash:

```bash
java -jar target/task-cli.jar
echo $?
```

An IDE may show the process exit code in the Run window, yet it does not always reflect how an external script will receive stdout, stderr, and the exit code. Therefore, verify the process from a real terminal before releasing.

## 7. Encoding, Locale, and Operating System Differences

CLIs often display Vietnamese text, read files, and handle path names. Results can differ between an IDE and a terminal due to encoding, fonts, locale, timezone, or how shells handle quotes.

Principles to follow:

- Read and write text files with UTF-8 explicitly specified in the API, such as `StandardCharsets.UTF_8`.
- Check that the terminal font supports Vietnamese characters and check the terminal encoding configuration.
- Do not assume the path separator is always `/`; use Java's `Path` and `Paths`.
- Set an explicit timezone when data or reports depend on time; avoid relying on the developer machine's implicit timezone.
- Quote strings containing spaces according to the active shell's syntax. Bash, PowerShell, and Command Prompt have different quoting rules.
- Test read/write permissions, paths with spaces, Unicode filenames, and case sensitivity differences across filesystems.

Example of building a path in an OS-independent way:

```java
Path output = Paths.get("data", "exports", "tasks.csv");
Files.createDirectories(output.getParent());
Files.writeString(output, csvContent, StandardCharsets.UTF_8);
```

This example still uses a path relative to the current working directory. If the application needs a stable data directory, obtain that directory from configuration and display the resolved path when errors occur.

## 8. Choosing the Right Execution Method for Each Stage

| Task | Run from IDE | Run from Terminal/JAR |
| --- | --- | --- |
| Setting breakpoints, inspecting variables and call stacks | Yes | Less convenient |
| Quickly testing a command while editing code | Yes | Can use Maven/Gradle |
| Testing Tab completion, colors, and TTY | Preliminary check only | Yes |
| Testing environment variables and working directory like a user's machine | Can configure to simulate | Yes |
| Testing the executable JAR | Cannot be substituted | Yes |
| Testing redirects, pipes, and exit codes in scripts | Limited | Yes |
| Verifying the distribution package | No | Yes |

During development, an IDE shortens the edit-and-debug loop. Before release, a real terminal verifies how the application behaves as a standalone process. The two approaches complement each other: the IDE is great for finding root causes of bugs, while running the JAR in a user-like environment verifies release readiness.

## 9. Verification Workflow from IDE to JAR

Follow this workflow whenever you change startup logic, configuration, or input/output handling:

1. **Run from IDE:** use the exact main class, profile, environment variables, and working directory recorded in the Run configuration. Invoke `help`, a data-reading command, and a command with parameters.
2. **Run from Maven/Gradle:** launch the application from the project terminal to catch differences between the IDE and the build tool.
3. **Package:** run `clean package` or the equivalent build task, confirm the build succeeds, and note the exact artifact path.
4. **Run JAR:** open a new terminal, navigate to the expected directory, run the JAR, and test core commands.
5. **Test different environments:** run from a different working directory, set the profile via an environment variable, and test an external configuration file.
6. **Test terminal and scripts:** verify completion, Unicode, stdout/stderr redirection, non-interactive input, and exit codes.
7. **Document how to run:** update the README with the Java version, launch commands, environment variables, data directories, example commands, and how to interpret errors.

A checklist table you can use to record results:

| Item | IDE | Terminal/JAR |
| --- | --- | --- |
| Application starts and exits cleanly | ☐ | ☐ |
| Commands appear in `help` | ☐ | ☐ |
| Required options and default values are correct | ☐ | ☐ |
| Profile and configuration load properly | ☐ | ☐ |
| Resources are read/written at the right locations | ☐ | ☐ |
| Vietnamese text displays properly | ☐ | ☐ |
| Errors go to the proper diagnostic stream | ☐ | ☐ |
| Exit code reflects success/failure | ☐ | ☐ |
| Non-interactive run does not wait for keyboard input | ☐ | ☐ |

Not every feature needs to be verified using the same mechanism. For instance, breakpoint debugging only requires the IDE, while redirection and exit codes must be verified from a terminal process.

## 10. Common Issues and How to Find Root Causes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Runs in IDE but JAR reports missing class | Dependency not packaged or wrong artifact run | Inspect the executable JAR and Spring Boot Maven/Gradle plugin config |
| Configuration file not found | Working directory or relative paths differ | Print working directory, check absolute paths and file location |
| Active profile differs between environments | IDE has separate environment variables/VM options | Check `SPRING_PROFILES_ACTIVE`, application arguments, and system properties |
| Tab completion does not work in IDE | Console does not forward Tab or lacks a full TTY | Test in a real terminal emulator and check terminal recognition |
| Vietnamese characters are garbled | Incompatible encoding or font | Check UTF-8 on read/write and terminal configuration |
| Command hangs waiting for input in script | Command or run mode is waiting on a prompt | Supply all required options, check interactive mode and stdin |
| Script receives corrupted JSON | Banner, logs, or prompt mixed into stdout | Separate data output from stderr/logs |
| IDE reports success but script treats as failure | Process exit code is not mapped as expected | Run JAR directly and check `$LASTEXITCODE` or `$?` |

When investigating, record the exact launch command, Java version, profile, working directory, and relevant environment variables. Do not include secrets in logs or bug reports. Comparing the two environments factor by factor narrows down the root cause faster.

## 11. Hands-On Exercise

Create a Spring Shell CLI with `task-list` and `task-add` commands, then verify the application using both execution methods.

1. Configure Run/Debug in the IDE with the main class, working directory, and `dev` profile.
2. Run the application from the IDE, run `help`, add a task, and list the data.
3. Package the executable JAR with Maven or Gradle.
4. Open a terminal in the project directory and run the JAR with the same profile. Verify configuration loading and command behavior.
5. Run the JAR again from a different directory. If the application reads/writes files, confirm paths resolve according to the design.
6. Redirect output to a file and inspect its contents, while also checking the process exit code.
7. Try an invalid input and confirm the error is reported clearly and the process returns a failure code per project convention.
8. Document the launch commands and required environment variables in the README so someone else can reproduce the run.

After this exercise, you should be able to explain why an IDE console can differ from a TTY, how Program arguments differ from VM options, how the working directory affects execution, and why you must test the packaged artifact before distribution.

## 12. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Running from IDE | Clear and reproducible Run/Debug configuration |
| Running from terminal | Able to start the application from Maven/Gradle and the executable JAR |
| Configuration | Correctly distinguishes application arguments, VM options, and environment variables |
| Resources | No implicit dependence on IDE working directory or classpath |
| Interactivity | Understands IDE console limits and verifies in a real terminal |
| Automation | stdout, stderr, stdin, and exit codes behave predictably |
| Distribution | README is sufficient for others to run the artifact in a clean environment |

Once these criteria are met, you can use the IDE for development and debugging while remaining confident that the Spring Shell application will behave reliably when launched as a standalone command-line tool.
