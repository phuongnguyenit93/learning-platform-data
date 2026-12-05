# Scope of Legacy Annotations When Upgrading to Spring Shell 4.x

When upgrading a Spring Shell application from 3.x to 4.x, legacy annotations such as `@ShellComponent`, `@ShellMethod`, and `@ShellOption` are no longer supported. They were deprecated in the 3.x line and removed in 4.x. Consequently, source code still importing these annotations must be migrated before compiling against Spring Shell 4.

The key distinction is that Spring Shell 3.x had two generations of annotation APIs. The legacy annotation set resides in `org.springframework.shell.standard`; the newer `@Command`, `@Option`, `@Argument` model resides in `org.springframework.shell.command.annotation`. In 4.x, the new model continues to be used, though the package and several attributes changed. This lesson defines where legacy annotations remain valid, identifies what was removed, and guides migration layer by layer across the API.

## 1. Which Versions Still Support Legacy Annotations?

The legacy annotation set was widely used in Spring Shell applications before the new command model arrived. In Spring Shell 3.x, it remained in place to ease transition but was deprecated. Starting in Spring Shell 4.x, the legacy annotations and their related APIs were removed from the framework.

| Spring Shell Generation | Legacy Annotation Status | Maintenance Guidance |
| --- | --- | --- |
| 2.x | Standard annotation model for declaring commands | Projects typically use `@ShellComponent`, `@ShellMethod`, `@ShellOption` |
| 3.x | Still present but deprecated; framework introduces the new `@Command`, `@Option`, `@Argument` model | Legacy code can remain during transition, but plan replacement before a major version upgrade |
| 4.x | Legacy annotations and related APIs removed | Code importing legacy annotations fails to compile on 4.x APIs; must migrate to the new model |

Commonly encountered legacy annotations include:

- `@ShellComponent`: marks a class containing command methods. In 3.x, it also acts as a Spring stereotype backed by `@Component`.
- `@ShellMethod`: marks a method callable from the shell; `value` provides the description and `key` specifies the invocation name or aliases.
- `@ShellOption`: defines option names, default values, and how method parameters are bound.
- Supporting annotations and APIs accompanying the legacy model, such as help customization, command availability, or parameter processing mechanisms.

In 4.x, there is no compatibility mode or configuration property to re-enable the legacy annotation set. If you must maintain a release branch running on 3.x, keep that branch on 3.x dependencies; code compiled for 4.x must use the new API.

## 2. Distinguishing the Two Annotation Models in Spring Shell 3.x

Distinguishing the two models in 3.x matters because not every change is merely renaming an annotation.

| Model | Package in Spring Shell 3.x | Primary Annotations | Status in 4.x |
| --- | --- | --- | --- |
| Legacy | `org.springframework.shell.standard` | `@ShellComponent`, `@ShellMethod`, `@ShellOption` | Removed |
| New annotations | `org.springframework.shell.command.annotation` | `@Command`, `@Option`, `@Argument` | Retained after updating packages and adjusting API attributes |

For example, a 3.x project might contain both classes using `@ShellComponent`/`@ShellMethod` and classes using `@Command`/`@Option`. When upgrading to 4.x, only classes using the new model provide a smooth transition base; legacy classes must still be rewritten.

The new model in 3.x also included some declaration styles no longer valid in 4.x. For instance, `@Command` could previously be placed on a class to declare a prefix and group; in 4.x, `@Command` applies only to methods. Simply swapping import packages while leaving class-level `@Command` usage intact will not complete the upgrade.

## 3. Replacing Legacy Annotations

The table below summarizes how to migrate from the legacy set to the 4.x API. This is a semantic mapping; not every legacy attribute has a one-to-one counterpart.

