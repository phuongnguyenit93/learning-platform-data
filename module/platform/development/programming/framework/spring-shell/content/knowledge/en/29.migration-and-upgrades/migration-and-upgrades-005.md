# Changing Packages and `@Command` Attributes from Spring Shell 3.x to 4.x

Spring Shell 4 changes the command annotation model and how the framework discovers commands. When upgrading from 3.x, simply updating import names is usually not enough: `@Command.command` changes to `name`, the `@Command` annotation is no longer placed on classes, command grouping moves to `@CommandGroup`, and `@Option` attributes are simplified.

A 3.x project may be using one of two models: the old `@ShellComponent`/`@ShellMethod`/`@ShellOption` annotations, or the new `@Command`/`@Option` annotation model introduced in the 3.x line. The two upgrade paths have different starting points. This article separates the two cases so you do not mechanically swap imports only to run into compilation errors or unregistered commands.

## 1. Choose the Right Source Version Before Upgrading

Spring Shell 3.x has both legacy APIs and the new annotation model APIs:

| Version/model | Common annotations | Main package |
|---|---|---|
| 3.3 legacy | `@ShellComponent`, `@ShellMethod`, `@ShellOption` | `org.springframework.shell.standard` |
| 3.3/3.4 new annotation model | `@Command`, `@Option`, `@Argument`, `@EnableCommand` | `org.springframework.shell.command.annotation` |
| 4.x | `@Command`, `@Option`, `@Argument`, `@Arguments`, `@CommandGroup`, `@EnableCommand` | `org.springframework.shell.core.command.annotation` |

The official migration guide recommends upgrading the project to the latest Spring Shell 3.4.x release before moving to 4.x. This intermediate step separates dependency upgrade errors from API change errors and allows moving off legacy annotations before the final package shift.

Spring Shell 4.0 requires Spring Framework 7 and Spring Boot 4 or later. Check your project's Spring Boot, Java, and dependency management versions before changing imports.

## 2. Key Package Mapping Table

### Annotations and Command APIs

| Spring Shell 3.x | Spring Shell 4.x | Notes |
|---|---|---|
| `org.springframework.shell.standard.ShellComponent` | `org.springframework.stereotype.Component` | Legacy `@ShellComponent` is removed; command classes must still be Spring beans |
| `org.springframework.shell.standard.ShellMethod` | `org.springframework.shell.core.command.annotation.Command` | Change annotation and rename attribute `key` to `name` |
| `org.springframework.shell.standard.ShellOption` | `org.springframework.shell.core.command.annotation.Option` | Change `value` to `longName`/`shortName`, `help` to `description` |
| `org.springframework.shell.standard.ShellCommandGroup` | `org.springframework.shell.core.command.annotation.CommandGroup` | Move class-level group to `name`; add `prefix` if a command prefix is needed |
| `org.springframework.shell.command.annotation.Command` (3.4) | `org.springframework.shell.core.command.annotation.Command` | Change package and rename `command` to `name` |
| `org.springframework.shell.command.annotation.Option` (3.4) | `org.springframework.shell.core.command.annotation.Option` | Change package; option name attributes change from plural to singular |
| `org.springframework.shell.command.annotation.Argument` (3.4) | `org.springframework.shell.core.command.annotation.Argument` | Change package |
| `org.springframework.shell.command.annotation.EnableCommand` (3.4) | `org.springframework.shell.core.command.annotation.EnableCommand` | Change package; still used outside Spring Boot |
| Class-level `@Command` in 3.4 | `@CommandGroup` | Separates prefix and group name from command method annotations |

### Other Packages

| 3.x Package | Direction in 4.x |
|---|---|
| `org.springframework.shell.standard` | Standard APIs consolidated into `spring-shell-core`; legacy annotations like `ShellMethod` no longer have an identically named equivalent |
| `org.springframework.shell.command` | Core command APIs moved to `org.springframework.shell.core.command` |
| `org.springframework.shell.command.annotation` | `org.springframework.shell.core.command.annotation` |
| `org.springframework.shell.table` | `org.springframework.shell.jline.tui.table` |

Do not automatically replace every `org.springframework.shell.standard.*` import with `org.springframework.shell.core.*`. Some legacy annotations were removed and must be migrated to new annotations or redesigned commands.

