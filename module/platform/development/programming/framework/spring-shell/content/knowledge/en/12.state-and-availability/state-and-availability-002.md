# Availability as a Condition for Whether a Command Makes Sense Right Now

A command may be validly registered yet not executable at the moment the user invokes it. For example, `download` only makes sense after the application has connected to a server; `deploy` should only run when a project and environment have been selected; `close-job` is only usable while a job is open. This is **availability**: the state indicating whether the current preconditions for executing a command are satisfied.

Spring Shell allows a command to return an availability status along with a reason when it is unavailable. As a result, the user can still see the command in the shell and know what needs to be done before invoking it again. Availability is computed from the application's state at check time, so it can change after commands such as connect, disconnect, select-project, or when a session expires.

## 1. What problem does availability solve?

Suppose a CLI manages a remote server with the following commands:

```text
connect <endpoint>
disconnect
download <remote-path>
upload <local-path> <remote-path>
```

When the application is not connected, `connect` can still run, but `download` and `upload` do not make sense yet. If the user invokes `download`, a generic error like “execution failed” does not help them understand the next step.

Availability allows the shell to respond clearly:

```text
shell:>download report.csv
Command 'download' exists but is not currently available because you are not connected to a remote server
```

The command still exists and can be found in help. The shell indicates which precondition is missing so the user can take the necessary step. Spring Shell also uses availability information in its built-in help. The reason is appended after the word “because”, so it should be written as a short explanatory phrase starting with a lowercase letter and without a trailing period. <Link url="https://docs.spring.io/spring-shell/reference/commands/availability.html" title="Spring Shell 4.0.3 — Command Availability"/>.

Availability is especially useful when state changes over the lifecycle of a CLI session:

- Disconnected → connected → disconnected.
- No project selected → project selected → switched to another project.
- Job open → processing → completed.
- Login session valid → expired → logged in again.
- Configuration uninitialized → valid configuration → configuration revoked.

## 2. Distinguishing whether a command exists from whether it is available

Two different questions need to be answered:

| Question | Meaning | Related mechanism |
| --- | --- | --- |
| Is the command registered? | Does the shell know the command's name and syntax? | Command registration |
| Is the command available right now? | Does the current application state allow starting the operation? | Availability |

Being unavailable does not mean the command is deleted or hidden. For example, `download` still appears in help when disconnected; the unavailable status helps users discover commands and understand required preconditions.

A command is usually always available if no availability provider is configured. When a provider is configured, Spring Shell checks the provider's result to decide whether the command can be invoked at that moment.

## 3. Availability is represented by `Availability`

Spring Shell provides two basic results:

```java
Availability.available()
Availability.unavailable("you are not connected to a remote server")
```

`available()` indicates that the command can begin executing. `unavailable(reason)` indicates that the command cannot run right now and provides a reason to the user.

The reason should describe the missing precondition and suggest the next step. For example:

| Recommended reason | Less helpful reason |
| --- | --- |
| `you are not connected to a remote server` | `invalid state` |
| `no project has been selected` | `project error` |
| `the current job is already complete` | `cannot execute` |
| `your session has expired; sign in again` | `unauthorized` |

For a Vietnamese application, you can use corresponding short phrases, such as `bạn chưa kết nối tới máy chủ` or `hãy chọn dự án trước khi triển khai`. Avoid including stack traces, secrets, or internal data in the reason.

## 4. Availability must be computed from current state

Availability is not a fixed value decided at application startup. It must reflect the application's current state. When the user connects successfully, connection-dependent commands become available; when disconnected or when a session expires, those commands switch back to unavailable.

Example of a simple state machine:

```mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: connect
    CONNECTING --> CONNECTED: connection succeeded
    CONNECTING --> DISCONNECTED: connection failed
    CONNECTED --> DISCONNECTED: disconnect
    CONNECTED --> EXPIRED: session expired
    EXPIRED --> CONNECTING: reconnect
    EXPIRED --> DISCONNECTED: clear session
```

