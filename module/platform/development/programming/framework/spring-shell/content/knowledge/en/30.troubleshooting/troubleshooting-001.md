# Application Starts and Exits Due to Mode or Runner Defaults

A Spring Shell application may print the Spring Boot banner, create beans successfully, log `Started ...`, and then immediately close the `ApplicationContext` and terminate the process. If the logs show no startup errors, the cause usually lies in how Spring Shell selects its runner: the application is running in non-interactive mode, the interactive runner has not been enabled, or the runner orchestrating the shell is not registered.

The most common source of confusion is in Spring Shell 3.3.x. Starting from this version, only `NonInteractiveShellRunner` is enabled by default; `InteractiveShellRunner` does not automatically open a REPL unless `spring.shell.interactive.enabled=true` is set. Therefore, an application that previously worked by running `java -jar app.jar` can start up and exit immediately after upgrading from 3.2.x to 3.3.x without any business logic error.

## Identifying the Exact Symptom

First, distinguish between a process that exits normally after completing a runner and an error that prevents the application from starting:

| Symptom | Likely Cause | What to Check |
|---|---|---|
| `Started ...` appears, followed immediately by context closing logs and exit code `0` | Runner completed; REPL was not opened or invocation was one-shot | Check version and `spring.shell.*.enabled` |
| `Started ...` appears, no prompt is shown, but the process stays running | Runner may be waiting at the input provider or the terminal is not displaying the prompt | Check TTY/console, JLine provider, and output stream |
| `APPLICATION FAILED TO START`, stack trace, or non-zero exit code | Configuration/bean/dependency error or runner execution failure | Read the first exception and the condition report |
| Works from a terminal, but exits when run from an IDE | Run configuration, program arguments, active profile, or console differs | Compare VM options, program arguments, and environment |
| Exits only after a single command completes | Running a non-interactive command as designed | Check the command and exit status |

A `Started ...` line confirms that Spring Boot has finished its startup phase. It does not prove that a REPL was opened. If the application exits with code `0`, do not rush to fix it by spawning a background thread or enabling a web server; determine which runner was selected and whether that runner intentionally terminated the process.

## Checking Default Changes by Version

Verify your Spring Shell version before modifying configuration:

| Version | Default Runner | How to Open REPL |
|---|---|---|
| Spring Shell 3.2.x and earlier | `InteractiveShellRunner`, `NonInteractiveShellRunner`, and `ScriptShellRunner` are all enabled by default | Running the application without command arguments typically opens the interactive shell |
| Spring Shell 3.3.x and 3.4.x | Only `NonInteractiveShellRunner` is enabled by default | Enable `spring.shell.interactive.enabled=true` |
| Spring Shell 4.0.x | Interactive mode is enabled by default | Usually no property is needed; check whether configuration overrides it to `false` |

Spring Shell 3.3.x changed the default to clearly separate applications that run a single command from arguments from applications that open a REPL. When only the non-interactive runner is active, the process starts to handle passed commands; if no matching command is available to execute, no REPL loop keeps the process alive. Spring Boot terminates once startup runners finish and no non-daemon threads remain to keep the JVM running.

In Spring Shell 4, the default returns to interactive mode. With the starter, the interactive runner uses JLine; if JLine is absent from the classpath, Spring Shell falls back to `SystemShellRunner` based on Java Console. To run a single command from process arguments, set `spring.shell.interactive.enabled=false`.

## Quick Fix for Spring Shell 3.3.x and 3.4.x

If the goal is to open a REPL when the user runs the application without passing a command, enable the interactive runner in `application.yaml`:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

Then rebuild and run again:

```bash
./mvnw clean package
java -jar target/customer-cli.jar
```

On Windows PowerShell:

```powershell
.\mvnw.cmd clean package
java -jar .\target\customer-cli.jar
```

When the REPL is active, the application displays the prompt, waits for commands, and stays running until the user invokes `exit`/`quit` or the shell terminates via the configured mechanism.

