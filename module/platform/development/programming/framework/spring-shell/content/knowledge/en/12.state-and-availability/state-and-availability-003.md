# Explaining Why a Command Is Not Yet Available

In a CLI, some commands always exist but can only be executed when the application is in an appropriate state. For example, `download` only makes sense after the user connects to a server; `deploy` should only be allowed to run once an environment has been selected; `report export` might be temporarily locked while another export job is running.

If you reject a command without an explanation, users have a hard time knowing what to do next. Spring Shell provides `Availability` to describe whether a command is currently available and include a reason when it is locked. This reason is shown when the user invokes an unavailable command and can also be included in help output.

## Learning objectives

After completing this lesson, you will be able to:

- Distinguish an unregistered command from a registered command that is currently unavailable.
- Use `Availability.available()` and `Availability.unavailable(reason)` to describe command state.
- Declare availability providers in both the annotation model and programmatic model of Spring Shell 3.x.
- Use `@ShellMethodAvailability` in the legacy annotation model.
- Write concise, clear reasons that indicate the next step.
- Design availability checks that are fast, side-effect-free, and updated with application state.
- Test messages when a command is locked and when conditions are satisfied.

## 1. What problem does availability solve?

A command can be properly registered, with a valid name and full description, yet still unable to execute in the current state. This is different from the command not existing.

For example, a remote server management application has two commands:

```text
connect
download
```

`connect` establishes a connection session. `download` requires an active connection session. When the application is not connected, the `download` command is still part of the CLI, but cannot run yet.

Spring Shell represents the check result using `Availability`:

```java
Availability.available()
```

indicates that the command can execute at check time, whereas:

```java
Availability.unavailable("you are not connected")
```

indicates that the command is locked and provides an explanatory reason.

A good availability check answers two questions: can the command run right now, and if not, what does the user need to know to fix it?

## 2. Where does availability sit in the execution flow?

When the user enters a command, Spring Shell locates the registered command and evaluates its availability condition before invoking the business logic.

```mermaid
flowchart TD
    A[User enters command] --> B[Resolve command]
    B -->|Not found| C[Report command not found]
    B -->|Found| D[Evaluate Availability]
    D -->|Available| E[Continue binding and execution flow]
    D -->|Unavailable| F[Report command unavailable and reason]
    E --> G[Return result or execution error]
```

Example when not connected:

```text
shell:> download
Command 'download' exists but is not currently available because you are not connected.
```

The user knows that `download` is a real command and that the issue lies in the connection state. After running `connect`, the command can become available.

Availability does not replace the parser, validation, or error handling. It checks state preconditions before execution; the parser remains responsible for recognizing syntax, validation checks input, and the service remains responsible for enforcing business rules.

## 3. `Availability` and the two basic states

In Spring Shell 3.x, `org.springframework.shell.Availability` provides two factory methods:

| Factory method | Meaning | Example |
|---|---|---|
| `Availability.available()` | Command is available | User is connected |
| `Availability.unavailable(reason)` | Command is unavailable, with reason | No active connection session |

`Availability` provides `isAvailable()` to check the status and `getReason()` to read the reason when unavailable.

Example:

```java
Availability availability = session.isConnected()
        ? Availability.available()
        : Availability.unavailable("you are not connected");

if (availability.isAvailable()) {
    // Can proceed with the command execution flow.
}
else {
    String reason = availability.getReason();
    // Display or record the reason why the command is locked.
}
```

In practice, Spring Shell invokes the availability provider configured for the command. Most applications only need to return one of the two results above and do not need to build a custom state framework.

## 4. Writing reasons users can understand and act on

The unavailability reason is part of the CLI's interface. It should explain the missing condition in language the user can understand.

Spring Shell interpolates the reason into its default message so that it reads as a phrase following the word “because”. Therefore, the documentation recommends starting the reason with a lowercase letter and omitting a trailing period.

Good examples:

