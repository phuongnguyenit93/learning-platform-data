# Configuring `spring.shell.interactive.enabled` for the Right Generation

Spring Shell supports two ways to run a CLI: interactive mode opens a REPL session where users enter multiple commands, while non-interactive mode executes a command or script and terminates the run. The `spring.shell.interactive.enabled` property controls runner selection, but **the property's default value and how runners coordinate have changed across Spring Shell generations**.

Therefore, you should not copy an `application.yml` snippet from a Spring Shell 3 project to a Spring Shell 4 project without checking the version. Spring Shell 3.3 changed the defaults relative to 3.2; Spring Shell 4 changed further by choosing a single mode at startup and enabling interactive mode by default. This article helps you identify your exact version line, configure the REPL, single-command execution, or scripts, and verify actual behavior.

## 1. How do interactive and non-interactive differ?

**Interactive mode** maintains an active shell session. The user sees a prompt, enters a command, views the result, and continues entering other commands. This mode fits scenarios requiring help, autocompletion, history, and multi-step operations.

**Non-interactive mode** receives a command from process arguments or a script, executes it, and exits. This suits shell scripts, CI/CD, automation, and single-run tasks.

| Criterion | Interactive | Non-interactive |
|---|---|---|
| Lifecycle | Maintains REPL until the user exits | Executes command/script and finishes |
| Input | User input at the prompt | Process arguments or script file depending on runner/version |
| Help and completion | Usable directly within the session | No Tab/REPL experience like an interactive terminal |
| Suitable scenarios | Manual administration, command exploration, multi-step operations | CI, cron, automation, running commands in pipelines |
| Termination | User exits the shell or application closes context per configuration | Runner finishes command/script and returns control to caller process |

Simply declaring commands in an application does not determine the mode. The mode is selected by the configuration and runners of the Spring Shell version in use.

## 2. Changes across Spring Shell generations

Key milestones to remember:

| Generation | Runner mechanism and defaults | Configuration notes |
|---|---|---|
| 2.1.x | Added support for distinguishing interactive and non-interactive; mode selection based on how the shell is launched and command-line arguments | Read the docs for the exact 2.1.x version; do not mechanically apply the 3.3+ runner property set |
| 3.2.x | `InteractiveShellRunner`, `NonInteractiveShellRunner`, and `ScriptShellRunner` are all enabled by default | Individual runners can be toggled via `spring.shell.interactive.enabled`, `spring.shell.noninteractive.enabled`, and `spring.shell.script.enabled` |
| 3.3.x–3.4.x | Only `NonInteractiveShellRunner` is enabled by default; REPL must be enabled explicitly | Set `spring.shell.interactive.enabled=true` to enable interactive runner; script runner still has its own property |
| 4.x | Mode chosen at startup; interactive mode enabled by default | `spring.shell.interactive.enabled=false` switches to `NonInteractiveShellRunner`; the 3.x three-property runner model is gone |

This is the most noticeable behavioral change when upgrading: the same unconfigured application opens a REPL in Spring Shell 4, whereas a Spring Shell 3.3 application may not open a REPL because the interactive runner is disabled by default.

### Spring Shell 2.1.x

Spring Shell 2.1 introduced built-in support for distinguishing the two modes. The 2.1 documentation describes selecting the mode based on how the application is launched and the command-line arguments. This was the era when command APIs still used annotations like `@ShellMethod`, and commands could declare `interactionMode`.

When maintaining a 2.1.x application, consult the documentation for the exact patch version and test how the runner receives arguments. Do not take the three-runner configuration of Spring Shell 3.3 or properties from Spring Shell 4 to infer default behavior for 2.1.x.

## 3. Spring Shell 3.2.x: all three runners enabled by default

In the 3.2.x line, Spring Shell has three main runners:

- `InteractiveShellRunner`: launches the REPL.
- `NonInteractiveShellRunner`: executes commands from process arguments.
- `ScriptShellRunner`: executes commands inside a script file.

