# Shared Session State Across Commands

In a Spring Shell application, multiple commands often need to share certain information throughout a running session. For example, after a user logs in, the `download` command needs to know the connection state; the `status` command needs to display the current account; and the `logout` command needs to clear the login information. Spring Shell 4.x can share this state through Spring beans managed within the same application context.

This lesson belongs to the **State and Availability** chapter of Spring Shell. It focuses on how to organize commands to share state, use a bean to manage shared state across multiple classes, control availability based on state, and understand the lifecycle of data within a shell process.

After completing this lesson, you will be able to:

- Explain why commands in the same Spring bean can share field state.
- Use a shared state bean when commands are spread across multiple classes.
- Distinguish application state from a single invocation's `CommandContext`.
- Use `AvailabilityProvider` to enable or disable commands based on state.
- Identify which data exists only in memory and when persistent storage is required.
- Avoid bugs caused by singleton mutable state, stale state, and sensitive data.

## What is shared state?

Shared state is data updated by one command and read back by another command within the same application run. For example:

| Command | State operation |
| --- | --- |
| `auth login` | Authenticates the user and records the current account. |
| `auth status` | Reads the login state and username. |
| `download` | Checks whether the session is connected before downloading data. |
| `auth logout` | Clears the current login state. |

In Spring Shell 4.x, methods annotated with `@Command` reside in Spring-managed beans. By default, Spring beans have singleton scope: one instance is used across the application context. Therefore, if multiple command methods are in the same bean, they can read and update fields of that same instance.

The Spring Shell documentation recommends placing related commands in the same class when they need to share state. If commands are split across multiple classes, place the state in a separate bean and inject that bean into the command classes.

## Sharing state between commands in the same bean

The simplest example is grouping authentication commands into the same class. The `connected` field is modified by `login` and `logout`, and then read by `status`:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(name = "Authentication Commands", prefix = "auth")
class SimpleAuthenticationCommands {

    private boolean connected;
    private String username;

    @Command(name = "login", description = "Log in")
    public String login(@Argument(index = 0) String username) {
        // Illustrative example: a real application needs to authenticate via a service.
        this.username = username;
        this.connected = true;
        return "Logged in: " + username;
    }

    @Command(name = "status", description = "View login status")
    public String status() {
        if (connected) {
            return "Logged in as " + username;
        }
        return "Not logged in";
    }

    @Command(name = "logout", description = "Log out")
    public String logout() {
        connected = false;
        username = null;
        return "Logged out";
    }
}
```

`@CommandGroup` sets the `auth` prefix for the commands in the class. Users can invoke:

```text
auth login lan
auth status
auth logout
```

`@CommandGroup` only organizes command groups and prefixes; it does not create or manage state on its own. The methods share fields because they execute on the same Spring bean instance.

After `auth login lan` updates the fields, the next `auth status` invocation reads the same state. `auth logout` resets the state so subsequent calls recognize that the user has logged out.

The example above only illustrates the state lifecycle. In a real application, you should not mark a login as successful just because the user entered a name. Call an authentication service first, then update the state after authentication succeeds.

## Sharing state across multiple command classes

When an application grows larger, commands may be split by functionality: an authentication class, a file download class, an account management class. If each class maintains its own `connected` field, the values can get out of sync. Create a single state management bean and inject it into the classes that need it.

### Creating the state management bean

```java
import java.util.Optional;

import org.springframework.stereotype.Component;

@Component
class ShellSessionState {

    private String username;
    private boolean connected;

    public synchronized void markConnected(String username) {
        this.username = username;
        this.connected = true;
    }

    public synchronized void clear() {
        this.username = null;
        this.connected = false;
    }

    public synchronized boolean isConnected() {
        return connected;
    }

    public synchronized Optional<String> username() {
        return Optional.ofNullable(username);
    }
}
```

The `ShellSessionState` bean stores the information needed for the shell session. Its methods are synchronized so that reads and updates do not observe partial changes when the application has concurrent thread access.

### Updating state after login

```java
import java.util.Arrays;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(name = "Authentication Commands", prefix = "auth")
class AuthenticationCommands {

