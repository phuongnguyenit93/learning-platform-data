# Avoiding Interactive Prompt Waits in Automated Mode

A CLI running in CI/CD, a cron job, or an OS script needs to receive all required data from arguments, configuration, or environment variables, execute, and exit. If the application still launches an interactive command loop or waits for terminal input, the automated job can hang, time out, or fail to complete.

In Spring Shell, you must configure the appropriate runner and design commands so they do not require interactive input during automated runs. Starting in Spring Shell 3.3, `InteractiveShellRunner` is disabled by default while `NonInteractiveShellRunner` is enabled by default. However, you should set properties explicitly per environment so behavior does not depend on version defaults or other profiles.

This lesson focuses on preventing the REPL and prompts from blocking automation processes, supplying complete inputs to commands, separating CI configuration, and testing the application without an interactive terminal.

## 1. Why Can an Automated Process Hang Waiting?

In a live terminal session, prompting is natural communication: the application asks for missing information and the user replies. In CI/CD or cron jobs, there is usually no person sitting at a terminal to respond.

Situations that can cause a process to wait:

- `InteractiveShellRunner` is enabled and opens the REPL when the application does not run a one-shot command.
- A command calls an API that reads lines from the terminal or displays a prompt to ask for missing values.
- A business flow waits for confirmation such as "Are you sure you want to delete?".
- A script runs a command that needs information the command does not accept via options or configuration.
- Tests start the interactive shell in an environment without a terminal.

Two layers need to be addressed here:

1. **Application execution mode:** select the non-interactive runner and disable the interactive runner in automated environments.
2. **Command design:** do not request terminal input or direct confirmation; all required data must be supplied before the command executes.

Disabling the interactive runner alone is not enough if the business code itself still invokes prompts or reads stdin.

## 2. Configuring the Non-Interactive Runner

Spring Shell provides three properties that control runners:

| Property | Runner | Purpose |
|---|---|---|
| `spring.shell.interactive.enabled` | `InteractiveShellRunner` | Enable/disable the REPL |
| `spring.shell.noninteractive.enabled` | `NonInteractiveShellRunner` | Enable/disable executing commands from startup arguments |
| `spring.shell.script.enabled` | `ScriptShellRunner` | Enable/disable executing `@`-prefixed script files |

In Spring Shell 3.3.x, the defaults are:

| Runner | Default |
|---|---:|
| Interactive | `false` |
| Non-interactive | `true` |
| Script | `false` |

In versions up to 3.2.x, all three runners were enabled by default. Therefore, explicit configuration is especially useful when an application supports multiple versions or is being upgraded.

### 2.1. Configuration for One-Shot Command Execution

In an automation environment that only invokes commands via startup arguments, you can use:

```yaml
# application-ci.yml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: false
```

This configuration states clearly:

- Do not open the REPL.
- Allow receiving commands from process arguments.
- Do not enable the script runner if the job does not run script files.

Example invoking a single command:

```bash
java -jar project-cli.jar report export --format=json --output=report.json
```

The application accepts the command, executes it, and exits. There is no step asking the user for further input.

If the application uses script files, set `spring.shell.script.enabled=true` instead of disabling the script runner.

### 2.2. Configuration via application.properties

You can use the corresponding key-value syntax:

```properties
spring.shell.interactive.enabled=false
spring.shell.noninteractive.enabled=true
spring.shell.script.enabled=false
```

Keep automation settings in a dedicated profile, such as `ci`, `batch`, or `production-cli`, to avoid accidentally enabling prompts in background jobs.

## 3. Separating Configuration by Environment

An application may need prompts when engineers run it locally while requiring non-interactive execution in CI. Use profiles to make each environment's intent explicit.

Default local configuration may enable interactive mode:

```yaml
# application.yml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: false
```

CI configuration overrides interactive mode:

```yaml
# application-ci.yml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: false
```

When activating the `ci` profile, properties in that profile override the corresponding settings:

```bash
java -jar project-cli.jar --spring.profiles.active=ci report export --format=json
```

In a pipeline, you can set the profile via an environment variable:

```bash
SPRING_PROFILES_ACTIVE=ci java -jar project-cli.jar report export --format=json
```

If the pipeline invokes the application through a wrapper script, set the profile and properties in one consistent place so every job follows the same rules.

## 4. Overriding with Environment Variables

Spring Boot supports relaxed binding for properties. The environment variable forms of the three runner properties are:

| Property | Environment variable |
|---|---|
| `spring.shell.interactive.enabled` | `SPRING_SHELL_INTERACTIVE_ENABLED` |
| `spring.shell.noninteractive.enabled` | `SPRING_SHELL_NONINTERACTIVE_ENABLED` |
| `spring.shell.script.enabled` | `SPRING_SHELL_SCRIPT_ENABLED` |

Example on Linux or macOS:

```bash
SPRING_SHELL_INTERACTIVE_ENABLED=false \
SPRING_SHELL_NONINTERACTIVE_ENABLED=true \
SPRING_SHELL_SCRIPT_ENABLED=false \
java -jar project-cli.jar report export --format=json
```