| Legacy API | Previous Role | Representation in Spring Shell 4.x |
| --- | --- | --- |
| `@ShellComponent` | Marks bean containing commands | Use `@Component`, `@Service`, or an appropriate Spring stereotype on the class containing command methods |
| `@ShellMethod(value = ..., key = ...)` | Registers method, description, and command name | Use `@Command(name = ..., description = ...)` on the method |
| `@ShellOption(value = "--name")` | Declares a long option | Use `@Option(longName = "name")` on the parameter |
| `@ShellOption(value = "-n")` | Declares a short option | Use `@Option(shortName = 'n')` |
| `@ShellOption(defaultValue = ...)` | Default value | Use `@Option(defaultValue = ...)`, and re-verify behavior when the option is omitted |
| `@ShellMethod(group = ...)` | Groups commands in help | Use `group` on `@Command`; for a shared class-level prefix and group, use `@CommandGroup` |
| Parameters inferred by name in legacy | Binds arguments under old conventions | Declare explicitly with `@Argument` or `@Option` depending on command syntax |

### Example Before Upgrading

The snippet below illustrates the legacy model in a Spring Shell 3.x application:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class UserCommands {

    @ShellMethod(
        value = "Create a new user.",
        key = "user create"
    )
    public String create(
            @ShellOption(value = "--username") String username,
            @ShellOption(value = "--role", defaultValue = "viewer") String role) {
        return "Created " + username + " with role " + role;
    }
}
```

In this example, `@ShellComponent` makes the class a Spring-managed bean; `@ShellMethod` registers the `user create` command; `@ShellOption` binds the two options to the `username` and `role` parameters.

### Example After Upgrading to Spring Shell 4.x

In 4.x, commands are declared on methods of a Spring bean. `@Command` uses `name` to define the command path, while `@Option` uses `longName` or `shortName` to define options.

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class UserCommands {

    @Command(
        name = {"user", "create"},
        description = "Create a new user."
    )
    public String create(
            @Option(longName = "username", required = true) String username,
            @Option(longName = "role", defaultValue = "viewer") String role) {
        return "Created " + username + " with role " + role;
    }
}
```

Users still invoke the command via the familiar path:

```text
shell:> user create --username linh --role editor
Created linh with role editor
```

In the 4.x API, `name` is an array of command path segments. For instance, `{"user", "create"}` represents the two segments `user` and `create`. The `alias` attribute on `@Command` declares alternative names for the command. Do not mechanically convert a legacy `key` array used for multiple aliases into `name`, because `name` defines the command path whereas `alias` defines aliases.

## 4. Package and Structure Changes for `@Command`

When migrating the new annotation model from 3.x to 4.x, update both imports and class organization:

| Element | Spring Shell 3.x | Spring Shell 4.x |
| --- | --- | --- |
| New annotation package | `org.springframework.shell.command.annotation` | `org.springframework.shell.core.command.annotation` |
| Command name | `@Command(command = ...)` | `@Command(name = ...)` |
| `@Command` target | Allowed on classes and methods | Allowed on methods only |
| Shared group and prefix | Could be declared with class-level `@Command` | Use `@CommandGroup(prefix = ..., name = ...)` |
| Registration in Spring Boot | Typically used `@CommandScan` or `@EnableCommand` | Command scanning is automatically enabled by Spring Boot; `@CommandScan` was removed |

Example of declaring a command group in Spring Shell 4.x:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(
    prefix = "user",
    name = "User Management"
)
public class UserCommands {

    @Command(name = "create", description = "Create a new user.")
    public String create() {
        return "User created";
    }

