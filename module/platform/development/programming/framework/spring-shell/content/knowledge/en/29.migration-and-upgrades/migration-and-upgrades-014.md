# Running a CLI Contract Test Suite Against Real-World Scripts

A command can work properly when invoked directly in a Spring Shell test yet still fail when users run the application through a launcher or deployment script. The cause usually lies at the process boundary: scripts pass wrong arguments, environment variables are not forwarded, the working directory differs from expectations, output gets mixed with logs, exit codes are lost, or output files are created in the wrong place.

CLI contract testing verifies the behavior that external users, schedulers, and scripts actually observe. Instead of only calling Java methods or mocking the parser, tests launch the artifact through the real launcher, pass arguments the same way operations do, and assert exit codes, stdout, stderr, and committed side effects.

In the Spring Shell module, this testing style complements application-level command tests. It is especially valuable when upgrading Spring Shell, changing runners, updating option parsing, modifying launchers, or changing packaging workflows.

## Learning Objectives

After this lesson, you will be able to:

- Explain the public contract of a CLI and why it must be tested through real processes.
- Distinguish unit tests, Spring Shell command tests, and end-to-end contract tests.
- Select representative scenarios from real operational scripts and workflows.
- Launch the real launcher using ProcessBuilder with individual arguments.
- Independently verify exit codes, stdout, stderr, and timeouts.
- Verify output files, contents, encodings, and created paths.
- Test environment variables, profiles, working directories, and paths containing spaces.
- Write deterministic, safe, and repeatable fixture scripts.
- Avoid tests depending on interactive terminals or production data.
- Run the same contract suite across Windows, Linux, and macOS.
- Detect compatibility-breaking changes after upgrading Spring Shell.
- Produce actionable failure reports pinpointing which contract was violated.

## 1. What Is a CLI Contract?

A CLI contract is the set of external behaviors that scripts, users, or automated systems can rely on. This contract generally stays stable much longer than the internal implementation.

For example, a Spring Shell tool provides commands:

~~~text
report export --format csv --output <file>
customer show --id <id>
backend status
~~~

Real-world scripts may rely on:

- Command names and option spelling.
- Required options, optional options, and default values.
- How invalid arguments are handled.
- Exit codes for success and failure.
- Output content that scripts may parse.
- Diagnostics written to stderr.
- Files created, save locations, and content formats.
- How environments are selected via profiles or environment variables.
- Behavior when executed from a different working directory.
- Maximum duration scripts wait for a command to complete.

An internal change that does not alter these behaviors usually does not break the contract. Conversely, renaming `--output` to `--destination`, changing an exit code, or printing an extra banner line to stdout can break scripts even if the command itself succeeds.

### 1.1. Example of a Testable Contract

Suppose a script invokes:

~~~bash
./bin/support-cli report export --format csv --output "$TEMP_DIR/customers.csv"
~~~

The contract may specify:

| Component | Commitment |
|---|---|
| Command | report export |
| Options | --format csv, --output <path> |
| Success | Exit code 0 |
| Success output | A short message containing the file path |
| Error stream | No diagnostics on success |
| Side effect | Creates a CSV file at the exact path |
| Content | Contains headers and data per the published schema |
| Validation error | Non-zero exit code, understandable error message |

A contract does not necessarily have to lock down every word of output. If scripts only inspect the created file and exit code, tests should focus on those two things. Only commit to exact stdout formatting when callers are explicitly allowed to rely on it.

## 2. Three Complementary Testing Layers

No single test type catches every bug.

| Layer | Execution style | What to verify |
|---|---|---|
| Unit tests | Call Java methods and mock dependencies | Business rules, validation, mapping |
| Spring Shell tests | Use ShellTestClient or test context | Command registration, input parsing, shell output |
| CLI contract tests | Launch launcher/artifact as external process | Scripts, arguments, environment, exit codes, stdout/stderr, filesystem |