    private final ShellSessionState sessionState;
    private final AuthenticationService authenticationService;

    AuthenticationCommands(
            ShellSessionState sessionState,
            AuthenticationService authenticationService) {
        this.sessionState = sessionState;
        this.authenticationService = authenticationService;
    }

    @Command(name = "login", description = "Log in")
    public String login(
            @Option(longName = "username", required = true) String username,
            CommandContext context) throws Exception {

        char[] password = context.inputReader().readPassword("Password: ");
        try {
            authenticationService.authenticate(username, password);
            sessionState.markConnected(username);
            return "Logged in as " + username;
        }
        finally {
            Arrays.fill(password, '\0');
        }
    }

    @Command(name = "logout", description = "Log out")
    public String logout() {
        sessionState.clear();
        return "Logged out";
    }

    @Command(name = "status", description = "View login status")
    public String status() {
        return sessionState.username()
            .map(name -> "Logged in as " + name)
            .orElse("Not logged in");
    }
}
```

`AuthenticationService` represents the application's authentication service. The `authenticate` method must complete successfully before `markConnected` is called. The password is only used during the authentication step and is not stored in `ShellSessionState`.

### Reading state from another command

The download command class can receive the same `ShellSessionState` bean via its constructor:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class DownloadCommandsWithGuard {

    private final ShellSessionState sessionState;
    private final DownloadService downloadService;

    DownloadCommandsWithGuard(
            ShellSessionState sessionState,
            DownloadService downloadService) {
        this.sessionState = sessionState;
        this.downloadService = downloadService;
    }

    @Command(name = "download")
    public String download() {
        if (!sessionState.isConnected()) {
            return "You need to log in before downloading data";
        }

        downloadService.download();
        return "Data downloaded";
    }
}
```

Both command classes receive the same singleton bean managed by Spring. When the login command calls `markConnected`, the download command reads the updated value from that bean.

Checking state inside the method is still useful to protect business logic. If you want Spring Shell to prevent users from invoking the command before conditions are met, combine it with the command availability mechanism.

The `DownloadCommandsWithGuard` example illustrates checking state directly inside the method. The next section shows how to use `AvailabilityProvider` so Spring Shell reports that the command is unavailable before invoking the method.

## State-dependent command availability

A command may be registered yet only be valid in a specific state. For example, `download` only makes sense after the user has logged in. Spring Shell 4.x supports `AvailabilityProvider` to describe that condition.

With annotations, the `availabilityProvider` attribute of `@Command` takes the name of the bean that provides the availability status:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class DownloadCommands {

    private final DownloadService downloadService;

    DownloadCommands(DownloadService downloadService) {
        this.downloadService = downloadService;
    }

    @Command(
        name = "download",
        description = "Download data from server",
        availabilityProvider = "downloadAvailability")
    public String download() {
        downloadService.download();
        return "Data downloaded";
    }
}
```

Declare the `AvailabilityProvider` bean reading the same state holder:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Configuration
class ShellAvailabilityConfiguration {

    @Bean
    AvailabilityProvider downloadAvailability(ShellSessionState sessionState) {
        return () -> sessionState.isConnected()
            ? Availability.available()
            : Availability.unavailable("you are not logged in");
    }
}
```

The bean name `downloadAvailability` must match the `availabilityProvider` value in `@Command`. When not logged in, Spring Shell indicates that the command exists but is currently unavailable and displays the reason. After `auth login` updates the state, the provider returns `Availability.available()` and the command can be invoked.

An illustrative interaction sequence:

```text
shell:>download
Command 'download' exists but is not currently available because you are not logged in

shell:>auth login --username lan
Password:
Logged in as lan

shell:>download
Data downloaded

shell:>auth logout
Logged out

shell:>download
Command 'download' exists but is not currently available because you are not logged in
```

`AvailabilityProvider` is a condition-checking layer for the shell to present command status. Sensitive business logic should still verify permissions in the service before performing actions, because hiding or disabling a command does not replace authorization checks at the business layer.