You do not need to disable `spring.shell.noninteractive.enabled` just to open the REPL. In Spring Shell 3.3.x/3.4.x, multiple runners can be enabled; their priority order lets the appropriate runner handle the invocation. The official documentation example enables the interactive runner with the property above while leaving the non-interactive runner at its default state.

### Additional Configuration If Running a Script at Startup

If the application needs to execute a file containing multiple commands and then exit, enable the script runner:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    script:
      enabled: true
```

Run the script file using the `@file` argument:

```bash
java -jar target/customer-cli.jar @examples/startup.shell
```

Do not confuse `ScriptShellRunner`, which accepts `@file` at startup, with the built-in `script` command invoked inside a REPL session. If you want to open a REPL after the script finishes, test the runner ordering and the behavior of the version in use; script invocations are normally designed to run in batch mode and exit.

## Choosing the Right Run Mode for Your Purpose

A CLI can be used in three different ways. You must decide clearly which mode is the default for users:

| Purpose | Spring Shell 3.3.x/3.4.x | Spring Shell 4.0.x |
|---|---|---|
| Open REPL when run with no command | `spring.shell.interactive.enabled=true` | Interactive by default |
| Run a single command and exit | Pass command arguments; `NonInteractiveShellRunner` is enabled by default | Set `spring.shell.interactive.enabled=false`, then pass the command |
| Run a sequence of commands from a file | Enable `spring.shell.script.enabled=true`, pass `@file` | Use the script/command mechanism supported by 4.x and verify the selected mode |

Example of running a non-interactive command in Spring Shell 3.3.x/3.4.x:

```bash
java -jar target/customer-cli.jar customer-list --status ACTIVE --limit 20
```

The process executes the command and returns an exit status to the OS shell. This is the expected behavior for a CLI used in scripts or CI.

In Spring Shell 4.0.x, if you want to run a command from arguments instead of opening a REPL, configure:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Then:

```bash
java -jar target/customer-cli.jar customer-list --status ACTIVE --limit 20
```

If `interactive.enabled=false` is placed in shared configuration, a 4.x application will not open a REPL when run without a command. Check profiles, environment variables, and command-line properties before concluding that the runner is broken.

## Distinguishing Runners from Command InteractionMode

In Spring Shell 3.x, two layers of concepts are easily confused:

- **Shell runner** determines whether the application opens a REPL, runs a command from arguments, or runs a script.
- **Command `InteractionMode`** determines whether a command is allowed to appear in interactive or non-interactive invocations.

Setting `@ShellMethod(interactionMode = InteractionMode.INTERACTIVE)` does not automatically enable `InteractiveShellRunner`. If the interactive runner is not registered, this annotation cannot keep the application in a REPL.

Example of an interactive-only command:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.context.InteractionMode;

@ShellComponent
class SessionCommands {

    @ShellMethod(
            key = "session-info",
            value = "Display shell session information.",
            interactionMode = InteractionMode.INTERACTIVE)
    public String sessionInfo() {
        return "Shell session is active.";
    }
}
```

If the REPL is open but a command does not appear in `help`, check the command's `interactionMode`. If neither the prompt nor the REPL appears and the process terminates, check the runner first.

In Spring Shell 4, `InteractionMode` was removed; commands are no longer marked specifically for interactive/non-interactive mode. The application selects the mode at startup via `spring.shell.interactive.enabled`.

## Checking Which Configuration Is Actually Loaded

Properties in a file can be overridden by profiles, environment variables, Java system properties, or command-line arguments. Spring Boot prioritizes higher-precedence property sources; thus, editing `application.yaml` while still seeing exits may mean another source sets `spring.shell.interactive.enabled=false`.

Check in order:

1. Which version of Spring Shell is the application actually running?
2. Which profiles are active (`dev`, `test`, `prod`)?
3. Does `application-{profile}.yaml` set `spring.shell.interactive.enabled`?
4. Does the environment have `SPRING_SHELL_INTERACTIVE_ENABLED=false`?
5. Do VM options include `-Dspring.shell.interactive.enabled=false`?
6. Do program arguments include `--spring.shell.interactive.enabled=false`?
7. Is there a custom runner configuration or a replaced shell orchestration bean?