Unit tests are fast and locate logic bugs close to where they occur. Spring Shell tests verify commands are registered and executed through the framework. Contract tests cross the process boundary and catch issues invisible to the first two layers.

Example:

- Unit tests verify ReportService produces valid CSV data.
- Spring Shell tests verify `report export --format csv` calls the service and returns expected output.
- Contract tests run `bin/support-cli` or `support-cli.cmd` and verify the real CSV file appears at the path passed by the script.

Do not replace all unit tests with process tests. Starting the JVM and Spring context repeatedly is slower. Use the contract suite for high-value execution paths while keeping detailed logic tests at lower layers.

## 3. Collect Real-World Usage Scripts

Start from scripts that users or operations systems actually invoke, such as:

- Daily report export scripts.
- Pre-workday data sync scripts.
- Backend health check scripts.
- Resource creation or update scripts.
- Pipeline migration scripts.
- Scheduler or container entrypoint CLI invocations.

For each script, record the expanded command line, working directory, environment variables, profile, timeout, expected exit code, and output files.

Do not treat every internal script as a contract if it only reflects changeable implementation details. Choose invocations that callers outside the module rely on.

### 3.1. Build an Inventory Table

Example inventory:

| Script | Command | Key commitment | Priority |
|---|---|---|---|
| daily-export.sh | report export | CSV file, schema, exit code | High |
| health-check.ps1 | backend status | Exit code and concise output | High |
| sync-customers.cmd | customer sync | Profile, environment variables, connection errors | High |
| cleanup-local.sh | cache clear | Side effects within test directory | Medium |

From the inventory, pick test cases representing each input pattern and side effect. You do not need to test every option combination if already covered at the parser or unit test layer.

### 3.2. Keep Scripts as Controlled Fixtures

Scripts can be stored in the test resources directory:

~~~text
src/test/resources/cli-contract/
  scripts/
    daily-export.sh
    health-check.ps1
    sync-customers.cmd
  fixtures/
    customers.csv
    invalid-customers.csv
  expected/
    customers-header.txt
~~~

Fixtures should be small and free of personal data or real secrets. Name them clearly to show intent and keep content concise enough for reviewers to understand what the test verifies.

If an existing script contains tokens, production URLs, or personal paths, replace them with placeholders and inject test values from the environment or test configuration.

## 4. Launch the Real Launcher Using ProcessBuilder

ProcessBuilder lets Java tests spawn child processes with an explicit executable and separate argument list. This is the right way to test the JAR or launcher users actually invoke.

Example helper running a JAR while redirecting output to two files to avoid pipe-buffer deadlocks:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

record CliResult(int exitCode, String stdout, String stderr, boolean timedOut) {}

final class CliProcess {

    static CliResult run(
            List<String> command,
            Path workingDirectory,
            Map<String, String> environment,
            Path stdoutFile,
            Path stderrFile,
            Duration timeout) throws Exception {

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(workingDirectory.toFile());
        builder.environment().putAll(environment);
        builder.redirectOutput(stdoutFile.toFile());
        builder.redirectError(stderrFile.toFile());

        Process process = builder.start();
        boolean finished = process.waitFor(timeout.toMillis(), TimeUnit.MILLISECONDS);

        if (!finished) {
            process.descendants().forEach(ProcessHandle::destroy);
            process.destroy();
            if (!process.waitFor(500, TimeUnit.MILLISECONDS)) {
                process.descendants().forEach(ProcessHandle::destroyForcibly);
                process.destroyForcibly();
                process.waitFor();
            }
        }

        String stdout = Files.exists(stdoutFile)
                ? Files.readString(stdoutFile, StandardCharsets.UTF_8) : "";
        String stderr = Files.exists(stderrFile)
                ? Files.readString(stderrFile, StandardCharsets.UTF_8) : "";

        return new CliResult(finished ? process.exitValue() : -1,
                stdout, stderr, !finished);
    }
}
~~~