Example on Windows PowerShell:

```powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
$env:SPRING_SHELL_NONINTERACTIVE_ENABLED = "true"
$env:SPRING_SHELL_SCRIPT_ENABLED = "false"

java -jar .\project-cli.jar report export --format=json
```

Environment variables fit well when the CI system manages configuration through secrets, variables, or job environments. These values must be set inside the exact job or container running the CLI; do not assume variables are forwarded to child processes if the CI runner does not configure that.

## 5. Supplying Complete Data via Options and Arguments

An automated command should accept all required data from options or arguments. It should not wait until execution time to ask the user for missing values.

Example report export command:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    @Command(
        command = "report export",
        description = "Export report in the selected format"
    )
    public String export(
            @Option(longName = "format", required = true)
            String format,
            @Option(longName = "output", required = true)
            String output) {

        // Call the application service to generate the report file.
        return "Exported " + format + " report to " + output;
    }
}
```

Automated invocation:

```bash
java -jar project-cli.jar report export --format=json --output=report.json
```

If a required option is missing, the parser or binder can return an error before the method is invoked. This is the right behavior for automation: the job gets a clear error and can stop instead of waiting for user input.

For values that can have a safe default, declare an explicit default value. For values that must be decided per run, mark them required and force the caller to supply them.

Do not assign arbitrary default values to critical data such as deployment environment, account ID, or target path. A wrong default can cause a job to operate on the wrong resource.

## 6. Avoiding Prompts and Terminal Reads Inside Commands

Disabling `InteractiveShellRunner` only prevents the shell from opening the REPL. It does not automatically disable arbitrary code that reads input.

Example to avoid in commands used by automation:

```java
public void deleteProject(String projectId) {
    System.out.print("Are you sure you want to delete? (y/n): ");
    // Read the answer from the terminal...
}
```

In CI, there is no user to answer this question. The process may hang indefinitely, hit EOF, or fail depending on how input is read and the environment.

Instead, move the decision into an explicit option:

```text
project delete --id=42 --confirm
```

A command can require `--confirm` for destructive operations. If the confirmation flag is missing, fail and exit:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;

@Command(command = "project delete")
public String delete(
        @Option(longName = "id", required = true) String id,
        @Option(longName = "confirm", defaultValue = "false") boolean confirm) {

    if (!confirm) {
        throw new IllegalArgumentException(
            "Delete operation requires --confirm"
        );
    }

    // Call the service to delete the project.
    return "Deleted project " + id;
}
```

In a live terminal session, you can provide a separate interactive command to ask for confirmation. For automation, the caller must pass `--confirm` explicitly. This ensures logs and scripts show the exact decision that was made.

Never treat the absence of stdin as automatic confirmation. If confirmation is missing, abort the operation.

## 7. Do Not Use Multi-Step Prompts in Automated Flows

Some CLIs include multi-step wizards to collect information, select configurations, or confirm actions. Wizards help new users, but are poorly suited for automation.

For example, an interactive flow might ask:

1. Choose environment.
2. Choose project.
3. Choose format.
4. Confirm file overwrite.

For an automated job, turn those answers into explicit options:

```bash
java -jar project-cli.jar deploy \
  --environment=staging \
  --project=payments \
  --format=zip \
  --overwrite=false
```

Named options make it clear to anyone reading the script what the job will do. When adding a new required field, the command should fail if the caller has not supplied it rather than falling back to a wizard.

If you need to support both a wizard and automation, separate input collection from business execution:

- The interactive flow prompts the user and builds a structured request.
- The non-interactive flow builds the request from options, arguments, or a configuration file.
- Both call the same application service to perform the business logic.

This keeps deployment or export logic independent of the terminal.

## 8. Running Script Files Without Opening a Prompt

When you need to execute multiple commands sequentially, you can use `ScriptShellRunner`. The script runner accepts arguments prefixed with `@` and reads commands from the file.

Example `release.shell` file:

```text
project validate --id=42
project export --id=42 --format=json --output=project-42.json
project publish --id=42 --confirm
```