For other retained standard APIs, the migration guide moves packages under `org.springframework.shell.standard` to `org.springframework.shell.core`; look up each specific class rather than assuming every old type still exists under the same name.

## 3. Migrating from the 3.3 Legacy Model

Example command in Spring Shell 3.3:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ProjectCommands {

    @ShellMethod(value = "List projects.", key = "project list")
    public String list(
            @ShellOption(
                    value = { "--status" },
                    defaultValue = "all",
                    help = "Filter projects by status") String status) {
        return "Projects with status: " + status;
    }
}
```

In Spring Shell 4:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ProjectCommands {

    @Command(name = { "project", "list" }, description = "List projects.")
    public String list(
            @Option(
                    longName = "status",
                    defaultValue = "all",
                    description = "Filter projects by status") String status) {
        return "Projects with status: " + status;
    }
}
```

Changes made:

1. `@ShellComponent` is replaced with `@Component` or an appropriate Spring stereotype.
2. `@ShellMethod` is replaced with `@Command`.
3. `key` is replaced with `name`; `value` describing the command is replaced with `description`.
4. `@ShellOption` is replaced with `@Option`.
5. `value = "--status"` becomes `longName = "status"`; do not include the `--` prefix in `longName`.
6. The option's `help` becomes `description`.

Keep business logic inside the method or service unchanged. Focus on updating command metadata and verifying actual command syntax after upgrading.

## 4. Migrating from the 3.4 New Annotation Model

If the project already uses `@Command` in Spring Shell 3.4, changes are usually smaller because the annotation model is already close to 4.x.

Spring Shell 3.4:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(command = "hello", description = "Greet a user")
    public String hello(
            @Option(longNames = { "name", "user" },
                    shortNames = { 'n', 'u' },
                    defaultValue = "World") String name) {
        return "Hello " + name;
    }
}
```

Spring Shell 4:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(name = "hello", description = "Greet a user")
    public String hello(
            @Option(longName = "name", shortName = 'n',
                    defaultValue = "World") String name) {
        return "Hello " + name;
    }
}
```

Key differences:

- Package `org.springframework.shell.command.annotation` changes to `org.springframework.shell.core.command.annotation`.
- `command` is renamed to `name`.
- `longNames` is renamed to `longName`.
- `shortNames` is renamed to `shortName`.
- Only one long name and one short name remain per option.

If you are using the 3.4 annotation model, do not change `@Command` to `@ShellMethod`. `@ShellMethod` is a legacy API that was removed in 4.x.

## 5. Rename the `command` Attribute to `name`

In the 3.4 annotation model, the `command` attribute specifies the command name and could be used at both class and method levels. In 4.x, `@Command` is only placed on methods and the command name uses the `name` attribute.

| 3.4 | 4.x |
|---|---|
| `@Command(command = "project list")` | `@Command(name = "project list")` |
| `@Command(command = { "project", "list" })` | `@Command(name = { "project", "list" })` |
| `@ShellMethod(key = "project list")` | `@Command(name = { "project", "list" })` |

The command name can be passed as a full string or an array of parts. Spring Shell splits and normalizes the name parts. For multi-level commands, using an array keeps the structure clear:

```java
@Command(name = { "project", "environment", "list" })
public String listEnvironments() {
    return "...";
}
```

In 4.x, do not place `@Command` on a class. To group commands sharing a prefix, use `@CommandGroup` as shown in the next section.

## 6. Migrate Class-Level Command Grouping to `@CommandGroup`

Spring Shell 3.4 allowed placing `@Command` at the class level to declare a shared prefix and group:

```java
// Spring Shell 3.4
@Component
@Command(command = "github auth", group = "GitHub Authentication")
public class GitHubCommands {

    @Command(command = "login", description = "Log in to GitHub")
    public void login() {
        // ...
    }

    @Command(command = "logout", description = "Log out from GitHub")
    public void logout() {
        // ...
    }
}
```

In 3.4, the command class also had to be included in command scanning with `@EnableCommand` or `@CommandScan` depending on how the application was initialized. The example above only illustrates group/prefix mapping.