This snippet uses ProcessHandle, available since Java 9. If a project must support an older runtime, replace child process termination with a compatible mechanism. On timeout, the helper must terminate the process and collect any output already written.

Redirecting stdout and stderr to separate files lets the process keep writing without blocking on unread pipe buffers. If using InputStream instead of file redirection, read stdout and stderr concurrently while the process runs.

### 4.1. Pass Arguments Separately

Do not concatenate a command line into a single string:

~~~java
// Avoid: manual OS-specific quoting is error-prone.
new ProcessBuilder("java -jar support-cli.jar --output C:\\Reports\\daily.csv");
~~~

Pass each argument as a separate element:

~~~java
new ProcessBuilder(
        "java",
        "-jar",
        jar.toString(),
        "report",
        "export",
        "--output",
        output.toString());
~~~

A path containing spaces is still a single argument. ProcessBuilder does not require you to manually add quotes around path strings. Adding quotes into an argument element can cause the quote characters themselves to become part of the received value.

### 4.2. Avoid Unintended PATH Dependencies

Tests should explicitly resolve the Java executable and artifact under test. You can obtain Java home from the system property:

~~~java
Path javaExecutable = Path.of(
        System.getProperty("java.home"),
        "bin",
        isWindows() ? "java.exe" : "java");
~~~

The isWindows() helper should inspect os.name or use a test harness abstraction. When testing the actual .cmd launcher or shell script, invoke that launcher directly instead of bypassing the wrapper to run the JAR.

## 5. Run Real Scripts Instead of Calling Only the JAR

If operators run the tool via `bin/support-cli`, `support-cli.cmd`, or `support-cli.ps1`, contract tests should invoke that exact file. Calling only `java -jar` fails to verify:

- How the script locates the JAR relative to itself.
- Whether arguments are forwarded intact.
- Whether the working directory is altered.
- Whether environment variables are preserved.
- Whether Java's exit code is propagated.
- Whether the script works when paths contain spaces.

Example on Linux/macOS:

~~~java
ProcessBuilder builder = new ProcessBuilder(
        script.toAbsolutePath().toString(),
        "report",
        "export",
        "--format",
        "csv",
        "--output",
        output.toString());
~~~

Scripts need the executable bit set in checkout or packaged artifacts. If tests fail due to permissions, check Git mode 100755 and how the launcher is packaged.

Example on Windows CMD:

~~~java
ProcessBuilder builder = new ProcessBuilder(
        "cmd.exe",
        "/c",
        launcher.toAbsolutePath().toString(),
        "backend",
        "status");
~~~

For a PowerShell script:

~~~java
ProcessBuilder builder = new ProcessBuilder(
        "powershell.exe",
        "-NoProfile",
        "-NonInteractive",
        "-File",
        script.toAbsolutePath().toString(),
        "backend",
        "status");
~~~

The PowerShell example above only illustrates invocation in a CI environment already configured with an appropriate policy. Do not tell production users to disable Execution Policy. In real pipelines, prefer signed scripts or policies approved by the organization.

Do not invoke a shell wrapper via `sh -c` or `cmd /c` unless shell expansion is actually needed. Invoking executables directly reduces quoting layers and avoids injection pitfalls.

## 6. Verify Exit Codes

Exit codes are the primary signal for schedulers and pipelines. Scripts routinely branch on exit codes to decide the next step:

~~~bash
if ./bin/support-cli backend status; then
  echo "Backend is available"
else
  echo "Backend check failed" >&2
  exit 1
fi
~~~

Tests must verify exit codes match the contract. Do not merely check whether output contains the word success.

JUnit example:

~~~java
@Test
void successfulHealthCheckReturnsZero() throws Exception {
    CliResult result = runCli("backend", "status");

    assertThat(result.timedOut()).isFalse();
    assertThat(result.exitCode()).isZero();
}
~~~

On errors:

~~~java
@Test
void invalidOptionReturnsNonZero() throws Exception {
    CliResult result = runCli("report", "export", "--unknown-option");

    assertThat(result.timedOut()).isFalse();
    assertThat(result.exitCode()).isNotZero();
    assertThat(result.stderr()).contains("unknown-option");
}
~~~

Only pin specific non-zero exit codes when they are part of the published contract. If the contract only promises 0 for success and non-zero for failure, tests should not over-constrain all errors to one exact integer.

### 6.1. Ensure the Launcher Propagates the Exit Code

A wrapper can accidentally mask the exit code:

~~~bash
# Avoid: echo becomes the last command and alters the exit status.
java -jar "$APP_JAR" "$@"
echo "Finished"
~~~

You can use exec:

~~~bash
exec java -jar "$APP_JAR" "$@"
~~~

With CMD:

~~~bat
java -jar "%APP_JAR%" %*
exit /b %ERRORLEVEL%
~~~

With PowerShell:

~~~powershell
& java -jar $jarPath @args
exit $LASTEXITCODE
~~~

Contract tests running through the launcher will catch wrappers returning success even when the Java process failed.

## 7. Verify stdout and stderr Independently

stdout is typically reserved for results that scripts can consume. stderr is for diagnostics, warnings, or error messages. Merging both streams in tests makes it hard to detect whether the application is polluting its output stream.

For example, a CSV export command might commit to:

- Writing the CSV file to the specified path.
- stdout containing only the completion message.
- stderr being empty on success.
- Writing validation errors to stderr.

Test:

~~~java
@Test
void successfulExportKeepsStreamsSeparate() throws Exception {
    CliResult result = runCli(
            "report", "export",
            "--format", "csv",
            "--output", outputFile.toString());

    assertThat(result.exitCode()).isZero();
    assertThat(result.stdout()).contains("Export completed");
    assertThat(result.stderr()).isBlank();
}
~~~

Avoid asserting entire banners or ANSI colors unless they are part of the contract. If the application supports color terminals, tests can disable color using documented test configs or environment variables.

If scripts treat stdout as machine-readable data such as JSON or CSV, never write banners, progress bars, or logs to the same stream. Tests should verify the output parses cleanly with the corresponding parser.

## 8. Test Arguments, Quoting, and Paths

Real-world scripts frequently involve paths containing spaces, Unicode characters, or values expanded from environment variables. The contract suite should include at least one case using a non-trivial temporary directory name.

Example:

~~~java
Path testRoot = Files.createTempDirectory("cli contract ");
Path outputFile = testRoot.resolve("November report — résumé.csv");

CliResult result = runCli(
        "report", "export",
        "--format", "csv",
        "--output", outputFile.toString());

assertThat(result.exitCode()).isZero();
assertThat(outputFile).exists();
~~~

The test verifies that the launcher preserves a single path argument intact. If a wrapper concatenates command lines manually or quotes improperly, output can end up in the wrong place or commands may report missing options.

Cases to include:

- Absolute paths.
- Relative paths resolved against working directory.
- Paths with spaces.
- Paths with Unicode characters.
- Non-existent paths or unwritable parent directories.
- Option values starting with a dash if syntax permits.

Do not assume every filesystem handles case sensitivity identically. Test filenames according to supported platforms and the product contract.

## 9. Verify Filesystem Side Effects

Exit code 0 does not prove a command created the right file. When a command creates or updates resources, tests must verify observable side effects.

Example checking CSV:

~~~java
assertThat(outputFile).exists();
assertThat(Files.size(outputFile)).isGreaterThan(0);

List<String> lines = Files.readAllLines(
        outputFile,
        StandardCharsets.UTF_8);

assertThat(lines.get(0)).isEqualTo("id,name,status");
~~~

Additional checks:

- Encoding matches the contract.
- Headers and columns are in the right order.
- Record count is accurate.
- No stray auxiliary files are created outside permitted directories.
- Temporary files are cleaned up when commands fail.
- Second invocation follows defined behavior: overwrite, reject, or create a new file.

