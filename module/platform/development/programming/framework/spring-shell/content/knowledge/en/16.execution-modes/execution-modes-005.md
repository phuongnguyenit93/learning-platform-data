# ShellApplicationRunner and Forwarding Startup Arguments in the 3.x Model

When a Spring Shell application is launched with `java -jar`, the arguments passed by the user go through Spring Boot before reaching the shell executor. Spring Boot wraps them in `ApplicationArguments`. Spring Shell uses `ShellApplicationRunner` to receive those startup arguments and choose an appropriate `ShellRunner`, such as running a single command, reading a script file, or opening an interactive session.

Understanding the boundary between `ApplicationArguments`, `ShellApplicationRunner`, and `ShellRunner` helps prevent losing options when forwarding arguments, avoids launching the wrong shell mode, and identifies the right extension point when customizing startup behavior.

## Startup flow in Spring Shell 3.x

In a Spring Boot application, the `main` method passes `String[] args` to `SpringApplication.run(...)`. Spring Boot creates the `ApplicationContext`, parses startup arguments into `ApplicationArguments`, initializes beans, and invokes beans implementing `ApplicationRunner` once the context is ready. Spring Shell registers a dedicated runner during this phase.

```mermaid
flowchart TD
    A[main String[] args] --> B[SpringApplication.run]
    B --> C[Spring Boot creates ApplicationContext]
    C --> D[Parse ApplicationArguments]
    D --> E[ShellApplicationRunner.run]
    E --> F[DefaultShellApplicationRunner]
    F --> G[Ordered list of ShellRunners]
    G --> H{Which runner claims handling?}
    H -->|Script| I[ScriptShellRunner reads @script file]
    H -->|Command args| J[NonInteractiveShellRunner runs command]
    H -->|No earlier runner claims| K[InteractiveShellRunner opens REPL]
    I --> L[Terminate process after script]
    J --> M[Return result and exit]
    K --> N[User continues entering commands]
```

The three components have distinct responsibilities:

| Component | Role |
|---|---|
| `ApplicationArguments` | Represents the startup arguments received by Spring Boot |
| `ShellApplicationRunner` | Integration point between Spring Boot's `ApplicationRunner` lifecycle and Spring Shell |
| `ShellRunner` | Performs a specific shell execution mode based on the input arguments |

In the 3.x model, `ShellApplicationRunner` is a specialized interface extending `ApplicationRunner`. There should be only one bean implementing `ShellApplicationRunner` in an application context. By default, Spring Shell provides `DefaultShellApplicationRunner`; this class receives the list of `ShellRunner` beans and dispatches to the first runner capable of handling the current launch.

If you only need to read additional configuration or prepare data when the application starts, use a separate `ApplicationRunner` bean. Replace `ShellApplicationRunner` only when you truly want to change how Spring Shell selects and invokes runners.

## Spring Boot's ApplicationArguments

`ApplicationArguments` belongs to Spring Boot, not Spring Shell's own API. It provides both the original argument array and a parsed view categorized into options and non-options:

| Method | Description |
|---|---|
| `getSourceArgs()` | The raw `String[]` array passed to `SpringApplication.run(...)`, preserving order and tokens |
| `getOptionNames()` | Set of option names in `--name` or `--name=value` form |
| `containsOption(name)` | Checks whether an option with the given name exists |
| `getOptionValues(name)` | Retrieves the values bound to the option |
| `getNonOptionArgs()` | List of tokens classified by Spring Boot's parser as non-option arguments |

Launch example:

```text
java -jar customer-cli.jar deploy --environment=staging --tag=release-42
```

Spring Boot provides corresponding information:

```text
getSourceArgs()
  ["deploy", "--environment=staging", "--tag=release-42"]

getOptionNames()
  ["environment", "tag"]

getOptionValues("environment")
  ["staging"]

getOptionValues("tag")
  ["release-42"]

getNonOptionArgs()
  ["deploy"]
```