```java
Availability.unavailable("you are not connected")
Availability.unavailable("the selected workspace is read-only")
Availability.unavailable("an export job is already running")
Availability.unavailable("you must select an environment first")
```

Full message example:

```text
Command 'deploy' exists but is not currently available because you must select an environment first.
```

A good reason typically has three traits:

- States the specific condition that is missing or blocking the command from running.
- Is concise, avoiding internal jargon and stack traces.
- Indicates the next action if the user can resolve it themselves.

Comparison:

| Weak reason | More helpful reason |
|---|---|
| `not available` | `you are not connected; run connect first` |
| `invalid state` | `the selected workspace is read-only` |
| `error` | `an export job is already running` |
| `failed` | `you must select an environment first` |

Avoid returning an overly generic message like `operation cannot be performed`. It does not help the user know which state needs to change.

### 4.1. Reasons should fit the surrounding sentence

Do not write the reason as a standalone sentence starting with an uppercase letter or ending with a period if the application uses Spring Shell's default message. For example:

```java
// Recommended
Availability.unavailable("you are not connected")

// Not recommended with the default message
Availability.unavailable("You are not connected.")
```

The default English message joins together into a natural sentence. If a product needs an interface entirely in Vietnamese, customize the message presentation layer so both the opening clause and the reason are in the same language. Do not translate only the reason while leaving “because” untouched if that makes the displayed sentence unnatural.

### 4.2. Do not put sensitive data in the reason

The reason can appear in help screens or error messages. Do not include passwords, access tokens, session IDs, connection strings, or internal infrastructure details in it.

For example, instead of:

```text
authentication failed for user admin with token eyJhbGci...
```

use a safer reason:

```text
the current session is not authenticated; run login first
```

Detailed technical information, if needed for diagnostics, should be written to controlled logs and not displayed to CLI users.

## 5. Declaring availability with the annotation model in Spring Shell 3.x

In the new annotation model of Spring Shell 3.x, use `@CommandAvailability` on a command method to specify the bean providing `Availability`. The annotation takes the bean name via the `provider` attribute.

Example of a connection-management application:

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.stereotype.Component;

@Component
public class RemoteSession {

    private final AtomicBoolean connected = new AtomicBoolean(false);

    public boolean isConnected() {
        return connected.get();
    }

    public void markConnected() {
        connected.set(true);
    }

    public void markDisconnected() {
        connected.set(false);
    }
}
```

Command class:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.CommandAvailability;

@Command
public class RemoteCommands {

    private final RemoteSession session;

    public RemoteCommands(RemoteSession session) {
        this.session = session;
    }

    @Command(command = "connect", description = "Connect to the server")
    public String connect() {
        // A real application would perform a handshake with the server here.
        session.markConnected();
        return "Connected to the server.";
    }

    @Command(command = "download", description = "Download data from the server")
    @CommandAvailability(provider = "downloadAvailability")
    public String download() {
        return "Downloading data...";
    }
}
```

Availability provider bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.Availability;
import org.springframework.shell.AvailabilityProvider;

@Configuration
public class RemoteAvailabilityConfiguration {

    @Bean
    AvailabilityProvider downloadAvailability(RemoteSession session) {
        return () -> session.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected; run connect first");
    }
}
```

`@CommandAvailability(provider = "downloadAvailability")` references the bean named `downloadAvailability`. Spring Shell calls the provider to evaluate the status before executing `download`.

In applications that manually configure the Spring context, command targets must be registered according to the annotation model, for example via `@EnableCommand(RemoteCommands.class)` or `@CommandScan`. For Spring Boot applications using Spring Shell's auto-configuration, registration may be configured automatically depending on how the application is initialized.

Example explicit registration configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.EnableCommand;

@Configuration
@EnableCommand(RemoteCommands.class)
public class ShellCommandConfiguration {
}
```

In the example, `AtomicBoolean` makes the connection state safer when multiple threads read or update it. This is only illustrative state; a real application should obtain state from the connection session manager and update it after connecting or disconnecting succeeds.