    @Command(name = "list", description = "List users.")
    public String list() {
        return "User list";
    }
}
```

`@CommandGroup` supplies the `user` prefix for commands in the class and the group name shown in help. This annotation was introduced in Spring Shell 4.0.2; if your project is on 4.0.0 or 4.0.1, specify the full command name on each method, such as `@Command(name = {"user", "create"})`, or upgrade to a version with `@CommandGroup`.

For Spring Boot 4 applications, command scanning is auto-configured; do not carry over `@CommandScan` from 3.x code. For plain Spring applications without Boot, you still need to enable command registration with `@EnableCommand` and specify configuration or command targets per the 4.x API.

## 5. Changes to Option Declarations

In 3.x's new annotation model, `@Option` allowed declaring multiple long names and multiple short names via `longNames` and `shortNames`. In 4.x, `@Option` has only a single `longName` and a single `shortName`; the `label` attribute was also removed.

| Spring Shell 3.x | Spring Shell 4.x | Notes |
| --- | --- | --- |
| `longNames = {"username", "user"}` | `longName = "username"` | Pick one primary long name; removing alternatives should be treated as a CLI syntax change |
| `shortNames = {'u', 'U'}` | `shortName = 'u'` | Only a single short name |
| `required = true` | `required = true` | Still means the option is required |
| `defaultValue = "viewer"` | `defaultValue = "viewer"` | Verify the default value converts cleanly to the parameter type |
| `label = "User name"` | `label` attribute removed | Move necessary details into `description` or command `help` |

Example 4.x option:

```java
@Command(name = "user-create", description = "Create a user.")
public String create(
        @Option(
            longName = "username",
            shortName = 'u',
            required = true,
            description = "Username"
        ) String username) {
    return "Created " + username;
}
```

For already-released commands, dropping option aliases can impact user scripts and documentation. Inventory all legacy syntax currently in use, choose one primary name in 4.x, and update scripts, guides, examples, and tests together. If multiple invocation forms must be kept, consider command-level aliases where appropriate; command aliases cannot substitute for per-option aliases.

Spring Shell 4 also requires an option to always take a value, even for boolean options. Thus, bare flag syntax like `--enabled` no longer implicitly sets a boolean to true as in some other CLIs. Pass values explicitly in 4.x syntax, such as `--enabled=true`. Short options also cannot be bundled together like `-abc`; pass each option individually per supported syntax.

## 6. Supporting Annotations and Hooks That Must Also Migrate

Upgrading involves more than turning `@ShellMethod` into `@Command`. Several capabilities previously configured via separate annotations or extension points were reorganized in 4.x.

| 3.x API or Pattern | Change in 4.x | Migration Path |
| --- | --- | --- |
| `@CommandAvailability` or custom availability hooks | Availability metadata moved into `@Command` | Use `@Command(availabilityProvider = "...")` with an `AvailabilityProvider` bean |
| `@OptionValues` and per-option completers | `@OptionValues` removed; completion moved to the command level | Use `@Command(completionProvider = "...")` with a `CompletionProvider` bean |
| Multiple command customization annotations | Command settings consolidated into `@Command` | Review availability, completion, help, and exception mapping and move them to the corresponding attributes |
| `CommandExceptionResolver` / `CommandHandlingResult` | Exception and exit code model simplified | Use `ExitStatusExceptionMapper` and `@Command(exitStatusExceptionMapper = "...")` when mapping exceptions |
| `InteractionMode` | Enum removed; commands no longer declare interactive/non-interactive flags separately | Select the shell mode at startup; commands run under the chosen mode |

Example availability migration:

```java
@Command(
    name = "download",
    availabilityProvider = "downloadAvailability"
)
public void download() {
    // Download data once connected.
}

@Bean
AvailabilityProvider downloadAvailability() {
    return () -> connected
            ? Availability.available()
            : Availability.unavailable("you are not connected");
}
```

Example completion migration:

```java
@Command(
    name = "hello",
    completionProvider = "helloCompletionProvider"
)
public void hello(@Option(longName = "name") String name) {
    System.out.println("Hello " + name);
}