`getNonOptionArgs()` is not a copy of the command line. Tokens starting with `--` are classified by Spring Boot as options; values in `--key=value` form are split into name and value. Therefore, if you need to forward the full command syntax to Spring Shell, preserve `getSourceArgs()`.

`getSourceArgs()` also retains Spring Boot configuration options, such as `--spring.profiles.active=prod`. If you pass this entire array to a `ShellRunner`, those configuration tokens remain in the input the runner receives. To avoid confusion with command options, put Boot configuration in `application.yml`/`application.properties`; if passing them on the command line is unavoidable, a custom dispatcher should strip known Boot keys before forwarding the remainder to the shell.

Example of reading startup arguments in a Spring Boot bean:

```java
import java.util.Arrays;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
class StartupArgumentInspector implements ApplicationRunner {

    @Override
    public void run(ApplicationArguments args) {
        System.out.println("Raw args: " + Arrays.toString(args.getSourceArgs()));

        if (args.containsOption("environment")) {
            System.out.println(
                    "Environment: " + args.getOptionValues("environment"));
        }
    }
}
```

This example merely demonstrates how a bean reads startup configuration. This `ApplicationRunner` bean is still invoked by Spring Boot in `@Order` sequence alongside Spring Shell's runner; it does not replace `ShellApplicationRunner`.

### Why preserve the raw argument array?

Suppose a command accepts `--environment` and `--tag` options. If you use `getNonOptionArgs()`, those two options disappear from the list, leaving only `deploy`. If the user writes options as separate tokens like `--environment staging`, Spring Boot's parser might even classify `staging` as a non-option. `getSourceArgs()` keeps the exact token sequence passed by the user so Spring Shell can parse it using its own command syntax.

Best practices:

- Use `getOptionValues()` when reading configuration meant for Spring Boot or the application.
- Use `getSourceArgs()` when forwarding the complete argument line to `ShellRunner`.
- Do not reconstruct a command by joining `getNonOptionArgs()` if the command accepts named options.
- Do not assume that Spring Boot recognizing a token as an option means Spring Shell has bound it to a command parameter.

## Default ShellApplicationRunner

Spring Shell provides `DefaultShellApplicationRunner`, which implements `ShellApplicationRunner`. It receives `List<ShellRunner>` already ordered by Spring and queries each runner to see if it can handle the input. Once a runner handles execution, it signals that it claimed responsibility; subsequent runners are not called for the same launch.

Normally, you do not need to create `ShellApplicationRunner` yourself. Let Spring Shell's auto-configuration register the default runner. This preserves the priority mechanism and property-enabled runners.

If the application needs custom coordination, you can provide a `ShellApplicationRunner` bean to replace the default. Do not register multiple `ShellApplicationRunner` beans simultaneously because this is the single coordination point for the shell.

## Three types of ShellRunner in the 3.x model

Spring Shell 3.x has three main runners:

| Runner | How it works | Usage example |
|---|---|---|
| `ScriptShellRunner` | Looks for an argument starting with `@`, reads the specified file as a command script, and exits | `java -jar customer-cli.jar @deploy.shell` |
| `NonInteractiveShellRunner` | Receives command and options from process arguments, runs the command without opening a REPL | `java -jar customer-cli.jar deploy --environment=staging` |
| `InteractiveShellRunner` | Opens a REPL loop so users can enter multiple commands | `java -jar customer-cli.jar` |

In 3.4.x APIs, the default priority order is `ScriptShellRunner` (`@Order(-100)`), `NonInteractiveShellRunner` (`@Order(-50)`), and then `InteractiveShellRunner` (`@Order(0)`). Higher-priority runners are evaluated first. A runner returning `true` from `run(String[])` indicates it handled the current run; returning `false` gives the next runner a chance.

### InteractiveShellRunner

This runner opens a REPL, keeping the shell active so users can enter multiple commands. Commands that only make sense within an interactive session, such as `exit` or history navigation, are typically designed for this mode.

Starting in Spring Shell 3.3.x, the interactive runner is no longer enabled by default. You must enable the `spring.shell.interactive.enabled` property if you want the application to launch a REPL.

