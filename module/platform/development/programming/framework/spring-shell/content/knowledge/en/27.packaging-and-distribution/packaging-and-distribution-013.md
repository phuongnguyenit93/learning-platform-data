# Re-Testing Syntax, I/O, and Exit Codes on the Actual Distribution Package

A Spring Shell application may run smoothly inside an IDE yet fail once packaged: missing runtime dependencies, picking the plain JAR instead of the executable JAR, configuration that exists only on a developer's machine, commands failing to receive arguments with spaces, garbled Vietnamese output, or processes returning the wrong exit code.

Therefore, the final testing step must run **the exact artifact to be released** inside a dedicated distribution directory. This verification confirms that users can launch the application using the documented commands, pass valid syntax, supply input, read output, and receive the right exit codes.

The scope of this article covers Spring Shell 4, Spring Boot 4, and executable JARs. Similar principles apply to executable WARs, container images, or native executables, though each artifact type requires its own launch and verification steps.

## 1. Source Code Tests and Distribution Package Tests Answer Different Questions

Unit tests and Spring Shell tests inside an application context verify that command logic, parsers, validators, or services behave properly within a test environment. They do not prove that the release package contains the right classes, dependencies, resources, and configuration.

| Test Type | What It Verifies | What It Does Not Verify |
|---|---|---|
| Unit test | Service logic, parser helpers, validators | JAR structure and runtime classpath |
| Spring Shell test | Command registration, syntax, output, and interaction in a test context | Whether users can run the released artifact |
| Build/package test | Plugin produces an executable archive | Whether actual commands work properly when executed |
| Artifact acceptance test | JAR launches from a distribution folder, accepts input, and returns output/exit codes | Client environments unless tested on target OSes |
| Post-install smoke test | Installed file layout and wrappers work | All edge cases and sustained load |

Do not rely on IDE runs or the Gradle test runtime to conclude an artifact is release-ready. Acceptance tests must launch the executable JAR in a fresh Java process, using only the files and configuration bundled in the distribution package.

## 2. Building the Right Executable JAR

Spring Boot packages the application along with runtime dependencies into an executable JAR to run via **java -jar**. With Gradle, the **bootJar** task produces the executable archive. With Maven, **spring-boot-maven-plugin** executes the **repackage** goal on the JAR created during the package phase.

### 2.1. Gradle

Run:

~~~bash
./gradlew clean bootJar
~~~

On Windows:

~~~bat
gradlew.bat clean bootJar
~~~

The **bootJar** task creates the executable JAR. The **assemble** task depends on **bootJar**, so **build** also produces the executable archive. However, a project can often generate both a plain JAR and an executable JAR simultaneously; select the file with the Spring Boot layout for distribution.

### 2.2. Maven

Run:

~~~bash
mvn clean package
~~~

If the project uses **spring-boot-starter-parent**, the **repackage** goal is preconfigured when the Spring Boot Maven plugin is declared. If not using this parent, configure an execution for the **repackage** goal on the plugin.

Do not run **spring-boot:repackage** alone on an empty directory. This goal processes an archive already created during the package phase; when invoking from the command line, run the full package phase.

### 2.3. Selecting the Released Artifact

Typical output paths:

| Build Tool | Executable JAR | Plain JAR |
|---|---|---|
| Gradle | build/libs/task-cli-1.0.0.jar | build/libs/task-cli-1.0.0-plain.jar |
| Maven | target/task-cli-1.0.0.jar | target/task-cli-1.0.0.jar.original |

Actual filenames depend on group, artifact, version, and classifier settings. Never write release scripts around guessed filenames; pick the exact build output and inspect the archive contents.

## 3. Checking Archive Structure Before Running

A Spring Boot executable JAR contains a dedicated launcher in its manifest. The manifest typically defines two entries:

- **Main-Class:** Spring Boot's bootstrap launcher.
- **Start-Class:** the application class containing the main method.