From this state machine, the rules can be expressed as follows:

| State | `connect` | `download` | `disconnect` |
| --- | --- | --- | --- |
| `DISCONNECTED` | Available | Unavailable | Unavailable |
| `CONNECTING` | Unavailable or in progress | Unavailable | Unavailable |
| `CONNECTED` | Unavailable if reconnect is not supported | Available | Available |
| `EXPIRED` | Available to reconnect | Unavailable | Unavailable or only clears local state |

The table above is an example policy. The application should clearly define each state and the conditions for each command, rather than using a single boolean variable for everything if the real workflow has multiple intermediate states.

## 5. Place state in a component with clear responsibility

Do not let each command maintain its own copy of the state. Having `connect` set `connected = true` while `download` reads another variable or `disconnect` forgets to update the variable will cause incorrect availability.

Create a service as a single source of truth for state. Example contract for a remote connection session:

```java
public interface RemoteSession {

    boolean isConnected();

    void connect(String endpoint);

    void disconnect();

    void download(String remotePath);

    void upload(String localPath, String remotePath);
}
```

The service implementing this contract is responsible for managing the actual connection, updating state after an operation succeeds, and verifying state before using the resource. Both the availability provider and the commands read state from that single source.

When state becomes more complex, represent it with an enum or state object instead of multiple potentially conflicting booleans:

```java
public enum SessionStatus {
    DISCONNECTED,
    CONNECTING,
    CONNECTED,
    DISCONNECTING,
    EXPIRED
}
```

For example, `connecting = true` and `connected = true` can create confusing combinations. An enum makes it explicit which exact state the application is in at any given time.

## 6. Declaring availability in Spring Shell 4.x

In Spring Shell 4, `AvailabilityProvider` is the component that supplies `Availability`. You can attach a provider to a command using the `availabilityProvider` attribute of `@Command`, or using `availabilityProvider(...)` when building a command with `Command.Builder`.

Example with the new annotation model:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommands {

    private final RemoteSession session;

    public RemoteCommands(RemoteSession session) {
        this.session = session;
    }

    @Command(name = "connect")
    public String connect(
            @Argument(index = 0, description = "Server address") String endpoint) {
        session.connect(endpoint);
        return "Connected to " + endpoint;
    }

    @Command(name = "download", availabilityProvider = "downloadAvailability")
    public String download(
            @Argument(index = 0, description = "Remote file path") String remotePath) {
        session.download(remotePath);
        return "Downloaded " + remotePath;
    }
}
```

Declare the provider bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Configuration
public class CommandAvailabilityConfiguration {

    @Bean
    AvailabilityProvider downloadAvailability(RemoteSession session) {
        return () -> session.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected to a remote server");
    }
}
```

The bean name `downloadAvailability` is referenced from `@Command`. The provider reads the state from `RemoteSession` every time it is queried, so the result changes after the `connect` or `disconnect` command updates the session.

If using programmatic registration in 4.x, pass the provider directly to the builder:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandArgument;
import org.springframework.shell.core.command.availability.Availability;