### NonInteractiveShellRunner

This runner receives command arguments from the process and executes the command without opening a prompt. This is the right mode for CI/CD scripts, cron jobs, automated tasks, or invocations from another process.

The 3.3.x+ API provides `setCommandsFromArgs(Function<String[], List<String>>)` to customize how the input argument array is converted into one or more command strings. Each string is formatted as a command with options, e.g., `history --file myHistory.txt`. When customizing the mapping, preserve values containing spaces and the parser's quoting rules.

In auto-configuration, you can use `NonInteractiveShellRunnerCustomizer` to receive the pre-created non-interactive runner and configure `setCommandsFromArgs(...)`. The customizer function takes the raw `String[]` args and returns a `List<String>` containing zero or more command strings. Use this extension point when the application needs to map a custom CLI syntax into Spring Shell commands. If you must rebuild command strings from tokens, escape them according to the parser; joining tokens with a single space can lose boundaries of values containing spaces or quotes.

### ScriptShellRunner

This runner looks for an argument prefixed with `@` and treats the remainder as a script file path. Lines in the file are read and executed as shell commands; after processing the script, the process terminates.

Example `deploy.shell`:

```text
connect
login
environment-use staging
resource-use customer-api
deploy
```

Launch:

```text
java -jar customer-cli.jar @deploy.shell
```

The script runner has higher priority than the non-interactive runner, so the `@deploy.shell` argument triggers script mode when this runner is enabled.

## Important changes starting in Spring Shell 3.3.x

The `ShellRunner` API changed at the 3.3 milestone. This matters if your application has a custom runner or is upgrading from 3.2.x:

| Version | Primary `ShellRunner` contract | Meaning |
|---|---|---|
| Spring Shell 3.0.x–3.2.x | `canRun(ApplicationArguments)` and `run(ApplicationArguments)` | Runner checks capability itself and executes using Spring Boot's object |
| Spring Shell 3.3.x–3.4.x | `run(String[] args)` | Runner receives the raw argument array and returns a `boolean` indicating whether it handled the run |

From 3.3.x onward, `run(String[])` is the primary API. Older methods taking `ApplicationArguments` were deprecated for future removal. Do not write new custom runners using `canRun(ApplicationArguments)`/`run(ApplicationArguments)` if your project uses 3.3.x or later.

Example custom runner for Spring Shell 3.3.x and later:

```java
import org.springframework.core.annotation.Order;
import org.springframework.shell.ShellRunner;
import org.springframework.stereotype.Component;

@Component
@Order(-75)
class BootstrapShellRunner implements ShellRunner {

    @Override
    public boolean run(String[] args) throws Exception {
        if (args.length == 0 || !"bootstrap".equals(args[0])) {
            return false;
        }

        // Handle the application's special bootstrap command.
        // Return true so subsequent ShellRunners do not process the same run.
        return true;
    }
}
```

`@Order(-75)` places this runner after the script runner (`-100`) but before the non-interactive runner (`-50`). Only use this ordering if the application genuinely has a special launch mode that must be handled ahead of regular commands. Otherwise, the default runners are sufficient.

## Configuring runners by version

Main properties:

| Property | Controlled runner |
|---|---|
| `spring.shell.interactive.enabled` | `InteractiveShellRunner` |
| `spring.shell.noninteractive.enabled` | `NonInteractiveShellRunner` |
| `spring.shell.script.enabled` | `ScriptShellRunner` |

Default differences across versions:

- Through 3.2.x: all three runners are enabled by default.
- From 3.3.x: only `NonInteractiveShellRunner` is enabled by default; interactive and script must be enabled explicitly.

Example Spring Shell 3.3.x/3.4.x configuration to support both REPL and scripts:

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

If you only want the application to run commands from process arguments, keep the default non-interactive configuration and leave the other two runners disabled. If the application needs a prompt, enable `interactive.enabled`. If it needs to process `@script` files, enable `script.enabled`.