If a command mutates backend state, use a test database or stub server in an isolated environment and assert post-process state. Never hit production endpoints from a contract suite.

## 10. Test Environment, Profiles, and Working Directory

A script may rely on environment variables to choose a profile or endpoint. Tests should build a dedicated environment map for the child process:

~~~java
ProcessBuilder builder = new ProcessBuilder(command);
builder.environment().put("SPRING_PROFILES_ACTIVE", "test");
builder.environment().put("SUPPORT_BACKEND_BASEURL", "http://127.0.0.1:18081");
builder.directory(testWorkingDirectory.toFile());
~~~

Do not mutate the global environment of the test JVM when only one process needs custom values. Each test should configure its own environment and working directory to stay isolated from other tests.

Test these scenarios:

- No profile set, falling back to the documented default profile.
- Test profile explicitly set.
- Environment variables overriding file configuration.
- Missing environment variable.
- Working directory differing from the launcher's directory.
- External config file present or missing per policy.

Never put real secrets in CI environments. Use dummy tokens or temporary secrets generated by the test and destroyed afterward.

## 11. Timeouts and Process Cleanup

Process tests must enforce finite timeouts. If a command hangs waiting for input, hitting a deadlock, or waiting on an unresponsive dependency, the test suite must not hang indefinitely.

On timeout:

1. Record that the test timed out.
2. Send a terminate signal or destroy the process.
3. Wait briefly for the process to exit.
4. If still running, forcibly terminate the process.
5. Collect any stdout/stderr written so far.
6. Report the exact command line and working directory used.

If the application spawns child processes, killing only the parent process can leave orphan processes behind. In Java, iterate `ProcessHandle.descendants()` and terminate child processes in the test fixture if the runner architecture requires it.

Do not use overly long timeouts that mask hangs. Choose timeouts suited to the task in CI and enforce timeouts at both the test framework and process layers.

## 12. Handling Large Output and Pipe Deadlocks

Every process has bounded buffers for stdout and stderr. If a test does not drain streams while a process writes large output, buffers can fill up. The process blocks on write while the test blocks waiting for exit: a deadlock.

Avoid this pattern:

~~~java
process.waitFor();
String stdout = new String(process.getInputStream().readAllBytes());
~~~

for any command that may produce substantial output.

Options:

- Drain stdout and stderr concurrently on two separate tasks.
- Redirect each stream to its own temp file and read afterward.
- Use `redirectErrorStream(true)` if the contract does not distinguish the two streams.
- Keep output small in test fixtures when testing simple commands.

Redirection example:

~~~java
Path stdoutFile = tempDirectory.resolve("stdout.log");
Path stderrFile = tempDirectory.resolve("stderr.log");

ProcessBuilder builder = new ProcessBuilder(command);
builder.redirectOutput(stdoutFile.toFile());
builder.redirectError(stderrFile.toFile());

Process process = builder.start();
~~~

After the process exits, read both files using UTF-8 per the output contract. For tests verifying stdout and stderr do not mix, always redirect them separately.

## 13. Testing Interactive Scripts

Some scripts open an interactive shell, send multiple commands, or answer prompts. This is more complex than single-invocation process tests.

Before writing such a test, verify whether the contract genuinely requires an interactive session. If scripts only invoke one command per execution, prefer non-interactive invocation to reduce nondeterminism.

For interactive scripts:

- Feed input via stdin or an appropriate test harness.
- Do not use fixed sleeps to guess when a prompt appeared.
- Wait for prompts or output markers with timeout-bounded conditions.
- Send inputs in the exact expected order.
- Verify final state and exit code.
- Close stdin so the application knows no more input will arrive.
- Ensure terminal modes are not left corrupted after the test.

Do not assume ProcessBuilder provides a pseudo-terminal automatically. Behaviors such as password echo suppression, line editing, or JLine terminal detection can differ when stdin/stdout are pipes instead of a TTY. If you must verify real terminal UX, use a pseudo-terminal environment suited to your CI platform or perform manual checks during release qualification.

