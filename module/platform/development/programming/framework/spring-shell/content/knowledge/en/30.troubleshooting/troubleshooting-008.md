# Completion Does Not Work Because the Runner Does Not Use JLine

A Spring Shell application can start up cleanly, run commands normally, and even have a `ValueProvider` or `CompletionProvider` declared, yet pressing Tab still produces no suggestions. A common cause is that the application is running with a shell runner that does not integrate JLine.

Completion consists of two distinct parts:

1. **Suggestion source:** Spring Shell identifies available commands, options, and fillable values. This part uses the command registry, completion resolver, or providers.
2. **Input experience:** a line editor intercepts the Tab key, inspects the current line, asks Spring Shell for candidates, and displays proposals. In Spring Shell, this interactive Tab experience is provided by a JLine-backed shell.

A provider only generates the list of candidates. It does not install Tab key handling or turn a non-interactive runner into a REPL. Therefore, inspect the active runner and dependencies before changing provider logic.

## 1. Understand the Flow of a Tab Keypress

When a user types `inventory deploy --environment de` and presses Tab in a JLine-backed interactive shell, the high-level flow is:

~~~text
User presses Tab
        |
        v
JLine line editor captures key and current line
        |
        v
Parser determines cursor position and current token
        |
        v
Spring Shell queries command, options, and completion providers
        |
        v
Completion proposals are returned
        |
        v
JLine displays suggestions or completes the token
~~~

If the application only runs a command from process arguments, executes a script, or uses a console runner without JLine, the interactive input pipeline above does not exist. Spring Shell can still parse and execute commands, but there is no JLine line editor to handle Tab.

Distinguish these three capabilities:

| Capability | Function | Requires JLine Interactive Runner? |
|---|---|---|
| Command completion in REPL | Press Tab to suggest command names and options | Yes |
| Option value completion | Suggest enums, files, environments, or domain values while typing in REPL | Yes |
| Completion at Bash prompt | Press Tab in the OS terminal before launching the command | Uses Bash completion script; not the JLine REPL |

Do not use the result of one completion mechanism to assume another is working.

## 2. Identify the Spring Shell Version and Active Runner

First check the actual runtime version. Runner configuration in Spring Shell 3.x differs significantly from 4.x.

### 2.1. Spring Shell 3.3.x

Spring Shell 3.3 provides three runners:

- `InteractiveShellRunner`: opens an interactive REPL backed by JLine.
- `NonInteractiveShellRunner`: executes a command from process arguments and exits.
- `ScriptShellRunner`: reads and executes scripts via Spring Shell's script mechanism.

An important change starting in 3.3.x is that only `NonInteractiveShellRunner` is enabled by default. Versions up to 3.2.x enabled runners more broadly by default. Thus, an application upgraded to 3.3 may still run one-shot commands while no longer opening a REPL automatically.

To enable the REPL, configure:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
~~~

When running the application without passing a command in process arguments, `InteractiveShellRunner` can open a shell session where users enter commands and use Tab completion.

If the application needs both a REPL and automated command/script execution, enable the runners appropriate for your deployment workflow. Do not blindly disable non-interactive mode if pipelines or scripts depend on it.

Runner properties in 3.3.x:

| Property | Purpose |
|---|---|
| `spring.shell.interactive.enabled` | Enable/disable `InteractiveShellRunner` |
| `spring.shell.noninteractive.enabled` | Enable/disable `NonInteractiveShellRunner` |
| `spring.shell.script.enabled` | Enable/disable `ScriptShellRunner` |

Properties can be set in `application.yml`, profiles, environment variables, or Spring Boot launch arguments. Example using an environment variable:

~~~powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "true"
java -jar .\inventory-shell.jar
~~~

On Bash:

~~~bash
SPRING_SHELL_INTERACTIVE_ENABLED=true java -jar inventory-shell.jar
~~~

If you only want it enabled in development, place the setting in a dedicated profile:

~~~yaml
# application-dev.yml
spring:
  shell:
    interactive:
      enabled: true
~~~

Launch with the profile:

~~~bash
java -jar inventory-shell.jar --spring.profiles.active=dev
~~~

Once the REPL opens, try `help`, type part of a command name, and press Tab. If built-in commands and options are suggested, the runner and JLine are working; only then should you debug custom providers.

### 2.2. Spring Shell 4.x

Spring Shell 4 changes packaging and runner selection. `spring-shell-core` no longer depends on JLine. The three primary implementations are:

- `SystemShellRunner`: interactive shell based on JDK's `java.io.Console`.
- `JLineShellRunner`: interactive shell based on JLine.
- `NonInteractiveShellRunner`: executes a command or script without opening an interactive REPL.

`SystemShellRunner` can read commands interactively, but it does not provide JLine features such as history, Tab completion, and rich text formatting. Seeing a prompt and typing commands successfully therefore does not prove the application is using JLine.

In Spring Boot, the simplest way to get JLine configuration is to use the Spring Shell starter:

~~~xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-starter</artifactId>
</dependency>
~~~

With Gradle:

~~~groovy
dependencies {
    implementation("org.springframework.shell:spring-shell-starter")
}
~~~

The Spring Shell starter provides interactive JLine configuration. If the application uses individual core modules directly, add the JLine module:

~~~xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-jline</artifactId>
</dependency>
~~~

With Gradle:

~~~groovy
dependencies {
    implementation("org.springframework.shell:spring-shell-jline")
}
~~~

In applications not using Spring Boot or managing runner configuration manually, in addition to the JLine dependency you must register `JLineShellRunner` as the active runner. Simply adding JLine to the classpath while still launching another runner will not enable Tab completion.

Spring Shell 4 requires the Spring Boot 4/Spring Framework 7 platform when using Spring Boot integration. Do not mix Spring Shell 4 dependencies into a Spring Boot 3 application just to get JLine; follow the appropriate migration guide to upgrade.

The `spring.shell.interactive.enabled` property in 4.x defaults to `true`. Setting it to `false` switches the application to non-interactive mode to run commands from process arguments and exit:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

This setting is appropriate for jobs or automation. It is not a fix for Tab completion inside a REPL because it disables the REPL itself.

### 2.3. Quick Comparison by Version

| Aspect | Spring Shell 3.3.x | Spring Shell 4.x |
|---|---|---|
| Interactive JLine runner | `InteractiveShellRunner` | `JLineShellRunner` |
| Basic console runner | No equivalent runner in the 3.3.x runner set | `SystemShellRunner` |
| Non-interactive runner | `NonInteractiveShellRunner` | `NonInteractiveShellRunner` |
| Interactive default | Only non-interactive runner enabled by default | Interactive mode enabled by default |
| How to enable JLine | Enable `spring.shell.interactive.enabled=true` and use Spring Shell configuration/dependencies with JLine | Use the starter with JLine or add `spring-shell-jline` and select `JLineShellRunner` |
| Command annotations | `@ShellComponent`, `@ShellMethod`, `@ShellOption` | `@Command`, `@Option`, `@Argument` |

When troubleshooting, do not copy 3.x runner configuration straight into 4.x without checking the migration guide.

## 3. Check Dependencies for JLine

A project can declare Spring Shell core yet omit the JLine module. Commands still register and run because the command registry is independent of the JLine line editor.

With Maven, inspect the dependency tree:

~~~bash
./mvnw dependency:tree -Dincludes=org.springframework.shell
~~~

With Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Look for artifacts matching your active version:

| Artifact | Role |
|---|---|
| `spring-shell-starter` | Spring Shell starter for Spring Boot apps; in 4.x provides interactive JLine configuration |
| `spring-shell-core` | Core APIs, command model, and functionality independent of JLine |
| `spring-shell-jline` | JLine integration, line editor, and interactive completion in 4.x |
| `spring-shell-core-autoconfigure` | Auto-configuration for core in the 4.x module layout |

Artifact names and dependency relationships vary across major versions. Use the BOM or dependency management of the matching Spring Shell release to avoid mixing versions across modules.

If the dependency tree contains only core without JLine, check whether the application intentionally uses `SystemShellRunner`. If your goal is Tab completion in the REPL, add JLine and configure the appropriate runner.

## 4. Confirm the Application Runs in an Interactive Terminal

JLine requires a suitable terminal I/O environment. Several launch methods deprive the application of an interactive terminal:

- Running a one-shot command via process arguments and exiting.
- Redirecting standard input or output to files or pipes.
- Running inside a CI environment that does not allocate a pseudo-terminal.
- Running from an IDE console that does not forward control keys properly.
- Launching a non-interactive runner or `SystemShellRunner` while expecting JLine features.

Verify using a real terminal:

1. Open PowerShell/Windows Terminal, Bash, or your OS's native terminal.
2. Run the JAR without passing a business command at the end of the line.
3. Wait for the Spring Shell prompt to appear.
4. Type part of a known command name, such as `inv`, then press Tab.
5. Try completing options after typing a command name.

Example:

~~~text
shell:>inv<Tab>
inventory

shell:>inventory <Tab>
list
show
deploy
~~~

Actual output depends on your registered commands. If pressing Tab inserts a literal tab character, renders as a control character, or produces no response, check the runner and terminal before editing providers.

`System.console()` returning `null` can indicate an environment without a Java Console, but do not rely on that value alone to judge whether JLine works. JLine can construct a terminal through its own mechanisms. A better check is verifying dependencies/runners and testing directly in an interactive terminal.

## 5. Test Built-in Completion Before Custom Providers

Spring Shell can suggest registered command and option names without any custom provider. Run a few quick checks:

| Input | Expected Result |
|---|---|
| Partial command name | Suggests matching commands |
| Command name plus space | Suggests available options or next arguments |
| Partial option name | Suggests option names |
| Enum option value | Suggests enum values if supported by type and provider |
| File path | Suggests files/directories when using a file provider |

If all built-in suggestions fail, the cause usually lies in the runner, JLine, terminal, or interactive mode.

If command and option name suggestions work yet custom values for a specific option do not appear, then investigate the custom provider.

## 6. Check ValueProvider in Spring Shell 3.x

In Spring Shell 3.x's annotation model, `ValueProvider` generates candidate values for parameters marked with `@ShellOption(valueProvider = ...)`.

Example suggesting deployment environments:

~~~java
import java.util.List;

import org.springframework.stereotype.Component;
import org.springframework.shell.completion.CompletionContext;
import org.springframework.shell.completion.CompletionProposal;
import org.springframework.shell.standard.ValueProvider;

@Component
public class EnvironmentValueProvider implements ValueProvider {

    @Override
    public List<CompletionProposal> complete(
            CompletionContext completionContext) {
        return List.of(
                new CompletionProposal("dev"),
                new CompletionProposal("staging"),
                new CompletionProposal("production"));
    }
}
~~~

Attach the provider to the command parameter:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class DeploymentCommands {

    @ShellMethod(key = "inventory deploy")
    public String deploy(
            @ShellOption(valueProvider = EnvironmentValueProvider.class)
            String environment) {
        return "Deploying to " + environment;
    }
}
~~~

With the JLine REPL active, test:

~~~text
shell:>inventory deploy --environment <Tab>
dev
staging
production
~~~

If the provider queries a database or API for values, add debug-level logging inside `complete()` to confirm whether it is invoked. Never log passwords, tokens, or sensitive data in completion logs.

Check the following:

- Is the provider registered as a Spring bean?
- Does `@ShellOption` reference the exact provider class?
- Does `complete()` return a list of `CompletionProposal` items?
- Is the completion context positioned at the parameter handled by this provider?
- Does the provider throw an exception when fetching data?
- Is the JLine runner actually active?

A provider returning an empty list is not a runner failure. Conversely, if a provider returns a full list while the runner lacks JLine, users still will not get a Tab experience in the REPL.

## 7. Check CompletionProvider in Spring Shell 4.x

Spring Shell 4 centralizes completion at the command level using `CompletionProvider`. Define the provider as a bean and reference its bean name from `@Command`.

Example:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;

@Configuration
class CompletionConfiguration {

    @Bean
    CompletionProvider environmentCompletionProvider() {
        return completionContext -> List.of(
                new CompletionProposal("dev"),
                new CompletionProposal("staging"),
                new CompletionProposal("production"));
    }
}
~~~

Command using the provider:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DeploymentCommands {

    @Command(
            name = "inventory deploy",
            completionProvider = "environmentCompletionProvider")
    public String deploy(
            @Option(longName = "environment") String environment) {
        return "Deploying to " + environment;
    }
}
~~~

This snippet illustrates Spring Shell 4's new annotation API. Do not use `@ShellComponent`, `@ShellMethod`, or `@ShellOption` from the old model in 4.x code because legacy annotations have been removed.

`CompletionProvider` only returns proposals. The application still needs a JLine-backed interactive runner so users can press Tab and view suggestions.

## 8. Distinguish REPL Tab Completion from Bash Completion

A common source of confusion is when users sit at a Bash/PowerShell prompt expecting Spring Shell to autocomplete the application's commands there.

Example of the two distinct contexts:

~~~text
# Tab inside Spring Shell REPL
shell:>inventory de<Tab>
deploy

# Tab at Bash prompt to complete JAR launch command
$ java -jar inventory-shell.jar inv<Tab>
~~~

The first case is completion inside the REPL, handled by JLine.

The second case is OS shell completion. Spring Shell 3.x includes a built-in command to generate a Bash script:

~~~text
shell:>completion bash
~~~

This script must be sourced into Bash per the command's instructions or your version's documentation. It enables Bash to suggest commands at the OS prompt; it does not add a JLine REPL to a non-interactive process.

According to Spring Shell 3.3 documentation, built-in command-line completion is supported for Bash. If the application runs as one-shot invocations or in scripts, choose the OS shell completion mechanism instead of trying to force a JLine REPL.

## 9. Diagnose by Symptom

| Symptom | Cause to Check | Resolution |
|---|---|---|
| Command runs once and process exits | `NonInteractiveShellRunner` is handling arguments | Enable interactive runner if a REPL is desired |
| No prompt after upgrading to Spring Shell 3.3 | 3.3.x enables only non-interactive runner by default | Set `spring.shell.interactive.enabled=true` |
| Prompt appears but Tab suggests nothing and history is missing | Runner does not use JLine | Use `InteractiveShellRunner` in 3.x or `JLineShellRunner` in 4.x |
| Spring Shell 4 shows prompt without Tab | Using `SystemShellRunner` | Add `spring-shell-jline` or use the starter with JLine |
| Provider is not invoked | Provider not attached properly or completion context mismatch | Check annotations, beans, and cursor position |
| Provider is invoked but shows no suggestions | Empty list returned or query error | Check data and exceptions inside the provider |
| Commands and options complete, but values do not | Custom value provider misconfigured | Check `ValueProvider`/`CompletionProvider` |
| Tab works in REPL but not at Bash prompt | Expecting the wrong completion mechanism | Install the OS shell completion script |
| Works in a real terminal but fails in IDE | IDE console does not forward terminal control sequences | Test in an external terminal or configure a compatible console |
| Works locally but fails in CI | CI does not allocate a terminal/pseudo-terminal | Use non-interactive commands or allocate a PTY if testing REPL |

## 10. Ordered Troubleshooting Workflow

Follow these steps in order to avoid rewriting providers when the root cause is the runner:

1. Identify the actual Spring Shell version.
2. Inspect the dependency tree and verify the JLine module is on the runtime classpath if Tab completion is needed.
3. Identify the active runner: non-interactive, system console, or JLine interactive.
4. For Spring Shell 3.3.x, enable `spring.shell.interactive.enabled=true` in environments requiring a REPL.
5. For Spring Shell 4.x, use the starter with JLine or add `spring-shell-jline` and select `JLineShellRunner`.
6. Launch the application from an interactive terminal without passing a one-shot command if the goal is opening the REPL.
7. Test Tab on built-in command names and options.
8. Only after built-in completion works should you debug custom `ValueProvider` or `CompletionProvider` beans.
9. If Bash prompt completion is desired, generate and load the OS shell completion script.
10. Re-test both interactive and non-interactive modes to ensure existing jobs/scripts still work.

## 11. Post-Fix Verification Matrix

Do not stop testing as soon as you see a prompt. Verify each mode the application supports:

| Scenario | How to Test | Expected Result |
|---|---|---|
| Interactive REPL | Run JAR without a business command | Prompt appears and waits for input |
| Command completion | Type partial command name and press Tab | Command name is suggested |
| Option completion | Type partial option name and press Tab | Valid options are suggested |
| Value completion | Place cursor after an option with a provider and press Tab | Values returned by provider are displayed |
| History | Run a command then press history navigation keys | History works when JLine runner is selected |
| Non-interactive command | Pass command and options via process arguments | Command executes and process exits |
| Script | Run a script using the version's runner mechanism | Lines execute in sequence |
| Bash completion | Source completion script and press Tab at Bash prompt | Bash suggests commands per the script |
| Headless CI without TTY | Run automated command with redirected I/O | Command does not hang waiting on REPL |

Testing commands via `ShellTestClient` or calling methods directly verifies command logic, but does not prove JLine Tab key handling works. Include at least one smoke test via a real terminal or pseudo-terminal for interactive features.

## 12. Example Configurations for Both Goals

### 12.1. Application Prioritizing Operator REPL

For Spring Shell 3.3.x:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
~~~