## Distinguishing runner selection from command interactionMode

`ShellApplicationRunner`/`ShellRunner` determines how the shell is launched. `InteractionMode` determines whether a command is considered appropriate for the current mode. The two mechanisms are related but do not replace each other.

In Spring Shell 3.x's legacy annotation API, `@ShellMethod` has an `interactionMode` attribute. The newer `@Command` annotation model in 3.x also supports this attribute; the difference is that `@Command` uses an `InteractionMode[]` array, whereas `@ShellMethod` uses a single `InteractionMode` value. The values are:

- `InteractionMode.ALL`: the command works in both modes; this is the default.
- `InteractionMode.INTERACTIVE`: the command is only appropriate for the REPL.
- `InteractionMode.NONINTERACTIVE`: the command is only appropriate when running from arguments or scripts.

Example:

```java
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
class SessionCommands {

    @ShellMethod(key = "session-exit", interactionMode = InteractionMode.INTERACTIVE)
    public String sessionExit() {
        return "Exiting interactive session.";
    }

    @ShellMethod(key = "health-check", interactionMode = InteractionMode.NONINTERACTIVE)
    public String healthCheck() {
        return "OK";
    }
}
```

`session-exit` only makes sense when there is a REPL session to terminate. `health-check` fits pipelines or automated scripts. `interactionMode` is an availability hint for a command; it does not automatically enable or disable the corresponding runner.

## When should you replace ShellApplicationRunner?

Most applications should use `DefaultShellApplicationRunner`. Replace it only when you need to change the dispatch policy, such as:

- Selecting a runner based on product-specific configuration.
- Transforming startup arguments into a special command structure.
- Intercepting or logging certain launch patterns before handing off to standard runners.
- Integrating a custom `ShellRunner` with bespoke priority rules.

The following example shows how to replace the default runner in Spring Shell 3.3.x and later. `ShellApplicationRunner` is the single coordinator bean; the `ShellRunner` list is sorted by Spring according to `@Order`:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.ShellApplicationRunner;
import org.springframework.shell.ShellRunner;

@Configuration
class CustomShellApplicationRunnerConfiguration {