## 6. Declaring availability with the programmatic model in Spring Shell 3.x

If the command is built with `CommandRegistration`, use the `availability(...)` method to supply a `Supplier<Availability>`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.Availability;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class DownloadCommandConfiguration {

    @Bean
    CommandRegistration downloadCommand(
            CommandRegistration.BuilderSupplier builders,
            RemoteSession session) {
        return builders.get()
                .command("download")
                .availability(() -> session.isConnected()
                        ? Availability.available()
                        : Availability.unavailable(
                                "you are not connected; run connect first"))
                .withTarget()
                    .consumer(context -> {
                        // Call the data download service here.
                    })
                    .and()
                .build();
    }
}
```

The main difference lies in where it is declared:

- The annotation model uses `@CommandAvailability` to point to a provider bean.
- The programmatic model attaches a `Supplier<Availability>` directly to the builder via `.availability(...)`.

In both approaches, the provider must reflect the application's current state and return a sufficiently clear reason when the command is locked.

## 7. Legacy annotation model: `@ShellMethodAvailability`

Some Spring Shell 3.x applications still use the legacy annotation model with `@ShellComponent` and `@ShellMethod`. In this model, the availability check method is usually named by the convention `<commandName>Availability` and returns `Availability`.

Example:

```java
import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class LegacyRemoteCommands {

    private boolean connected;

    @ShellMethod("Connect to the remote server")
    public void connect() {
        connected = true;
    }

    @ShellMethod("Download data from the remote server")
    public void download() {
        // Perform data download.
    }

    public Availability downloadAvailability() {
        return connected
                ? Availability.available()
                : Availability.unavailable("you are not connected; run connect first");
    }
}
```

Spring Shell recognizes `downloadAvailability()` as the check for the `download` command. When the check method has a name different from the convention, use `@ShellMethodAvailability` to explicitly specify the check method:

```java
@ShellMethod("Download data from the remote server")
@ShellMethodAvailability("checkRemoteSession")
public void download() {
    // Perform data download.
}

public Availability checkRemoteSession() {
    return connected
            ? Availability.available()
            : Availability.unavailable("you are not connected; run connect first");
}
```

`@ShellMethodAvailability` can also be placed on an availability method to apply to multiple commands in the same class:

```java
@ShellMethod("Download data")
public void download() {
}

@ShellMethod("Disconnect from the server")
public void disconnect() {
}

@ShellMethodAvailability({"download", "disconnect"})
public Availability remoteSessionAvailability() {
    return connected
            ? Availability.available()
            : Availability.unavailable("you are not connected; run connect first");
}
```

The default value `*` of `@ShellMethodAvailability` can apply one availability method to all commands in the class. Only use this approach when the commands truly share the same condition; otherwise, attach separate providers so readers clearly understand the rules.

Do not mix `@CommandAvailability` from the new annotation model with `@ShellMethodAvailability` from the legacy model in the same example. They belong to two different ways of declaring commands.

## 8. Availability changes with application state

Availability is typically a dynamic condition. A command may be locked initially, become available after another command, and then become locked again when state changes.

Example connection session lifecycle:

| Application state | `connect` | `download` | `disconnect` |
|---|---|---|---|
| Disconnected | Available | Unavailable | Unavailable |
| Connecting | Per application policy | Unavailable | Unavailable |
| Connected | May remain available or become unavailable | Available | Available |
| Disconnected (after close) | Available | Unavailable | Unavailable |

The provider should read current state rather than storing a fixed availability result from startup. If a provider returns `unavailable` once and keeps that same object forever, the command will not automatically unlock after the user connects.

For multi-part state, you can place the rules into a dedicated service:

```java
@Component
public class DeploymentState {

    private volatile boolean environmentSelected;
    private volatile boolean deploymentRunning;