According to the 3.2 documentation, all three runners are enabled by default. Each runner can be controlled via properties:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true
```

The values above illustrate the default state of the 3.2.x line. If you want one specific mode, disable the unnecessary runners to avoid relying on how runners decide to claim arguments or scripts.

Example keeping only the REPL:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: false
    script:
      enabled: false
```

Example keeping only single-command execution:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: false
```

If the application needs to run scripts, enable `script.enabled` according to the docs for your exact version and check the script/argument syntax supported by that runner.

## 4. Spring Shell 3.3.x and 3.4.x: interactive is no longer enabled by default

Starting in Spring Shell 3.3.x, only `NonInteractiveShellRunner` is enabled by default. This means a new application may not open a REPL prompt when run without extra configuration.

To enable interactive mode, set:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

If you want explicit configuration for an application serving only interactive users:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: false
    script:
      enabled: false
```

For applications running commands from scripts or CI, keep the non-interactive runner enabled and do not enable the interactive runner:

```yaml
spring:
  shell:
    interactive:
      enabled: false
    noninteractive:
      enabled: true
    script:
      enabled: false
```

If using `ScriptShellRunner`, enable it separately:

```yaml
spring:
  shell:
    script:
      enabled: true
```

From 3.3.x onward, `ShellRunner` has a new `run(String[] args)` API to receive raw application arguments. Older APIs accepting `ApplicationArguments` are deprecated. This is a runner API change alongside the default change.

### Do not assume runner flags form a mode enum

In 3.3.x–3.4.x, the three properties are flags that enable/disable individual runners. When multiple runners are enabled simultaneously, runner selection depends on input-handling capability and their order. If you want predictable configuration, explicitly identify which runner is needed and disable runners outside your deployment purpose.

## 5. Spring Shell 4.x: interactive enabled by default

Spring Shell 4 changes the execution model. The application selects a single mode from the start instead of maintaining the 3.x model of three independently toggled runners.

Default:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

You can omit this property entirely because `true` is the default. When running the application, Spring Shell launches the interactive shell, typically backed by JLine.

To run a command from process arguments and exit, set:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Example:

```bash
java -jar catalog-cli.jar report-export --format=csv
```

When `interactive.enabled=false`, `NonInteractiveShellRunner` receives the command arguments, executes the command, and terminates the run.

### 3.x properties are no longer how mode is selected in 4.x

Do not copy the following properties from a 3.x configuration to a 4.x application expecting them to keep toggling runners as before:

```yaml
spring:
  shell:
    noninteractive:
      enabled: true
    script:
      enabled: true
```

In Spring Shell 4, control the mode with `spring.shell.interactive.enabled`. The non-interactive runner can process either a single command or a script file; a script file is specified by prefixing the filename with `@` in process arguments.

Example running a script:

```bash
java -jar catalog-cli.jar @commands.txt
```

The `commands.txt` file contains one command per line:

```text
help
report-export --format=csv
system-status
```

Ensure `spring.shell.interactive.enabled=false` when using this execution method. If interactive mode stays at its default, the application will launch the REPL according to the selected mode instead of using the non-interactive runner to process the script.

## 6. Why not use the same YAML for every major version?

Suppose an older configuration file has:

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

In Spring Shell 3.x, this configuration controls separate runners. When upgrading to Spring Shell 4.x, `interactive.enabled=false` remains meaningful and selects non-interactive mode, whereas `noninteractive.enabled` and `script.enabled` are no longer independent runner-control flags as in the 3.x model.

Conversely, if a 3.3.x application only has:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

this configuration is essential to enable the REPL because 3.3.x does not enable the interactive runner by default. When upgrading to 4.x, `true` still runs interactive mode, except now it is also the default if the property is omitted.

Manage configuration according to the major version of the dependency rather than assuming identical property names imply identical defaults and runner models.

## 7. Configuring by environment profile

An application may need a REPL for manual development and non-interactive mode for CI. You can separate configurations using Spring profiles, provided each profile matches the Spring Shell generation in use.

Example for Spring Shell 4.x:

