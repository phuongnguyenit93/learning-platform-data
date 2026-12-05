# Updating and Clearing State After a Command Succeeds or Fails

In a Spring Shell session, one command may modify state that subsequent commands need to read. For example, the connect command establishes a connection so the download command can run; the disconnect command closes the connection so server-dependent operations are no longer available. Another command might start a data import, record the outcome upon completion, and clear an in-progress marker regardless of whether the import succeeded or failed.

To ensure state always reflects reality, clearly define when to update stable state, when to record results, and when to clear temporary data. Only update success state after the operation actually completes; use finally to clean up temporary state in both success and failure branches. Spring Shell's Availability reads the current state to decide which commands can be invoked.

## 1. Distinguishing stable state from temporary state

Not all data in a shell session shares the same lifecycle. Divide it into three groups:

| State group | Examples | Lifecycle |
| --- | --- | --- |
| Stable session state | Connected to server, current endpoint, selected workspace | Updated when a state transition completes; persists until the next modifying operation |
| Temporary operation state | Import in progress, temp files, running task ID, operation lock flag | Created when a command starts and must be cleared once the command finishes |
| Latest outcome | Successful import ID, latest error code, completion timestamp | Recorded once an outcome exists; may be retained for status viewing or diagnostics |

For example, after data import succeeds, the application can keep lastImportId for the data report command to use. The importInProgress flag must be cleared because the operation has ended. If the import fails, the application records the error code yet must still clear the running flag. Do not wipe out all session state just because an arbitrary command failed.

A helpful rule is:

- **Stable state:** transition to the new state only after the corresponding action completes successfully.
- **Temporary state:** always release inside finally.
- **Outcomes:** record success or failure separately for subsequent commands and diagnostics.

## 2. State lifecycle in a Spring Shell session

In interactive mode, the shell keeps the application context alive across multiple command invocations. Spring beans default to singleton scope, so a singleton state holder can be shared by multiple commands within the same process. That state exists only in the process's memory; it is not automatically persisted across the next application startup.

In non-interactive mode, the application typically starts, executes the passed command, and exits. If a user runs java -jar app.jar connect ... and then java -jar app.jar download, those are two separate processes; the in-memory state holder in the first process does not automatically appear in the second process. To preserve state across runs, persist it to configuration, files, a database, or an external service.

For an application with a single interactive terminal session, a singleton state holder is usually sufficient. If the same application context serves multiple sessions or concurrent users, singleton state will be shared across them. In that case, isolate state per session/user using a scoping mechanism or a state store keyed by an explicit identifier; do not treat fields on a singleton bean as per-user state.

## 3. Designing explicit state transitions

Before writing commands, describe the valid states and allowed transitions. For example, a remote connection may pass through these states:

```mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: connect starts
    CONNECTING --> CONNECTED: connection succeeds
    CONNECTING --> DISCONNECTED: connection fails and resources cleaned up
    CONNECTED --> DISCONNECTING: disconnect starts
    DISCONNECTING --> DISCONNECTED: connection closed successfully
    DISCONNECTING --> UNKNOWN: close outcome undetermined
    UNKNOWN --> CONNECTED: verified connection still active
    UNKNOWN --> DISCONNECTED: verified connection closed
```

Do not rely solely on a boolean connected if the application must distinguish connecting, disconnecting, and unknown states. A boolean only represents two values; if a command fails mid-disconnect, assigning false might mislead the application into thinking the connection is closed while the server still holds the session.

| State | Meaning | Connection-dependent commands |
| --- | --- | --- |
| DISCONNECTED | No active connection | Unavailable |
| CONNECTING | Establishing connection | Unavailable |
| CONNECTED | Connection confirmed | May be available |
| DISCONNECTING | Closing connection | Unavailable |
| UNKNOWN | Close or check command failed; true state unknown | Unavailable until verified |

When a command fails, pick a state that reflects what is known. If no connection was created and temporary resources were cleaned up, return to DISCONNECTED. If a disconnect request was sent but the response was lost, transition to UNKNOWN and require verification or reconnecting rather than assuming success.

## 4. Placing a shared state holder for commands

Separating state from command classes ensures every command reads and updates a single source of truth. The example below uses Spring Shell 4.x and an immutable snapshot stored in an AtomicReference:

```java
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.stereotype.Component;
import org.springframework.shell.core.command.availability.Availability;

@Component
public class ShellSessionState {

    public enum ConnectionPhase {
        DISCONNECTED,
        CONNECTING,
        CONNECTED,
        DISCONNECTING,
        UNKNOWN
    }

    public record ConnectionSnapshot(
            ConnectionPhase phase,
            String endpoint,
            String lastError) {
    }

    private final AtomicReference<ConnectionSnapshot> connection =
            new AtomicReference<>(
                    new ConnectionSnapshot(ConnectionPhase.DISCONNECTED, null, null)
            );

    public ConnectionSnapshot connection() {
        return connection.get();
    }

    public void connecting(String endpoint) {
        connection.set(new ConnectionSnapshot(
                ConnectionPhase.CONNECTING, endpoint, null));
    }

    public void connected(String endpoint) {
        connection.set(new ConnectionSnapshot(
                ConnectionPhase.CONNECTED, endpoint, null));
    }

    public void connectFailed() {
        connection.set(new ConnectionSnapshot(
                ConnectionPhase.DISCONNECTED, null, "connection failed"));
    }

    public void disconnecting() {
        ConnectionSnapshot current = connection.get();
        connection.set(new ConnectionSnapshot(
                ConnectionPhase.DISCONNECTING, current.endpoint(), null));
    }

    public void disconnected() {
        connection.set(new ConnectionSnapshot(
                ConnectionPhase.DISCONNECTED, null, null));
    }

    public void disconnectFailed() {
        ConnectionSnapshot current = connection.get();
        connection.set(new ConnectionSnapshot(
                ConnectionPhase.UNKNOWN, current.endpoint(), "disconnect failed"));
    }

    public Availability downloadAvailability() {
        ConnectionSnapshot current = connection.get();
        if (current.phase() == ConnectionPhase.CONNECTED) {
            return Availability.available();
        }

        String reason = switch (current.phase()) {
            case CONNECTING -> "a connection attempt is in progress";
            case DISCONNECTING -> "the connection is being closed";
            case UNKNOWN -> "the connection state is unknown; check the connection status";
            default -> "you are not connected";
        };
        return Availability.unavailable(reason);
    }
}
```

AtomicReference allows reading and swapping the snapshot atomically. For more complex state, you can use a service with synchronized methods or a dedicated state machine. Whichever approach you choose, avoid letting multiple commands mutate related fields under differing conventions.

In the example, lastError stores only a short descriptive code, not passwords, tokens, or raw exception messages that may contain sensitive data. If detailed logging is needed, write filtered data to a logger.

## 5. Update success state only after the action completes

A common bug is setting connected = true before the client confirms the connection. If the connect operation fails, availability for the download command can be unlocked erroneously.

With Spring Shell 4.x, the connect command should update state after the client connects successfully:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommands {

    private final RemoteClient remoteClient;
    private final ShellSessionState state;

    public RemoteCommands(RemoteClient remoteClient, ShellSessionState state) {
        this.remoteClient = remoteClient;
        this.state = state;
    }

    @Command(name = "connect", description = "Connect to the server.")
    public String connect(@Option(longName = "endpoint", required = true) String endpoint) {
        state.connecting(endpoint);
        try {
            remoteClient.connect(endpoint);
            state.connected(endpoint);
            return "Connected to " + endpoint;
        }
        catch (RuntimeException ex) {
            state.connectFailed();
            throw ex;
        }
    }

    @Command(
        name = "download",
        description = "Download data from the server.",
        availabilityProvider = "downloadAvailability"
    )
    public String download() {
        remoteClient.download();
        return "Data downloaded";
    }
}
```

The provider is declared as a bean so Spring Shell checks state before allowing the command to be invoked:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Configuration
public class ShellAvailabilityConfiguration {

    @Bean
    AvailabilityProvider downloadAvailability(ShellSessionState state) {
        return state::downloadAvailability;
    }
}
```

When remoteClient.connect returns normally, state transitions to CONNECTED and download becomes available. If connecting throws an exception, state returns to DISCONNECTED, the download command remains blocked, and the exception propagates for Spring Shell to display or map according to the application's error configuration.

The example assumes remoteClient.connect cleans up any temporary socket or session if connecting fails. If the client does not guarantee that, the command must close or verify resources before setting state to DISCONNECTED; when the outcome cannot be determined, use UNKNOWN.

AvailabilityProvider only reads state to return Availability.available() or Availability.unavailable(reason). It should never mutate state, initiate network connections, or perform operations with side effects. Updating state belongs to the command or application service that performed the action.

## 6. Use finally to clear temporary state in both branches

Not all state should remain after a command ends. For example, an importInProgress flag, temporary files, or a lock preventing two concurrent imports must be cleaned up when the command finishes regardless of success or failure.

A common handling pattern:

```java
@Command(name = "data import", description = "Import data from a file.")
public String importData(@Option(longName = "file", required = true) Path file) {
    operationState.begin("import");
    try {
        ImportResult result = importService.importFile(file);
        operationState.recordSuccess(result.importId());
        return "Data imported, job ID " + result.importId();
    }
    catch (RuntimeException ex) {
        operationState.recordFailure("IMPORT_FAILED");
        throw ex;
    }
    finally {
        operationState.clearActiveOperation();
    }
}
```

