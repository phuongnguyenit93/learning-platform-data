# Migrating Legacy Annotations to the New Version's Supported Model

## 1. Why Migrate Away from Legacy Annotations?

Spring Shell 3.x has two annotation models coexisting. The legacy model uses `@ShellComponent`, `@ShellMethod`, and `@ShellOption`. The new annotation model uses `@Command` and `@Option`. The new model was introduced in Spring Shell 3.x versions to unify command declarations with `CommandRegistration` and prepare for major changes in Spring Shell 4.

Spring Shell 4 removed the legacy annotations. Classes or methods still using `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and related annotations will not compile after upgrading dependencies to 4.x. Applications must migrate to `@Command`, `@Option`, `@Argument`, and the new annotations in package `org.springframework.shell.core.command.annotation`.

There are two distinct milestones in the transition:

1. Migrate from legacy annotations to the new annotation model while still on Spring Shell 3.4.x. This step separates changing the command model from upgrading the major version.
2. When upgrading to Spring Shell 4.x, update packages, attribute names, and API changes in the new annotation model.

The official migration guide recommends upgrading the application to the latest Spring Shell 3.4.x before moving to 4.x. Spring Shell 4 is based on Spring Framework 7 and supports Spring Boot 4 and later.

## 2. Distinguish Three Generations of Command Declaration

| Version/model | Annotation on bean | Annotation on method | Annotation on parameter |
|---|---|---|---|
| Legacy, Spring Shell 3.x | `@ShellComponent` | `@ShellMethod(key, value)` | `@ShellOption(value, defaultValue, ...)` |
| New annotations, Spring Shell 3.4 | `@Component`, optionally combined with class-level `@Command` | `@Command(command, description, ...)` | `@Option(longNames, shortNames, ...)` |
| New annotations, Spring Shell 4.x | `@Component` or `@CommandGroup` | `@Command(name, description, ...)` | `@Option(longName, shortName, ...)`, `@Argument`, `@Arguments` |

The `@Command` annotation name appears in both Spring Shell 3.4 and 4.x, but the APIs are not identical. Do not just change imports and expect the source code to stay the same. Several attributes and command grouping mechanisms changed between the two versions.

## 3. Record Current Behavior Before Making Changes

Before migrating annotations, list your commands and record the syntax users currently rely on. For each command, check:

- Primary name, aliases, and description shown in `help`.
- Option names, short options, option aliases, default values, and required options.
- Which parameters are interpreted as named options.
- Which commands have custom availability or completion.
- Which commands depend on login state, configuration, or environment.
- Which commands run only in interactive mode or only in scripts.
- Exceptions and exit codes that scripts rely on.

Keep several sample commands as regression tests. For example, if users previously ran `project create --name demo -p prod`, after migration the syntax and result should remain unchanged unless the new version requires you to intentionally change the contract.

## 4. Legacy Example in Spring Shell 3.x

A command in the legacy annotation model can be declared as follows:

~~~java
package com.example.cli.commands;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ProjectCommands {

    @ShellMethod(
            key = "project create",
            value = "Create a new project")
    public String create(
            @ShellOption(value = { "--name", "-n" }) String name,
            @ShellOption(value = "--profile", defaultValue = "dev") String profile) {
        return "Created project " + name + " with profile " + profile;
    }
}
~~~

In this example:

- `@ShellComponent` both marks a Spring component and indicates a bean that may contain shell methods.
- `key` specifies the command name; `value` is the description used in help.
- `@ShellOption` specifies the option name and default value.
- Both `--name` and `-n` refer to the same option.

In the legacy model, method parameters are automatically mapped as options based on parameter names if `@ShellOption` is not declared. Do not assume `@ShellMethod` parameters automatically become positional arguments like `command value`.

## 5. Migrate to the New Annotation Model on Spring Shell 3.4

Spring Shell 3.4 allows replacing legacy annotations with `@Component`, `@Command`, and `@Option` without upgrading to 4.x yet.

~~~java
package com.example.cli.commands;

import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ProjectCommands {

    @Command(
            command = "project create",
            description = "Create a new project",
            group = "Project Commands")
    public String create(
            @Option(longNames = "name", shortNames = 'n', required = true) String name,
            @Option(longNames = "profile", defaultValue = "dev") String profile) {
        return "Created project " + name + " with profile " + profile;
    }
}
~~~

Key points to note:

- The annotation package in Spring Shell 3.4 is `org.springframework.shell.command.annotation`.
- `@Command` uses the `command` attribute, not `name` yet.
- `@Option` uses `longNames` and `shortNames`, both of which are array-valued.
- `@ShellComponent` is replaced by a standard Spring stereotype such as `@Component` or `@Service`.
- Because `@Option.required` defaults to `false`, set `required = true` for options that were previously required in the legacy command.

The new annotation model in Spring Shell 3.4 must be enabled with `@EnableCommand` or `@CommandScan`, even when the application uses Spring Boot. Explicit declaration example:

~~~java
import com.example.cli.commands.ProjectCommands;

import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.EnableCommand;

@Configuration
@EnableCommand(ProjectCommands.class)
public class ShellCommandConfiguration {
}
~~~

You can use `@CommandScan` to scan packages instead of listing each class. Ensure command classes remain Spring beans and are not excluded from component scanning.

### 5.1. Why Take This Intermediate Step?

If you migrate legacy annotations to the new model while still on Spring Shell 3.4, you can independently verify differences in command names, options, default values, and availability. Once those tests are stable, upgrading to 4.x mainly consists of updating APIs and major-version changes.

## 6. Migrate Packages and Attribute Names When Upgrading to Spring Shell 4

Spring Shell 4 moves the annotation model to package `org.springframework.shell.core.command.annotation`.

| Spring Shell 3.4 | Spring Shell 4 |
|---|---|
| `org.springframework.shell.command.annotation.Command` | `org.springframework.shell.core.command.annotation.Command` |
| `org.springframework.shell.command.annotation.Option` | `org.springframework.shell.core.command.annotation.Option` |
| `org.springframework.shell.command.annotation.EnableCommand` | `org.springframework.shell.core.command.annotation.EnableCommand` |
| `@Command(command = "project create")` | `@Command(name = "project create")` |
| `@Option(longNames = "name")` | `@Option(longName = "name")` |
| `@Option(shortNames = 'n')` | `@Option(shortName = 'n')` |

Import example in Spring Shell 4:

~~~java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.EnableCommand;
import org.springframework.shell.core.command.annotation.Option;
~~~

`@Command` in Spring Shell 4 can only be placed on methods. Do not continue using `@Command` at the class level as a way to set a default prefix as in the 3.4 annotation model.

## 7. Migrate Class-Level @Command to @CommandGroup

In the Spring Shell 3.4 annotation model, `@Command` could be placed on a class to define a shared prefix and group for command methods in that class:

~~~java
// Spring Shell 3.4
@Command(command = "project", group = "Project Commands")
@Component
public class ProjectCommands {

    @Command(command = "list", description = "List projects")
    public String list() {
        return "project-a, project-b";
    }

    @Command(command = "status", description = "Show project status")
    public String status() {
        return "ready";
    }
}
~~~

In Spring Shell 4, `@Command` is no longer supported at the class level. Use `@CommandGroup` to declare the prefix and group name:

~~~java
// Spring Shell 4.0.2+
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(prefix = "project", name = "Project Commands")
public class ProjectCommands {

    @Command(name = "list", description = "List projects")
    public String list() {
        return "project-a, project-b";
    }

    @Command(name = "status", description = "Show project status")
    public String status() {
        return "ready";
    }
}
~~~

Users still invoke `project list` and `project status`. `@CommandGroup` was added in Spring Shell 4.0.2. If your application is on 4.0.0 or 4.0.1, declare the full command name on each method and set `group` on each `@Command` instead of using `@CommandGroup`.

## 8. Explicitly Convert Parameters into Options or Positional Arguments

This is the step most likely to change syntax. In the legacy model, method parameters were usually mapped to options by name. In the new Spring Shell 4 model, the two parameter kinds are declared explicitly:

- `@Option` represents a named option, such as `--name demo` or `-n demo`.
- `@Argument(index = 0)` represents a positional argument, such as `project show demo`.
- `@Arguments` collects multiple positional arguments into an array or collection.

Example preserving the `--name` parameter from the legacy command:

~~~java
@Command(name = "project create", description = "Create a new project")
public String create(
        @Option(shortName = 'n', longName = "name", required = true) String name,
        @Option(longName = "profile", defaultValue = "dev") String profile) {
    return "Created project " + name + " with profile " + profile;
}
~~~

Users invoke:

~~~bash
project create --name demo --profile prod
project create -n demo
~~~

If you want positional syntax, declare it explicitly:

~~~java
@Command(name = "project show", description = "Show project details")
public String show(
        @Argument(index = 0, description = "Project ID") String projectId) {
    return "Project: " + projectId;
}
~~~

Users invoke `project show demo`. This is a contract change if the command previously accepted `--project-id demo`; only do this when you have decided to change the syntax and updated scripts, documentation, and tests.

To accept multiple filenames or multiple IDs:

~~~java
import java.util.List;
import org.springframework.shell.core.command.annotation.Arguments;

@Command(name = "project remove-files", description = "Remove specified files")
public String removeFiles(
        @Arguments(description = "List of paths") List<String> paths) {
    return "Received " + paths.size() + " paths";
}
~~~

Do not convert every old parameter to `@Argument` just because the new annotation name contains the word argument. Check how users currently invoke the command and keep named options with `@Option` if that was the previous behavior.

## 9. Review Required, Default Values, and Aliases

Attributes of `@ShellOption` do not always have a one-to-one mapping. Use the following table to review:

| Legacy | New annotation 3.4 | New annotation 4.x | Notes |
|---|---|---|---|
| `@ShellOption(value = "--name")` | `@Option(longNames = "name")` | `@Option(longName = "name")` | Omit the `--` prefix from the name in the annotation. |
| `@ShellOption(value = "-n")` | `@Option(shortNames = 'n')` | `@Option(shortName = 'n')` | Short name is a single character. |
| `@ShellOption(defaultValue = "dev")` | `@Option(defaultValue = "dev")` | `@Option(defaultValue = "dev")` | Verify the result when users omit the option. |
| Required `@ShellOption` | `@Option(required = true)` | `@Option(required = true)` | `required` in the new model defaults to `false`. |
| `@ShellOption(defaultValue = ShellOption.NULL)` | `@Option(required = false)` | `@Option(required = false)` | Check how the service handles missing values. |
| `@ShellOption(value = { "--name", "-n" })` | `@Option(longNames = "name", shortNames = 'n')` | `@Option(longName = "name", shortName = 'n')` | 4.x only accepts one long name and one short name per option. |
| `@ShellMethod(key = { "project create", "project new" })` | `@Command(command = "project create", alias = "project new")` | `@Command(name = "project create", alias = "project new")` | Keep one primary name and convert alternative invocations into command aliases. |

Spring Shell 3.4 allows multiple long/short names in `@Option`. Spring Shell 4 limits each option to one short name and one long name. If a legacy command had multiple aliases for the same option, choose one primary pair of names and plan compatibility for scripts using the old aliases.

Command aliases can still be declared using the `alias` attribute of `@Command`. Do not confuse command aliases with option aliases.

The `label` attribute of `@Option` from the 3.4 model has also been removed in 4.x. If `label` was only used for presentation in help, move the needed content into the option's `description` or command's `help`; do not rely on `label` for sorting or grouping options.

## 10. Migrate Availability and Completion

### Availability

In the Spring Shell 3 annotation model, availability could be declared with a separate annotation alongside `@Command`:

~~~java
// Spring Shell 3.x annotation model
@Command(command = "download")
@CommandAvailability("loginAvailabilityProvider")
public void downloadCommand() {
    // Download logic
}
~~~

In Spring Shell 4, the bean name providing availability is placed directly on `@Command`:

~~~java
@Command(
        name = "download",
        availabilityProvider = "loginAvailabilityProvider")
public void downloadCommand() {
    // Download logic
}
~~~

Keep the availability bean unchanged and test both states: the command is available after login and unavailable before login. `@Command` in 4.x consolidates command settings into one place.

### Completion

In Spring Shell 3, `@OptionValues` could attach a provider to an option parameter. The Spring Shell 4 model moves to a command-level completion provider via `@Command(completionProvider = "...")`. The new provider receives a completion context so it can inspect the current option and already-entered values, supporting interdependent suggestions across multiple options.

When migrating completion:

1. Identify which options currently have custom suggestions.
2. Consolidate suggestion logic into a `CompletionProvider` suited to the command.
3. Register the provider as a Spring bean.
4. Attach the bean name via `completionProvider` on `@Command`.
5. Test suggestions for each option and each combination of entered values.

Do not keep `@OptionValues` in 4.x source code; this annotation has been removed.

## 11. Command-Related Changes to Handle Together

Upgrading the major version also affects APIs surrounding commands. Review the following if your application uses them:

| 3.x API | Change in 4.x |
|---|---|
| `@CommandAvailability` | Move configuration into `@Command(availabilityProvider = "...")`. |
| `@OptionValues` | Use command-level `CompletionProvider`. |
| `InteractionMode` and mode config on commands | Removed; choose interactive or non-interactive mode when starting the shell. |
| `CommandExceptionResolver` | Replaced by `ExitStatusExceptionMapper`. |
| `CommandHandlingResult` and `CommandExitCode` | New exit status model uses `ExitStatus`. |
| `@CommandScan` | Removed; Spring Boot enables command scanning automatically. Non-Boot apps still need `@EnableCommand`. |
| Class-level `@Command` | Use `@CommandGroup` from 4.0.2 or declare full names on each method. |
| Multiple short/long option names | Each option in 4.x has only one short name and one long name. |

In Spring Shell 4, commands are no longer individually marked as interactive or non-interactive. The application chooses the runner/mode at startup; the `spring.shell.interactive.enabled=false` property switches to non-interactive mode. Therefore, test both automated scripts and REPL sessions after upgrading.

If the application handles exceptions and exit codes itself, migrate logic from `CommandExceptionResolver` to `ExitStatusExceptionMapper`. Tests must verify exit codes for business errors and system errors, because external scripts may depend on those codes.

## 12. Update Modules and Packages When Upgrading to Spring Shell 4

Not only annotation packages changed. Spring Shell 4 also adjusts module boundaries:

- `spring-shell-core` no longer depends on Spring Boot. Spring Boot applications should use the Spring Shell starter or declare the appropriate `spring-shell-core-autoconfigure`.
- `spring-shell-core` no longer depends on JLine. If a JLine-based REPL is needed, add `spring-shell-jline` or a starter providing it.
- `spring-shell-standard` and `spring-shell-standard-commands` are merged into `spring-shell-core`.
- `spring-shell-table` is merged into `spring-shell-jline`.
- `spring-shell-autoconfigure` is renamed to `spring-shell-core-autoconfigure`.
- APIs in `org.springframework.shell` and `org.springframework.shell.standard` moved into subpackages of `org.springframework.shell.core`.
- Table APIs in `org.springframework.shell.table` moved to `org.springframework.shell.jline.tui.table`.

If the application uses a starter, avoid adding old dependencies just because the source code previously declared separate modules. Inspect the dependency tree to remove merged or renamed modules, and verify that the starter provides the console provider your application expects.

If the application also uses programmatic registration via `CommandRegistration` and `CommandCatalog`, that is a separate migration branch rather than an annotation swap. Spring Shell 4 uses `Command`/`Command.Builder` and `CommandRegistry` for the new programmatic model. Inventory and migrate those registrations separately while keeping tests for command names, targets, availability, and exit status.

For native image/GraalVM, the migration guide notes that annotation-based command registration was not yet supported as of Spring Shell 4.0.0; the programmatic command model was the supported approach in that note. If your release target includes a native image, verify support status for the exact Spring Shell version you are using before choosing a declaration model.

## 13. Step-by-Step Migration Roadmap

1. **Inventory commands:** record keys, aliases, options, defaults, availability, completion, interaction mode, and current exit codes.
2. **Upgrade to latest Spring Shell 3.4.x:** resolve deprecations and compatibility issues before changing major versions.
3. **Migrate legacy annotations to the 3.4 annotation model:** change `@ShellComponent` to `@Component`, `@ShellMethod` to `@Command`, `@ShellOption` to `@Option`; enable registration with `@EnableCommand` or `@CommandScan`.
4. **Run regression tests on 3.4.x:** check `help`, command names, options, default values, validation, availability, and completion.
5. **Upgrade platform to Spring Boot 4 and Spring Shell 4:** update BOM, starter, and modules according to the new dependency model.
6. **Migrate packages and attributes:** change annotation package to `org.springframework.shell.core.command.annotation`, `command` to `name`, `longNames`/`shortNames` to `longName`/`shortName`.
7. **Migrate grouping and parameters:** replace class-level `@Command` with `@CommandGroup`; clearly classify named options and positional arguments.
8. **Migrate extension points:** consolidate availability and completion onto the new APIs, update exception mappers and exit statuses if applicable.
9. **Verify runners and dependencies:** choose interactive/non-interactive mode, JLine provider, and appropriate modules.
10. **Run integration and smoke tests:** execute commands from a terminal, scripts, CI, and the real deployment environment.

Do not bundle all changes into a single large commit if the application has many commands. Migrating by functional group helps quickly pinpoint which command changed behavior and reduces rollback risk.

## 14. Testing After Migration

A migration test suite should verify the contract before and after upgrading:

| Test group | What to verify |
|---|---|
| Registration | All business commands are discovered; no command is registered twice. |
| Command name | Primary names and aliases still work. |
| Help | Descriptions, groups, help text, and options display properly. |
| Required option | Missing a required option produces an error as before. |
| Default value | Omitting an option still yields the right default value. |
| Option alias | Short/long names are preserved or have a replacement plan for old aliases. |
| Positional argument | `@Argument` has the right index; does not alter old named option syntax. |
| Multi-value input | `@Arguments` receives the expected number of tokens per design. |
| Validation | Constraints are still enforced before calling services. |
| Availability | Commands enable/disable based on business state. |
| Completion | Suggestions match each option and value combination. |
| Exception/exit status | Messages and exit codes are right for scripts. |
| Execution mode | REPL and non-interactive runners start according to configuration. |
| Packaging | Executable JAR starts on the target JDK and Spring Boot version. |

In addition to unit tests for each command, run integration tests via the shell test client or start the real JAR and invoke key commands. A command might compile cleanly yet fail to register due to missing component scanning or enable configuration.

## 15. Common Migration Pitfalls

**Changing only imports while keeping `key` or `command`:** 4.x `@Command` uses `name`. Change both the package and the attribute.

**Keeping `@Command` on classes:** Spring Shell 4 only allows `@Command` on methods. Use `@CommandGroup` or set full names on each method.

**Forgetting to replace `@ShellComponent`:** the legacy annotation has been removed. Use `@Component` or an appropriate Spring stereotype.

**Using `longNames`/`shortNames` on 4.x:** those are `@Option` attribute names in 3.4. 4.x uses singular `longName` and `shortName`.

**Setting `required` wrong:** the new `@Option` defaults to optional. If an old option was required, set `required = true` and test omitting the option.

**Turning named options into positional arguments:** legacy parameters were typically mapped by option name. Only use `@Argument` when intentionally changing command invocation syntax.

**Forgetting command registration in non-Boot apps:** `@EnableCommand` is still required. Spring Boot 4 configures scanning automatically; `@CommandScan` was removed.

**Using old completion or availability APIs:** migrate `@OptionValues` to `CompletionProvider`, and move availability into the `availabilityProvider` attribute of `@Command`.

**Assuming successful compilation means migration is done:** you must test help, completion, runners, exit codes, and command execution in a real environment.

## 16. Migration Completion Checklist

- [ ] Application was upgraded to the latest Spring Shell 3.4.x before switching major versions.
- [ ] No `@ShellComponent`, `@ShellMethod`, or `@ShellOption` remains in Spring Shell 4 source code.
- [ ] Command classes are Spring-managed via `@Component`, `@Service`, or `@CommandGroup`.
- [ ] All command methods use `@Command(name = ...)`.
- [ ] Named option parameters use `@Option(longName, shortName, ...)`.
- [ ] Positional arguments are only used where the new syntax is explicitly intended.
- [ ] Class-level prefixes/groups migrated to `@CommandGroup` or full command names.
- [ ] Registration is configured properly: Boot 4 auto-scans; non-Boot apps have `@EnableCommand`.
- [ ] Availability, completion, exception mapping, and exit status APIs are migrated.
- [ ] Interactive/non-interactive runners are configured and tested.
- [ ] Dependency tree contains no old merged or renamed modules.
- [ ] Regression tests confirm command names, options, help, and results have no unintended changes.
- [ ] Executable JAR or release artifact runs on the target environment.

## Conclusion

To migrate legacy annotations to the model supported by newer Spring Shell versions, pass through Spring Shell 3.4's new annotation model first before upgrading to 4.x. Legacy `@ShellComponent`, `@ShellMethod`, and `@ShellOption` are replaced by standard Spring beans, `@Command`, and `@Option`. When moving to 4.x, switch the package to `org.springframework.shell.core.command.annotation`, change `command` to `name`, change `longNames`/`shortNames` to `longName`/`shortName`, and use `@CommandGroup` instead of class-level `@Command`. Finally, re-verify options, positional arguments, registration, availability, completion, runners, and exit status with regression tests.

## References

- [Spring Shell – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell 3.4 – Reading Docs: Legacy and new annotation model](https://docs.spring.io/spring-shell/reference/3.4/basics/reading.html)
- [Spring Shell 3.4 API – Command annotation](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Command.html)
- [Spring Shell 3.4 API – Option annotation](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Option.html)
- [Spring Shell 3.4 API – EnableCommand](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/EnableCommand.html)
- [Spring Shell 4 – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4 – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4 – Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell 4 API – Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell 4 API – CommandGroup](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html)
- [Spring Shell 4 API – Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
- [Spring Shell 4 API – Argument](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html)
- [Spring Shell 4 API – Arguments](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Arguments.html)
