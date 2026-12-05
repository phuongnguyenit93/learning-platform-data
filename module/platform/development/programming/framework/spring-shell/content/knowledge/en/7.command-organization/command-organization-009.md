# Hiding Commands from Help Based on Version Capabilities

A Spring Shell application may contain commands meant for maintenance, diagnostics, operational support, or internal testing. These commands still need to be registered for authorized operators, yet do not necessarily need to appear in `help` listings or completion suggestions for regular users. Spring Shell provides `hidden` metadata to mark such commands; how you declare it depends on the version and registration model.

A crucial point is that **hiding a command only limits discoverability**. Anyone who knows the exact command name and arguments can still invoke it. Therefore, `hidden` does not replace access control checks in the application.

## What does a hidden command affect?

In Spring Shell 3.2.x–3.4.x documentation, a command marked hidden is excluded from the following discovery surfaces:

- The `help` command listing.
- The detailed help page when a user runs `help <command>`; the shell responds as if the command does not exist.
- Command completion suggestions in an interactive session.
- Bash completion.

The command still exists in the registration structure and can still be executed if the user knows its name and required options. Consequently, hiding a command is not the same as removing it from the application, making it unavailable, or blocking invocation.

```mermaid
flowchart TD
    A[Command is registered] --> B{Hidden metadata?}
    B -- No --> C[Shown in help and completion]
    B -- Yes --> D[Hidden from supported discovery surfaces]
    C --> E[User looks up command name]
    D --> F[User must know command name]
    E --> G[Parser resolves command]
    F --> G
    G --> H{Command exists and is available?}
    H -- Yes --> I[Execute command]
    H -- No --> J[Return appropriate message]
```

The diagram shows that `hidden` metadata neither removes the command from the registry nor prevents the parser from resolving its name. When testing, verify hiding from help/completion separately from direct execution by full name.

## Choosing a declaration approach by version

Support for hiding via annotations has changed across Spring Shell releases. Do not assume an attribute present in Javadoc for a newer release is supported in every older version.

| Documented version | Programmatic model | Annotation model |
|---|---|---|
| Spring Shell 3.0.x–3.3.x, including 3.2.8 and 3.3.4 docs | `CommandRegistration.Builder.hidden()` or `hidden(true)` | Docs explicitly state hidden commands are not yet supported via annotation-based configuration |
| Spring Shell 3.4.1 | `CommandRegistration.Builder.hidden()` or `hidden(true)` | 3.4.1 docs still state not yet supported via annotations |
| Spring Shell 3.4.3 | `CommandRegistration.Builder.hidden()` or `hidden(true)` | Supported; use `hidden = true` in `@Command` to hide from help listings |
| Spring Shell 4.0.x | `Command.Builder.hidden(true)` or `AbstractCommand` constructor taking `hidden` | `@Command(hidden = true)` exists in API; 4.0.3 annotation targets methods (`@Target(METHOD)`) |

The 3.4.1 and 3.4.3 milestones show why checking patch versions matters. If a project uses 3.4.x, open the documentation for the exact version declared in dependency management. For Spring Shell 2.1.x, do not reuse 3.x/4.x hidden examples without verifying the specific 2.1.x API; the 2.1.1 documentation does not describe hidden commands under the later model.

## Spring Shell 3.0.x–3.4.1: use CommandRegistration.Builder

In versions 3.0.x, 3.1.x, 3.2.x, 3.3.x, and 3.4.1, hidden command documentation instructs using the programmatic model. Call `hidden()` or `hidden(true)` on `CommandRegistration.Builder` to mark the registration.

Example registering a diagnostic command as a bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
class InternalCommandConfiguration {

    @Bean
    CommandRegistration diagnosticsCommand() {
        return CommandRegistration.builder()
                .command("diagnostics")
                .description("Display diagnostic information")
                .hidden()
                .withTarget()
                    .function(context -> "Internal diagnostic information")
                    .and()
                .build();
    }
}
```

`CommandRegistration` describes the command, metadata, and execution target. When Spring Shell discovers the bean and registers it in `CommandCatalog`, the hidden attribute is retained in the registration. You can use `.hidden(true)` to make the boolean explicit or `.hidden(false)` when you want the command visible.

Example setting state conditionally from configuration:

```java
boolean hideDiagnostics = true;

CommandRegistration registration = CommandRegistration.builder()
        .command("diagnostics")
        .description("Display diagnostic information")
        .hidden(hideDiagnostics)
        .withTarget()
            .function(context -> "Internal diagnostic information")
            .and()
        .build();