@Bean
Command downloadCommand(RemoteSession session) {
CommandArgument remotePathArgument = new CommandArgument.Builder()
        .index(0)
        .description("Remote file path")
        .type(String.class)
        .build();

return Command.builder()
        .name("download")
        .arguments(remotePathArgument)
        .availabilityProvider(() -> session.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected to a remote server"))
        .execute(context -> {
            String remotePath = context.getArgumentByIndex(0).value();
            session.download(remotePath);
            return "Downloaded " + remotePath;
        });
}
```

This code snippet declares both a positional argument and a provider, so the command has the syntax `download <remotePath>` and only runs when the session is connected.

## 7. Declaring availability in Spring Shell 3.x

Spring Shell 3.x has programmatic registration, the new annotation model, and the legacy annotation model. The same availability concept is expressed with different APIs.

**Programmatic registration:** use `availability(...)` with a `Supplier<Availability>` on `CommandRegistration.Builder`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.Availability;
import org.springframework.shell.command.CommandRegistration;

@Bean
CommandRegistration downloadCommand(
        CommandRegistration.BuilderSupplier builder,
        RemoteSession session) {

    return builder.get()
            .command("download")
            .availability(() -> session.isConnected()
                    ? Availability.available()
                    : Availability.unavailable("you are not connected to a remote server"))
            .withOption()
                .longNames("remote-path")
                .required()
                .type(String.class)
                .and()
            .withTarget()
                .consumer(context -> session.download(
                        context.getOptionValue("remote-path")))
                .and()
            .build();
}
```

The example uses the `--remote-path` option to keep the illustration concise. The difference in the 3.x API is that the `.availability(...)` method takes a supplier returning `Availability`.

**New annotation model:** use `@CommandAvailability` to point to an `AvailabilityProvider` bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.Availability;
import org.springframework.shell.AvailabilityProvider;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.CommandAvailability;

@Command(command = "download")
@CommandAvailability(provider = "downloadAvailability")
public void download() {
    // Call service to download data.
}

@Bean
AvailabilityProvider downloadAvailability(RemoteSession session) {
    return () -> session.isConnected()
            ? Availability.available()
            : Availability.unavailable("you are not connected to a remote server");
}
```

**Legacy annotation model:** Spring Shell can automatically locate a zero-argument method named `<commandName>Availability` returning `Availability`:

```java
import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class LegacyRemoteCommands {

    private final RemoteSession session;

    public LegacyRemoteCommands(RemoteSession session) {
        this.session = session;
    }

    @ShellMethod("Download file from server")
    public void download(String remotePath) {
        session.download(remotePath);
    }

    public Availability downloadAvailability() {
        return session.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected to a remote server");
    }
}
```

If you want to give the check method a different name, use `@ShellMethodAvailability` on the command method to point to the method returning `Availability`. This annotation can also be placed on the check method to apply to multiple commands at once; the default value `*` applies to all commands in that class. <Link url="https://docs.spring.io/spring-shell/reference/3.3/commands/availability.html" title="Spring Shell 3.3.4 — Command Availability"/>.

Example of a shared check method for two commands:

```java
@ShellMethod("Download file from server")
public void download(String remotePath) {
    session.download(remotePath);
}

@ShellMethod("Upload file to server")
public void upload(String localPath, String remotePath) {
    session.upload(localPath, remotePath);
}

@ShellMethodAvailability({"download", "upload"})
public Availability remoteCommandsAvailability() {
    return session.isConnected()
            ? Availability.available()
            : Availability.unavailable("you are not connected to a remote server");
}
```

When placing the annotation on a method returning `Availability`, the list of names must match the commands or aliases that the method manages. The value `*` applies to every command in the class, so only use the wildcard if every command in the class truly shares the same condition.

## 8. Sharing one condition across multiple commands

Several commands depend on the same state. For example, `download`, `upload`, and `list-remote` all require an active connection. You can reuse a single provider instead of duplicating the check logic in every command.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Bean
AvailabilityProvider connectedAvailability(RemoteSession session) {
    return () -> session.isConnected()
            ? Availability.available()
            : Availability.unavailable("you are not connected to a remote server");
}
```

In Spring Shell 4, commands can reference the same `connectedAvailability` bean:

```java
@Command(name = "download", availabilityProvider = "connectedAvailability")
public String download(...) { ... }

@Command(name = "upload", availabilityProvider = "connectedAvailability")
public String upload(...) { ... }

@Command(name = "list-remote", availabilityProvider = "connectedAvailability")
public String listRemote(...) { ... }
```

If commands have different preconditions, create separate providers or combine conditions explicitly. For example, `delete-remote` might require both being connected and having admin mode enabled; `download` only requires being connected.

## 9. Writing clear availability conditions

A good availability condition has three characteristics:

1. **A clear source of state:** read from the session, service, or state object responsible for managing state.
2. **Fast computation with no side effects:** inspect existing state without performing operations that mutate data.
3. **An actionable reason:** the user understands the missing condition and the next step.

Example of a command requiring both a connection and a selected project:

```java
@Bean
AvailabilityProvider deployAvailability(
        RemoteSession session,
        ProjectSelection selection) {

    return () -> {
        if (!session.isConnected()) {
            return Availability.unavailable("you need to connect to the server first");
        }
        if (!selection.hasProject()) {
            return Availability.unavailable("you need to select a project first");
        }
        return Availability.available();
    };
}
```

Checking conditions in order returns the first reason that needs to be addressed. If you want to show multiple missing conditions at once, you can combine them into a short message, but avoid creating a long or confusing block of help text.

## 10. Availability does not replace validation and authorization

Availability answers the question “should the command be allowed to start in the current state?”. It does not handle every kind of check.

| Mechanism | Question | Example |
| --- | --- | --- |
| Availability | Is the current application state ready? | Are we connected to the server? |
| Validation | Does the command input conform to format and rules? | Is the file path valid? |
| Authorization | Does the user have permission to perform this action? | Does the account have permission to delete that file? |
| Business rule | Is the action valid for the current data? | Can a completed job be closed again? |

Do not use availability to protect resources. Hiding a command or marking it unavailable does not replace permission checks in the service or security layer. A user might invoke the service through another path; state might change after the provider checks it; and permissions may vary per specific resource. The service must still verify authorization and business rules right before performing the operation.

## 11. Availability checks and race conditions

Availability is typically checked before a command runs, but state can change immediately after that check. For example:

1. The provider checks and sees that the session is connected.
2. The command is marked available.
3. The connection is closed by the server or expires.
4. The command starts downloading the file and encounters a connection-lost error.

This is a race condition between check time and execution time. Therefore, availability is a state indicator that improves user experience, not a guarantee that the operation will succeed.

To handle this:

- The service performing the operation must re-verify state before using the resource.
- If the operation requires atomicity, use synchronization, transactions, or locking appropriate to the resource type.
- Catch connection-lost errors occurring during execution and turn them into clear messages.
- When a session expires or is closed remotely, update the state service so subsequent availability checks reflect the new state.
- Do not retain a stale `connected` value after the underlying connection resource has been lost.

## 12. Keep availability providers fast and side-effect-free

Spring Shell may query availability when the user invokes a command and when generating help output. Therefore, a provider may be called many times during a session. Design it as a short state read:

- Read status flags or a state object already updated by the session manager.
- Do not log in, connect, disconnect, or mutate data inside the provider.
- Avoid synchronous network calls every time the shell needs to display help.
- Do not run heavy queries or wait on long-running tasks.
- Do not log repeatedly on every check; only log when state changes if observability is needed.

If remote state needs refreshing, let the session-management component update state via events, heartbeats, or a separate task. The provider only reads the current snapshot and returns a fast result.

## 13. State scope and session lifecycle

A typical interactive CLI runs in a single process and serves one user at a time. In that case, a session service in the application context can manage the shell session's state.

If the application supports multiple sessions or multiple users within the same process, do not place per-user connection state in a shared singleton variable. Each session must have its own state, and the provider must read the right current session. Otherwise, User A connecting could accidentally cause User B's commands to be marked available.

Define the state lifecycle clearly:

- On startup: initial state is disconnected or uninitialized.
- On connect: transition to connected only after confirming the connection succeeded.
- On connection failure: remain disconnected and store an appropriate reason.
- On disconnect: close resources and update state.
- On session expiry: mark expired and require reconnecting.
- On application shutdown: release resources and clear session state.

Updating state only after an operation succeeds keeps availability aligned with reality rather than user intent.

## 14. Testing availability

Tests should verify that the provider accurately reflects each state and that the shell actually blocks commands when preconditions are not met.

**Unit tests for the provider** verify results according to session state:

```java
import org.junit.jupiter.api.Test;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class DownloadAvailabilityTest {

    @Test
    void isUnavailableWhenSessionIsDisconnected() {
        RemoteSession session = mock(RemoteSession.class);
        when(session.isConnected()).thenReturn(false);

        AvailabilityProvider provider = () -> session.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected to a remote server");

        assertFalse(provider.get().isAvailable());
    }

    @Test
    void isAvailableWhenSessionIsConnected() {
        RemoteSession session = mock(RemoteSession.class);
        when(session.isConnected()).thenReturn(true);

        AvailabilityProvider provider = () -> session.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected to a remote server");

        assertTrue(provider.get().isAvailable());
    }
}
```

In Spring Shell 4.0.3, `Availability` provides `isAvailable()` and `reason()`. If your project uses another version branch, check the corresponding API when writing assertions.

**Integration tests with Spring Shell** should verify:

- An unavailable command does not invoke execution logic.
- The message displays the expected reason.
- After a successful `connect` command, dependent commands become available.
- After `disconnect` or session expiry, commands return to unavailable.
- Help reflects the current state.
- Multiple commands sharing a provider are updated consistently.

**End-to-end tests** run the actual shell or JAR to verify state transitions across a sequence of commands. Also test behavior when the connection drops right after the availability check and verify the service returns an appropriate error.

## 15. Common pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Command stays unavailable after connecting | Provider reads a different variable or state was not updated | Share a single session service and update it after connection succeeds |
| Command stays available even after disconnect | Provider caches an old result or does not read new state | Compute availability from current state on each invocation |
| Unclear reason | Generic message or internal state description | State the missing precondition and next step |
| Help is slow | Provider makes network calls or heavy queries | Read a fast state snapshot; update it from the session manager |
| Command runs even though availability just changed | State changed between check and execution | Re-verify in the service and handle concurrency errors |
| One user affects another user's state | Using singleton state for multiple sessions | Partition state by session or user |
| Using availability as access control | Only marking unavailable without checking permissions in service | Enforce authorization in the business/security layer |
| Does not compile after upgrading to 4.x | Still using legacy-model availability annotations | Switch to the `availabilityProvider` attribute on `@Command` |

## 16. Comprehensive practice exercise

Build a CLI to manage a remote connection session:

1. Create `RemoteSession` managing the states `DISCONNECTED`, `CONNECTING`, `CONNECTED`, and `EXPIRED`.
2. Create a `connect` command to open a session and a `disconnect` command to close it.
3. Create `download` and `upload` commands that are only available when the session is connected.
4. Create a shared `AvailabilityProvider` for both connection-dependent commands.
5. When the session expires, update the state and verify that both commands become unavailable.
6. Write a concise reason clearly indicating that reconnecting is required.
7. Verify that the service still confirms state and permissions right before downloading or uploading.
8. Write unit tests for the provider, integration tests for state changes after each command, and end-to-end tests for the connect/download/disconnect flow.

After completing the exercise, you should be able to explain why a command remains registered when unavailable, why providers must read current state, why availability must not be treated as authorization, and how to handle state changes between check time and execution time.

## 17. Completion criteria

| Competency | Criterion |
| --- | --- |
| Concept | Distinguish command registration from state-based availability |
| State | Model the lifecycle of a connection or resource |
| Provider | Return `Availability.available()` or `Availability.unavailable(reason)` appropriately |
| Integration | Configure availability for commands according to the version's API |
| Reason | Clearly explain the missing precondition and next step |
| Scope | Distinguish availability from validation, authorization, and business rules |
| Reliability | Re-verify conditions in the service and handle race conditions |
| Testing | Cover state before/after connect, disconnect, expiry, and help |

## References

- [Spring Shell 3.3.4 — Command Availability](https://docs.spring.io/spring-shell/reference/3.3/commands/availability.html)
- [Spring Shell 4.0.3 — Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell 4.0.3 — `AvailabilityProvider` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/AvailabilityProvider.html)
- [Spring Shell 4.0.3 — `Command` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