    @Bean
    ShellApplicationRunner shellApplicationRunner(List<ShellRunner> shellRunners) {
        return applicationArguments -> {
            String[] rawArgs = applicationArguments.getSourceArgs();

            for (ShellRunner runner : shellRunners) {
                if (runner.run(rawArgs)) {
                    return;
                }
            }
        };
    }
}
```

When a custom `ShellApplicationRunner` bean is present, auto-configuration does not create the default runner. Therefore, the custom bean must preserve full dispatch responsibility: use raw args, iterate through runners in order, and stop once a runner returns `true`. This example targets the 3.3.x+ API; for 3.0.x–3.2.x, the `ShellRunner` contract still relies on `ApplicationArguments`.

Do not register a second `ShellApplicationRunner` just to log or read an option. For auxiliary tasks, use a separate `ApplicationRunner` so you do not accidentally alter the shell execution lifecycle.

## Testing startup argument forwarding

You should separately test Spring Boot argument parsing, runner selection, and command execution:

| Case | What to verify |
|---|---|
| No arguments | If the interactive runner is enabled, the REPL starts; otherwise, the application does not open a REPL |
| `help` or `version` | Non-interactive runner claims the command and executes once |
| `deploy --environment=staging` | `getSourceArgs()` preserves both command and options so the shell parser receives everything |
| `@deploy.shell` | Script runner claims the file if enabled and has higher priority than other runners |
| Spring Boot option like `--spring.profiles.active=prod` | Boot reads the property; if raw args are forwarded, a custom dispatcher filters Boot keys before calling runners |
| Custom `ShellRunner` returns `false` | The next runner is still attempted |
| Custom `ShellRunner` returns `true` | Subsequent runners are not called for that launch |
| Mismatched `interactionMode` | The command is not exposed in the current shell mode |
| Running with tokens containing spaces | Token boundaries are preserved; joining args does not break quoting |

In Spring Shell 3.x, `ShellTestClient` can create interactive or non-interactive sessions to test commands. For custom dispatch logic, unit-test `ShellRunner` with `String[]` inputs to verify the boolean return value, then add integration tests confirming the right runner is selected.

## Common issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Application starts and exits without a prompt | Spring Shell 3.3.x+ enables only the non-interactive runner by default | Set `spring.shell.interactive.enabled=true` |
| `@script` does not run | Script runner is not enabled or file path is wrong | Enable `spring.shell.script.enabled=true`, check path and file read permissions |
| Command does not receive options passed at startup | Used `getNonOptionArgs()` to build the command | Forward `getSourceArgs()` to the shell runner |
| Option value gets split into separate tokens | Rebuilt command line by string concatenation without handling quoting | Keep raw args or escape according to the parser |
| Custom runner is never invoked | Another runner with higher order claimed execution | Check `@Order` and boolean return values |
| Multiple runners process the same run | Custom runner returned `false` after executing | Return `true` as soon as the runner claims responsibility |
| REPL and one-shot commands interfere with each other | Runners or command interaction modes are not configured clearly | Configure runners and `InteractionMode` for the intended use |
| Compilation error after upgrading to 3.3.x | Custom runner only implements the old `ApplicationArguments` API | Switch to `run(String[])` and return a boolean |
| Two shell loops run or startup behavior is unpredictable | Multiple `ShellApplicationRunner` beans registered | Keep a single coordinator runner; use `ApplicationRunner` for side tasks |

## Startup argument handling workflow

When accepting startup arguments in a Spring Shell 3.x application, follow these steps in order:

1. Identify the Spring Shell version: 3.0.x–3.2.x or 3.3.x–3.4.x.
2. Inspect `ApplicationArguments` to distinguish raw args from options and non-options parsed by Spring Boot.
3. Keep `getSourceArgs()` if forwarding the original command line to the shell.
4. Let `DefaultShellApplicationRunner` dispatch to `ShellRunner` beans in order unless custom coordination is required.
5. Enable interactive/script runners via properties if using 3.3.x or later.
6. Use `InteractionMode` to restrict commands per execution mode.
7. If writing a custom `ShellRunner` in 3.3.x+, implement `run(String[])` and return `true` once handled.
8. Replace `ShellApplicationRunner` only when changing dispatch policy; ensure only one coordinator bean exists.
9. Test commands, options, script paths, and cases where a runner declines handling.

By preserving raw arguments and clearly separating the coordinator runner from execution runners, an application can support REPL, single commands, and scripts without dropping options or launching the wrong mode.

## References

- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): `ShellApplicationRunner`, the three `ShellRunner` implementations, enable/disable properties, and API changes since 3.3.x.
- [Spring Shell 3.3.0 API — DefaultShellApplicationRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/DefaultShellApplicationRunner.html): default runner dispatching across the `ShellRunner` list.
- [Spring Shell 3.4.x API — NonInteractiveShellRunner](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/NonInteractiveShellRunner.html): running commands from raw arguments and customizing `setCommandsFromArgs`.
- [Spring Shell 3.4.x API — ScriptShellRunner](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/ScriptShellRunner.html): accepting `@file` arguments to run scripts.
- [Spring Shell 3.4.x API — ShellRunner](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/ShellRunner.html): the `run(String[])` API from 3.3.x and deprecated methods taking `ApplicationArguments`.
- [Spring Shell 3.4.x API — NonInteractiveShellRunnerCustomizer](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/NonInteractiveShellRunnerCustomizer.html): extension point to customize the non-interactive runner.
- [Spring Shell 3.4.x API — InteractionMode](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/context/InteractionMode.html): the ALL, INTERACTIVE, and NONINTERACTIVE modes.
- [Spring Boot 3.4 — Accessing Application Arguments](https://docs.spring.io/spring-boot/3.4/reference/features/spring-application.html): `ApplicationArguments`, source args, option names/values, and non-option args.