```

This condition merely illustrates passing a value to the builder. In a real application, the value can come from Spring configuration, a profile, or a feature flag. Clearly define who can enable the feature and avoid letting a public configuration accidentally expose internal commands.

### Why not use @Command(hidden = true) in these versions?

Spring Shell 3.2.8, 3.3.4, and 3.4.1 documentation explicitly states that hidden commands are not yet supported with annotation-based configuration. Even though later annotation APIs added a `hidden` attribute, that does not make newer examples backward-compatible with older releases.

If your project is on one of these versions, move only the commands that need to be hidden to programmatic registration via `CommandRegistration`. Do not add an annotation attribute expecting it to take effect when the running version does not support it yet.

## Spring Shell 3.4.3: hiding with annotations

As of Spring Shell 3.4.3 documentation, hidden commands are supported in annotation-based configuration. You can set `hidden = true` directly on a `@Command` method:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class DiagnosticsCommands {

    @Command(
            command = "diagnostics",
            description = "Display diagnostic information",
            hidden = true
    )
    public String diagnostics() {
        return "Internal diagnostic information";
    }
}
```

In Spring Shell 3.4.3, `hidden = true` is documented as hiding the command from the help listing. Test `help` and completion in the actual running version if your product requires hiding across all discovery surfaces. This check is especially helpful when upgrading from 3.4.1, where docs still stated annotation-based hiding was unsupported.

## Spring Shell 4.0.x: annotation and programmatic APIs

Spring Shell 4.0.x provides the `hidden` attribute on `org.springframework.shell.core.command.annotation.Command`. You can use the annotation on a command method:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class DiagnosticsCommands {

    @Command(
            name = "diagnostics",
            description = "Display diagnostic information",
            hidden = true
    )
    public String diagnostics() {
        return "Internal diagnostic information";
    }
}
```

In the 4.0.3 API, `@Command` is declared with `@Target(METHOD)`. Therefore, place `hidden = true` on command methods; do not carry class-level examples from the 3.4.x annotation model straight into 4.0.x.

If registering commands in code, `Command.Builder` provides `hidden(boolean)`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class InternalCommandConfiguration {

    @Bean
    Command diagnosticsCommand() {
        return Command.builder()
                .name("diagnostics")
                .description("Display diagnostic information")
                .hidden(true)
                .execute(context -> {
                    context.outputWriter()
                            .println("Internal diagnostic information");
                });
    }
}
```

`Command.Builder.execute(Consumer<CommandContext>)` creates a command that executes the lambda body. `hidden(true)` stores the hidden metadata on the command. The 4.x API also offers `AbstractCommand` with a constructor taking `hidden` if the application needs a specialized command class instead of the builder.

`Command.isHidden()` lets you inspect the hidden status of a command. In the 4.x model, the command remains managed by `CommandRegistry`; `hidden` is command metadata rather than an operation that removes the command from the registry.

## Hiding, unavailability, and unregistering are three distinct concepts

These three mechanisms serve different purposes:

| Mechanism | Meaning | Callable by known name? |
|---|---|---|
| Hidden | Reduces discoverability in help/completion per version support | Yes; hidden commands can still execute |
| Availability | Command is registered but not currently permitted to run in the present state | Cannot execute when unavailable; shell can explain why |
| Unregister | Removes the command from the catalog/registry | Cannot resolve command until registered again |

For example: `diagnostics` may always exist yet remain hidden from regular users; `download` may appear in help yet only run after connecting; a feature-flagged command may be registered when the flag turns on and unregistered when turned off. Picking the right mechanism keeps shell responses aligned with actual system state.

## Hidden commands are not a security mechanism

Never use `hidden` to protect sensitive operations such as deleting data, exporting personal information, changing permissions, or running administrative actions. Users can discover command names through old documentation, terminal history, logs, source code, or colleagues. Spring Shell documentation explicitly warns that hidden commands remain executable if the caller knows the name and options.

If a command must restrict users, enforce authorization in the security layer or service before running business logic. For instance, an admin command can check the current principal, role, or account permissions; this check must execute even when the command is invoked directly by its full name.

If a command should not exist in a specific deployment profile, consider not creating its bean or not registering the command in that configuration. If a command must disappear while the application is running, unregister it through the version's registry/catalog API. Only use `hidden` when the goal is keeping a command available without advertising it in discovery surfaces.

## Testing hidden commands

Do not stop at verifying that the annotation or builder accepted `hidden = true`. Test the user-visible behavior:

1. Run `help` and verify the hidden command does not appear in the listing.
2. Run `help diagnostics` and confirm the response matches the version's hidden behavior.
3. Press Tab at the start of the line or after a relevant prefix and verify the hidden command is not suggested if your version supports hiding from completion.
4. If the application generates Bash completion, regenerate the completion script and confirm the hidden command is omitted.
5. Type `diagnostics` directly to confirm the command still executes when the design requires preserving direct invocation.
6. Check commands with aliases; confirm aliases are not exposed in listings or suggestions when hidden is applied.
7. Test access control independently of `hidden` using an unprivileged account.
8. Re-run these checks after upgrading Spring Shell, especially when crossing 3.4.3 or 4.0.x milestones.

For Spring Shell 3.4.3, the annotation-based hidden docs state hiding from help listings; check completion behavior on your exact patch version if that is an acceptance criterion. For programmatic hiding in 3.2.x–3.4.x docs, documentation covers help listings, detailed help, interactive completion, and Bash completion.

## Common issues

| Symptom | Possible cause | How to resolve |
|---|---|---|
| `hidden` has no effect on `@Command` | Running 3.x version does not support annotation-based hiding yet | Use `CommandRegistration.Builder.hidden()` or upgrade to a supporting release |
| `.hidden()` fails to compile | Wrong API or version in use | Check packages and Javadoc for your version; 4.x uses `Command.Builder.hidden(boolean)` |
| Command neither appears in help nor executes | Command was not registered, was unregistered, or is unavailable | Inspect registry/catalog and availability separately |
| Command leaks via an alias | Alias was not hidden/registered with the same metadata, or completion cache is stale | Inspect aliases in registry and regenerate Bash completion |
| Expecting `hidden` to block unauthorized users | Confusing discoverability with authorization | Add permission checks in the service or security layer |
| Help output changes after upgrading from 3.4.1 to 3.4.3 | Newer patch version supports annotation-based hiding | Re-verify help output and completion after upgrading |

## Workflow for choosing how to hide a command

When implementing a hidden command, follow these steps:

1. Determine the exact Spring Shell version from dependencies or BOM.
2. Identify whether the command uses the annotation model or programmatic model.
3. Open the hidden command documentation and Javadoc for that exact version.
4. If on 3.0.x–3.4.1, use `CommandRegistration.Builder.hidden()` for commands to hide.
5. If on 3.4.3, you can use `@Command(hidden = true)` per the annotation-based hidden documentation.
6. If on 4.0.x, use `@Command(hidden = true)` on methods or `Command.Builder.hidden(true)` in the programmatic model.
7. Test help, detailed help, completion, and direct invocation; add authorization checks if the command performs sensitive operations.

## Version-specific references

- [Spring Shell 3.2.8 — Hidden Command](https://docs.spring.io/spring-shell/reference/3.2/commands/hidden.html): hidden via `CommandRegistration.Builder`; annotation-based configuration not yet supported.
- [Spring Shell 3.3.4 — Hidden Command](https://docs.spring.io/spring-shell/reference/3.3/commands/hidden.html): hiding behavior across help, detailed help, interactive completion, and Bash completion.
- [Spring Shell 3.4.1 — Hidden Command](https://docs.spring.io/spring-shell/reference/3.4/commands/hidden.html): doc milestone still noting annotation-based configuration is not supported.
- [Spring Shell 3.4.3 — Hidden Command](https://docs.spring.io/spring-shell/reference/3.4/commands/hidden.html): annotation-based hiding supported via `@Command(hidden = true)`.
- [Spring Shell 3.4.2-SNAPSHOT API — Command annotation](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Command.html): Javadoc describing `hidden` at TYPE/METHOD scope and inheritance to method mappings; verify against a specific stable release before relying on this behavior.
- [Spring Shell 2.1.1 Reference Documentation](https://docs.spring.io/spring-shell/docs/2.1.1/site/reference/htmlsingle/): 2.1.x reference for checking legacy APIs; do not apply hidden examples from newer versions without verifying the API.
- [Spring Shell 4.0.3 API — Command annotation](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html): `hidden` attribute and METHOD target scope in the 4.0.x API.
- [Spring Shell 4.0.3 API — AbstractCommand](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html): constructor accepting the hidden flag and `isHidden()` method.
- [Spring Shell 4.0.4 API — Command.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.Builder.html): `hidden(boolean)` method for programmatic registration.
- [Spring Shell 4.0.3 API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html): `isHidden()` method.
