# Default Display, Required Parameters, and Unavailability Reasons

Help is part of the user interface of a command-line application. Users need to know which commands exist, what each command does, which parameters must be passed, which values have defaults, and why a command cannot run in the current state.

Spring Shell provides the `help` command along with command and parameter metadata to generate help content. In Spring Shell 3.4, the help listing can include unavailable commands as well; the detailed command page provides information on parameter types, required status, descriptions, and default values. The help model also carries availability status and the unavailability reason so templates can present them to users.

## Learning Objectives

After this lesson, you can:

- Use `help`, `help <command>`, and `--help`/`-h` to discover commands.
- Explain the content of the command list and detailed help page in the default template.
- Distinguish required parameters, optional parameters, and parameters with default values.
- Declare `required` and `defaultValue` in the annotation model or programmatic model.
- Explain why having a default value does not mean the input has been validated by business rules.
- Understand how help displays commands that are registered but currently unavailable.
- Design concise and helpful availability reasons.
- Customize help templates while preserving essential information.
- Test help content, required parameters, default values, and unavailable states.

## 1. Discovering Commands with Built-in Help

Spring Shell provides the built-in `help` command. In an interactive session, enter `help` and press Enter to see the list of commands known to the shell. The list is usually organized into groups and shows command names with short descriptions.

Illustrative example:

```text
support:> help

AVAILABLE COMMANDS

Customer
    customer find       Find a customer by code or email
    customer list       List customers

Deployment
    deploy              Deploy the application to the selected environment
    deployment status   View deployment status

Built-In Commands
    help                Show help about commands
    history             View command history
    quit                Exit the shell
```

This is an illustrative output. Group names, alignment, capitalization, and the list of built-in commands depend on the application, version, and template in use.

To view details for a specific command, enter `help` followed by the command name:

```text
support:> help deploy
```

The detailed page typically provides the name, description, general synopsis, and parameters with their data types, descriptions, and required or optional status. This is where users verify the exact inputs a command requires.

In Spring Shell 3.4, `help` lists unavailable commands as well. As a result, commands that cannot run yet remain discoverable; users can read the reason and satisfy the prerequisites before running them again. [Spring Shell 3.4 Help Documentation](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/help.html).

## 2. Three Ways to Request Help

There are three common ways to request help:

| Invocation | Purpose |
|---|---|
| `help` | Lists registered commands |
| `help deploy` | Displays detailed help for the `deploy` command |
| `deploy --help` or `deploy -h` | Requests short help directly on the command being entered |

Spring Shell 3.x can automatically add `--help` and `-h` options to commands under its default configuration. When a help option is present, execution is redirected to the help command instead of invoking the command's business logic. This configuration can be enabled/disabled and option names changed globally; programmatic registration also allows per-command customization.

Example:

```text
support:> deploy --help
NAME
    deploy - Deploy the application to the selected environment

SYNOPSIS
    deploy --environment String --version String --dry-run
```

Do not assume every application keeps `--help` and `-h` unchanged. If the project team changed help option settings, use the names documented by that application.

## 3. Contents of a Detailed Help Page

A detailed help page usually includes these sections:

- **NAME:** command name and overall description.
- **SYNOPSIS:** invocation shape, including the command name and parameters.
- **OPTIONS or PARAMETERS:** option/argument names, data types, descriptions, and required status.
- **Availability:** whether the command can run and the reason if it is locked, depending on the template.

Illustrative example for a deployment command:

```text
NAME
    deploy - Deploy the application to the selected environment

SYNOPSIS
    deploy --environment String --version String [--dry-run]

OPTIONS
    --environment String
        Target environment for deployment
        [Mandatory]

    --version String
        Application version to deploy
        [Mandatory]

    --dry-run Boolean
        Validate the plan only without executing the deployment
        [Optional] Default: false
```

This layout illustrates the meaning of the metadata, not a fixed output format for every version or template. Templates determine labels, ordering, how defaults are rendered, and availability status.

## 4. Required and Optional Parameters

A **required** parameter must be provided by the user for the command to be parsed and invoked properly. If a required parameter is missing, Spring Shell reports an input/usage error before running the command body.

An **optional** parameter may be omitted. When an optional option is not passed, the value the command receives depends on the parameter type, target, and default configuration. For reference types without a default, the application usually needs to handle the absent value; test the actual behavior of your target.