@Bean
CompletionProvider helloCompletionProvider() {
    return context -> List.of();
}
```

The provider body in the example is the extension point for returning proposals tailored to current state and input context. When migrating older completers, review logic at the command level because the new provider can inspect context across multiple options together.

## 7. Platform Changes Affecting the Upgrade

Spring Shell 4 builds on Spring Framework 7; Spring Boot support requires Spring Boot 4 or newer. Therefore, an application that upgrades only the Spring Shell version while staying on Boot 3 will not meet the 4.x compatibility requirements.

Notable dependency changes include:

- `spring-shell-core` no longer depends on Spring Boot. Boot applications must add `spring-shell-core-autoconfigure` or an appropriate Spring Shell starter.
- `spring-shell-core` no longer depends on JLine. If a JLine-based shell is needed, add `spring-shell-jline` or use a starter preconfigured with the corresponding runner.
- The `spring-shell-standard` and `spring-shell-standard-commands` modules were merged into `spring-shell-core`.
- The `spring-shell-autoconfigure` module was renamed to `spring-shell-core-autoconfigure`.
- The `spring-shell-table` module was merged into `spring-shell-jline`.

These changes are not annotations, yet they can break the build even after all command source code is migrated. Update dependencies and verify imports for related APIs before diagnosing compilation failures.

## 8. Safe Migration Roadmap

Break the upgrade into small steps so you can clearly tell annotation issues apart from platform issues:

1. **Stabilize on 3.x:** upgrade to the latest Spring Shell 3.4.x release before jumping major versions, as recommended in the official migration guide.
2. **Inventory annotations:** search for all `org.springframework.shell.standard` imports and record every use of `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and supporting annotations.
3. **Catalog commands:** document command keys, aliases, groups, options, arguments, defaults, availability, completion, and exception handling currently in use.
4. **Migrate command classes:** replace `@ShellComponent` with an appropriate Spring stereotype; replace `@ShellMethod` with `@Command`; replace `@ShellOption` with `@Option` or `@Argument` to match actual syntax.
5. **Migrate groups and prefixes:** replace class-level `@Command` usage from 3.x with `@CommandGroup` in supporting 4.x versions, or declare full command names on each method.
6. **Update configuration and dependencies:** upgrade Spring Boot to 4+, update Spring Shell modules, remove `@CommandScan` from Boot config, and retain `@EnableCommand` if not using Boot.
7. **Verify CLI behavior:** execute commands via primary names and aliases, testing required options, defaults, booleans, arguments, quoting, help, completion, availability, and exit codes.
8. **Update scripts and docs:** fix any changed syntax, especially option names, bundled short options, and command aliases.

If an organization must maintain both 3.x and 4.x release lines simultaneously, consider isolating version-specific command adapter classes into separate modules or source sets. Core domain logic such as services, repositories, and data models can be shared; each adapter maps its CLI syntax onto the same services. This avoids tying shared code to annotations that exist in only one major version.

## 9. Common Upgrade Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| `ShellComponent` or `ShellMethod` not found at compile time | Legacy annotations were removed in 4.x | Migrate classes to `@Component` and methods to `@Command` |
| `org.springframework.shell.command.annotation` not found | Package for the new annotation API changed | Use `org.springframework.shell.core.command.annotation` |
| `@Command(command = ...)` fails to compile | The `command` attribute was renamed to `name` | Switch to `name`, expressing path segments as array elements |
| `@Command` on a class causes a compile error | 4.x only permits `@Command` on methods | Use `@CommandGroup` or declare full paths on methods |
| `@CommandScan` not found in Boot | Boot 4 enables command scanning automatically; annotation removed | Remove `@CommandScan`; for non-Boot apps, use `@EnableCommand` |
| `longNames` or `shortNames` fail to compile | 4.x uses singular `longName` and `shortName` | Choose one long name and one short name per option |
| `label` or `@OptionValues` no longer exists | Label metadata and option-level completion were removed | Move descriptions into `description`/`help`, and use command-level `CompletionProvider` |
| Boolean scripts stop working | The 4.x parser requires option values | Pass `--enabled=true` or `--enabled=false` explicitly |
| Spring Boot or JLine dependency errors | Platform baseline and module layout changed | Upgrade Boot to 4+, add starter/autoconfigure and JLine as needed |

## 10. Post-Upgrade Annotation Scope Verification Checklist

- No `org.springframework.shell.standard` imports remain in 4.x command classes.
- Every command is declared with `@Command` on a Spring bean method.
- Every option uses singular `longName` or `shortName`; no `longNames`, `shortNames`, or `label` remain.
- Positional parameters are declared explicitly with `@Argument` or `@Arguments`.
- Class-level groups and prefixes use `@CommandGroup` where supported by the version.
- Availability, completion, and exception mapping use the new providers.
- Command registration configuration is accurate: Boot scans automatically; non-Boot apps enable `@EnableCommand`.
- Scripts and CLI documentation are updated for the 4.x parser.
- Builds and tests confirm commands work on the compatible Spring Boot/Spring Framework stack.

## References

- [Spring Shell — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell 3.3 — Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html)
- [Spring Shell 4.0.3 — Command API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell 4.0.3 — Option API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
- [Spring Shell 4.0.3 — CommandGroup API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html)
- [Spring Shell 4.0.3 — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell 4.0.3 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