`application-dev.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

`application-ci.yml`:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Select the profile at launch:

```bash
java -jar catalog-cli.jar --spring.profiles.active=dev
```

or:

```bash
java -jar catalog-cli.jar --spring.profiles.active=ci report-export --format=csv
```

If the application configures `setAddCommandLineProperties(false)` as discussed in the lesson on separating Boot and Spring Shell arguments, do not use `--spring.profiles.active=...` after the JAR name to select a profile. Instead, set the profile via the `SPRING_PROFILES_ACTIVE` environment variable, a Java System Property before `-jar`, or another configuration mechanism permitted by the application.

For Spring Shell 3.3.x, the interactive profile must enable `interactive.enabled=true`; the non-interactive profile keeps that runner off and uses the corresponding runner. For 3.2.x, evaluate all three runners and set the flags explicitly in each profile.

## 8. Selecting mode via environment variable or JVM argument

Spring Boot externalized configuration allows setting properties via environment variables or Java System Properties. This is useful when the same artifact is deployed across multiple environments.

With Spring Shell 4.x, the property:

```text
spring.shell.interactive.enabled=false
```

can be set via an environment variable:

```bash
SPRING_SHELL_INTERACTIVE_ENABLED=false java -jar catalog-cli.jar report-export --format=csv
```

Or via a Java System Property before `-jar`:

```bash
java -Dspring.shell.interactive.enabled=false -jar catalog-cli.jar report-export --format=csv
```

PowerShell:

```powershell
$env:SPRING_SHELL_INTERACTIVE_ENABLED = "false"
java -jar .\catalog-cli.jar report-export --format=csv
```

Environment variable names follow Spring Boot's relaxed binding rules: dots become underscores, uppercase is used, and hyphens are also normalized to underscores.

For Spring Shell 3.x, the corresponding environment variables can be `SPRING_SHELL_INTERACTIVE_ENABLED`, `SPRING_SHELL_NONINTERACTIVE_ENABLED`, and `SPRING_SHELL_SCRIPT_ENABLED`. Only use the corresponding runner variables when the application actually runs 3.x.

## 9. Checking the Spring Shell version before changing configuration

Before editing YAML, verify the actual dependency on the runtime classpath. Do not guess Spring Shell from the Spring Boot version because an application may pin its own version or use a BOM.

With Maven:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.shell:*
```

With Gradle:

```bash
./gradlew dependencyInsight --dependency spring-shell --configuration runtimeClasspath
```

Then determine the line:

- `2.1.x`: check the 2.1.x mode detection documentation.
- `3.2.x`: account for all three runners enabled by default.
- `3.3.x` or `3.4.x`: explicitly enable interactive if a REPL is needed.
- `4.x`: interactive is default; set `interactive.enabled=false` for non-interactive.

If the dependency tree shows multiple Spring Shell modules with differing versions, resolve dependency management before drawing conclusions about runner behavior. A classpath mixing major versions can cause configuration or linkage errors that are hard to diagnose.

## 10. Testing the mode in a realistic environment

Test launching with no arguments, with command arguments, and with a script. The same JAR file can behave differently solely because a different profile or property was loaded.

| Version | Test configuration | Run command | Result to verify |
|---|---|---|---|
| 3.2.x | All three runners enabled by default | Run JAR without arguments | Interactive runner can open REPL per runner selection mechanism |
| 3.2.x | Only interactive enabled | Run JAR without arguments | Opens REPL |
| 3.3.x–3.4.x | Default configuration | Run JAR without arguments | Does not open REPL by default; non-interactive runner is the default enabled runner |
| 3.3.x–3.4.x | `interactive.enabled=true` | Run JAR without arguments | Opens REPL |
| 3.3.x–3.4.x | Interactive off, non-interactive on | Run JAR with command | Executes command once |
| 4.x | `interactive.enabled=true` or omitted | Run JAR without arguments | Opens REPL |
| 4.x | `interactive.enabled=false` | Run JAR with command | Executes command and exits |
| 4.x | `interactive.enabled=false` | Run JAR with `@commands.txt` | Executes commands in file and exits |

With 3.x, if multiple runners are enabled, check how runners claim argument handling on your exact minor version. Do not only verify that the property binds; verify which mode actually starts.

### Checking in automated tests