Example:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class CustomerCommands {

    @Command(command = "customer find", description = "Find a customer")
    public String find(
            @Option(longNames = "customer-id", required = true,
                    description = "Customer ID") String customerId,
            @Option(longNames = "include-disabled", required = false,
                    description = "Include disabled customers") boolean includeDisabled) {
        return "Finding customer " + customerId
                + "; includeDisabled=" + includeDisabled;
    }
}
```

In the example:

- `customer-id` is required because `required = true`.
- `include-disabled` is optional because `required = false`.
- The user must pass the customer ID, whereas the boolean flag can be omitted according to option binding rules.

Invocations:

```text
customer find --customer-id C-100
customer find --customer-id C-100 --include-disabled true
```

An invocation missing the customer ID:

```text
customer find --include-disabled true
```

will not satisfy the required parameter contract. The command method should not be invoked with a missing `customerId`.

## 5. Declaring required Across Registration Models

Spring Shell 3.x supports declaring options via the annotation model, programmatic model, and legacy annotation model. The same required/optional semantics are expressed differently by each API.

| Model | Required | Optional |
|---|---|---|
| Annotation model | `@Option(required = true)` | `@Option(required = false)` |
| Programmatic model | `.required()` | `.required(false)` |
| Legacy annotation | `@ShellOption` defaults to required | `@ShellOption(defaultValue = ShellOption.NULL)` |

Programmatic model example:

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("customer find")
        .withOption()
            .longNames("customer-id")
            .required()
            .and()
        .withOption()
            .longNames("include-disabled")
            .required(false)
            .type(boolean.class)
            .defaultValue("false")
            .and()
        .withTarget()
            .function(context -> {
                String customerId = context.getOptionValue("customer-id");
                Boolean includeDisabled = context.getOptionValue("include-disabled");
                return "customer=" + customerId
                        + "; includeDisabled=" + includeDisabled;
            })
            .and()
        .build();
```

This example only illustrates option metadata and the target. In a real application, check the data type returned by `CommandContext` and handle absent values appropriately for your configuration.