Spring Shell includes application-level test APIs for testing interactive sessions and inputs. Use those tests to verify prompts, completion, and input handling inside the shell; still keep at least one process contract test verifying the real launcher scripts invoke.

## 14. Building a Contract Suite with JUnit

A straightforward organization is creating a dedicated test class:

~~~java
@Tag("cli-contract")
class SupportCliContractTests {

    @Test
    void helpCommandIsAvailable() throws Exception {
        CliResult result = runCli("help");

        assertThat(result.timedOut()).isFalse();
        assertThat(result.exitCode()).isZero();
        assertThat(result.stdout()).contains("AVAILABLE COMMANDS");
    }

    @Test
    void missingRequiredOptionFails() throws Exception {
        CliResult result = runCli("report", "export");

        assertThat(result.timedOut()).isFalse();
        assertThat(result.exitCode()).isNotZero();
        assertThat(result.stderr()).contains("output");
    }

    @Test
    void exportCreatesCsvAtRequestedPath() throws Exception {
        Path output = tempDirectory.resolve("report output.csv");

        CliResult result = runCli(
                "report", "export",
                "--format", "csv",
                "--output", output.toString());

        assertThat(result.timedOut()).isFalse();
        assertThat(result.exitCode()).isZero();
        assertThat(output).exists();
        assertThat(Files.size(output)).isPositive();
    }
}
~~~

Methods like `runCli()` and `tempDirectory` are test suite fixtures, not Spring Shell APIs. You can use JUnit `@TempDir` to create isolated directories per test that are automatically cleaned up afterward.

Tagging lets you run the suite separately:

~~~bash
./mvnw -Dgroups=cli-contract verify
~~~

or configure the corresponding task/tag in your project's build tool. Do not assume Maven/Gradle profile names exist by default; declare the test task/tag explicitly in your repository's build configuration.

## 15. Using Spring Shell Test APIs at the Command Layer

Spring Shell 4.x provides `@ShellTest`, `ShellTestClient`, and `ShellAssertions` to test commands without launching an external executable for every case.

Example:

~~~java
@ShellTest
class ReportCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void reportHelpIsAvailable() throws Exception {
        ShellScreen screen = client.sendCommand("help");

        ShellAssertions.assertThat(screen)
                .containsText("AVAILABLE COMMANDS");
    }
}
~~~

This test verifies commands inside the Spring Shell context. It does not verify `.sh`, `.cmd`, or `.ps1` wrappers, does not verify exit-code propagation in wrappers, and does not prove the artifact was packaged properly.

Combine both layers:

1. Shell tests for command registration, parsing, and internal output.
2. Contract tests for launchers, process arguments, environment, exit status, and side effects.

Do not use process tests to replace all `ShellTestClient` tests, since each process test launches a new JVM and Spring context.

## 16. Verifying Compatibility When Upgrading Spring Shell

When upgrading Spring Shell, changes that can impact script contracts include:

- Command names or aliases.
- Option and argument parsing.
- Default values.
- Error reporting when options are missing.
- Interactive/non-interactive runners.
- Help display formatting.
- Exit codes on command failure.
- Output or diagnostic formatting.
- How the application reads environment/profiles.

Before upgrading, run the contract suite on the current version and save baseline results. After upgrading, run the exact same scripts and fixtures.

Do not update snapshots just to turn tests green. When a difference appears:

1. Determine whether the difference is intentional or unintended.
2. Check whether real-world scripts depend on the old behavior.
3. If changing the contract, update documentation and migration notes.
4. If the change is unintended, fix the implementation or launcher.
5. Keep the test to prevent regressions.

### 16.1. Selective Output Comparison

Output may include timestamps, execution durations, or temporary paths. Do not snapshot entire outputs if those parts are unstable.

Assert stable markers and structures instead:

~~~java
assertThat(result.stdout())
        .contains("Export completed")
        .contains("records:");
~~~