## Application state and CommandContext

`CommandContext` provides information for a single command invocation: parsed input, registry, output writer, and input reader. It is the context serving the current execution, not a data store for holding state across multiple commands.

| Component | Lifetime scope | Purpose |
| --- | --- | --- |
| `CommandContext` | Single command invocation | Reads options/arguments, reads input, and writes output. |
| Field in a singleton command bean | Lifetime of the bean/application context | Shares state between methods in the same bean. |
| Singleton `ShellSessionState` bean | Lifetime of the application context | Shares state across multiple command classes and services. |
| Database or secret store | Across multiple application runs | Stores data that must persist after the process exits. |

Do not retain `CommandContext` in a field for use in a later invocation. Once the method finishes, the next invocation receives a new context, and data from the previous invocation is not preserved in that context.

In Spring Shell 3.x, there used to be a `ShellContext` attached to `CommandContext`; that API described shell environment information such as interaction mode and PTY capabilities. It should not be confused with an arbitrary session store for business data. In Spring Shell 4.x, manage business state using application beans.

## Lifecycle of state in a shell session

State stored in fields or singleton beans exists only within the current application context:

```mermaid
flowchart TD
    A[Application startup] --> B[Spring creates ShellSessionState]
    B --> C[Not logged in]
    C --> D[auth login]
    D --> E[State transitions to connected]
    E --> F[status / download / other commands read state]
    F --> G[auth logout]
    G --> C
    C --> H[Close ApplicationContext or JVM]
    H --> I[In-memory state is released]
    I --> A
```

This has several implications:

- When running multiple commands within the same shell process, they can share state.
- When restarting the application, in-memory fields and beans are recreated; previous state is lost.
- If each non-interactive command is run in a separate JVM process, in-memory state is not shared across processes.
- When using a script command running in the same shell process, commands in the script can observe state updated by earlier commands.

If login needs to persist across the next startup, use an appropriate storage mechanism such as tokens/refresh tokens in a secret store, authentication configuration, or a secure data store. Do not write raw passwords to configuration files or logs.

## Singleton state and user scope

Spring beans are singletons by default within the application context. Therefore, a `ShellSessionState` bean typically represents shared state for the current CLI process. This is an appropriate model for a local shell controlled by a single user.

If the same application context serves multiple users or multiple terminals concurrently, a global `connected` field no longer accurately represents each individual user. User A logging in could cause User B's commands to see the logged-in state. In that case, design state keyed by session/user identity and pass that identifier on every call; you can use a lifecycle-managed session registry or an external store. Do not assume Spring Shell automatically creates a separate web session per terminal.

If commands can be invoked from multiple threads, protect state reads and writes with appropriate synchronization. For example, `synchronized` in `ShellSessionState` ensures individual operations in the example do not interleave. When multiple fields must change together as a transaction, update them in an atomic method so you never produce a half-old, half-new state.

## Designing safe and testable state

A state holder should store only the minimum information required by commands:

- Whether the session is connected or not.
- The current account identity if needed for display or permission checks.
- Expiration timestamp or non-sensitive session info if required by business logic.

Avoid storing raw passwords. If you must keep an access token in memory, restrict access to it, never write the token to output or logs, and clear the token on logout. Commands should not mutate individual fields arbitrarily; provide meaningful business methods such as `markConnected`, `clear`, or `currentUser`.

Keep authentication, data download, and business processing logic inside services. Commands should only orchestrate: call the service, update state after the operation succeeds, and display the result. This organization allows testing the state holder independently of the shell.

## Testing shared state

You can test at multiple layers:

1. **Unit testing the state holder:** verify that the initial state is disconnected, `markConnected` updates the identity, and `clear` resets the state.
2. **Command testing:** invoke `auth login`, then `auth status`; verify that the second command sees the state from the first command.
3. **Availability testing:** invoke `download` before logging in and verify that the command is unavailable; log in, invoke it again, and verify that the command runs.
4. **Logout testing:** after `auth logout`, invoke `download` again and verify that the command returns to the unavailable state.
5. **Lifecycle testing:** create a new application context and verify that in-memory state resets to default values.
6. **Authentication failure testing:** if `AuthenticationService` rejects the credentials, verify that `markConnected` is not called.