    public Availability deployAvailability() {
        if (!environmentSelected) {
            return Availability.unavailable("you must select an environment first");
        }
        if (deploymentRunning) {
            return Availability.unavailable("another deployment is already running");
        }
        return Availability.available();
    }
}
```

The provider can delegate to the service:

```java
@Bean
AvailabilityProvider deployAvailability(DeploymentState state) {
    return state::deployAvailability;
}
```

Separating state from commands allows multiple commands to share one rule, simplifies testing, and prevents command classes from accumulating too much state-management logic.

## 9. An availability check should be fast and side-effect-free

Spring Shell may evaluate availability when a user invokes a command or when the system builds help information. Therefore, the provider can be called multiple times and at moments when the user is not directly executing a command.

A provider should:

- Read existing state from a service or session manager.
- Return a fast result with predictable execution time.
- Not mutate application state.
- Not open new connections or perform business operations.
- Not prompt the user for additional input.
- Not call remote services without a time bound.

Do not use availability checks to connect to a server, start an export, or update a database. Those actions belong in command methods or services. The provider only answers whether the command can run right now.

If the condition depends on a remote system, prefer state already tracked in a session manager or a time-bounded cache. If a remote query is unavoidable, use a short timeout, handle errors clearly, and avoid letting command invocation or help generation hang because of a slow availability provider.

When the provider cannot determine the state, choose an explicit policy. For high-risk operations, you can return unavailable with a safe reason such as `the remote service status is temporarily unknown`; for low-risk operations, a different policy may be appropriate. Never let an unexpected technical exception turn into a vague message for the user.

## 10. Availability is not a security barrier

Availability helps users understand whether a command can currently run. It does not replace authorization or condition checks inside the service.

The following situation can occur:

1. The provider evaluates the command as available.
2. System state changes immediately afterward.
3. The user invokes the command.
4. The service detects that the session has expired or permissions were just revoked.

This is the window between check time and execution time. Therefore, the service must still verify permissions, state, and required data immediately before important operations, ideally within a transaction or appropriate synchronization mechanism.

Do not rely on hiding commands or returning unavailable to protect data. A user might still invoke business APIs via another path, or state might change between the check and execution.

For example, the provider may check that the user is logged in, but the report download service must still verify access permissions for the specific report. Availability improves the CLI experience; the service/domain layer protects correctness and security.

## 11. Distinguishing unavailable from other error types

| Situation | Meaning | How to handle |
|---|---|---|
| Command not found | Command is not registered or name was mistyped | Check name, aliases, and registration configuration |
| Command unavailable | Command exists but current state does not allow running | Return `Availability.unavailable(reason)` |
| Invalid input | Option or argument value has wrong format/range | Use parser, converters, and Bean Validation |
| User lacks permission | Not permitted to perform the action under security policy | Check authorization in the service and return a safe error |
| Command ran but failed | An error occurred during execution | Handle the exception and display the corresponding error message |

For example, `report export --format xyz` is an input error if only `csv` or `json` is accepted. It is not an availability error. Conversely, `report export` might have completely valid input yet be unavailable because another export job is currently running.

Proper classification ensures users receive appropriate guidance and prevents operational logs from lumping every incident into the same error category.

## 12. Integration with the `help` command

Spring Shell's built-in help can list known commands, including commands that are currently unavailable. This allows users to discover commands before satisfying the preconditions to run them.

Availability information can also be included in the help model, comprising the `available` status and `reason`. In Spring Shell 3.4, you can customize templates via these properties:

| Property | Template content |
|---|---|
| `spring.shell.command.help.commands-template` | List of groups and commands |
| `spring.shell.command.help.command-template` | Details of a single command |

The help model includes an availability field with `available` and `reason` properties. Therefore, custom templates can display locked commands along with their reasons or guidance for the next step.

Illustrative help listing example:

```text
AVAILABLE COMMANDS

Connection
  connect       Connect to the server
  disconnect    Disconnect

