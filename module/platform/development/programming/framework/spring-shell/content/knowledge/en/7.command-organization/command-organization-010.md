# Distinguishing Hiding Commands, Unregistering, and Disallowing Execution

Spring Shell provides several ways to control how users see and invoke a command. Three mechanisms that are often confused are **hiding a command**, **marking a command unavailable**, and **unregistering a command from the registry**. They produce three distinct outcomes: hiding only reduces discoverability; availability prevents a command from running when preconditions are not met; unregistering removes the command from the set of commands recognized by the shell.

In the `SPRING_SHELL` module, picking the right mechanism helps organize commands according to application state, enabled features, and operational needs. It also affects help output, auto-completion, scripts, and how errors are reported to users.

## 1. Three mechanisms and their purposes

Imagine a server management application with commands `server status`, `server connect`, `server download`, and `server diagnostics`. Each command may require a different control mechanism:

- `server diagnostics` is intended only for the support team, so it does not need to be advertised in normal help.
- `server download` can only run after a successful server connection.
- `server diagnostics` may be removed from the registry when a support plugin is disabled during the current session.

| Criterion | Hide command (`hidden`) | Unavailable (`availability`) | Unregister (`unregister`) |
| --- | --- | --- | --- |
| Command remains in registry | Yes | Yes | No |
| Shown in normal help | No | Remains a registered command; not hidden merely by being unavailable | No |
| Directly callable by known name | Yes | Shell refuses execution when conditions are unmet | No; shell no longer recognizes the command |
| Depends on runtime state | Not necessarily | Yes, provider is evaluated against current state | Usually depends on lifecycle or feature configuration |
| Use cases | Internal commands, debugging, rarely used operations | Not logged in, not connected, missing resource, or business preconditions unmet | Disabling a plugin, revoking a command in-session, removing a feature from the registry |

The key distinction is: **hidden does not mean locked**, **unavailable does not mean unregistered**, and **unregistering is not deleting a bean or source code**.

## 2. Hiding commands with `hidden`

Hiding a command is appropriate when the command must still exist and remain executable, yet should not appear in the standard command list. Examples include diagnostic commands for support teams, debug commands, or commands meant for development testing.

The Spring Shell 3.4 new annotation model supports `@Command(hidden = true)` in package `org.springframework.shell.command.annotation`. Spring Shell 4.x retains this attribute in package `org.springframework.shell.core.command.annotation`; in 4.x, `@Command` is placed on methods. The example below uses 4.x imports and declarations:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class DiagnosticCommands {

    @Command(
        name = "server diagnostics",
        description = "Display diagnostic information.",
        hidden = true
    )
    public String diagnostics() {
        return "Server diagnostic information";
    }
}
```

Regular users do not see this command in help listings or completion suggestions. Anyone who knows the exact name and options can still invoke it directly:

```text
shell:> server diagnostics
Server diagnostic information
```

Spring Shell documentation states that hidden commands are excluded from help listings, detailed help pages, and interactive/Bash completion lists; the command can still be invoked if the user knows the syntax. Therefore, `hidden = true` only reduces discoverability and is not a security measure.

### Differences across API generations

- In Spring Shell 3.2, hidden command documentation describes this capability via programmatic `CommandRegistration.Builder.hidden(...)` and explicitly notes annotation-based configuration is not supported.
- In Spring Shell 3.4's new annotation model, `@Command` gained the `hidden` attribute at class and method levels.
- In Spring Shell 4.x, `@Command(hidden = true)` continues to be supported; the programmatic `Command.Builder` API also has `hidden(boolean)`.
- Do not assume the legacy `@ShellMethod` annotation in older applications supports `hidden`. When using the legacy API, verify the exact version and consider programmatic registration if hiding is required.

With Spring Shell 4.x, a command created via builder can also be marked hidden:

```java
import org.springframework.shell.core.command.Command;

Command diagnostics = Command.builder()
        .name("server diagnostics")
        .description("Diagnostic information for support.")
        .hidden(true)
        .execute(context -> context.outputWriter()
                .println("Server diagnostic information"));