In Spring Shell 4.0.2 and later:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(prefix = "github auth", name = "GitHub Authentication")
public class GitHubCommands {

    @Command(name = "login", description = "Log in to GitHub")
    public void login() {
        // ...
    }

    @Command(name = "logout", description = "Log out from GitHub")
    public void logout() {
        // ...
    }
}
```

`@CommandGroup` is available since Spring Shell 4.0.2 and acts as a component stereotype. Main attributes:

- `prefix`: shared prefix when invoking commands, such as `github auth`.
- `name`: group name displayed in help.
- `description`: group description.

If a command has its own `group` attribute, the command-level group can override the class's default group. If you only need display grouping without a prefix, use `@CommandGroup(name = "...")`.

With Spring Shell 4.0.0 or 4.0.1, `@CommandGroup` does not exist yet. You can specify the full name in each `@Command(name = ...)` and declare `group` on each method, or upgrade to at least 4.0.2 before migrating class-level grouping.

## 7. Migrate `key`, Aliases, and Command Descriptions

In the legacy model:

- `@ShellMethod(key = ...)` specifies command names.
- `@ShellMethod(value = ...)` specifies the description.
- `key` could contain multiple names to register multiple invocations.

In 4.x:

- `@Command(name = ...)` specifies the primary name.
- `@Command(alias = ...)` declares aliases.
- `@Command(description = ...)` describes the command.
- `@Command(value = ...)` is an alias for `description` in the current 4.x API; prefer `description` for readability.

Example:

```java
@Command(
        name = "project list",
        alias = { "projects", "prj-list" },
        description = "List all projects")
public String list() {
    return "...";
}
```

Do not put multiple command names into `name` intending to create aliases. Use `alias` for alternative names; `name` serves as the primary name.

## 8. Migrate `@Option` Attributes

The `@Option` API in 4.x is simplified compared to the 3.4 annotation model:

| 3.4 `@Option` | 4.x `@Option` | Meaning |
|---|---|---|
| `longNames = { "output", "out" }` | `longName = "output"` | Primary long option name; only one name remains |
| `shortNames = { 'o', 'O' }` | `shortName = 'o'` | Primary short option name; only one character remains |
| `label = "OUTPUT"` | Removed | Label has been removed |
| `description = "Output file"` | `description = "Output file"` | Option description is preserved |
| `defaultValue = "result.txt"` | `defaultValue = "result.txt"` | Default value is preserved |
| `required = true` | `required = true` | Required option constraint is preserved |

Example:

```java
// Spring Shell 3.4
@Option(
        longNames = { "output", "out" },
        shortNames = { 'o', 'O' },
        label = "FILE",
        description = "Output file",
        defaultValue = "result.txt") String output
```

```java
// Spring Shell 4
@Option(
        longName = "output",
        shortName = 'o',
        description = "Output file",
        defaultValue = "result.txt") String output
```

When a 3.x option has multiple long/short names, choose one long name and one short name as the standard. The 4.x annotation API no longer supports an alias list for options. Command aliases do not replace option aliases because they operate at two different levels.

### Migrating from `@ShellOption`

With legacy `@ShellOption`, the `value` attribute could contain option keys. Convert them to `longName` and/or `shortName`:

```java
// Spring Shell 3.3
@ShellOption(value = { "--output", "-o" },
        defaultValue = "result.txt",
        help = "Output file") String output
```

```java
// Spring Shell 4
@Option(longName = "output", shortName = 'o',
        defaultValue = "result.txt",
        description = "Output file") String output
```

The name in `longName` is `output`, not `--output`; the name in `shortName` is the character `o`, not the string `-o`.

## 9. Migrate Positional Parameters to `@Argument`

In 4.x, `@Option` represents named parameters, while `@Argument` represents positional parameters. Decide clearly which CLI syntax users need:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "project show", description = "Show a project")
public String show(
        @Argument(index = 0, description = "Project identifier") long id,
        @Option(longName = "details", description = "Include full details") boolean details) {
    return "Project " + id + ", details=" + details;
}
```

Users can invoke the command with a positional ID and a named option, for example `project show 42 --details true`.

`@Arguments` collects remaining positional tokens into an array or collection type. Example using `List<String>`:

```java
import java.util.List;

@Command(name = "project tag", description = "Add tags to a project")
public String addTags(
        @Argument(index = 0, description = "Project identifier") long projectId,
        @Arguments(description = "Tags to add") List<String> tags) {
    return "...";
}
```

Do not confuse `@Arguments` with a multi-valued option: this annotation collects remaining positional arguments and does not replicate every use of the old `@ShellOption(arity = ...)`.

## 10. Handle `arity` and Multi-Valued Options

Legacy `@ShellOption` had an integer `arity` attribute; the 3.4 annotation model had `OptionArity`, `arityMin`, and `arityMax`. The Spring Shell 4.0.x `@Option` API uses a simpler option naming model and does not have the same set of arity attributes as 3.4 annotations.

If an old command accepted multiple tokens after an option, do not invent a nonexistent `arity` attribute in 4.x. Choose a new representation based on the syntax to preserve:

- If the data can be a single value, use a single `@Option` and define a format such as a comma-separated string.
- If the values are remaining positional arguments, use `@Arguments` with an array or collection.
- If you must preserve multi-valued option semantics or custom parsing rules, check the parser capabilities of the target version and consider programmatic command registration.

Write tests for zero values, one value, multiple values, and exceeding allowed counts. Do not assume that compiling code means the old syntax works identically.

## 11. Move Availability and Completion into `@Command`

In the 3.4 annotation model, command availability could be declared using a separate annotation:

```java
// Spring Shell 3.4
@Command(command = "download")
@CommandAvailability("loginAvailabilityProvider")
public void download() {
    // ...
}
```

In 4.x, configure the provider directly on `@Command`:

```java
@Command(
        name = "download",
        availabilityProvider = "loginAvailabilityProvider")
public void download() {
    // ...
}
```

Completion is also consolidated at the command level:

```java
@Command(
        name = "project deploy",
        completionProvider = "projectDeployCompletionProvider")
public void deploy(
        @Option(longName = "environment") String environment,
        @Option(longName = "region") String region) {
    // ...
}
```

In 4.x, `@OptionValues` and value providers attached directly to `@ShellOption` are no longer used. Instead, create a `CompletionProvider` bean and reference it with `completionProvider`. The completion provider receives the command's completion context, allowing it to provide suggestions based on multiple options at once.

Similarly, separate availability annotations in 3.x such as `@CommandAvailability` or `@ShellMethodAvailability` move into the `availabilityProvider` attribute of `@Command`.

`@Command` also has an `exitStatusExceptionMapper` attribute to specify a bean that maps exceptions to exit statuses. When migrating exception handling from 3.x, review old resolvers/mappers and move to the new mechanism rather than keeping removed annotations.

## 12. Handle the Removed `interactionMode`

The 3.x annotation model could attach `interactionMode` to designate a command for interactive or non-interactive shells. In 4.x, `InteractionMode` is no longer used and commands are no longer individually marked by mode.

The application selects the shell mode at startup. All commands are registered with the shell and execute under the mode the shell is running in. If a command genuinely requires a terminal, check interactivity at runtime and show an appropriate message; do not try to recreate `interactionMode` using a custom attribute on `@Command`.

## 13. Migrate the Command Registration Mechanism

### Spring Boot Applications

In Spring Shell 3.4, applications commonly declared `@EnableCommand` or `@CommandScan`, even when using Spring Boot. In 4.x, Spring Boot auto-configuration scans commands automatically; remove `@CommandScan` and do not add `@EnableCommand` merely to enable command scanning.

Command classes must still be discovered by Spring. Use `@Component`, `@Service`, or `@CommandGroup` and ensure the package is covered by component scanning.

### Non-Spring Boot Applications

For plain Spring Framework applications, continue using `@EnableCommand` on configuration with the new import:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.annotation.EnableCommand;