Unit test example for the state holder:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class ShellSessionStateTests {

    private final ShellSessionState state = new ShellSessionState();

    @Test
    void stateChangesAcrossCommands() {
        assertThat(state.isConnected()).isFalse();

        state.markConnected("lan");

        assertThat(state.isConnected()).isTrue();
        assertThat(state.username()).contains("lan");

        state.clear();

        assertThat(state.isConnected()).isFalse();
        assertThat(state.username()).isEmpty();
    }
}
```

In integration tests, use `ShellTestClient` to send multiple consecutive commands within the same test context. Importantly, the commands must run within the same application context to properly test the state-sharing mechanism.

## Common pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `status` does not see the state updated by `login` | Each command class holds its own field. | Move the state into the same bean or an injected shared bean. |
| State disappears after restart | Data is only stored in memory. | Use a persistent store or credential storage mechanism if it must survive across runs. |
| `download` remains available when not logged in | Availability provider is not configured or reads the wrong state. | Check the bean name in `availabilityProvider` and the injected state bean. |
| Command cannot find availability provider | Name in the annotation does not match the bean name. | Align `availabilityProvider = "downloadAvailability"` with the `@Bean` method name. |
| Login fails but state is still connected | State was updated before the authentication service completed. | Only update state after authentication succeeds. |
| Another user sees the logged-in state | Singleton state is shared across multiple users/terminals. | Partition state by session or user identity. |
| State has inconsistent values | Multiple fields are updated piecemeal or accessed concurrently. | Encapsulate changes in atomic methods and synchronize appropriately. |
| Tokens or passwords appear in logs | Command prints full input or state. | Never log secrets; only display non-sensitive account details. |

## Implementation checklist

- [ ] Commands that need to share state are clearly identified.
- [ ] State is placed in the same command bean or a shared state management bean.
- [ ] The state bean is injected via constructor rather than instantiated with `new` in each command.
- [ ] State is only updated after the business operation succeeds.
- [ ] State-dependent commands have an `AvailabilityProvider` when early invocation needs to be prevented.
- [ ] Business logic still checks permissions inside services.
- [ ] Sensitive data is not stored or printed beyond what is strictly necessary.
- [ ] Decided whether state needs to live for one process or persist across runs.
- [ ] If multiple users or threads are involved, state scoping and synchronization are properly designed.
- [ ] Unit tests and integration tests cover login, status, state-dependent commands, and logout.

## Takeaways

In Spring Shell 4.x, command methods in the same Spring bean can share field state because they belong to the same bean instance. When commands span multiple classes, inject a shared state bean. `CommandContext` only contains information for the current invocation; business state that must persist across commands should be managed by application beans. Use `AvailabilityProvider` to reflect the command's current precondition, while still checking permissions in services. In-memory state only lives within the application context, so a secure store is required if data must survive restarts.

## References

- [Spring Shell 4.0.2 — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html): grouping commands in the same class to share state and using `@CommandGroup`.
- [Spring Shell 4.0.3 — Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html): `AvailabilityProvider`, `Availability`, and state-based availability conditions.
- [Spring Shell 4.0.3 — Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html): data for a command invocation and how to read/write input/output.
- [Spring Shell 4.0.3 — Reading Input](https://docs.spring.io/spring-shell/reference/commands/reading.html): reading data and passwords using `CommandContext.inputReader()`.
- [Spring Shell 4.0.3 API — `CommandContext`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html): components `ParsedInput`, `CommandRegistry`, `InputReader`, and `PrintWriter`.
- [Spring Shell 4.0.3 API — `@Command`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html): the `availabilityProvider` attribute of the command annotation.
- [Spring Shell 4.0.3 API — `AvailabilityProvider`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/AvailabilityProvider.html): contract for providing availability status.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): command bean model and examples of state shared across commands.