When creating an `ApplicationContext` in tests, an interactive runner can wait for input and hang the test. Test configuration should select non-interactive mode or exclude the interactive runner from the context.

Example test profile for Spring Shell 4:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

With Spring Shell 3.3.x, test configuration should also avoid enabling the interactive runner; set `spring.shell.interactive.enabled=false` and keep the non-interactive runner according to test goals. With 3.2.x, disable both interactive and script runners if the test only needs to initialize the context.

Do not use `@SpringBootTest` to create a context with an interactive REPL in automated tests unless there is an explicit mechanism to supply input and terminate the shell.

## 11. Common errors when upgrading

| Symptom | Common cause | Resolution |
|---|---|---|
| Upgraded from 3.2 to 3.3 and REPL does not open | From 3.3 onward only the non-interactive runner is enabled by default | Set `spring.shell.interactive.enabled=true` |
| Upgraded from 3.4 to 4 and application opens REPL unexpectedly | Spring Shell 4 enables interactive by default | Set `spring.shell.interactive.enabled=false` for scripts/CI |
| Copied `noninteractive.enabled` and `script.enabled` to 4.x | That is the 3.x independent-runner model | Select mode via `interactive.enabled` in 4.x |
| Old scripts fail to run after major upgrade | 3.x script runner mechanism differs from 4.x runner/script input | Read the migration guide and switch to script syntax supported by the new version |
| Tests hang when creating ApplicationContext | Interactive runner waits for terminal input | Disable interactive in the test profile or replace the runner |
| Command with `interactionMode` no longer compiles | The `InteractionMode` API was removed in 4.x | Remove mode declarations on commands; mode is chosen by the application at startup |
| Passed command arguments yet still seeing prompt | Mode config mismatches version or profile was not loaded | Check dependency tree, property sources, and active runner mode |

## 12. Generation-specific configuration checklist

- [ ] Identified the exact Spring Shell version on the runtime classpath.
- [ ] Classified the application as 2.1.x, 3.2.x, 3.3–3.4.x, or 4.x.
- [ ] Avoided inferring `interactive.enabled` defaults from another major version.
- [ ] For 3.2.x, accounted for interactive, non-interactive, and script runners.
- [ ] For 3.3–3.4.x, explicitly enabled interactive when a REPL is needed.
- [ ] For 4.x, left interactive default for REPL or set `interactive.enabled=false` for one-shot/script.
- [ ] Did not carry over 3.x `noninteractive.enabled` and `script.enabled` to 4.x as if they still control independent runners.
- [ ] Adapted scripts to the syntax supported by your major version's runner.
- [ ] Configured dev, CI, and test profiles with separate, version-appropriate mode settings.
- [ ] Tested launching with no arguments, with command arguments, and with scripts.
- [ ] Verified `ApplicationContext` and process terminate with the expected lifecycle.

## References

1. [Spring Shell 4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html) – runners, interactive/non-interactive modes, and `spring.shell.interactive.enabled`.
2. [Spring Shell 4 – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) – interactive default changes and mode selection in 4.x.
3. [Spring Shell 3.3 – Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html) – the three runners and the default enabling only the non-interactive runner from 3.3.x.
4. [Spring Shell 3.3 – Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html) – enabling the interactive runner to use the REPL.
5. [Spring Shell 3.2 – Reference Documentation](https://docs.spring.io/spring-shell/docs/3.2.0-SNAPSHOT/docs/) – all three runners enabled by default and individual control properties.
6. [Spring Shell 2.1 – Execution](https://docs.spring.io/spring-shell/docs/2.1.15/site/reference/htmlsingle/) – history of distinguishing interactive/non-interactive since 2.1.x.
7. [Spring Shell 4 – `NonInteractiveShellRunner` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html) – running a single command or script file via process arguments.

Always start by confirming the exact Spring Shell version before choosing configuration. The `spring.shell.interactive.enabled` property keeps the same name across generations, but its default and runner model change: 3.3.x switched to non-interactive by default, whereas 4.x returned to interactive by default and uses `false` to select non-interactive mode. Testing the actual mode on the target artifact is the final step to ensure configuration matches the deployment environment.