For JSON, parse and compare fields rather than comparing raw strings. For CSV, parse headers and records rather than only checking file existence.

If the main output is a machine-readable interface such as JSON/CSV on stdout, compare parsed structures or canonicalized representations against the published schema.

## 17. Cross-Platform Test Matrix

If a Spring Shell CLI claims support for Windows, Linux, and macOS, run the corresponding launcher on each operating system.

| Item | Windows | Linux | macOS |
|---|---|---|---|
| Launcher | `.cmd` or `.ps1` | `.sh` | `.sh` |
| Shell invocation | `cmd.exe`/PowerShell | Bash/POSIX shell | Bash/zsh |
| Arguments with spaces | Test Windows quoting | Test `"$@"` | Test `"$@"` |
| Exit code | `%ERRORLEVEL%`/`$LASTEXITCODE` | `$?` | `$?` |
| Working directory | Windows drive/path | POSIX path | POSIX path |
| Line endings | CRLF for batch | LF for shell | LF for shell |
| Permissions | Execution policy/file type | Git mode/chmod | Git mode/chmod |
| Encoding | Console and file output | UTF-8 | UTF-8 |
| Unicode paths | Accented directory names | Accented directory names | Accented directory names |

CI should use native runners for each OS. Windows tests run in emulated Bash do not replace CMD/PowerShell launcher tests; likewise, Linux tests do not prove shell scripts are macOS-compatible.

If a platform is outside the support scope, state that explicitly in release docs instead of letting users guess.

## 18. Avoiding Nondeterministic Tests

Contract tests often fail intermittently when they depend on external environments or mutable data.

Principles:

- Use fixed data fixtures.
- Use a separate temp directory per test.
- Never call production APIs.
- Do not depend on test execution order.
- Avoid fixed ports when dynamic ports can be allocated.
- Do not depend on system clocks or exact timestamps.
- Enforce finite timeouts.
- Capture output and diagnostics on failure.
- Clean up child processes, temp files, and mock servers after tests.
- Control locale, timezone, and profile explicitly.

If a command calls a backend, use a test server or managed container in CI. Only mock HTTP at the right layer; process contract tests should still go through real HTTP in an isolated environment when HTTP is part of script-observed behavior.

Do not enable blanket retries on failing tests to mask flaky behavior. Retries may help for certain external dependencies, yet the initial failure and root cause must still be recorded.

## 19. Actionable Contract Test Failure Reports

When a test fails, provide enough information to reproduce it:

- Command executable and arguments.
- Working directory.
- Configured environment variables, excluding secrets.
- Exit code or timeout state.
- stdout and stderr.
- Expected file path.
- Actual file state.
- OS, JDK, and Spring Shell version under test.

Never dump the entire environment because it may contain credentials. Use an allowlist of safe variable names and replace secrets with `<redacted>`.

Example failure report:

~~~text
CLI contract failed: report export
OS: Linux
JDK: 21
Working directory: /tmp/cli-contract-381
Command: bin/support-cli report export --format csv --output "/tmp/cli-contract-381/report output.csv"
Expected exit code: 0
Actual exit code: 2
Timed out: false
stdout:
Export started
stderr:
Cannot create output file: permission denied
Expected file:
/tmp/cli-contract-381/report output.csv
~~~

This detail distinguishes parser errors, permission errors, launcher bugs, and service failures.

## 20. A Complete Contract Test Flow

A test for a report export script can follow this sequence:

~~~mermaid
flowchart TD
    A[Prepare artifact and script] --> B[Create temp directory]
    B --> C[Set environment and working directory]
    C --> D[Launch real launcher]
    D --> E{Process exits before timeout?}
    E -- No --> F[Terminate process and collect diagnostics]
    E -- Yes --> G[Read exit code, stdout, stderr]
    G --> H{Exit code valid?}
    H -- No --> I[Fail test with process details]
    H -- Yes --> J[Verify file and content]
    J --> K{Side effects valid?}
    K -- No --> I
    K -- Yes --> L[Contract test PASS]