@Configuration(proxyBeanMethods = false)
@EnableCommand(ProjectCommands.class)
public class ShellConfiguration {
}
```

`@CommandScan` has been removed. Switch to `@EnableCommand` with an explicit list of command classes or an appropriate programmatic registration approach.

## 14. Module and Dependency Changes Accompanying Packages

Some post-upgrade import errors stem from modules being merged or renamed:

| 3.x Module | Change in 4.x |
|---|---|
| `spring-shell-standard` | Merged into `spring-shell-core` |
| `spring-shell-standard-commands` | Merged into `spring-shell-core` |
| `spring-shell-autoconfigure` | Renamed to `spring-shell-core-autoconfigure` |
| `spring-shell-table` | Merged into `spring-shell-jline` |

In addition:

- `spring-shell-core` no longer depends on Spring Boot. Spring Boot applications need `spring-shell-core-autoconfigure` or a Spring Shell starter.
- `spring-shell-core` no longer pulls in JLine. If a JLine-based console is needed, add `spring-shell-jline` or the corresponding starter.
- Built-in commands previously in `spring-shell-standard-commands` have been moved into core.

Do not simply delete old modules from the build file without checking which features the application uses. If the project uses the table API, JLine console, or Spring Boot auto-configuration, add the corresponding target module.

## 15. Recommended Upgrade Workflow

Follow this order to limit error scope:

1. **Upgrade to the latest Spring Shell 3.4.x.** Keep compatible Spring Boot 3.x and resolve deprecation warnings first.
2. **Identify the command model.** Locate `@ShellComponent`/`@ShellMethod`/`@ShellOption` and the new annotation model's `@Command`/`@Option`.
3. **Migrate legacy annotations if still used.** Switch to `@Component`, `@Command`, `@Option`, `@Argument`.
4. **Upgrade Spring Boot and Framework.** Spring Shell 4 requires Spring Boot 4+ and Spring Framework 7+.
5. **Update dependency modules.** Switch autoconfigure, remove merged modules, and add JLine if needed by the application.
6. **Update imports.** Change annotation packages to `org.springframework.shell.core.command.annotation` and related APIs to their new packages.
7. **Update annotation attributes.** Change `command` to `name`, `longNames` to `longName`, `shortNames` to `shortName`; remove `label` and other removed attributes.
8. **Migrate grouping.** Use `@CommandGroup` for class-level prefix/group if targeting 4.0.2+.
9. **Migrate customizations.** Consolidate availability, completion, and exception mapping onto `@Command`.
10. **Update registration.** Remove `@CommandScan` in Spring Boot; keep `@EnableCommand` for non-Boot apps.
11. **Compile and run tests.** Verify help, command names, options, arguments, completion, and availability.
12. **Verify runtime behavior.** Test interactive/non-interactive modes, scripts, and exit status since Spring Shell 4 has its own execution changes.

## 16. Search for Legacy APIs in the Source Code

Before compiling, search for old annotations and attributes in source:

```bash
rg -n "ShellComponent|ShellMethod|ShellOption|CommandAvailability|ShellMethodAvailability|CommandScan|OptionValues|interactionMode|longNames|shortNames|label|command\s*=" src
```

This is a starting checklist, not an automated replacement command. A string like `command =` may appear in unrelated configurations; inspect each match before editing.

Check imports:

```bash
rg -n "org\.springframework\.shell\.(standard|command\.annotation|table)" src
```

After updating, recompile and confirm no imports to removed legacy annotations remain.

## 17. Testing After Migration

A command that compiles can still change syntax or fail to register. Write tests covering user-visible behaviors:

| Item | What to verify |
|---|---|
| Registration | Command appears in help and registry |
| Command name | Primary name and aliases remain accurate |
| Group/prefix | Command group and prefix do not change unintentionally |
| Description/help | Descriptions and option guidance remain clear |
| Long/short option | `--name` and `-n` work properly |
| Option default | Default values and required behavior remain correct |
| Positional argument | `@Argument(index=...)` receives the right position |
| Multi-argument | `@Arguments` collects remaining tokens properly |
| Availability | Command is hidden/unavailable in the right states |
| Completion | `CompletionProvider` returns accurate suggestions |
| Exception/exit status | Exceptions map to the right exit codes |
| Spring profile | Only commands for active profiles are registered |
| Interactive mode | Commands do not wrongly rely on the old `InteractionMode` |

Run tests with the target Spring Shell version, not just compilation. If option syntax changed, check both help output and existing scripts to catch user-facing breaking changes.

## 18. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `ShellMethod` or `ShellOption` not found | Legacy annotations were removed in 4.x | Migrate to `@Command` and `@Option` |
| `org.springframework.shell.command.annotation` does not exist | 3.4 package not yet updated | Use `org.springframework.shell.core.command.annotation` |
| `command` is no longer a valid attribute | `@Command.command` was renamed to `name` | Change `command =` to `name =` |
| `@Command` cannot be applied to class | 4.x only allows `@Command` on methods | Use `@CommandGroup` on the class |
| Old group/prefix missing | Class-level mapping not migrated | Set `prefix` and `name` in `@CommandGroup` |
| `longNames`/`shortNames` do not compile | 4.x uses singular long/short name | Pick one `longName` and one `shortName` |
| `label` no longer exists | Option label was removed | Put helpful details in `description` |
| `@OptionValues` not found | Completion moved to command level | Create a `CompletionProvider` and set `completionProvider` |
| `@CommandScan` not found | Annotation was removed | Remove in Boot or use `@EnableCommand` outside Boot |
| Command does not appear | Class is not a bean or package is not scanned | Check `@Component`/`@CommandGroup` and component scan |
| Missing table or JLine classes | Modules were merged/renamed | Use `spring-shell-jline` and the new table package |
| Spring Boot auto-config not working | `spring-shell-core` no longer pulls Boot | Add starter or `spring-shell-core-autoconfigure` |
| Command fails only when passing multiple values | Old arity semantics not redesigned | Use `@Arguments` if appropriate or programmatic registration |

## 19. Migration Completion Checklist

- [ ] Upgraded project to latest Spring Shell 3.4.x before moving to 4.x.
- [ ] Upgraded Spring Boot to 4+ and Spring Framework to 7+.
- [ ] Removed `@ShellComponent`, `@ShellMethod`, and `@ShellOption`.
- [ ] Migrated annotation packages to `org.springframework.shell.core.command.annotation`.
- [ ] Changed `@Command(command = ...)` to `@Command(name = ...)`.
- [ ] `@Command` is placed only on methods.
- [ ] Migrated class-level grouping to `@CommandGroup` if using 4.0.2+.
- [ ] Changed `longNames`/`shortNames` to `longName`/`shortName` and handled extra aliases.
- [ ] Removed `label`, `@OptionValues`, and old `interactionMode`.
- [ ] Moved availability/completion/exception mapping into `@Command` attributes.
- [ ] Used `@Argument`/`@Arguments` for positional inputs.
- [ ] Removed `@CommandScan` in Spring Boot apps.
- [ ] Kept `@EnableCommand` for non-Spring Boot apps.
- [ ] Updated `spring-shell-core-autoconfigure` and `spring-shell-jline` modules as needed.
- [ ] Tested help, registration, options, arguments, completion, and exit status.
- [ ] Tested existing scripts and command syntax against 4.x.

## References

1. [Spring Shell – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) – breaking changes from 3.x to 4.x, annotations, command grouping, registration, and dependency modules.
2. [Spring Shell 3.3 – Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html) – legacy `@ShellComponent`, `@ShellMethod`, and `@ShellOption` model.
3. [Spring Shell 3.4 – `@Command` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Command.html) – package and `command` attribute in the 3.4 annotation model.
4. [Spring Shell 4 – `@Command` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html) – `name`, `alias`, `availabilityProvider`, `completionProvider`, and `exitStatusExceptionMapper` attributes.
5. [Spring Shell 4 – `@Option` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html) – `longName`, `shortName`, `description`, `required`, and `defaultValue`.
6. [Spring Shell 4 – `@Argument` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html) – positional arguments by index.
7. [Spring Shell 4 – `@CommandGroup` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html) – command prefix and group, available since 4.0.2.
8. [Spring Shell 4 – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) – annotation and programmatic registration in Spring Boot/Framework.
9. [Spring Shell Releases](https://github.com/spring-projects/spring-shell/releases) – verify features and changes per 4.0.x release.

When upgrading from Spring Shell 3.x to 4.x, first identify whether the project uses 3.3 legacy annotations or the 3.4 new annotation model. Then update packages, rename `command` to `name`, move command grouping to `@CommandGroup`, and update options and registration to the new APIs. Finally, verify help, command syntax, and real scripts to ensure the migration not only compiles cleanly but also preserves the user experience.