```

The snippet above builds a command object with hidden metadata. To make a programmatic command usable by the shell, register that object with `CommandRegistry`.

## 3. Disallowing execution with availability

Some commands must remain visible so users know the application supports that capability, yet only execute when the current state meets preconditions. For example, `download` runs only after connecting to a server, `deploy` runs only after selecting an environment, or `publish` runs only after a build finishes.

Spring Shell uses `Availability` and `AvailabilityProvider` to model this state. The provider returns one of two outcomes:

- `Availability.available()`: the command can execute.
- `Availability.unavailable(reason)`: the command cannot currently execute; `reason` briefly explains why.

Example in Spring Shell 4.x:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommands {

    private boolean connected;

    @Command(name = "connect", description = "Connect to server.")
    public String connect() {
        connected = true;
        return "Connected to server";
    }

    @Command(
        name = "download",
        description = "Download data from server.",
        availabilityProvider = "downloadAvailability"
    )
    public String download() {
        return "Data downloaded";
    }

    @Bean
    AvailabilityProvider downloadAvailability() {
        return () -> connected
                ? Availability.available()
                : Availability.unavailable("not connected to the server");
    }
}
```

When not connected, the user types:

```text
shell:> download
Command 'download' exists but is not currently available because you are not connected.
```

The `download()` method is not executed. After calling `connect`, the provider returns `available()` and the command can run.

The unavailability reason should be a short explanatory phrase written in lowercase with no trailing period, because Spring Shell appends it to a message containing the word "because". In a real application, connection state should be managed by a dedicated service or component; keeping a boolean field in the command class here simply illustrates the flow.

### Availability in Spring Shell 3.x

In the Spring Shell 3.4 new annotation model, `@CommandAvailability` can be paired with `AvailabilityProvider` to attach conditions to a command. In the legacy model, Spring Shell supports methods returning `Availability` named by convention `commandNameAvailability()` or specifying a check method via `@ShellMethodAvailability`.

When upgrading to Spring Shell 4.x, availability configuration moves directly onto `@Command(availabilityProvider = "...")`. The provider still returns `Availability.available()` or `Availability.unavailable(reason)`, but packages and declaration placement must follow the 4.x API.

Availability fits conditions that change at runtime. Do not unregister and re-register a command every time connection state changes; a provider keeps the command in the registry and toggles only its executability.

## 4. Unregistering a command from the registry

When a feature or plugin is no longer offered in the current session, you can unregister the command from the registry. Once removed, the shell no longer finds that command during command-line resolution. Users typing the old name get the same result as an unrecognized command.

### Unregistering in Spring Shell 4.x

Spring Shell 4.x provides `CommandRegistry`, which stores the commands known to the shell. Spring automatically populates the registry from commands in the application context and also supports runtime registration and unregistration.

```java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.stereotype.Component;

@Component
public class CommandLifecycle {

    private final CommandRegistry commandRegistry;

    public CommandLifecycle(CommandRegistry commandRegistry) {
        this.commandRegistry = commandRegistry;
    }

    public void removeDiagnosticsCommand() {
        Command command = commandRegistry.getCommandByName("server diagnostics");
        if (command != null) {
            commandRegistry.unregisterCommand(command);
        }
    }
}
```

`getCommandByName` returns the command by name or `null` if absent. Only call `unregisterCommand` when an object is found. The registry also provides `getCommandByAlias` for alias lookup, `registerCommand` to register again, and `getCommands` to inspect the current command set.

Example re-registering a command after enabling a plugin:

```java
public void addDiagnosticsCommand() {
    Command command = Command.builder()
            .name("server diagnostics")
            .description("Display diagnostic information.")
            .execute(context -> context.outputWriter()
                    .println("Server diagnostic information"));

    commandRegistry.registerCommand(command);
}
```

A command built with the builder is a programmatic command. If the original command came from an annotation, unregistering it from the registry does not delete the Spring bean or the annotation from source code. When the application restarts, the registry is automatically repopulated from the application context; annotation-based commands are discovered and registered again if their beans remain within scan scope.

### Unregistering in Spring Shell 3.x

In the Spring Shell 3.x programmatic model, `CommandCatalog` provides `register(...)` and `unregister(...)` operations. You can unregister by command name or by `CommandRegistration` instance:

```java
import org.springframework.shell.command.CommandCatalog;

public class CommandLifecycle {

    private final CommandCatalog commandCatalog;

    public CommandLifecycle(CommandCatalog commandCatalog) {
        this.commandCatalog = commandCatalog;
    }

    public void removeDiagnosticsCommand() {
        commandCatalog.unregister("server diagnostics");
    }
}
```

The 3.x API uses `CommandCatalog` and `CommandRegistration`; the 4.x API uses `CommandRegistry` and `Command`. Do not copy data types or method names directly between the two major versions.

## 5. Do not register the command in the first place

If a command should not exist in an application or deployment profile, the simplest approach is omitting that command target from registration altogether:

- Do not declare the command class as a Spring bean in that configuration.
- Keep the command class outside component scan scope or use configuration conditions so the bean is created only when the feature is enabled.
- In non-Boot applications using `@EnableCommand`, list only the command targets to register.
- For programmatic commands, do not create the corresponding `Command` bean when the feature is disabled.

This is an application configuration-time decision. It differs from runtime unregistration: unregistering removes an existing command from the active registry, whereas never registering prevents the command from entering the registry at startup.

## 6. Comparing outcomes when users invoke a command

Suppose a command named `server diagnostics` is configured under each mechanism:

| Configuration | `help` | Typing `server diagnostics` directly | Outcome |
| --- | --- | --- | --- |
| Normal command | Present in listing | Resolved and executed | Executes normally |
| `hidden = true` | Not advertised in normal listing | Still resolved and runnable | Executes if the user knows the syntax |
| `Availability.unavailable(...)` | Remains a registered command | Recognized, but execution is refused | Displays unavailability reason |
| Unregistered | Absent from listing | Not resolved | Reports command does not exist / unrecognized |
| Never registered | Absent from listing | Not resolved | Reports command does not exist / unrecognized |

The difference between the last two rows lies in timing and mechanism: one command existed and was later removed from the registry at runtime; the other was never registered in the application configuration.

## 7. Choosing a mechanism by scenario

| Need | Suitable mechanism | Reason |
| --- | --- | --- |
| Keep a debug command without showing it to regular users | `hidden` | Command remains callable when support needs it |
| Allow running only after login or connection | `AvailabilityProvider` | Condition is evaluated against current state with a clear reason |
| Disable a command when a plugin is removed or feature is revoked in-session | `CommandRegistry.unregisterCommand` or `CommandCatalog.unregister` | Removes the command from what the shell recognizes |
| A deployment profile does not provide the feature | Do not register the bean/command target | Command never enters the registry at startup |
| User lacks permission for a sensitive operation | Enforce permissions in business layer; optionally combine with availability for UX | Access control must actually be enforced on execution |

## 8. Security considerations

Hiding a command does not protect functionality from anyone who knows the command name. Availability also does not replace authorization. A user may know the syntax, call it from a script, or invoke underlying services outside the shell if the application exposes other entry points.

For sensitive operations such as deleting data, modifying production configuration, or deploying systems, enforce authorization in the service or business layer on every invocation. You may use availability to signal beforehand that a user is ineligible, yet the service must still reject requests from unauthorized callers. Never embed secrets, tokens, or credentials inside command names or hidden metadata.

Additionally, unregistering a command alters only Spring Shell's registry. It does not revoke access to other APIs, services, or endpoints; those access surfaces require their own security controls.

## 9. Common issues

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Hidden command still runs when typed accurately | `hidden` only hides from help and completion | To block execution, use availability or service-level authorization |
| Command missing from `help` despite being declared | `hidden = true`, bean not scanned, or command target not registered | Check hidden metadata, component scan, and registration config |
| Command always reports unavailable | Provider always returns `Availability.unavailable` or reads stale state | Check condition and confirm state updates after connect/login |
| Unavailability message reads awkwardly | Reason starts uppercase or ends with a period, making the combined sentence unnatural | Write a short reason starting lowercase with no trailing period |
| Unregistered command reappears after restart | Annotated bean remains in application context and registry reloads it automatically | Exclude bean from component scan/config or reserve unregister for runtime lifecycle |
| Unregistered command is still reachable via another API | Only the shell registry was modified | Secure services and APIs at the business layer |

## 10. Selection and verification checklist

- Decide whether the goal is reducing discoverability, blocking by state, or removing from the registry.
- When using `hidden`, test `help`, completion, and direct invocation by full name.
- When using availability, test both available and unavailable states; confirm the command refuses to run when preconditions are unmet.
- When using unregister, verify both the command name and aliases stop resolving; test re-registration if applicable.
- Confirm whether the command is registered via annotations, programmatic beans, or `@EnableCommand`.
- To exclude a command across restarts, update configuration or bean scanning rather than relying solely on runtime unregistration.
- For sensitive operations, verify authorization in the business layer even when `hidden` or availability is configured.
- Use the proper API: `CommandCatalog` for 3.x or `CommandRegistry` for 4.x.

## References

- [Spring Shell 4.x — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.x — Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell 4.0.3 — `@Command` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell 4.0.3 — `CommandRegistry` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html)
- [Spring Shell 3.4 — Command Catalog](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/commandcatalog.html)
- [Spring Shell 3.4 — `@Command` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Command.html)
- [Spring Shell 3.2 — Hidden Command](https://docs.spring.io/spring-shell/reference/3.2-SNAPSHOT/commands/hidden.html)