The three operations serve distinct roles:

1. begin marks the command as executing and can reject a duplicate operation.
2. recordSuccess or recordFailure records the outcome matching the branch taken.
3. clearActiveOperation always runs upon leaving the try block, even if the service throws an exception.

Do not place a return statement inside finally, as it can swallow the result or exception from the try/catch block. Nor should you catch and ignore an exception just to keep the shell running; perform the needed state updates and rethrow the exception or translate it into a meaningful error.

### Separating running state from the final outcome

If there is only a single lastStatus variable, a command might erase the result it just recorded when finally runs. Keep the two separate:

| Field | At start | On success | On failure | In finally |
| --- | --- | --- | --- | --- |
| activeOperation | Name of running task | Remains until command ends | Remains until command ends | Reset to null |
| lastSuccessId | Keeps previous successful result | Updates with new ID | Keeps previous successful result | Do not clear |
| lastFailureCode | May keep previous error or reset by convention | Clears old error or records success state | Records new error code | Do not clear |

For example, data report may use lastSuccessId after a successful import. If the next import fails, the application can retain the previous successful import so reports continue running on verified data. If business rules require invalidating the old result when a new import fails, model that as an explicit rule in the state service rather than clearing every field in finally.

## 7. Resource cleanup and partial failure handling

finally guarantees cleanup code runs when control leaves the try block, but it does not automatically undo side effects that already occurred in external systems. Distinguish three types of work:

- **Local resources:** streams, temp files, locks, and handles. Use try-with-resources or finally to close/release them.
- **Database changes:** use transactions; configure rollback appropriately for exception types. By default, Spring transactions typically roll back on unchecked exceptions and Error, while checked exceptions require configuring rollbackFor if rollback is desired.
- **External side effects:** calling remote APIs, sending emails, uploading files, or publishing messages. Database transactions do not automatically undo these operations; use compensation mechanisms, safe retries, idempotency keys, or reconciliation steps.

Example:

```java
@Transactional
public ImportResult importData(Path file) {
    ImportJob job = jobRepository.createPending(file);
    try {
        ImportResult result = externalImporter.importFile(file, job.id());
        job.markCompleted(result.importId());
        return result;
    }
    catch (ExternalImportException ex) {
        job.markFailed("EXTERNAL_IMPORT_FAILED");
        throw ex;
    }
}
```

This is only an illustrative skeleton. If externalImporter already wrote data remotely and the response was lost, the database transaction might roll back while the external system still completed. In that case, use a task/idempotency key to query the actual status before retrying. Never definitively mark FAILED if the external outcome cannot be verified; a state like UNKNOWN or PENDING_RECONCILIATION may be needed.

For local Java resources, prefer try-with-resources:

```java
try (InputStream input = Files.newInputStream(file)) {
    importService.importFrom(input);
}
```

The stream will be closed whether importing succeeds or throws an exception. If temporary state flags must be updated, still use finally for the state holder.

## 8. Updating state when a disconnect command fails

Do not always set state to DISCONNECTED when disconnect throws an exception. The client might have closed the connection while the response was lost, or closing might not have happened yet. If the outcome is unknown, transition to UNKNOWN:

```java
@Command(
    name = "disconnect",
    description = "Disconnect from the server."
)
public String disconnect() {
    state.disconnecting();
    try {
        remoteClient.disconnect();
        state.disconnected();
        return "Disconnected";
    }
    catch (RuntimeException ex) {
        state.disconnectFailed();
        throw ex;
    }
}
```

When state is UNKNOWN, connection-dependent commands should be unavailable. Provide a connection status or reconnect command to verify the state from the server side. After verification:

- If the server confirms the session is still active, update to CONNECTED.
- If the server confirms the session is closed, update to DISCONNECTED.
- If it still cannot be verified, keep UNKNOWN and require an appropriate recovery action.

This prevents the application from continuing to execute commands based on a false assumption about connection state.

## 9. Availability reflects the latest state

Spring Shell evaluates a command's availability via an AvailabilityProvider. If a command only runs after connecting, the provider reads current state and returns a reason when preconditions are unmet:

```java
@Bean
AvailabilityProvider downloadAvailability(ShellSessionState state) {
    return () -> state.connection().phase() == ShellSessionState.ConnectionPhase.CONNECTED
            ? Availability.available()
            : Availability.unavailable("you are not connected");
}
```

The reason should be a short phrase, lowercase, and without a trailing period so it reads naturally inside Spring Shell's message, for example: Command 'download' exists but is not currently available because you are not connected. The provider should only read a consistent snapshot; do not use it to connect or clear state.