Spring Shell 3.4 documentation has dedicated examples for required and optional options in all three models. [Optional Value — Spring Shell 3.4](https://docs.spring.io/spring-shell/reference/3.4/options/optional.html).

## 6. What Does Default Value Mean?

A default value is used when the user does not pass the corresponding option. It gives the command deterministic behavior without forcing the user to re-type a common value.

For example, a report-listing command can default to returning 50 rows:

```java
@Command(command = "report list", description = "List reports")
public String list(
        @Option(longNames = "limit", defaultValue = "50",
                description = "Maximum number of reports to display") Integer limit) {
    return "Displaying up to " + limit + " reports.";
}
```

Users can omit `--limit`:

```text
support:> report list
Displaying up to 50 reports.
```

Or override the default:

```text
support:> report list --limit 100
Displaying up to 100 reports.
```

In the programmatic model, declare it with `.defaultValue("50")`; in the legacy annotation model, use `@ShellOption(defaultValue = "50")`. [Default Value — Spring Shell 3.4](https://docs.spring.io/spring-shell/reference/3.4/options/default.html).

### 6.1. A Default Value Is Not the Same as User-Provided Input

When a parameter receives a default value, the command still runs with a concrete value even though the user did not enter the option. If business logic needs to distinguish whether the user explicitly specified the value, design additional metadata or logic accordingly; do not infer option presence solely from the bound parameter value.

For example, user-entered `--limit 50` and `50` applied as a default can produce the exact same Java value. If you need to distinguish the two cases, inspect metadata or use a parameter design that explicitly captures that intent under the API you are using.

### 6.2. Default Values Must Match Type and Be Valid

Default values are typically declared as strings in metadata and then converted to the parameter type. Therefore, the default must be convertible to the target Java type.

Example:

```java
@Option(longNames = "limit", defaultValue = "50") Integer limit
```

matches the `Integer` type. Setting the default to `many` will fail conversion to `Integer`.

Defaults must also satisfy validation and business rules. If `@Min(1)` is applied to `limit`, a default of `0` violates the contract. Test your defaults and ensure they fall within the allowed domain.

## 7. Required, Default, and Validation Are Three Distinct Concepts

These concepts are related but do not replace one another:

| Mechanism | Question answered | Example |
|---|---|---|
| `required` | Must the user provide the option? | `--customer-id` must be present |
| `defaultValue` | If the option is absent, what value is used? | `--limit` defaults to `50` |
| Validation | Does the bound value satisfy constraints? | `limit` must be between 1 and 500 |

An option can be provided properly yet still have an invalid value. Example:

```text
report list --limit 0
```

The `limit` option is present, but the value `0` may violate `@Min(1)`. Conversely, if the user omits a required option, an error occurs for missing input before business validation ever runs on that value.

For required strings, `required = true` ensures the option is syntactically provided. If whitespace-only strings must also be rejected, add `@NotBlank`. Option presence alone does not guarantee meaningful content.

## 8. Unavailability Reasons for Commands

A command may already be registered yet only execute when the application state meets a condition. Examples:

- `download` requires an active connection session.
- `deploy` requires the user to select an environment first.
- `report export` cannot run while another export job holds the resource.
- `user delete` requires administrator privileges.

Spring Shell represents state conditions with `Availability`. A provider returns `Availability.available()` when the command can run or `Availability.unavailable(reason)` when it cannot run yet.

3.x annotation model example:

```java
import org.springframework.shell.Availability;
import org.springframework.shell.AvailabilityProvider;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.CommandAvailability;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommands {

    private boolean connected;

    @Command(command = "connect", description = "Connect to the server")
    public String connect() {
        connected = true;
        return "Connected.";
    }

    @Command(command = "download", description = "Download data from the server")
    @CommandAvailability(provider = "downloadAvailability")
    public String download() {
        return "Downloading data...";
    }

    @org.springframework.context.annotation.Bean
    AvailabilityProvider downloadAvailability() {
        return () -> connected
                ? Availability.available()
                : Availability.unavailable("you are not connected; run connect first");
    }
}
```

When not connected, `download` still exists in the command list. If a user invokes it directly, Spring Shell may display a message such as:

```text
Command 'download' exists but is not currently available because you are not connected; run connect first.
```

The reason should be a short phrase that reads naturally after the word "because": start with a lowercase letter and do not end with a period. Do not include passwords, tokens, or internal details in the reason. [Command Availability — Spring Shell 3.4](https://docs.spring.io/spring-shell/reference/3.4/commands/availability.html).

## 9. How Help Displays Unavailable Commands

Spring Shell 3.4's `help` listing includes registered commands even when they are currently unavailable. This is intentional in the help interface: users can still discover features and learn what condition must be met before running them.

The help model contains an availability field with:

| Field | Meaning |
|---|---|
| `available` | `true` if the command is currently available; otherwise `false` |
| `reason` | Reason the command is unavailable, if any |

Illustrative presentation example:

```text
Deployment
    connect             Connect to the server
    download            Download data from the server
                        Unavailable: you are not connected; run connect first
```

The default template or a custom template determines how status and reason are displayed. If the help list only shows names and short descriptions, users can still run `help download` to see details or invoke the command to receive the unavailable message. When customizing templates, keep the `reason` field so users do not lose important guidance.

### 9.1. Distinguishing Unavailable from Nonexistent Commands

| State | Meaning | User experience |
|---|---|---|
| Not registered | Runtime does not know the command | Help does not list it; invoking it reports command not found |
| Registered and available | Command exists, current state permits running | Can execute |
| Registered but unavailable | Command exists, state condition is not met | Help can still list it; invoking it states the reason |

Do not hide a command just because it is unavailable in the current state. Users need to know the feature exists and how to unlock it. If a command is genuinely not intended for that user or environment, use appropriate command registration/hiding policies instead of misusing availability.

## 10. Customizing Help Templates

Spring Shell 3.4 uses templates for both the command listing and the single-command detail page. The two main properties are:

| Property | Function |
|---|---|
| `spring.shell.command.help.commands-template` | Template for displaying the command list and groups |
| `spring.shell.command.help.command-template` | Template for displaying details of a single command |

The default templates reside on the classpath:

```text
classpath:template/help-commands-default.stg
classpath:template/help-command-default.stg
```

You can configure the grouping mode to render by group or as a flat list. Configuration example:

```yaml
spring:
  shell:
    command:
      help:
        enabled: true
        grouping-mode: group
        commands-template: classpath:template/custom-help-commands.stg
        command-template: classpath:template/custom-help-command.stg
```

If using `grouping-mode: flat`, the command list is rendered without dividing into groups. If using `group`, help preserves group structure when metadata specifies corresponding groups.

Help templates receive a data model prepared by Spring Shell. For the listing page, `GroupsInfoModel` provides fields such as `showGroups`, `groups`, `commands`, and `hasUnavailableCommands`. For the detail page, `CommandInfoModel` provides name, aliases, description, parameters, and availability.

Key fields in `CommandParameterInfoModel`:

| Field | Meaning |
|---|---|
| `type` | Parameter type |
| `arguments` | Argument name or described forms |
| `required` | Whether the parameter is required |
| `description` | Parameter description |
| `defaultValue` | Default value if present |
| `hasDefaultValue` | Whether a default value exists |

With `CommandAvailabilityInfoModel`, templates can read `available` and `reason`. When writing a custom template, check `hasDefaultValue` before displaying `defaultValue`; avoid printing `null` or an empty "Default" line for parameters without defaults.

There is no need to rewrite the entire help renderer just to change a label. If a template is customized, retain command name, description, type, required, default, and availability so auto-generated documentation does not lose input contract details.

## 11. Two Different Help Configuration Groups

Spring Shell has configuration for the help command and configuration for `--help`/`-h` options automatically attached to commands. These two groups serve different purposes.

**Built-in help command and template configuration:**

```yaml
spring:
  shell:
    command:
      help:
        enabled: true
        grouping-mode: group
        commands-template: classpath:template/help-commands-default.stg
        command-template: classpath:template/help-command-default.stg
```

**Configuration for help options attached to commands:**

```yaml
spring:
  shell:
    help:
      enabled: true
      long-names: help
      short-names: h
      command: help
```

The first group controls the `help` command and how content is rendered. The second group controls the quick-help options added to commands. Do not confuse `spring.shell.command.help.enabled` with `spring.shell.help.enabled`.

In the annotation model, help option configuration is usually controlled globally. With programmatic registration, help options can be configured individually per command via `withHelpOptions()`.

## 12. Designing Clear and Consistent Help

Help is the public contract of a CLI. Each command should have a description stating the action, and each parameter should explain the value the user needs to pass.

Some principles:

- Use command names and aliases consistent with how users invoke them.
- Describe commands using verbs and concrete outcomes.
- State data types when the type cannot be inferred easily.
- Clearly mark required and optional parameters.
- Show default values when present, especially if the default affects business outcomes.
- If a command is unavailable, provide an actionable reason.
- Never include stack traces or sensitive data in help.
- Do not let custom templates strip out important metadata.

Good description examples:

| Weak description | More helpful description |
|---|---|
| `limit` | `Maximum number of records to display` |
| `environment` | `Target environment: dev, staging, or production` |
| `run command` | `Deploy the selected version to the target environment` |
| `not ready` | `you must select an environment first` |

## 13. Testing Help Content

Test both metadata and actual rendered output. Unit tests on command methods do not prove the help renderer properly displays required flags, defaults, or reasons.

An integration test suite should cover:

1. Invoke `help` and confirm expected commands are present.
2. Invoke `help <command>` and confirm description and parameters are presented.
3. Verify required options are marked properly.
4. Verify optional options are not presented as required.
5. Verify default values are accurately reflected in the help model or template output.
6. Invoke the command without passing an option that has a default and verify the default value is used.
7. Omit a required option and confirm the command does not execute.
8. Put the command in an unavailable state and confirm help can still list it with its reason per the template.
9. Change state to make the command available and confirm the reason is no longer presented as the current state.
10. Test `--help`/`-h` if the application enables help options.

Example test matrix:

| Scenario | Expected verification |
|---|---|
| `help` | Command list and short descriptions |
| `help report list` | Parameter details and types |
| `report list` without `--limit` | Uses declared default |
| `customer find` without `--customer-id` | Reports missing required option |
| `download` when disconnected | States unavailability reason |
| `help download` when disconnected | Command remains discoverable; reason handled by template |
| `download` after connecting | Command executes under the new state |
| `deploy --help` | Displays help without running deploy business logic |

If templates are customized, test content at the snapshot level or check key fields rather than depending on whitespace, ANSI colors, or alignment outside the contract.

## 14. Common Mistakes

### Command does not appear in help

Check whether the command is registered in the runtime, whether the help command is disabled, and whether the template filters commands by custom conditions. An unregistered command differs from a registered command that is unavailable.

### Required parameters are not marked properly

Check `required` in annotations or `.required()` in programmatic registration. With legacy annotations, check `@ShellOption` and default values because optionality works differently from the new model.

### Help shows a default, yet the command does not use that default

Check that `defaultValue` metadata is attached to the right option, the type can be converted, and the target receives the value through binding as expected. Help reflects metadata; execution tests verify behavior.

### Invalid default value

Check that the default converts to the parameter type and satisfies Bean Validation. Default values must also obey the input contract.

### Unavailable command is mistaken for nonexistent

Keep availability information in help. The reason should explain the missing condition, such as needing to connect or select an environment.

### Unavailability reason reads unnaturally

The reason is appended after "because" in the default message. Start with a lowercase letter and omit a trailing period; do not repeat the word "because".

### Custom template drops parameter information

Check whether the template iterates over `parameters`, `required`, `defaultValue`, and `hasDefaultValue`. Do not render only the command name and description if users need to know how to invoke it.

### Confusing the two help property namespaces

`spring.shell.command.help.*` controls the built-in help command and templates; `spring.shell.help.*` controls help options attached to commands. Verify the right namespace before changing configuration.

## 15. Notes When Using Spring Shell 4.x

Spring Shell 4.x reorganizes annotations and packages. `@Command` can hold command configuration attributes such as name, description, and availability provider; `@Option` uses `longName`, `shortName`, `required`, and `defaultValue` in the new API.

Condensed example using the 4.x annotation model:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommandsV4 {

    @Command(name = "report list", description = "List reports")
    public String list(
            @Option(longName = "limit", required = false,
                    defaultValue = "50",
                    description = "Maximum number of records to display") Integer limit) {
        return "Displaying up to " + limit + " reports.";
    }
}
```

In 4.x, `--help`/`-h` remains a documented short help invocation; the help command continues to provide command lists and details. However, default output, packages, and annotation attributes can differ across major versions. Check the documentation for your exact version before copying 3.x configuration into 4.x.

## 16. Pre-Release CLI Checklist

- [ ] `help` accurately lists the commands users need to discover.
- [ ] `help <command>` provides complete descriptions and syntax.
- [ ] Help options `--help`/`-h` are enabled and consistently named if used.
- [ ] Each parameter has the right required/optional status.
- [ ] Default values are displayed or explained when meaningful to users.
- [ ] Default values are convertible and pass validation.
- [ ] Help model/template retains `required`, `defaultValue`, and `hasDefaultValue` fields.
- [ ] Unavailable commands remain discoverable per the help design.
- [ ] Reasons state the missing prerequisite and next step.
- [ ] Reasons do not leak secrets or internal information.
- [ ] Both `spring.shell.command.help.*` and `spring.shell.help.*` property groups are configured for their intended purposes.
- [ ] Integration tests cover help, required, default, and availability.
- [ ] APIs have been verified against the exact major/minor version in use.

## 17. Self-Check

**Question 1.** What two kinds of information do `help` and `help deploy` provide?

**Suggested answer:** `help` lists commands and short descriptions; `help deploy` displays command details, syntax, and parameter metadata.

**Question 2.** How does `required = true` differ from `defaultValue = "50"`?

**Suggested answer:** `required` dictates whether the user must provide the option; `defaultValue` supplies a fallback value when the option is omitted.

**Question 3.** Why do default values still need to be tested?

**Suggested answer:** Defaults must convert to the parameter type and pass validation/business rules. Accurate help metadata alone does not prove runtime binding works properly.

**Question 4.** Should unavailable commands disappear from help?

**Suggested answer:** Not necessarily. Spring Shell 3.4 lists unavailable commands as well so users can discover capabilities and learn why they cannot run yet.

**Question 5.** Which fields can a help template use to decide whether to display a default value?

**Suggested answer:** `hasDefaultValue` indicates whether a default exists; `defaultValue` holds the value to display.

**Question 6.** How should an availability reason be written?

**Suggested answer:** Concise, specific, reading naturally after "because", starting with a lowercase letter, without a trailing period, and suggesting the corrective step.

## Conclusion

Spring Shell's help tells users which commands exist and how to invoke them. `help` shows the command list; `help <command>` provides details; `--help` or `-h` can open short help directly on a command. Parameter metadata indicates types, descriptions, required status, and default values.

`required` decides whether a user must pass an option, `defaultValue` defines the value used when the option is absent, and validation checks whether the bound value is valid. Availability adds state information: a command may be registered yet unable to run and needs to state why. Keep these fields in your help template, write actionable reasons, and test both help output and command behavior so the CLI documents itself accurately.

## References

- [Spring Shell 3.4.3 — Help](https://docs.spring.io/spring-shell/reference/3.4/commands/builtin/help.html)
- [Spring Shell 3.4.1 — Optional Value](https://docs.spring.io/spring-shell/reference/3.4/options/optional.html)
- [Spring Shell 3.4.1 — Default Value](https://docs.spring.io/spring-shell/reference/3.4/options/default.html)
- [Spring Shell 3.4.3 — Command Availability](https://docs.spring.io/spring-shell/reference/3.4/commands/availability.html)
- [Spring Shell 3.3.4 — Help Options](https://docs.spring.io/spring-shell/reference/3.3/commands/helpoptions.html)
- [Spring Shell 4.0.4 — Help](https://docs.spring.io/spring-shell/reference/commands/builtin/help.html)
- [Spring Shell 4.x — Migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
