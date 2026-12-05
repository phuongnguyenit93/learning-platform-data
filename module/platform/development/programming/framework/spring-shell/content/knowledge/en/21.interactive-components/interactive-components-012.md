# Fallback Options for Automated Execution Without Interactivity

Spring Shell's interactive components such as `StringInput`, `PathInput`, `ConfirmationInput`, `SingleItemSelector`, and `MultiItemSelector` help users enter data or choose values right in the terminal. They fit sessions with a human user, but can cause a command to hang when executed in CI/CD, cron, scripts, or processes without a pseudo-terminal (PTY).

A command that works in both environments needs two input paths: prompting the user when the shell is genuinely interactive, and accepting all values via options, configuration files, or environment variables when running automatically. Spring Shell 3.x provides `ShellContext` to check the interaction mode and PTY availability before running a flow.

## Why can't ComponentFlow always be invoked?

`ComponentFlow` composes multiple components into a wizard. When calling `flow.run()`, each component runs an input-reading loop, creates a context, renders status, and finishes. `StringInput` waits for text input; `SingleItemSelector` waits for an item choice; `ConfirmationInput` waits for a confirmation answer.

In CI or when stdin/stdout are piped, there is no user pressing keys. If the command still invokes a flow, the process may hang indefinitely, hit EOF, or fail when JLine lacks an interactive terminal.

For example, a deployment command might ask:

1. Choose environment `dev`, `staging`, or `production`.
2. Enter the version to deploy.
3. Confirm whether to proceed.

In a terminal session, a wizard makes the operation quick. In a pipeline, the same information must be passed explicitly:

```text
java -jar deploy-cli.jar deploy \
  --environment staging \
  --version 2.7.1 \
  --yes
```

An automated command must never pick `production` on its own, auto-confirm dangerous actions, or wait for user input when no terminal exists.

## Distinguishing interaction mode and PTY

Spring Shell 3.x provides `ShellContext` in the `org.springframework.shell.context` package. Two key pieces of information are:

| API | Meaning |
|---|---|
| `getInteractionMode()` | Indicates whether the shell is in `INTERACTIVE` or `NONINTERACTIVE` mode |
| `hasPty()` | Indicates whether the terminal has a pseudo-terminal to support interaction |

`InteractionMode` reflects the shell's execution mode. `hasPty()` reflects terminal capability. When output is piped to a file or a command runs in CI without a real terminal, `hasPty()` can return `false`.

The `ShellContext.hasPty()` check in this article targets Spring Shell 3.3.x/3.4.x. If an application is still on 3.2.x, verify the API of that minor version before using it; `hasPty()` was not yet part of the `ShellContext` contract in the 3.2.x line. Without an equivalent PTY check, require explicit input for automated entry points and do not invoke interactive components.

Therefore, the safe condition to invoke interactive components is that both checks are true:

```java
ShellContext shellContext = commandContext.getShellContext();

boolean canPrompt =
        shellContext.getInteractionMode() == InteractionMode.INTERACTIVE
        && shellContext.hasPty();
```

Do not check `InteractionMode.INTERACTIVE` alone: an environment in interactive mode without a PTY still cannot receive keyboard input like a regular terminal. Conversely, having a PTY does not mean the command was requested to run interactively.

## Obtaining ShellContext in a command

In Spring Shell 3.x, `CommandContext` has a `getShellContext()` method. You can accept `CommandContext` directly in a command method and use that context to decide whether to display a wizard.

```java
import org.springframework.shell.command.CommandContext;
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.context.ShellContext;

boolean canPrompt(CommandContext commandContext) {
    ShellContext shellContext = commandContext.getShellContext();
    return shellContext.getInteractionMode() == InteractionMode.INTERACTIVE
            && shellContext.hasPty();
}
```

Place this check at the command boundary or in a shared helper. Business services should not depend on `ShellContext`, `Terminal`, or `ComponentFlow`; services should only receive collected and validated data.

## Mapping components to automated inputs

Every interactive component should have an equivalent representation in the command line or configuration:

| Interactive Component | Data User Enters/Selects | Option for Scripts/CI |
|---|---|---|
| `StringInput` | Name, version, label | Option like `--version 2.7.1` |
| `PathInput` | File/directory path | Option like `--config config/staging.yml` |
| `ConfirmationInput` | Yes/No | Explicit flag like `--yes` or `--confirm` |
| `SingleItemSelector` | Choose one environment/resource | Option like `--environment staging`; validate against enum/allowlist |
| `MultiItemSelector` | Choose multiple features/resources | List-type option or config file |
| Secret input | Password/token | Environment variable, secret store, or restricted secret file |

Keep the same data model across both input paths. After collecting values, call the same validator and the same business service. Do not let the interactive branch skip validation just because the component showed a selection list.

## Marking options optional so they can be prompted interactively

If an option is required by the parser, the command will be rejected before the method is invoked; the method then has no chance to open a wizard to ask for the missing value. For commands supporting both modes, declare promptable values as optional, then inspect and handle them inside the method.

In Spring Shell 3.x legacy annotations, use `ShellOption.NULL` to represent a `null` default value:

```java
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellMethod(key = "deploy")
public String deploy(
        @ShellOption(value = "environment", defaultValue = ShellOption.NULL)
        String environment,
        @ShellOption(value = "version", defaultValue = ShellOption.NULL)
        String version) {
    // Collect missing values in interactive mode or report a clear error.
}
```

`ShellOption.NULL` differs from omitting a default: it indicates the option may be absent and the parameter receives `null`. Afterward, the command can choose either to launch a wizard or require the caller to pass all options.

## Building a flow only when the terminal supports interaction

The example below uses Spring Shell 3.3.x and `ComponentFlow.Builder`. The flow has a selector for environment and an input for version. If the command line already passed a value, the flow only prompts for the missing ones.

```java
import java.util.Map;

import org.springframework.shell.component.context.ComponentContext;
import org.springframework.shell.component.flow.ComponentFlow;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

@Component
class DeploymentPrompt {

    private final ComponentFlow.Builder componentFlowBuilder;

    DeploymentPrompt(ComponentFlow.Builder componentFlowBuilder) {
        this.componentFlowBuilder = componentFlowBuilder;
    }

    DeploymentOptions collectMissing(
            String environment,
            String version,
            boolean askConfirmation) {

        ComponentFlow.Builder builder = componentFlowBuilder.clone().reset();

        if (!StringUtils.hasText(environment)) {
            builder.withSingleItemSelector("environment")
                    .name("Environment")
                    .selectItems(Map.of(
                            "dev", "dev",
                            "staging", "staging",
                            "production", "production"))
                    .and();
        }

        if (!StringUtils.hasText(version)) {
            builder.withStringInput("version")
                    .name("Version")
                    .and();
        }

        if (askConfirmation) {
            builder.withConfirmationInput("confirm")
                    .name("Confirm deployment?")
                    .defaultValue(false)
                    .and();
        }

        ComponentContext<?> values = builder.build().run().getContext();

        String selectedEnvironment = StringUtils.hasText(environment)
                ? environment
                : values.get("environment", String.class);

        String selectedVersion = StringUtils.hasText(version)
                ? version
                : values.get("version", String.class);

        boolean confirmed = !askConfirmation
                || Boolean.TRUE.equals(values.get("confirm", Boolean.class));

        return new DeploymentOptions(
                selectedEnvironment, selectedVersion, confirmed);
    }
}

record DeploymentOptions(
        String environment,
        String version,
        boolean confirmed) {
}
```

`ComponentFlow.Builder` is cloned and reset on every run so it does not reuse previous flow configurations. Calling `flow.run()` yields `ComponentFlowResult`; `getContext()` returns `ComponentContext`, from which values can be read by key and data type.

In the example, `defaultValue(false)` sets the confirmation's initial choice to `false`. It does not skip the prompt. Likewise, `defaultSelect(...)` on a selector only pre-selects an option for the user to confirm in the UI. To automate, skip the entire flow when interactivity is unavailable and use the supplied options.

## Completing the command for both terminal and CI

The following command illustrates combining options, `ShellContext` checks, the wizard, and the `--yes` flag. The non-interactive branch never calls `ComponentFlow.run()`.