With Maven, inspect the resolved dependencies:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.shell
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Ensure all Spring Shell modules belong to the same compatible version line. If starter and core versions are mixed, auto-configuration may not match the documentation you are referencing.

## Using the Condition Report to Find Missing Runners

When it is unclear why the interactive runner was not created, run the application with Spring Boot's debug condition report:

```bash
java -jar target/customer-cli.jar --debug
```

This is Spring Boot's `--debug` flag to print the condition evaluation report. It helps identify which auto-configurations were applied and which conditions caused a runner to be skipped.

In Spring Shell 3.4.x, look for conditions related to:

| Bean/runner | What to Check |
|---|---|
| `interactiveApplicationRunner` / `InteractiveShellRunner` | Is `spring.shell.interactive.enabled=true` loaded? Are all required classes/dependencies present? |
| `nonInteractiveApplicationRunner` / `NonInteractiveShellRunner` | Is the non-interactive runner enabled and handling the current invocation? |
| `scriptApplicationRunner` / `ScriptShellRunner` | Is `spring.shell.script.enabled=true` enabled when using `@file`? |
| `springShellApplicationRunner` or `ShellApplicationRunner` | Is an orchestrator bean calling `ShellRunner` registered? |

If the condition report shows the interactive runner was not created due to a property mismatch, fix the overriding property source. If the runner was skipped due to a missing class, inspect dependencies and starters. If the runner exists but is not invoked, check the orchestrator bean and any custom startup runners.

Do not leave `--debug` enabled in production long-term just to keep observing behavior. After diagnosing, remove the debug flag and keep runner configuration explicit in the appropriate profile.

## Checking ApplicationRunner and Custom Runner Configuration

Spring Shell connects runners to the Spring Boot lifecycle via `ApplicationRunner`. If the application defines its own runner for startup work, check whether Spring Shell's default runner still exists and is being called.

In Spring Shell 4.0.4, the default orchestrator bean is named `springShellApplicationRunner` and calls the configured `ShellRunner`. If you want to replace this logic, the documentation requires providing an `ApplicationRunner` with that exact bean name. When overriding it, the new bean must explicitly invoke the desired runner; if it only runs custom work and returns, the application may never open a REPL.

Example of intentional custom orchestration configuration:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.ShellRunner;

@Configuration
class ShellStartupConfiguration {