Across API generations:

| Version/model | How availability is attached |
| --- | --- |
| Spring Shell 3.x legacy | `commandNameAvailability()` method returning `Availability`, or `@ShellMethodAvailability` specifying the check method |
| Spring Shell 3.4 new annotations | `@CommandAvailability(provider = "...")` with `AvailabilityProvider` |
| Spring Shell 4.x new annotations | `@Command(availabilityProvider = "...")` on the command method |

In the 3.x legacy model, if a command method is named download, Spring Shell can locate a downloadAvailability() method by convention. When multiple commands share state, @ShellMethodAvailability can bind one availability method to multiple commands. In 4.x, the new annotation API puts the provider bean name directly in @Command.

Availability only indicates whether the command can run in the current state. The command must still check critical business preconditions in the service because state can change between the moment the provider is evaluated and the moment the command begins executing.

## 10. Avoiding stale state and poorly timed updates

Common mistakes when multiple commands share state:

| Symptom | Cause | Resolution |
| --- | --- | --- |
| download is available even though connect failed | Setting connected = true before client confirmation | Only update CONNECTED after the operation succeeds |
| Other commands still think import is running after an error | Only clearing the flag at the end of the success branch | Place cleanup in finally |
| Previous import result lost when new import fails | Sharing one field for temporary status and final outcome | Separate activeOperation from lastSuccess/lastFailure |
| State reports disconnected while server still holds session | Always setting DISCONNECTED in catch | Use UNKNOWN if disconnect outcome is unverified |
| Second script command does not see state from first command | Each command runs in a new process | Persist state to durable storage if needed across startups |
| Two users affect each other's state | Singleton bean sharing state across sessions | Isolate state by session/user |
| Provider reports available but service rejects | State changed after provider check | Re-verify invariants in the service and handle race conditions |
| State stores sensitive data | Writing password/token or raw exception into snapshot | Store only status codes and filtered metadata |

In particular, do not clear connection state just because a download command failed. File download failures can stem from access permissions, insufficient disk space, or a server error while the connection remains active. Each command should only modify the pieces of state it owns and has evidence to update.

## 11. Testing the state lifecycle

Test both commands and the state holder to verify every path leaves state consistent.

**Testing connection state transitions:**

- Initially DISCONNECTED, download is unavailable.
- connect succeeds, state transitions to CONNECTED and download is available.
- connect fails, state returns to DISCONNECTED; download remains unavailable.
- disconnect succeeds, state transitions to DISCONNECTED.
- disconnect fails and outcome cannot be verified, state is UNKNOWN; data download commands are blocked.

**Testing operation state cleanup:**

- When import succeeds, lastSuccessId is updated and activeOperation is cleared.
- When import fails, lastFailureCode is updated and activeOperation is still cleared.
- When an exception occurs, the exception still propagates after cleaning up state.
- When a task is running, commands incompatible with that state must return unavailable or reject according to application rules.

Spring Shell provides @ShellTest and ShellTestClient to test both interactive sessions and non-interactive commands. An interactive test can run connect, then invoke download in the same session to confirm state is preserved across commands. Testing the state holder and application services separately helps distinguish state-management bugs from business-execution errors.

## 12. Checklist for updating and clearing state

- Classify state into stable session state, temporary operation state, and latest outcomes.
- Define valid states and transitions before implementing commands.
- Update success state only after the service confirms the operation completed.
- Record errors using codes or filtered details; never store secrets in state.
- Use finally to clear running flags, locks, and temporary data in every branch.
- Use try-with-resources for streams and AutoCloseable resources.
- Do not treat finally as rollback; use transactions or compensation mechanisms for side effects.
- Use UNKNOWN when the outcome of a remote operation cannot be verified.
- Keep AvailabilityProvider read-only on state; update state in commands/services.
- Re-verify business rules at execution time to handle concurrent state changes.
- Determine whether state lives for one process or requires durable persistence.
- Isolate state per session/user if the application context serves multiple concurrent sessions.
- Test success, failure, exceptions, cleanup, and availability after each state transition.

When state has a clear lifecycle, subsequent commands can rely on trustworthy state; failed operations do not leave behind running flags or false success records, while outcomes needed for lookup remain intentionally preserved.

## References

- [Spring Shell 4.0.3 — Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell 4.0.3 — Command API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell 3.4 — Command Availability](https://docs.spring.io/spring-shell/reference/3.4/commands/availability.html)
- [Spring Shell 3.4 — ShellMethodAvailability API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/ShellMethodAvailability.html)
- [Spring Shell 3.4 — Testing Basics](https://docs.spring.io/spring-shell/reference/3.4/testing/basics.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