Enable the script runner while keeping interactive mode disabled:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: true
```

Run the script:

```bash
java -jar project-cli.jar @release.shell
```

Each line in the script must contain all required options and arguments so the command runs without asking for additional input. If any command in the script triggers a prompt, the entire process can still block even though the interactive runner is disabled.

When using scripts in a pipeline, verify how your deployed Spring Shell version handles mid-script errors, execution order, and exit codes. If a job must stop immediately when one step fails, verify that policy with integration tests or orchestrate individual commands in the CI script.

## 9. Distinguishing Runners from InteractionMode

`spring.shell.interactive.enabled` enables or disables the runner that opens the REPL. `InteractionMode` is a command-level mechanism in the legacy annotation model that governs which modes a command is allowed to run in.

| Mechanism | Scope | Role |
|---|---|---|
| `spring.shell.interactive.enabled` | Application-wide | Enable/disable the interactive runner |
| `spring.shell.noninteractive.enabled` | Application-wide | Enable/disable the runner for single-shot command execution |
| `@ShellMethod(interactionMode = ...)` | Single legacy command | Restrict a command by interaction mode |
| Prompts or stdin reads in code | Command implementation | Can wait for input regardless of which runner launched the shell |

Do not use `InteractionMode` as a replacement for runner properties. Also do not assume that a command marked non-interactive automatically avoids prompting; the command implementation itself must still honor the non-interactive contract.

When using the newer declarative annotations, check the API for your exact Spring Shell version before applying annotations or attributes carried over from the legacy model.

## 10. Testing to Catch Unintended Prompts

Commands should be tested under both conditions: with an interactive terminal and without an interactive terminal.

### 10.1. Testing ApplicationContext with Interactive Disabled

In tests that do not need a REPL, set the properties explicitly:

```java
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = {
    "spring.shell.interactive.enabled=false",
    "spring.shell.noninteractive.enabled=true",
    "spring.shell.script.enabled=false"
})
class ReportCommandsTests {
    // Test services or commands using the project's test fixtures.
}
```

The goal is to ensure the test context does not launch an unintended terminal input loop. If a test needs to verify real prompts, use a dedicated test with simulated input and an explicit timeout.

### 10.2. Testing the Process in a No-TTY Environment

An integration test can launch the JAR as a child process with stdin closed or detached from a terminal. Verify the following points:

- A command with complete options finishes cleanly.
- Missing required options return a clear error.
- No confirmation or wizard prompts appear.
- The process exits within a bounded timeout.
- The exit code reflects success or failure.
- Output and error output can be captured by CI.

Do not check only that the application does not print `shell:>`; a command can still block reading stdin without printing a prompt. Set a timeout on tests to catch hanging processes.

### 10.3. Testing Scripts and Direct Commands Separately

If the application supports both non-interactive and script runners, test both execution paths separately:

```bash
java -jar project-cli.jar project list
java -jar project-cli.jar @smoke-test.shell
```

Do not infer that because a command works directly, a script will necessarily work too. Scripts add file reading, line-by-line parsing, and error handling during execution.

## 11. Checklist Before Putting a CLI into CI/CD

- [ ] Disable `spring.shell.interactive.enabled` in the automation profile.
- [ ] Enable `spring.shell.noninteractive.enabled` if running commands via arguments.
- [ ] Enable `spring.shell.script.enabled` only when the job actually uses script files.
- [ ] Check default values if the application targets Spring Shell prior to 3.3.
- [ ] Provide all required options and arguments directly in the invocation.
- [ ] Do not call prompts, wizards, or read stdin in automated commands.
- [ ] Use explicit confirmation options for high-impact operations.
- [ ] Never treat missing input as confirmation.
- [ ] Separate business logic from input collection UI.
- [ ] Test the process in a no-TTY environment.
- [ ] Configure timeouts on jobs and integration tests.
- [ ] Verify stdout, stderr, and exit codes.
- [ ] Test direct commands and script files separately.
- [ ] Store runner configuration in managed profiles or environment variables.

## 12. Common Pitfalls

**Relying solely on Spring Shell 3.3 defaults.** Older environments or other profiles may enable interactive mode. Set properties explicitly in CI configuration.

**Disabling interactive mode while commands still ask for input.** The runner does not open a REPL, yet command code may still read stdin or invoke prompts. Move inputs to options, arguments, or configuration.

**Falling back to a wizard when an option is missing.** Automation cannot answer a wizard. Report an input error and terminate the command.

**Enabling the script runner when scripts call interactive commands.** `ScriptShellRunner` does not turn a prompting command into a non-interactive one. Fix the command or provide an automation-friendly execution path.

**Using a single configuration for both local and CI without separating profiles.** Local users may want prompts while pipelines need one-shot runs. Separate profiles to prevent accidental overrides.

**Omitting timeouts.** If a command blocks on an input API or external call, the job can hang indefinitely. Set timeouts at the job level and on blocking I/O operations.

**Treating missing stdin as confirmation.** EOF is not consent. For operations requiring confirmation, require an explicit confirmation option.

**Checking only output and ignoring exit codes.** CI jobs need to know whether the command succeeded or failed. Test and configure error-to-exit-code mapping appropriately.

## 13. Official References

- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): the three runners, enable/disable properties, and default changes starting in 3.3.
- [Spring Shell 3.3.4 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): enabling/disabling the interactive runner and non-interactive command execution.
- [Spring Shell 3.3.0 API — ShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/ShellRunner.html): runner execution contract.
- [Spring Shell 3.3.0 API — ScriptShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/jline/ScriptShellRunner.html): detecting script files via `@`-prefixed arguments.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): configuration via files, profiles, environment variables, and command-line arguments.

For a CLI to run reliably in automation, disable the interactive runner via profiles, enable the appropriate command-handling runner, and supply all data via options or arguments. At the same time, remove prompts from automated execution paths, verify exit codes, and set timeouts so jobs never hang indefinitely.