Remote data
  download      Download data from the server
                unavailable: you are not connected; run connect first
```

This is an illustrative layout, not a fixed output of the default template. Grouping, alignment, and how reasons are displayed depend on the application's help configuration.

The key point is that unavailable commands remain discoverable by users. Removing commands from help altogether may leave users unaware that the command exists or unaware of what step must be taken first.

## 13. Testing an availability provider

Test the provider as a state-dependent function. With `AvailabilityProvider` in Spring Shell 3.x, you can call `get()` because the interface extends `Supplier<Availability>`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.shell.Availability;
import org.springframework.shell.AvailabilityProvider;

class DownloadAvailabilityTests {

    @Test
    void explainsWhyDownloadIsUnavailable() {
        RemoteSession session = new RemoteSession();
        AvailabilityProvider provider = () -> session.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected; run connect first");

        Availability result = provider.get();

        assertFalse(result.isAvailable());
        assertEquals(
                "you are not connected; run connect first",
                result.getReason());
    }

    @Test
    void becomesAvailableAfterConnection() {
        RemoteSession session = new RemoteSession();
        AvailabilityProvider provider = () -> session.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected; run connect first");

        session.markConnected();

        assertTrue(provider.get().isAvailable());
    }
}
```

These two tests verify the reason and the state transition. In a real project, you can place the provider creation logic into a bean or service and test that component directly.

## 14. Testing commands through the Spring Shell runtime

Unit testing the provider does not prove Spring Shell wired the right provider to the command. Integration tests are needed to verify the entire flow:

1. Start the context with the command and availability provider.
2. While disconnected, invoke `download` and verify the message includes the reason.
3. Verify that the download method or data download service was not invoked.
4. Invoke `connect` to update state.
5. Invoke `download` again and verify that the command executes.
6. Disconnect and verify that `download` becomes locked again.
7. Run `help` and verify that the command and its status render properly according to the template.

Suggested test matrix:

| State | Command | Expected outcome |
|---|---|---|
| Disconnected | `download` | Rejected with reason stating not connected |
| Disconnected | `help` | Command remains discoverable per help configuration |
| Disconnected | `connect` | Establishes connection |
| Connected | `download` | Invokes data download service |
| Disconnected (after close) | `download` | Rejected with corresponding reason |
| Unknown remote status | `download` | Applies defined safety policy |

If using `@CommandAvailability`, verify the provider bean name matches exactly. If using the programmatic model, verify the builder attached `.availability(...)` to the right registration. If using legacy annotations, verify the naming convention or `@ShellMethodAvailability` value matches the command.

## 15. Common pitfalls

### Command stays unavailable even after connecting

Check whether the provider reads the right state, whether state was updated after connecting succeeded, and whether the provider holds a stale value. Avoid creating a fixed `Availability` at startup.

### Command stays available even when preconditions are unmet

Check whether `@CommandAvailability` references the right bean, whether the provider is actually attached to the command, and whether the condition reflects the real state. With programmatic registration, verify `.availability(...)` was called on the required registration.

### Reason displays duplicate “because”

Do not include the word `because` in the reason since Spring Shell already inserts it in the default message. Return only the reason phrase.

### Capital letter or trailing period makes the sentence awkward

Write the reason as a phrase continuing after “because”: start with a lowercase letter and omit a trailing period.

### Provider slows down the shell

Check whether the provider makes network calls, database queries, or waits on long locks. Switch to appropriately tracked/cached state, set timeouts, and keep availability evaluation lightweight.

### Using availability as a substitute for authorization

The service must still verify permissions and state at execution time. Availability is only informational and an experience gate at the command layer.

### Mixing the new annotation model with the legacy model

`@CommandAvailability` belongs to the new annotation model; `@ShellMethodAvailability` belongs to the `@ShellMethod` model. Use the proper annotations and imports matching your project's command registration style.

### Reason leaks internal information

Do not include tokens, passwords, session IDs, or private connection details in the reason. Display a safe cause and user-level actionable guidance.