Application classes and resources reside in **BOOT-INF/classes/**, while runtime dependencies reside in **BOOT-INF/lib/**. This structure is essential for the launcher to load nested JARs.

List contents:

~~~bash
jar tf build/libs/task-cli-1.0.0.jar
~~~

Quickly inspect key regions:

~~~bash
jar tf build/libs/task-cli-1.0.0.jar | grep -E '^(META-INF/MANIFEST.MF|BOOT-INF/classes/|BOOT-INF/lib/)'
~~~

In PowerShell:

~~~powershell
jar tf build/libs/task-cli-1.0.0.jar |
    Select-String '^(META-INF/MANIFEST.MF|BOOT-INF/classes/|BOOT-INF/lib/)'
~~~

Inspect the manifest. In environments with **unzip**:

~~~bash
unzip -p build/libs/task-cli-1.0.0.jar META-INF/MANIFEST.MF
~~~

Verify:

1. **META-INF/MANIFEST.MF** is present.
2. **Main-Class** points to a launcher matching the layout.
3. **Start-Class** points to the application class.
4. Command classes, configuration, and required resources exist in **BOOT-INF/classes/**.
5. Critical runtime dependencies exist in **BOOT-INF/lib/**.
6. You are not accidentally publishing a plain JAR, test JAR, or another module's artifact.

Do not edit the manifest manually to override Spring Boot Maven or Gradle plugin configuration. If the main class is not detected properly, configure `mainClass` in the plugin and rebuild the artifact.

## 4. Creating a Staging Directory Matching the Release Layout

After building, create a staging directory containing only the files delivered to users. Example:

~~~text
release/
└── task-cli/
    ├── task-cli.jar
    ├── config/
    │   └── application.yaml
    ├── scripts/
    │   ├── run.sh
    │   └── nightly.commands
    └── README.txt
~~~

Copy the newly built executable JAR into this directory. Include only configuration files, scripts, and documentation that genuinely belong to the release package. Never copy build folders, source folders, IDE class outputs, or test dependencies into staging.

Then run tests from the staging directory, not from the project root:

~~~bash
cd release/task-cli
java -Dspring.shell.interactive.enabled=false -jar task-cli.jar help
~~~

The goal is to uncover accidental dependencies on:

- Files existing only in the source tree.
- Relative paths that worked only because the IDE set the working directory to the project root.
- Environment variables configured only on a developer's machine.
- Classpaths or dependencies injected by the IDE.
- Local configuration files not packaged or shipped with the artifact.

Run an additional pass from a directory whose name contains spaces or Vietnamese characters. This catches wrappers or scripts that mishandle paths.

## 5. Verifying the Java Environment on Target Machines

Before running the artifact, check the Java runtime:

~~~bash
java -version
~~~

Compare the Java version against the requirements of the Spring Boot and Spring Shell versions used by your application. Build machines may run a newer JDK than target machines; test the artifact against the minimum runtime published in your distribution docs.

Also check:

- CPU architecture and OS fall within supported targets.
- The Java executable is found on `PATH` or via the wrapper's configured path.
- Working and configuration directories have appropriate read/write permissions.
- Any native dependencies or external tools (if required) exist on the target machine.
- Locale and terminal settings can display CLI output properly.

Never assume users have Gradle, Maven, or an IDE installed. The executable JAR must run using only the Java runtime and external prerequisites listed in installation requirements.

## 6. Testing Command Syntax on the Artifact

Spring Shell 4 supports long and short options. Long options can be written as **--key=value** or **--key value**; short options can be written as **-k=value** or **-k value**. Positional arguments are zero-indexed. Options and arguments may appear in any order supported by the parser.

In the interactive shell, the parser splits tokens on whitespace. Values containing spaces must be wrapped in single or double quotes. Outer quotes are stripped; embedded quotes of the same kind must be escaped with a backslash. Unbalanced quotes must be rejected.

Test examples:

~~~text
task create --title="Final term report"
task create --title='Final term report'
task create --title="He said \"Hello\""
task list --status OPEN
task list --status=OPEN
~~~

For every major command, test these cases directly against the artifact:

| Category | Test Case | Expected Result |
|---|---|---|
| Command name | Full name and aliases | Correct command is invoked |
| Options | Long form and short form | Values bind properly |
| Separator | Using equals sign vs. space | Both valid forms yield equivalent results |
| Ordering | Reordering options and arguments | Parser still binds according to contract |
| Whitespace | Values with spaces and Unicode | Not split into multiple values |
| Quotes | Single quotes, double quotes, escaping | Parsed value is exact |
| Malformed quotes | Missing closing quote | Clear syntax error reported |
| Arguments | Missing, extra, or misplaced | Usage error reported |
| Options | Missing required option or unknown option | Error reported without invoking business logic |
| Data types | Malformed numbers, booleans, enums, paths | Conversion/validation rejects properly |
| Help | Global help and command-specific help | Help text matches artifact |

When invoking from an OS command line, distinguish outer shell quoting from Spring Shell quoting. Bash, PowerShell, and CMD each have their own rules for turning a command line into a JVM argument array. Do not copy REPL test strings verbatim into `ProcessBuilder` and assume the parser receives the same input.

With **ProcessBuilder**, each element in the list is an individual argument; do not add shell quotes around elements. When testing commands with space-containing values, pass a single Java string containing the entire value and verify the result on the artifact.

## 7. Testing Validation and Conversion Errors

Spring Shell 4 integrates Bean Validation for command parameters. Constraints are checked before the command method runs. This must be verified on the packaged JAR, because missing validation dependencies or runtime configuration can cause behavior to differ from the test context.

Example command:

~~~java
import jakarta.validation.constraints.Size;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class LabelCommands {

    @Command(name = "label set")
    public String set(
            @Option(longName = "value", required = true)
            @Size(min = 3, max = 30) String value) {
        return "Label set.";
    }
}
~~~

In acceptance tests, run at least:

- A valid value within bounds.
- A value shorter than the minimum length.
- A value longer than the maximum length.
- Omitting a required option.
- Passing a value that fails conversion to the parameter type.
- Passing a nonexistent option.

Verify that commands produce no side effects when rejected by the parser or validator. Error output should be clear to users while omitting stack traces, secrets, or sensitive data in normal release mode.

## 8. Testing Interactive and Non-Interactive Modes Separately

Spring Shell 4 runs in interactive mode by default, even when command-line arguments are supplied. To execute a command from process arguments, set **spring.shell.interactive.enabled=false**. Spring Shell then uses **NonInteractiveShellRunner**.

You can set this property in the release configuration file:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

Or pass it as a JVM system property before the **-jar** flag:

~~~bash
java -Dspring.shell.interactive.enabled=false -jar task-cli.jar task list
~~~

On Windows:

~~~bat
java -Dspring.shell.interactive.enabled=false -jar task-cli.jar task list
~~~

Never place **-D** options after the JAR name, as the JVM no longer treats them as system properties. If properties are passed in command arguments with **--...** syntax, ensure Spring Boot and Spring Shell consume them at the intended layers.

Test the modes:

| Mode | How to Run | What to Verify |
|---|---|---|
| Interactive | Launch in a real terminal | Prompt, help, completion, running multiple commands, and exiting |
| Non-interactive | Pass command at launch | Command executes once and process exits |
| Script | Pass an argument starting with **@** | Lines in the script are read and executed properly |

**ProcessBuilder** with piped stdin/stdout does not allocate an interactive terminal. Thus, standard process tests suit non-interactive commands and contract-based I/O. To test prompts, JLine key bindings, completion, or terminal behavior, use a pseudo-terminal (PTY/ConPTY) or run smoke tests in a real terminal.

## 9. Testing Scripts in the Distribution Directory

Spring Shell's non-interactive runner supports running script files via the **@** prefix. Example:

~~~text
task list --status=OPEN
task create --title="Distribution package test"
task list --status=OPEN
~~~

Save the contents into **scripts/nightly.commands** with UTF-8 encoding, then run from the staging directory:

~~~bash
java -Dspring.shell.interactive.enabled=false -jar task-cli.jar @scripts/nightly.commands
~~~

Verify:

1. The script is found via working directory or absolute path.
2. Lines with spaces and quotes parse accurately.
3. Multiple commands execute in order.
4. Command errors are handled according to the runner policy and active version.
5. Final output and process exit code match the CLI contract.
6. Missing, unreadable, or syntactically invalid scripts produce clear failure signals.

Also test script files with CRLF if supporting Windows and LF if supporting Linux/macOS. Never assume a script file authored on one OS has suitable line endings on another.

For Spring Shell 4.0.4, issue #1391 noted cases where command parse errors or script file read errors could merely be logged while the process exited with code 0. Test these specific scenarios on your exact release version, track releases containing the fix, and do not extrapolate script-error exit codes from command execution failure tests.

## 10. Testing stdout, stderr, and Encoding

A CLI typically produces three types of output:

- **Command results:** content intended for users or downstream scripts.
- **Error messages:** reasons why a command could not complete.
- **Diagnostic logs:** operational and debug information.

Define clearly what goes to stdout, what goes to stderr, and what appears only when debug mode is enabled. Never let startup logs, banners, or ANSI colors corrupt JSON/CSV formats consumed by scripts.

In acceptance tests:

- Redirect stdout and stderr to separate files when each stream must be verified individually.
- Use **redirectErrorStream(true)** only when checking combined output.
- Read output files using UTF-8.
- Assert against stable strings or parsed data structures rather than relying on full banners and timestamps.
- Test accented Vietnamese text, non-ASCII characters, and filenames with spaces.
- Check for ANSI escape sequences when commands use color; disable color or strip sequences before comparing machine-readable output.
- Cap output size in tests to prevent unbounded file growth.

PowerShell example reading output:

~~~powershell
Get-Content .\stdout.txt -Raw -Encoding UTF8
Get-Content .\stderr.txt -Raw -Encoding UTF8
~~~

Do not conclude encoding is right simply because output renders fine in an IDE. Run from terminals and runtimes matching the target deployment environment. Java may process files in UTF-8 while a terminal lacks a suitable font or display configuration.

## 11. Testing stdin When Commands Support Piped Input

Not every Spring Shell command reads stdin. If an application defines a command accepting standard input, acceptance tests must write data to the process stream and close the stream afterward.

Java example:

~~~java
byte[] input = "task-one\nsecond task\n"
        .getBytes(StandardCharsets.UTF_8);

try (var processInput = process.getOutputStream()) {
    processInput.write(input);
    processInput.flush();
}
~~~

Closing the stream signals end-of-input (EOF) to the child process. If left open, a command reading until EOF may block indefinitely and hang the test.

Test:

- Empty input.
- Single-line and multi-line input.
- Final line with and without a trailing newline.
- UTF-8 Vietnamese data.
- Input larger than standard buffer sizes.
- Malformed input or input truncated mid-record.
- Command reporting an error and returning a non-zero code on invalid input.

If a command does not support stdin, do not pipe data assuming Spring Shell will automatically turn it into arguments. Test the exact input contract published by the command.

## 12. Testing the Real Process Exit Code

Checking output does not prove the process exit code is right. Launch the artifact via **ProcessBuilder**, wait for termination with a timeout, and read **exitValue()**.

The JUnit example below runs the JAR from the staging directory. System property **app.jar** points to the built executable JAR; **distribution.dir** points to the staging directory containing the JAR and external configuration:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.fail;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class DistributedArtifactTests {

    @TempDir
    Path tempDir;

    @Test
    void packagedCommandReturnsExpectedOutputAndExitCode() throws Exception {
        boolean windows = System.getProperty("os.name")
                .toLowerCase()
                .contains("win");

        Path java = Path.of(
                System.getProperty("java.home"),
                "bin",
                windows ? "java.exe" : "java"
        );
        Path jar = Path.of(System.getProperty("app.jar"))
                .toAbsolutePath()
                .normalize();
        Path distribution = Path.of(System.getProperty("distribution.dir"))
                .toAbsolutePath()
                .normalize();
        Path output = tempDir.resolve("stdout.txt");
        Path errors = tempDir.resolve("stderr.txt");

        ProcessBuilder builder = new ProcessBuilder(
                java.toString(),
                "-Dspring.shell.interactive.enabled=false",
                "-jar",
                jar.toString(),
                "task",
                "list",
                "--status=OPEN"
        );
        builder.directory(distribution.toFile());
        builder.environment().put(
                "SPRING_CONFIG_ADDITIONALLOCATION",
                "optional:file:./config/"
        );
        builder.redirectOutput(output.toFile());
        builder.redirectError(errors.toFile());

        Process process = builder.start();
        boolean finished = process.waitFor(30, TimeUnit.SECONDS);

        if (!finished) {
            process.destroy();
            if (!process.waitFor(2, TimeUnit.SECONDS)) {
                process.destroyForcibly();
                process.waitFor();
            }
            fail("CLI did not finish within the allowed time.");
        }

        String stdout = Files.readString(output, StandardCharsets.UTF_8);
        String stderr = Files.readString(errors, StandardCharsets.UTF_8);

        assertThat(process.exitValue()).isZero();
        assertThat(stdout).contains("OPEN");
        assertThat(stderr).doesNotContain("Exception");
    }
}
~~~

The example redirects to files so the test will not deadlock if stdout/stderr pipes fill up while waiting for the process. If reading output directly from pipes, drain stdout and stderr concurrently while the process runs.

The example assumes test data contains at least one record in status OPEN. In CI, pass **app.jar** and **distribution.dir** into the test task pointing to the freshly built artifact and staging directory; never hardcode JAR paths from a developer's machine.

To test error handling, run a command triggering a defined business error and verify:

- Process exit code is non-zero.
- Output contains a stable, user-facing message.
- No sensitive data or disallowed stack traces appear.
- No unintended side effects occur.

Process tests must execute the built JAR, not launch the main class on the test classpath. If tests run the JAR from the build directory without copying staging files, missing-file errors in the release layout can still slip through.

## 13. Testing Distribution Wrapper Launchers

If the package ships wrappers like **run.sh**, **run.cmd**, or **run.ps1**, test the wrappers themselves rather than testing only the equivalent raw Java command.

A simple Unix wrapper:

~~~bash
#!/usr/bin/env sh
set -eu

APP_HOME=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec java -Dspring.shell.interactive.enabled=false \
  -jar "$APP_HOME/task-cli.jar" "$@"
~~~

The wrapper resolves its own directory, references the JAR via an absolute path, and forwards each argument. Quoting **APP_HOME** and **"$@"** preserves paths with spaces and argument boundaries.

Test the wrapper with:

- Installation paths containing spaces.
- Arguments containing spaces, Vietnamese diacritics, and special characters.
- Java missing from `PATH`.
- Missing or unreadable JAR.
- Process returning a non-zero exit code.
- Script invoked from a different working directory.
- Execute permissions on Linux/macOS wrapper files.
- Line endings and encoding of the wrapper on target operating systems.

For Windows, create a wrapper suited to how the app is distributed and verify quoting rules in CMD or PowerShell. Never assume a Bash wrapper runs directly on Windows.

## 14. Testing External Configuration and Environment Variables

Spring Boot supports configuration via YAML/properties files, environment variables, Java system properties, and command-line properties. External configuration outside the JAR can override packaged defaults; acceptance tests must verify the application actually reads the distribution package's configuration file.

Example layout:

~~~text
task-cli/
├── task-cli.jar
└── config/
    └── application.yaml
~~~

Run from the staging directory with environment variables:

~~~bash
SPRING_CONFIG_ADDITIONALLOCATION=optional:file:./config/ \
SPRING_SHELL_INTERACTIVE_ENABLED=false \
java -jar task-cli.jar task list
~~~

In PowerShell:

~~~powershell
$env:SPRING_CONFIG_ADDITIONALLOCATION = "optional:file:./config/"
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
java -jar .\task-cli.jar task list
~~~

Verify:

1. External configuration files outside the JAR are loaded.
2. Environment values override defaults as designed.
3. Profiles or endpoints match the target environment.
4. Missing required configuration produces a clear error.
5. Secrets do not exist in archives or logs.
6. Running from another directory does not accidentally load stray local config files.

When using environment variables, Spring Boot maps property names by replacing dots with underscores, stripping hyphens, and uppercasing. For example, **spring.shell.interactive.enabled** maps to **SPRING_SHELL_INTERACTIVE_ENABLED**.

## 15. Testing Paths and Working Directories

Bugs that surface only after release often involve relative paths. For instance, an application reading **./config/data.csv** might work in an IDE where the working directory is the project root, yet fail when a user launches the JAR from their Downloads folder.

Run acceptance tests from at least three locations:

1. The root directory of the distribution package.
2. Another directory, invoking the JAR by absolute path.
3. An installation path containing spaces and Unicode characters.

Confirm that the application locates configuration files, scripts, and data files according to its published contract. If files are resolved relative to the working directory, document that explicitly in the README. If files must reside next to the JAR, resolve paths relative to the application's location rather than relying on the current directory.

Do not test solely on Windows if the product also supports Linux/macOS. Path separators, file permissions, symlinks, case sensitivity, and line endings can all alter behavior.

## 16. Verifying Package Contents and Integrity

After building, compute the artifact's checksum so tested files can be matched against released files:

~~~bash
sha256sum task-cli.jar
~~~

In PowerShell:

~~~powershell
Get-FileHash .\task-cli.jar -Algorithm SHA256
~~~

Store the checksum alongside release metadata or the artifact manifest. When uploading or copying to test machines, recompute the checksum to ensure you are not running a stale file.

Verify the archive contains no:

- Local configuration files containing passwords or tokens.
- Private keys, private certificates, or developer credentials.
- Test fixtures, dump files, or personal data.
- Debug dependencies or dev tools unnecessary at runtime.
- Stale JARs or plain JARs renamed to look like executable JARs.

If shipping a layered JAR for building Docker images, still inspect and run the final executable JAR. Successfully layering an archive does not prove the image or container command works.

## 17. Pre-Release Acceptance Test Matrix

Record test results per artifact version, Java runtime, and operating system:

| Category | Scenario | Expected Result |
|---|---|---|
| Package | Executable JAR has manifest and nested dependencies | Launches via `java -jar` |
| Runtime | Minimum supported Java version | Application boots cleanly |
| Syntax | Valid command | Right command executes |
| Syntax | Long/short options, with/without equals sign | Binds accurately |
| Syntax | Values with spaces and quotes | Not split or mangled |
| Syntax | Missing argument, unknown option, bad quotes | Syntax error reported |
| Validation | Valid and invalid values | Only valid values reach business logic |
| Help | Global and command-specific help | Documentation renders accurately |
| Input | UTF-8 files and stdin if supported | Contents read accurately |
| Output | Stdout, stderr, and Unicode | Proper streams, proper encoding |
| Script | `@script` file with multiple commands | Executes sequentially |
| Script | Missing or unreadable script | Reports error and exit code per contract |
| Exit code | Successful command | `0` |
| Exit code | Business error | Non-zero code per convention |
| Config | External file outside JAR and environment variables | Loaded properly |
| Paths | Changing working directory | Locates files per contract |
| Wrapper | Running from a path with spaces | Forwards arguments accurately |
| Cleanup | Command finishes or times out | Process and resources are released |
| Integrity | Artifact checksum | Tested file matches released file |

Save the JAR version, checksum, Java version, operating system, test commands, exit codes, and results. This report helps reproduce issues when users report their distribution behaves differently from development environments.

## 18. Recommended Release Workflow

~~~mermaid
flowchart TD
    A["Run unit and Spring Shell tests"] --> B["Build executable JAR"]
    B --> C["Verify manifest and BOOT-INF"]
    C --> D["Create staging distribution"]
    D --> E["Compute checksum"]
    E --> F["Run command syntax tests"]
    F --> G["Verify input, output, and UTF-8"]
    G --> H["Verify scripts and external config"]
    H --> I["Verify process exit code"]
    I --> J{"All tests pass?"}
    J -->|No| K["Fix issues and rebuild"]
    K --> B
    J -->|Yes| L["Package and release the exact tested artifact"]
~~~

The workflow should run in CI with the artifact archived after acceptance tests pass. Never rebuild a separate artifact after testing and ship the new file without re-verifying checksums or re-running tests.

## 19. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Running JAR reports missing class | Distributed plain JAR or missing runtime dependency | Pick executable JAR with launcher and `BOOT-INF/lib` |
| Works in IDE yet fails via `java -jar` | IDE supplies extra classpath or local config | Test in a staging folder containing only release files |
| Command does not run when passing arguments | Interactive mode still enabled | Set `spring.shell.interactive.enabled=false` |
| Space-containing value gets split | Confused OS shell quoting with Spring Shell parser | Test REPL, process `argv`, and scripts separately |
| Validation differs between test and artifact | Missing Bean Validation runtime or configuration | Check dependencies and run tests against the JAR |
| Corrupted Vietnamese output | Incompatible file or terminal encoding | Use UTF-8 and inspect the target terminal |
| Script runs wrong lines | Line endings, encoding, or relative paths | Test LF/CRLF and working directory |
| Process test hangs | Interactive runner waiting for terminal or stdin left open | Use non-interactive mode and close stdin to send EOF |
| Test hangs reading output | `stdout`/`stderr` pipes filled up | Redirect to files or drain both streams concurrently |
| Unexpected exit code | Tested only output or skipped process verification | Use `ProcessBuilder` and assert `exitValue` |
| Local configuration leaked into release | Accidentally copied file from developer machine | Audit staging directory and checksums |
| Ran the wrong JAR | Plain JAR or stale artifact with same name | Verify manifest and checksum before testing |
| Wrapper fails on path with spaces | Forgot to quote `APP_HOME` or arguments | Quote paths and forward arguments element-by-element |

## 20. Distribution Package Sign-Off Checklist

- [ ] Built the proper executable JAR using `bootJar` or Maven `repackage`.
- [ ] Verified manifest, `Main-Class`, `Start-Class`, and `BOOT-INF`.
- [ ] Selected the right artifact, not the plain JAR.
- [ ] Tested against the minimum supported Java runtime.
- [ ] Created a staging folder containing only distribution files.
- [ ] Ran the JAR from the staging folder outside the project root.
- [ ] Tested commands, options, arguments, quoting, and help.
- [ ] Tested Bean Validation and conversion errors.
- [ ] Tested interactive mode in a real terminal or PTY.
- [ ] Tested non-interactive commands and `@file` scripts.
- [ ] Tested stdin if commands support input streams.
- [ ] Tested stdout, stderr, Unicode, and ANSI output.
- [ ] Verified process exit codes with `ProcessBuilder`.
- [ ] Tested external configuration files outside the JAR and environment variables.
- [ ] Tested relative paths, working directories, and wrappers.
- [ ] Tested scripts across target operating systems.
- [ ] Computed checksums and verified the released file matches the tested file.
- [ ] Removed all secrets and development-only files from the package.

A distribution package is ready only when users can run that exact artifact in an environment close to deployment, enter documented syntax, receive accurate output, and observe the expected process exit codes. Final testing on a staging distribution uncovers issues that unit tests or IDEs cannot see.

## References

- [Spring Boot 4 — Packaging Executable Archives (Gradle)](https://docs.spring.io/spring-boot/4.0/gradle-plugin/packaging.html) — `bootJar` task, executable JAR, and archive structure.
- [Spring Boot 4 — Packaging Executable Archives (Maven)](https://docs.spring.io/spring-boot/4.0/maven-plugin/packaging.html) — `repackage` goal, manifest, and executable JAR.
- [Spring Boot — Launching Executable Jars](https://docs.spring.io/spring-boot/specification/executable-jar/launching.html) — `Main-Class`, `Start-Class`, launcher, and nested dependencies.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — configuration order, environment variables, system properties, and files outside the JAR.
- [Spring Shell 4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html) — interactive, non-interactive, and `NonInteractiveShellRunner`.
- [Spring Shell 4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) — options, arguments, quoting, escaping, and parser rules.
- [Spring Shell 4 — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html) — Bean Validation on command parameters.
- [Spring Shell 4 — Testing](https://docs.spring.io/spring-shell/reference/testing.html) — `ShellTest`, `ShellTestClient`, and command testing.
- [Spring Shell issue #1391](https://github.com/spring-projects/spring-shell/issues/1391) — process exit code bug when command parser or script file encounters an error.
- [Spring Shell pull request #1393](https://github.com/spring-projects/spring-shell/pull/1393) — proposal to handle parser errors and script read errors as command execution failures.
- [Java SE — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html) — launching processes with argument lists, working directory, environment, and stream redirection.
- [Java SE — Process](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Process.html) — waiting for processes, timeouts, exit values, and stream I/O.