```java
import org.springframework.shell.command.CommandContext;
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.context.ShellContext;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;
import org.springframework.util.StringUtils;

@ShellComponent
class DeploymentCommands {

    private final DeploymentPrompt deploymentPrompt;
    private final DeploymentService deploymentService;

    DeploymentCommands(
            DeploymentPrompt deploymentPrompt,
            DeploymentService deploymentService) {
        this.deploymentPrompt = deploymentPrompt;
        this.deploymentService = deploymentService;
    }

    @ShellMethod(key = "deploy", value = "Deploy a service version")
    public String deploy(
            @ShellOption(value = "environment", defaultValue = ShellOption.NULL)
            String environment,
            @ShellOption(value = "version", defaultValue = ShellOption.NULL)
            String version,
            @ShellOption(value = "yes", defaultValue = "false")
            boolean yes,
            CommandContext commandContext) {

        ShellContext shellContext = commandContext.getShellContext();
        boolean canPrompt =
                shellContext.getInteractionMode() == InteractionMode.INTERACTIVE
                && shellContext.hasPty();

        boolean missingValues = !StringUtils.hasText(environment)
                || !StringUtils.hasText(version);
        boolean needsConfirmation = !yes;

        if ((missingValues || needsConfirmation) && !canPrompt) {
            throw new IllegalArgumentException(
                    "Automated runs require passing --environment, --version, and --yes. "
                    + "Example: deploy --environment staging --version 2.7.1 --yes");
        }

        if (missingValues || needsConfirmation) {
            DeploymentOptions options = deploymentPrompt.collectMissing(
                    environment, version, needsConfirmation);
            environment = options.environment();
            version = options.version();

            if (!options.confirmed()) {
                return "Deployment cancelled by user choice.";
            }
        }

        if (!StringUtils.hasText(environment) || !StringUtils.hasText(version)) {
            throw new IllegalArgumentException(
                    "Environment and version are required.");
        }

        deploymentService.deploy(environment, version);
        return "Submitted deployment request for " + version + " to " + environment;
    }
}
```

In this example, interactive users can omit options to be prompted; if some options are passed, the flow only prompts for the remaining items and confirmation. When there is no PTY or the shell is in `NONINTERACTIVE` mode, the command requires all three values explicitly.

`--yes` only confirms that the caller intends to skip the confirmation prompt. It does not replace permission checks, validation, preconditions, or production protection policies. `DeploymentService` must still verify that the caller is authorized to deploy to the chosen environment and that the version is valid.

## Invoking in scripts and CI/CD

With a non-interactive runner, pass all required values directly on the command line:

```bash
java -jar deploy-cli.jar deploy \
  --environment staging \
  --version 2.7.1 \
  --yes
```

In Spring Shell 3.3.x, only `NonInteractiveShellRunner` is enabled by default. If you need to execute script files via `@file`, enable the script runner with properties:

```yaml
spring:
  shell:
    noninteractive:
      enabled: true
    script:
      enabled: true
```

Example `release.shell`:

```text
deploy --environment staging --version 2.7.1 --yes
deployment-verify --environment staging --version 2.7.1
```

Running the file:

```bash
java -jar deploy-cli.jar @release.shell
```

Do not enable the interactive runner in a CI profile if the pipeline does not need a REPL. Starting from Spring Shell 3.3.x, the interactive and script runners are no longer enabled by default; versions up to 3.2.x had different defaults. Configure runners according to your version and deployment purpose.

## Using a configuration file for many parameters

When a command needs many choices, passing each option individually can be verbose and error-prone. You can provide `--config` pointing to a validated YAML/JSON file containing the configuration:

```yaml
environment: staging
version: 2.7.1
replicas: 3
region: ap-southeast-1
```

Automated command:

```text
deploy --config config/staging-release.yml --yes
```

Define a clear precedence order when a value appears in multiple places—for example, CLI options override the config file, and the config file overrides safe defaults. Validate the entire configuration after merging and before causing side effects.

For sensitive data, prefer environment variables injected by a CI secret store or secret manager. Never pass tokens, passwords, or private keys directly on the command line because they can appear in process lists, shell history, or pipeline logs.

## Choosing safe defaults

Defaults help users enter values faster, but not every default is safe for automation:

| Data | Default Appropriate When | When Not to Auto-Select |
|---|---|---|
| Profile name | A documented default profile exists such as `dev` | Task can impact multiple tenants/environments |
| Environment | Application manages only one environment fixed by configuration | Both staging and production exist |
| Version | Derived from deterministic artifact/version metadata | User must choose a specific release |
| Config path | A clear default file exists inside the package | Files may hold different permissions or configurations |
| Confirmation | Read-only or side-effect-free operations | Deleting data, deploying to production, rotating credentials |

For dangerous operations, do not set `defaultValue(true)` on confirmation. If automation requires confirmation, require an explicit `--yes` or a target-bound confirmation value, such as `--confirm-environment production`. This flag still does not replace authorization.

## Distinguishing interactive-only commands from dual-mode commands

`@ShellMethod` has an `interactionMode` attribute with values `ALL`, `INTERACTIVE`, and `NONINTERACTIVE`:

- Use `INTERACTIVE` for commands that only make sense in a REPL session, such as opening a continuous selection UI.
- Use `NONINTERACTIVE` for commands that only take arguments and exit, suited for scripts/CI.
- Keep `ALL` for commands that support both input paths, like the `deploy` example above.

`interactionMode` controls which shell modes make a command available; it does not automatically make `ComponentFlow` non-interactive and does not automatically populate missing parameters.

## Testing both execution paths

Do not only test that the flow renders properly in a terminal. Verify that the command does not attempt to read keyboard input when running non-interactively.

### Testing the non-interactive branch

Spring Shell test support provides `ShellTestClient.nonInterative(...)` to execute commands non-interactively. The method name in the 3.x API is spelled `nonInterative`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
class DeploymentNonInteractiveTests {

    @Autowired
    ShellTestClient client;

    @Test
    void deployUsesExplicitArgumentsWithoutPrompting() {
        var session = client.nonInterative(
                "deploy --environment staging --version 2.7.1 --yes").run();

        ShellAssertions.assertThat(session.screen())
                .containsText("Submitted deployment request for 2.7.1 to staging");
    }