## 16. Availability message design checklist

- [ ] The command is registered and availability is used for dynamic state conditions.
- [ ] The provider returns `Availability.available()` when all required conditions are met.
- [ ] The provider returns `Availability.unavailable(reason)` when the command cannot run yet.
- [ ] The reason is short, specific, and ideally suggests a remediation step.
- [ ] The reason does not repeat “because”, starts with a lowercase letter, and has no trailing period when using the default message.
- [ ] The reason contains no secrets or sensitive infrastructure details.
- [ ] The provider is fast, side-effect-free, and performs no business operations.
- [ ] State is updated after connecting, disconnecting, or condition changes.
- [ ] The service still verifies authorization and business preconditions at execution time.
- [ ] Unit tests cover available/unavailable states and reasons.
- [ ] Integration tests cover command invocation, help, and state transitions.
- [ ] Annotations or programmatic registration reference the right provider.

## 17. Notes when using Spring Shell 4.x

Spring Shell 4.x reorganizes packages and attribute names. `Availability` and `AvailabilityProvider` moved to the `org.springframework.shell.core.command.availability` package. In the annotation model, the provider is specified directly via the `availabilityProvider` attribute of `@Command`; in the programmatic model, `Command`'s builder provides `.availabilityProvider(...)`.

Example 4.x annotation model:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommandsV4 {

    @Command(name = "download", availabilityProvider = "downloadAvailability")
    public String download() {
        return "Downloading data...";
    }
}
```

Corresponding provider bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Configuration
public class RemoteAvailabilityConfigurationV4 {

    @Bean
    AvailabilityProvider downloadAvailability(RemoteSession session) {
        return () -> session.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected; run connect first");
    }
}
```

Do not copy 3.x imports like `org.springframework.shell.Availability` or `@CommandAvailability` into a 4.x application. Use the API and migration guide for the matching minor version.

## 18. Self-check

**Question 1.** How does an unavailable command differ from a command not found?

**Suggested answer:** Unavailable means the command is registered, but the current state does not allow it to run yet. Not found means the runtime cannot find any matching command.

**Question 2.** What are the two basic factory methods of `Availability`?

**Suggested answer:** `Availability.available()` and `Availability.unavailable(reason)`.

**Question 3.** In the new annotation model of Spring Shell 3.x, which annotation attaches a provider?

**Suggested answer:** Use `@CommandAvailability(provider = "beanName")` on the command method and provide an `AvailabilityProvider` bean with the matching name.

**Question 4.** Why should an availability provider be fast and side-effect-free?

**Suggested answer:** The provider may be called multiple times when the shell checks commands or builds help. A slow provider or one that mutates state can cause the interface to hang or produce unintended side effects.

**Question 5.** Does availability replace permission checks in the service?

**Suggested answer:** No. State can change after the check, and the service can be invoked from multiple places. Authorization and business rules must still be enforced at the service/domain layer.

## Conclusion

`Availability` enables Spring Shell to explain why a registered command cannot execute in the current state. `Availability.available()` allows the command to run; `Availability.unavailable(reason)` returns a locked state with a reason so users know which condition is missing.

In Spring Shell 3.x, the new annotation model uses `@CommandAvailability` with an `AvailabilityProvider` bean; the programmatic model uses `.availability(...)`; the legacy model uses `@ShellMethodAvailability` or a `<command>Availability` method. Write concise and actionable reasons, keep providers fast and side-effect-free, and always verify permissions and business conditions in the service at execution time.

## References

- [Spring Shell 3.4 — Command Availability](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/commands/availability.html)
- [Spring Shell 3.4 — `Availability` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/Availability.html)
- [Spring Shell 3.4 — `CommandAvailability` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/CommandAvailability.html)
- [Spring Shell 3.4 — Help](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/commands/builtin/help.html)
- [Spring Shell 4.x — Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell 4.x — `@Command` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