    @Bean("springShellApplicationRunner")
    ApplicationRunner springShellApplicationRunner(ShellRunner shellRunner) {
        return args -> shellRunner.run(args.getSourceArgs());
    }
}
```

Only create a bean with the same name when you truly need to replace default orchestration and the version's API matches the example. If custom startup orchestration is not needed, let Spring Shell register the default bean. Do not create an `ApplicationRunner` with a colliding name just to run an unrelated startup task.

In Spring Shell 3.x, `ShellApplicationRunner` is the orchestration point taking `ApplicationArguments`; since 3.3.x, `ShellRunner` added `run(String[] args)` and the older API taking `ApplicationArguments` was marked deprecated. If custom code retains the older API, check the Javadoc for the exact minor version before upgrading.

## Checking Dependencies and Terminal Runner Selection

For Spring Shell 4.0.x:

| Runner | Condition | Characteristics |
|---|---|---|
| `JLineShellRunner` | JLine is on the classpath; standard starters provide this integration | History, completion, and JLine terminal features |
| `SystemShellRunner` | JLine is not on the classpath | Uses Java Console, no extra JLine dependency needed |
| `NonInteractiveShellRunner` | `spring.shell.interactive.enabled=false` | Runs a command from process arguments and exits |

If a 4.x application needs JLine features but only has `SystemShellRunner`, add `spring-shell-jline` or the appropriate starter matching your BOM. Missing JLine can cause the application to use the Console-based runner instead of JLine; do not assume by default that this is why the process exits. The condition report and actual registered beans will reveal which runner was created.

With Spring Shell 3.3.x/3.4.x, `InteractiveShellRunner` relies on JLine configuration and corresponding input beans. If assembling core modules manually instead of using the starter, verify that the JLine dependency and interactive runner are present on the runtime classpath. If using the starter, avoid excluding the JLine module without checking the impact.

## Checking IDE vs. Terminal Launch Behavior

An application can receive different configuration between an IDE and `java -jar`:

| IDE Setting | What to Check |
|---|---|
| Program arguments | Were commands or `--spring.shell.interactive.enabled=false` accidentally passed? |
| VM options | Is `-Dspring.shell.interactive.enabled=false` or a different terminal setting present? |
| Active profiles | Is the IDE running the `test`/`ci` profile instead of `dev`? |
| Working directory | Are external config files outside the JAR located in the directory the IDE uses? |
| Console | Does the IDE provide a console/PTY suitable for the runner? |
| Classpath | Does the runtime classpath include the desired Spring Shell starter and JLine modules? |

Try running the exact same artifact from a real terminal:

```bash
java -jar target/customer-cli.jar
```

If a real terminal works while the IDE does not, compare all arguments, environment variables, active profiles, and runtime classpath. An IDE console may accept text input without providing the full terminal capabilities expected by JLine.

## Checking the Test Profile to Prevent Hanging Tests

When the interactive runner is enabled, an integration test using `@SpringBootTest` may start Spring Shell along with the `ApplicationContext`. The test can hang because the runner waits for input as if opening a REPL, or fail because the test process lacks a terminal.

In the test profile, disable the interactive runner if the test's goal is not testing the REPL lifecycle:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

For command testing, prefer `@ShellTest` and `ShellTestClient` to invoke commands in a controlled way. For end-to-end REPL testing, run the process inside a pseudo-terminal/PTY and send scripted input. Do not disable interactive mode in production configuration just to make tests pass; place the property in `application-test.yaml` or test properties.

## Checking Context Close Configuration

Spring Boot normally closes the `ApplicationContext` after all `ApplicationRunner` beans finish if no non-daemon threads remain to keep the process alive. Spring Shell provides `spring.shell.context.close=true` to request closing the context after shell execution logic completes; this property is not enabled by default.

If configuration currently contains:

```yaml
spring:
  shell:
    context:
      close: true
```

determine why shell execution was considered finished. Only remove this property if the application does not want that explicit context-closing behavior. Setting `context.close=false` cannot replace a missing interactive runner; if no runner holds the REPL open, the JVM can still exit once other runners finish and no non-daemon threads remain.

Do not add `@EnableScheduling`, a web server, or dummy background threads merely to stop the JVM from exiting. Those components alter the application lifecycle without fixing why the runner failed to open the shell.

## Quick Diagnostic Decision Tree

```text
App logs Started ... and exits?
             |
             v
       Startup error present?
          /       \
        Yes        No
        |           |
        v           v
   Read first    Identify Spring Shell version
   exception          |
                      v
               Using 3.3.x/3.4.x?
                  /       \
                Yes        No
                |           |
                v           v
      Check if interactive  For 4.x, check if
      enabled=true is set   interactive.enabled=false
                |           |
                v           v
      Is runner created and invoked?
                      |
                      v
          Custom ApplicationRunner/
          ShellApplicationRunner override?
                      |
                      v
           Check condition report,
           JLine/Console, and terminal