Ensure starter/JLine dependencies match 3.x. When run with no command, operators get the prompt; when a pipeline passes a command as arguments, the non-interactive runner handles it per configuration.

For Spring Shell 4.x:

~~~groovy
dependencies {
    implementation("org.springframework.shell:spring-shell-starter")
}
~~~

The starter supplies interactive JLine configuration. If assembling modules manually, add `spring-shell-jline` and confirm `JLineShellRunner` is registered as the runner.

### 12.2. Automation-Only Application

If the application is only invoked from CI, cron, or scripts, do not enable a REPL solely for completion. Keep the non-interactive mode appropriate for your version and pass commands via process arguments or scripts:

~~~bash
java -jar inventory-shell.jar inventory report --format csv
~~~

In that setup, completion at the OS prompt requires a Bash script or the OS shell's native completion mechanism. Do not leave automated jobs waiting on an interactive prompt with no human operator.

## 13. Common Wrong Fixes

| Wrong Fix | Why It Fails to Solve the Root Cause | Right Approach |
|---|---|---|
| Rewriting `ValueProvider` repeatedly | Providers do not supply the line editor or Tab key handler | Check the JLine runner first |
| Adding `@Component` to every provider | Bean registration does not change which runner is executing | Debug providers only after built-in completion works |
| Enabling `spring.shell.interactive.enabled=true` in Spring Shell 4 without JLine | May simply activate `SystemShellRunner` | Add `spring-shell-jline` or use the starter |
| Adding JLine while keeping only non-interactive runner | JLine is on classpath but unused for a REPL | Select the interactive JLine runner |
| Disabling non-interactive mode across all environments | Breaks jobs and scripts passing command arguments | Split config by execution target |
| Testing only command methods | Does not test Tab key processing | Add a smoke test via terminal/pseudo-terminal |
| Using `completion bash` to fix REPL Tab | That generates Bash prompt completion | Check the JLine interactive runner |
| Using JLine REPL for automated pipelines | Pipelines can block waiting for input | Use the non-interactive runner |

## 14. Checklist Before Concluding Completion Is Fixed

- [ ] Identified the exact Spring Shell major/minor version.
- [ ] Dependency tree includes the matching JLine module when Tab completion is required.
- [ ] Active runner is a JLine-based interactive runner.
- [ ] For Spring Shell 3.3.x, the interactive runner is enabled.
- [ ] For Spring Shell 4.x, `SystemShellRunner` is not mistaken for `JLineShellRunner`.
- [ ] Application is tested in an interactive terminal.
- [ ] Built-in command and option completion work.
- [ ] Custom provider is a bean and attached to the right command/option.
- [ ] Provider returns valid proposals without throwing exceptions.
- [ ] Bash completion is configured separately if OS-prompt completion is required.
- [ ] Non-interactive commands and scripts continue to work after changes.

## 15. Summary

Completion is more than a list of values generated by a provider. To press Tab and see suggestions in the REPL, the application must run inside an interactive shell equipped with the JLine line editor.

In Spring Shell 3.3.x, watch for the runner default change: only `NonInteractiveShellRunner` is enabled by default, so enable `spring.shell.interactive.enabled=true` when a REPL is desired. In Spring Shell 4.x, JLine was decoupled from core; use the Spring Shell starter or add `spring-shell-jline` and select `JLineShellRunner`. `SystemShellRunner` can still accept interactive commands, but it does not offer Tab completion.

Once the runner, dependencies, and terminal are verified, inspect `ValueProvider` or `CompletionProvider`. If the goal is command suggestions at the Bash prompt, configure Bash completion scripts—that is a separate mechanism from Tab inside the Spring Shell REPL.

## References

- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html) — runners, interactive mode, and the property enabling `InteractiveShellRunner`.
- [Spring Shell 3.3.4 — Completion](https://docs.spring.io/spring-shell/reference/3.3/completion.html) — `CompletionResolver`, `ValueProvider`, and Bash completion.
- [Spring Shell 3.3.4 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html) — starter dependencies and interactive runner configuration.
- [Spring Shell 4.0.4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html) — `SystemShellRunner`, `JLineShellRunner`, and `NonInteractiveShellRunner`.
- [Spring Shell 4.0.4 — Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html) — completion in JLine-based shells and custom `CompletionProvider`.
- [Spring Shell — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — separating JLine from core, the `spring-shell-jline` module, runners, and the new command completion model.