    @Test
    void deployExplainsMissingArguments() {
        var session = client.nonInterative("deploy").run();

        ShellAssertions.assertThat(session.screen())
                .containsText("Automated runs require passing");
    }
}
```

The first test confirms the command executes when all arguments are provided. The second test confirms that when arguments are missing, the command returns a helpful error message instead of waiting for a prompt.

In Spring Shell 3.4.2 and later, `nonInterative(...)` was deprecated and replaced by `nonInteractive(...)`; use the new name once the project upgrades to that version.

### Testing the interactive branch

Spring Shell test support also provides `client.interactive().run()` and allows sending keystrokes into the session. Use this test to verify the flow appears, selected/entered values reach the command, and confirmation defaults to decline.

```java
import static org.awaitility.Awaitility.await;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class DeploymentInteractiveTests {

    @Autowired
    ShellTestClient client;

    @Test
    void commandOpensItsFlowInAnInteractiveSession() {
        var session = client.interactive().run();
        session.write(session.writeSequence()
                .text("deploy")
                .carriageReturn()
                .build());

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen()).containsText("Environment"));
    }
}
```

The test illustrates starting an interactive session. For specific flows, add key sequences to select an environment, enter a version, confirm, and assert the command result. Use `@DirtiesContext` if a test creates a long-lived shell session to avoid affecting subsequent tests.

### Required test matrix

| Mode | Input | Expected Result |
|---|---|---|
| Interactive + PTY | Missing environment/version | Flow prompts for missing values |
| Interactive + PTY | All options present, no `--yes` | Flow asks for confirmation; defaults to no |
| Interactive + PTY | User declines | Deployment service is not called |
| Non-interactive | All options and `--yes` | Command runs without invoking components |
| Non-interactive | Missing environment | Reports required options and usage example |
| Non-interactive | Missing `--yes` | Reports explicit confirmation is required |
| Interactive mode without PTY | Missing parameters | Does not open flow; returns guidance error |
| Script runner | Script has all options | Each command executes without prompting |
| Invalid value | Environment outside allowlist | Validation rejects in both modes |
| Missing permission | Caller unauthorized to deploy to production | Authorization rejects even with `--yes` |

## Common mistakes

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| CI hangs at prompt | Command calls `ComponentFlow.run()` without a PTY | Check both `InteractionMode` and `hasPty()` before running flow |
| `defaultValue` is set but CI still waits | Default is only the component's initial value | Use options/config to bypass the flow in non-interactive mode |
| Selector has `defaultSelect` but still waits for Enter | Item is only pre-selected; component remains interactive | Use `--environment` option when automating |
| Parser rejects before method runs | Option is declared required even though interactive mode wants to prompt | Declare optional/null, then check inside the command |
| CI deploys to the wrong environment | Command auto-picks a dangerous default | Require explicit `--environment` and validate against allowlist |
| `--yes` bypasses permission checks too | Conflating UI confirmation with authorization | Only skip the prompt; still enforce policy and authorization |
| Script runner ignores `@file` | `spring.shell.script.enabled` not enabled in 3.3.x | Enable script runner in the appropriate profile |
| Interactive test affects subsequent tests | Shell session remains running or context is reused | Close session/annotate `@DirtiesContext` per test support docs |
| Flow reuses input from an earlier run | Sharing a configured builder | Clone and reset builder before each flow |

## Design workflow for commands with interactive fallback

1. List all values that the wizard asks for or lets the user select.
2. Create a corresponding option for each value; use a config file for large parameter sets.
3. Declare promptable options as optional so the command method retains control.
4. Read `CommandContext.getShellContext()` and check `INTERACTIVE` along with `hasPty()`.
5. Only call `ComponentFlow.run()` when both conditions permit interaction.
6. If non-interactive, require all parameters and return an error with an example if any are missing.
7. Use `--yes` or an explicit confirmation flag for operations with side effects; do not auto-confirm via defaults.
8. Validate data and authorization identically across both input paths.
9. Keep business services independent of components and terminals.
10. Test interactive, non-interactive, no-PTY, script, and invalid-input scenarios.

This design keeps the wizard convenient when a user is present and keeps the command reliable in pipelines. The business layer receives the exact same validated request, regardless of whether the data originated from interactive components, CLI options, config files, or environment variables.

## References

- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): distinguishing interactive/non-interactive modes and runners; from 3.3.x only the non-interactive runner is enabled by default.
- [Spring Shell 3.3.0 API — ShellContext](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/context/ShellContext.html): `getInteractionMode()` and `hasPty()`.
- [Spring Shell 3.3.0 API — CommandContext](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandContext.html): retrieving `ShellContext` via `getShellContext()`.
- [Spring Shell 3.3.4 — Flow](https://docs.spring.io/spring-shell/reference/3.3/components/flow/index.html): combining multiple components into `ComponentFlow` and running flows.
- [Spring Shell 3.3.0 API — ComponentFlow.Builder](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.Builder.html): builder for string, path, confirmation, single selector, and multi selector.
- [Spring Shell 3.3.0 API — ComponentFlowResult](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ComponentFlow.ComponentFlowResult.html): retrieving the result context via `getContext()`.
- [Spring Shell 3.3.0 API — ComponentContext](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/context/BaseComponentContext.html): reading values by key and data type.
- [Spring Shell 3.3.0 API — StringInputSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/StringInputSpec.html): configuring text input and default value.
- [Spring Shell 3.3.0 API — ConfirmationInputSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/ConfirmationInputSpec.html): configuring confirmation and default value.
- [Spring Shell 3.3.0 API — SingleItemSelectorSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/flow/SingleItemSelectorSpec.html): selection list and `defaultSelect`.
- [Spring Shell 3.3.0 API — ShellMethod](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/ShellMethod.html): `interactionMode` attribute of the command annotation.
- [Spring Shell 3.3.0 API — ShellTestClient](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.html): interactive and non-interactive test sessions.
- [Spring Shell 3.4.1 — Optional Value](https://docs.spring.io/spring-shell/reference/3.4/options/optional.html): declaring optional options and using `ShellOption.NULL` in legacy annotations.
- [Spring Shell 3.4.1 — Testing Basics](https://docs.spring.io/spring-shell/reference/testing/basics.html): interactive and non-interactive testing with `ShellTestClient`.