~~~

This sequence ensures tests verify both process results and side effects. Do not stop at exit code 0 when the contract also commits to files or data state.

## 21. Pre-Merge or Pre-Release Checklist

- [ ] Listed real-world scripts and command lines in use.
- [ ] Identified what constitutes the public contract.
- [ ] Have unit tests for business logic.
- [ ] Have Spring Shell tests for command registration and parsing.
- [ ] Contract tests run the real launcher or script.
- [ ] Arguments are passed as separate elements.
- [ ] Success and failure exit codes are verified.
- [ ] stdout and stderr are verified independently.
- [ ] Finite timeouts and process cleanup are enforced.
- [ ] Output files are verified for location, encoding, and schema.
- [ ] Paths containing spaces and Unicode are tested.
- [ ] Working directory and environment/profile handling are tested.
- [ ] No secrets or production data are used.
- [ ] Interactive scripts are tested if included in the supported contract.
- [ ] Packaged/extracted artifacts are executed directly.
- [ ] CI runs on all officially supported operating systems.
- [ ] Dynamic outputs are compared selectively.
- [ ] Diagnostics do not expose environment secrets.
- [ ] Post-upgrade differences are evaluated before updating baselines.

## 22. Self-Check

**Question 1.** Why is calling a command method directly insufficient for testing a script's contract?

**Answer hint:** It bypasses the launcher, process arguments, working directory, environment, exit codes, and filesystem that scripts actually interact with.

**Question 2.** When should you invoke the real launcher instead of calling the JAR with ProcessBuilder?

**Answer hint:** When the launcher is the entrypoint used by users or schedulers and forwarding arguments, environment, working directory, or exit status is part of the contract.

**Question 3.** Why should stdout and stderr be kept separate?

**Answer hint:** stdout may carry data consumed by scripts; stderr is for diagnostics. Merging them can corrupt machine-readable output and hide stream-routing bugs.

**Question 4.** Why should ProcessBuilder accept a list of arguments?

**Answer hint:** Each element preserves argument boundaries, avoiding quoting bugs and reducing injection risks when paths or values contain spaces.

**Question 5.** Is exit code 0 enough to prove an export command succeeded?

**Answer hint:** No, if the contract also requires creating a file at the right path with the right encoding and schema. Side effects must be verified.

**Question 6.** Why do tests need timeouts and process cleanup?

**Answer hint:** Commands can hang due to prompts, deadlocks, or dependencies. Timeouts and cleanup prevent the test suite from hanging and leaving orphan processes.

**Question 7.** How do contract tests differ from Spring Shell test APIs?

**Answer hint:** Spring Shell test APIs test commands inside the context; contract tests launch the real executable/launcher to test process and script boundaries.

**Question 8.** Why must tests run on every supported OS?

**Answer hint:** Launchers, shell quoting, line endings, permissions, paths, and consoles differ across Windows, Linux, and macOS.

## Conclusion

CLI contract testing confirms that a Spring Shell tool behaves properly when invoked the way scripts and users actually call it. Start from real-world scripts, identify command lines and commitments around exit codes, output, environment, working directory, and side effects. Use Spring Shell tests for commands in context and process contract tests to run the real launcher or artifact.

A reliable contract suite preserves argument boundaries, verifies stdout/stderr separately, enforces timeouts, cleans up processes, and verifies created files or state. Run the suite on every declared supported OS and compare before/after behavior across upgrades. When contracts are verified automatically, framework or launcher changes catch regressions before real operational scripts are impacted.

## References

- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Shell 4.0.3 — ShellTestClient API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellTestClient.html)
- [Spring Shell 4.0.3 — ShellAssertions API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/test/ShellAssertions.html)
- [Java SE 21 — ProcessBuilder API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html)
- [Java SE 21 — Process API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Process.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [Git — gitattributes and line endings](https://git-scm.com/docs/gitattributes.html)