```

## Symptom and Resolution Matrix

| Symptom | Common Cause | Resolution |
|---|---|---|
| App exits immediately after upgrading 3.2.x to 3.3.x | Interactive runner is no longer enabled by default | Set `spring.shell.interactive.enabled=true` |
| Spring Shell 4 opens REPL on one machine but runs a command and exits on another | Different property/profile, `interactive.enabled=false` | Compare config and environment; choose mode explicitly |
| App logs `Started ...` then closes context with exit code 0 | No runner keeps the REPL open or runner already finished | Check runner selection and command arguments |
| Interactive runner does not appear in condition report | Property is false, class/dependency is missing, or auto-configuration is excluded | Check active profile, runtime dependencies, and condition report |
| Custom command is missing from `help` | Command bean not scanned/registered or restricted by `InteractionMode` in 3.x | Check package scan, annotations, and interaction mode |
| Custom `ApplicationRunner` runs but no prompt appears | Spring Shell orchestrator bean was replaced or not called | Keep default `springShellApplicationRunner` or invoke `ShellRunner` properly |
| `@file` is ignored | Script runner not enabled or wrong path syntax | Enable `spring.shell.script.enabled=true`, pass `@path` |
| JLine history/completion missing in 4.x | App uses `SystemShellRunner` because JLine is not on classpath | Add `spring-shell-jline`/appropriate starter if JLine is needed |
| Integration test hangs | Interactive runner runs inside `@SpringBootTest` | Disable interactive mode in test profile or use `@ShellTest` |
| App exits after script finishes | Script runner is a batch invocation and completed | Expected behavior; invoke REPL separately if an interactive session is needed |
| `context.close=true` closes context after shell execution | Explicit close mechanism is enabled | Remove property if undesired; check runner first |

## Verification Checklist Before Modifying Code

1. Record the actual Spring Shell version from the dependency tree.
2. Decide whether the intended behavior is a REPL, a single command, or a script file.
3. Verify runner defaults for your version: 3.3.x/3.4.x differs from 3.2.x and 4.0.x.
4. Check `spring.shell.interactive.enabled`, `noninteractive.enabled`, and `script.enabled` across all property sources.
5. Inspect active profiles and command-line/VM arguments.
6. Enable Spring Boot `--debug` to read the condition evaluation report.
7. Confirm that the runner bean and `springShellApplicationRunner`/`ShellApplicationRunner` orchestrator bean exist.
8. Check whether custom `ApplicationRunner`, `CommandLineRunner`, or runner overrides replace the shell startup flow.
9. Verify JLine/Console providers and test from a real terminal.
10. Check `spring.shell.context.close` if explicitly configured.
11. Separate the test profile from production REPL configuration.
12. Re-test all three scenarios: opening REPL with no arguments, running a one-shot command, and running a script.

When an application starts and exits immediately, inspect the runner before altering the JVM lifecycle. In Spring Shell 3.3.x/3.4.x, setting `spring.shell.interactive.enabled=true` is usually the required change to restore the REPL. In Spring Shell 4.0.x, interactive mode is already the default; look for overriding properties, replaced runner beans, or terminal/provider issues. Once the right mode is selected, the process will terminate at the right time: keeping the REPL open for interactive work and exiting after commands or scripts in automated runs.

## References

- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): default runners since 3.3.x and properties to enable interactive/non-interactive/script modes.
- [Spring Shell 3.4.3 — Execution](https://docs.spring.io/spring-shell/reference/3.4/execution.html): runner defaults, `ShellApplicationRunner`, and `InteractionMode`.
- [Spring Shell 3.4.x API — ShellRunnerAutoConfiguration](https://docs.spring.io/spring-shell/docs/3.4.x/api/org/springframework/shell/boot/ShellRunnerAutoConfiguration.NonePrimaryCommandConfiguration.html): conditions for creating `InteractiveShellRunner`, `NonInteractiveShellRunner`, and `ScriptShellRunner`.
- [Spring Shell 4.0.4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html): default interactive mode, switching to non-interactive mode, and SystemShell/JLine runner selection.
- [Spring Shell 4.0.4 API — ShellRunnerAutoConfiguration](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/ShellRunnerAutoConfiguration.html): `springShellApplicationRunner` and runner beans.
- [Spring Shell — Context Close](https://docs.spring.io/spring-shell/reference/customization/contextclose.html): ApplicationRunner lifecycle, automatic context closing, and `spring.shell.context.close` property.
- [Spring Shell 3.3 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): enabling the interactive runner when creating a 3.3.x application.
- [Spring Shell 4.0.4 — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): mode, runner, and `InteractionMode` changes in the 4.x line.
