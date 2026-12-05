# Simulating a Connection and Changing Availability by Session State

In an administrative CLI, some commands are only valid after the user completes a preparatory step. For example, an operator needs to connect to a server before listing files or downloading data. When not yet connected, those commands still need to appear in help so users know they exist, while Spring Shell should explain why they cannot run yet.

Spring Shell 3.3 provides `Availability` and `@ShellMethodAvailability` to describe this state. A check method can read the current connection state and return `Availability.available()` or `Availability.unavailable(reason)`. When the `connect` command updates the session state, dependent commands are re-evaluated against the new state.

This practice exercise builds an in-memory simulated remote server connection session. Users run `connect`, after which they can run `remote list` and `remote download`. When running `disconnect`, commands that require a connection return to the unavailable state. There is no real network connection in this exercise; the goal is to understand how to manage session state and control command availability.

After this lesson, you can:

- Model the connection state of a shell session.
- Separate session state from command classes.
- Use `Availability.available()` and `Availability.unavailable(reason)`.
- Bind an availability method to a command using `@ShellMethodAvailability`.
- Share one availability method across multiple commands.
- Update state after `connect` and `disconnect`.
- Transition to the connected state only after the connection operation succeeds.
- Protect the service by checking state before executing business logic.
- Test state and command behavior using unit tests and `@ShellTest`.
- Distinguish the session state of a single CLI process from a multi-user web application session.

> The example uses Spring Shell 3.3.4, Spring Boot 3.x, and Java 17 or later. Annotations use the legacy `@ShellComponent`, `@ShellMethod`, and `@ShellMethodAvailability` model of Spring Shell 3.x.

## 1. Problem Statement: Commands Depending on Connection State

Suppose an application administers a file storage server. Users need to perform the following operations:

| Command | Condition |
|---|---|
| `status` | Always available |
| `connect --host --user` | Available only when not connected |
| `disconnect` | Available only when connected |
| `remote list` | Available only when connected |
| `remote download --file` | Available only when connected |

If the user runs `remote list` right after opening the shell, Spring Shell should report that the command exists but is not currently available because no connection is active. After connecting successfully, `remote list` and `remote download` are enabled. On disconnect, they are locked again.

This is a dynamic command availability problem. Commands are registered at application startup, while executability is determined by the current state.

## 2. Session State Model

In this practice exercise, the connection session has two states:

- `DISCONNECTED`: no active connection to a server.
- `CONNECTED`: a simulated connection has been established with a host and account.

State transitions:

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTED: connect succeeds
    CONNECTED --> DISCONNECTED: disconnect
    CONNECTED --> DISCONNECTED: connection lost / expired
    DISCONNECTED --> DISCONNECTED: connect fails
~~~

Connection state is updated only after the simulated operation succeeds. If the simulated server does not respond, the session remains `DISCONNECTED`. When disconnecting or detecting a lost connection, connection info must be cleared so dependent commands become unavailable again.

### Availability Changes with State

| Current State | `connect` | `disconnect` | `remote list` | `remote download` |
|---|---|---|---|---|
| `DISCONNECTED` | Available | Unavailable | Unavailable | Unavailable |
| `CONNECTED` | Unavailable | Available | Available | Available |
| Connection lost | Available | Unavailable | Unavailable | Unavailable |

`status` is always available so users can inspect which state the session is currently in.

## 3. How Does Availability Work in Spring Shell?

Spring Shell represents status using the `Availability` class:

~~~java
Availability.available()
Availability.unavailable("you are not connected")
~~~

`available()` indicates the command can be invoked. `unavailable(reason)` indicates the command is locked and provides a reason. Spring Shell displays this reason when the user tries to run the command, and availability information is also used in the built-in help.

Example message:

~~~text
shell:>remote list
Command 'remote list' exists but is not currently available because you are not connected to a remote host.
~~~

The reason passed to `unavailable(...)` is appended after the word "because". Therefore, write the reason as a natural continuation phrase, starting with lowercase and without a trailing period. For the default setup:

With Spring Shell 3.3's default English message, the reason should continue naturally after the word "because", for example:

~~~java
Availability.unavailable("you are not connected to a remote host")
~~~

If the application localizes the availability message into another language, translate both the prefix and the reason so the displayed sentence reads consistently.

### Binding Availability to One Command

Place `@ShellMethodAvailability` on the command method to specify the name of the check method:

~~~java
@ShellMethod(key = "remote list")
@ShellMethodAvailability("remoteListAvailability")
public String list() {
    // ...
}

public Availability remoteListAvailability() {
    return connected
            ? Availability.available()
            : Availability.unavailable("you are not connected to a remote host");
}
~~~

The check method takes no parameters and returns `Availability`.

### Sharing One Availability Method Across Multiple Commands

When multiple commands depend on the same state, place the annotation on the check method and list the command names:

~~~java
@ShellMethodAvailability({"disconnect", "remote list", "remote download"})
public Availability connectedCommandsAvailability() {
    return connected
            ? Availability.available()
            : Availability.unavailable("you are not connected to a remote host");
}
~~~

The values in the annotation are the registered command names or aliases. If omitted, the default `*` applies to every command in the class. Use the wildcard only when every command in the class truly shares the same condition; otherwise, commands such as `status` or `connect` may be unintentionally locked.

## 4. Structuring the Session State Holder Class

Do not store separate `connected` fields inside each command. If `connect`, `remote list`, and `disconnect` hold separate variables, they can fall out of sync. Create a shared bean to hold connection details:

~~~java
import java.time.Instant;

import org.springframework.stereotype.Component;

@Component
public class RemoteSession {

    private ConnectionInfo connection;

    public synchronized ConnectionInfo connect(String host, String username) {
        if (connection != null) {
            throw new IllegalStateException("a connection is already active");
        }
        if (host == null || host.isBlank()) {
            throw new IllegalArgumentException("host must not be blank");
        }
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("username must not be blank");
        }

        // Simulate an unresponsive server to test the failure branch.
        if ("offline".equalsIgnoreCase(host)) {
            throw new IllegalStateException("the simulated server is unavailable");
        }

        // Record state only after the simulated connection step succeeds.
        connection = new ConnectionInfo(host, username, Instant.now());
        return connection;
    }

    public synchronized void disconnect() {
        connection = null;
    }

    public synchronized boolean isConnected() {
        return connection != null;
    }

    public synchronized ConnectionInfo requireConnection() {
        if (connection == null) {
            throw new IllegalStateException("not connected to a remote host");
        }
        return connection;
    }

    public synchronized String describe() {
        if (connection == null) {
            return "Status: DISCONNECTED";
        }
        return "Status: CONNECTED, host=%s, user=%s, since=%s"
                .formatted(
                        connection.host(),
                        connection.username(),
                        connection.connectedAt());
    }

    public record ConnectionInfo(
            String host,
            String username,
            Instant connectedAt) {
    }
}
~~~

Several design decisions in this class:

- Connection information is grouped into an immutable record.
- `synchronized` keeps state reads and mutations consistent if other tasks access it concurrently.
- `connect` rejects a second connection while a session is active.
- Host `offline` is reserved to simulate a connection failure.
- State is written only after validation checks succeed.
- `requireConnection()` protects the service when an operation requires a connection.

In a real application, the `offline` simulation is replaced by a client or gateway connection call. Call `session.connect(...)` only after the handshake succeeds. If the handshake fails, the session must never transition to `CONNECTED`.

## 5. Creating a Simulated Remote Data Service

The service does not need to know which commands are available. It receives validated connection info and executes business logic:

~~~java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class SimulatedRemoteCatalog {

    public List<String> listFiles(RemoteSession.ConnectionInfo connection) {
        return List.of(
                "daily-report.csv",
                "inventory.json",
                "users.csv");
    }

    public String download(
            RemoteSession.ConnectionInfo connection,
            String fileName) {

        if (!listFiles(connection).contains(fileName)) {
            throw new IllegalArgumentException("file does not exist: " + fileName);
        }

        return "Downloaded " + fileName + " from " + connection.host();
    }
}
~~~

In a real application, the service can use `connection.host()` to pick a client or endpoint. Do not pass passwords via the command line in this example. If credentials are needed, use an appropriate secret input mechanism or credential provider.

## 6. Building Session-Control Commands

The class below groups commands sharing session state. `connect` is available only when disconnected; `disconnect`, `remote list`, and `remote download` share the connected condition:

~~~java
import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellMethodAvailability;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class RemoteCommands {

    private final RemoteSession session;
    private final SimulatedRemoteCatalog catalog;

    public RemoteCommands(
            RemoteSession session,
            SimulatedRemoteCatalog catalog) {
        this.session = session;
        this.catalog = catalog;
    }

    @ShellMethod(
            key = "connect",
            value = "Connect to the simulated remote server.")
    @ShellMethodAvailability("connectAvailability")
    public String connect(
            @ShellOption("--host") String host,
            @ShellOption("--user") String username) {

        RemoteSession.ConnectionInfo connection =
                session.connect(host, username);

        return "Connected to " + connection.host()
                + " as user " + connection.username();
    }

    public Availability connectAvailability() {
        return session.isConnected()
                ? Availability.unavailable(
                        "a connection is already active; run disconnect first")
                : Availability.available();
    }

    @ShellMethod(key = "status", value = "View connection session status.")
    public String status() {
        return session.describe();
    }

    @ShellMethod(key = "disconnect", value = "Disconnect from the server.")
    public String disconnect() {
        session.disconnect();
        return "Disconnected";
    }

    @ShellMethodAvailability({
            "disconnect",
            "remote list",
            "remote download"
    })
    public Availability connectedCommandsAvailability() {
        return session.isConnected()
                ? Availability.available()
                : Availability.unavailable(
                        "you are not connected to a remote host");
    }

    @ShellMethod(key = "remote list", value = "List files on the server.")
    public String list() {
        RemoteSession.ConnectionInfo connection = session.requireConnection();
        return "Files on " + connection.host() + ":\n"
                + String.join("\n", catalog.listFiles(connection));
    }

    @ShellMethod(
            key = "remote download",
            value = "Download a file from the simulated server.")
    public String download(@ShellOption("--file") String fileName) {
        RemoteSession.ConnectionInfo connection = session.requireConnection();
        return catalog.download(connection, fileName);
    }
}
~~~

### Why Are There Two Check Methods?

`connectAvailability()` controls only the `connect` command. When a session is already connected, calling connect again is disallowed; the user must disconnect first.

`connectedCommandsAvailability()` controls the group of commands requiring a connection. A single method ensures `disconnect`, `remote list`, and `remote download` share the exact same rule. When the session changes state, every command in the group changes availability together.

`status` is excluded from this group because users must always have a way to inspect status. If `status` were placed in the connected group, users could not ask why the other commands are locked.

## 7. Running Through the Full Flow

Start the application in interactive mode, then run the commands in sequence:

### Step 1: Check Initial Status

~~~text
shell:>status
Status: DISCONNECTED
~~~

The `connect` command is available. Commands requiring a connection are not yet available.

### Step 2: Try a Command Before Connecting

~~~text
shell:>remote list
Command 'remote list' exists but is not currently available because you are not connected to a remote host.
~~~

The message indicates that the command is registered but cannot currently execute.

### Step 3: Connect Successfully

~~~text
shell:>connect --host demo.example.test --user alice
Connected to demo.example.test as user alice

shell:>status
Status: CONNECTED, host=demo.example.test, user=alice, ...
~~~

Once `session.connect(...)` finishes, `connectedCommandsAvailability()` returns available. `connectAvailability()` returns unavailable.

### Step 4: Run Connection-Dependent Commands

~~~text
shell:>remote list
Files on demo.example.test:
daily-report.csv
inventory.json
users.csv

shell:>remote download --file inventory.json
Downloaded inventory.json from demo.example.test
~~~

### Step 5: Disconnect

~~~text
shell:>disconnect
Disconnected

shell:>status
Status: DISCONNECTED
~~~

After this step, `remote list`, `remote download`, and `disconnect` become unavailable again. `connect` is re-enabled.

### Step 6: Simulate a Failed Connection

~~~text
shell:>connect --host offline --user alice
the simulated server is unavailable

shell:>status
Status: DISCONNECTED
~~~

The `RemoteSession` class updates `connection` only after the simulated check succeeds. Therefore, a connection error does not leave behind a false connected state.

## 8. Availability Does Not Replace Business Validation

Availability helps the shell UI guide the user. It is not a security mechanism and does not replace validation in the service.

There are three reasons:

1. State may change after the shell checks availability and before the command executes.
2. The service might be called from another thread or path rather than through the shell command.
3. A multi-user or multi-process application cannot rely on a single global boolean flag for authorization.

Therefore, the `remote list` command still calls `session.requireConnection()` before accessing the catalog. A real service must also verify permissions, credential validity, and business preconditions for the operation.

Do not use availability to hide a sensitive command as a substitute for authorization. If a user lacks permission to download files, the service must reject the operation even when the command is available.

## 9. Managing Scope and Lifecycle of Session State

In this practice exercise, `RemoteSession` is a Spring bean living inside a single application context. This fits one shell process and one operator at a time.

Distinguish three scopes:

| Scope | Example | Appropriate State Location |
|---|---|---|
| Single command invocation | Option values of one call | Command parameters or `CommandContext` |
| Single shell process | One operator using the REPL in a single process | In-memory state holder bean |
| Multiple concurrent users/sessions | Multiple terminals or users over a shared service | State keyed by principal or session identifier |

If an application serves multiple concurrent users, do not use a single shared `connection` field for everyone. One user might connect while another has not; singleton state would make one user's availability affect the other. In that case, you need a state store keyed by user identity or a session ID provided by the integration layer.

In-memory state is also lost when the process restarts. If a connection must be restored after a restart, design an explicit reconnect flow and credential validation; never serialize an open network connection and treat it as still valid.

### When a Connection Expires or Drops

In real applications, connections can drop due to timeouts, server-closed sockets, or expired credentials. When an error is detected:

1. Mark the session disconnected.
2. Close old client resources.
3. Clear tokens or temporary state that are no longer valid.
4. Return a clear message.
5. Let the availability provider read the updated state on the next check.

Do not keep `CONNECTED` simply because the initial connect succeeded. Session state must reflect the ability to perform operations at the current moment.

## 10. Testing State and Availability

Test two separate layers:

- Unit tests for the state holder and availability methods.
- Shell integration tests to confirm Spring Shell actually blocks or permits commands based on state.

### Unit Test for State Transitions

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class RemoteSessionTest {

    @Test
    void stateChangesAfterConnectAndDisconnect() {
        RemoteSession session = new RemoteSession();

        assertThat(session.isConnected()).isFalse();

        session.connect("demo.example.test", "alice");

        assertThat(session.isConnected()).isTrue();
        assertThat(session.requireConnection().host())
                .isEqualTo("demo.example.test");

        session.disconnect();

        assertThat(session.isConnected()).isFalse();
        assertThatThrownBy(session::requireConnection)
                .isInstanceOf(IllegalStateException.class);
    }

    @Test
    void failedConnectionLeavesSessionDisconnected() {
        RemoteSession session = new RemoteSession();

        assertThatThrownBy(() -> session.connect("offline", "alice"))
                .isInstanceOf(IllegalStateException.class);

        assertThat(session.isConnected()).isFalse();
    }
}
~~~

### Unit Test for Availability Methods

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class RemoteCommandsAvailabilityTest {

    @Test
    void availabilityFollowsSessionState() {
        RemoteSession session = new RemoteSession();
        RemoteCommands commands =
                new RemoteCommands(session, new SimulatedRemoteCatalog());

        assertThat(commands.connectAvailability().isAvailable()).isTrue();
        assertThat(commands.connectedCommandsAvailability().isAvailable())
                .isFalse();

        session.connect("demo.example.test", "alice");

        assertThat(commands.connectAvailability().isAvailable()).isFalse();
        assertThat(commands.connectedCommandsAvailability().isAvailable())
                .isTrue();

        session.disconnect();

        assertThat(commands.connectAvailability().isAvailable()).isTrue();
        assertThat(commands.connectedCommandsAvailability().isAvailable())
                .isFalse();
    }
}
~~~

This unit test verifies both directions of the state transition. It does not replace command registration tests because Spring Shell's binding between annotations and availability methods must be verified at the integration level.

### Shell Integration Test with @ShellTest

`ShellTestClient` can open an interactive session, send command sequences, and inspect the simulated screen. For example:

~~~java
import static org.awaitility.Awaitility.await;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.context.annotation.Import;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.InteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@Import({RemoteSession.class, SimulatedRemoteCatalog.class, RemoteCommands.class})
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class RemoteShellAvailabilityTest {

    @Autowired
    ShellTestClient client;

    @Test
    void commandAvailabilityChangesWithConnectionState() {
        InteractiveShellSession session = client.interactive().run();

        send(session, "remote list");
        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("not currently available"));

        send(session, "connect --host demo.example.test --user alice");
        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("Connected to demo.example.test"));

        send(session, "remote list");
        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("daily-report.csv"));

        send(session, "disconnect");
        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("Disconnected"));
    }

    private static void send(
            InteractiveShellSession session,
            String command) {
        session.write(
                session.writeSequence()
                        .text(command)
                        .carriageReturn()
                        .build());
    }
}
~~~

The example uses `@Import` to bring the three practice beans into the test context. In a project with its own `@SpringBootApplication`, you can use the application's test configuration instead of listing imports. `@DirtiesContext` creates a fresh context after each test method, preventing session state from one test from leaking into the next.

When expanding the test suite, also verify:

- `connect` is locked when a session is already connected.
- `disconnect` is locked when not connected.
- `remote download` is locked before connecting.
- After disconnect, `remote list` is rejected again.
- Host `offline` causes connect to fail while leaving the session disconnected.
- Help displays unavailable reasons matching the current state.

## 11. If Using Spring Shell 4

Spring Shell 4 removes the legacy annotations `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and `@ShellMethodAvailability`. The new model uses `@Command` together with the `availabilityProvider` attribute, pointing to an `AvailabilityProvider` bean.

Abbreviated example:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommandsV4 {

    private final RemoteSession session;

    public RemoteCommandsV4(RemoteSession session) {
        this.session = session;
    }

    @Command(name = "remote list", availabilityProvider = "connectedAvailability")
    public String list() {
        RemoteSession.ConnectionInfo connection = session.requireConnection();
        return "Listing files on " + connection.host();
    }

    @Bean
    AvailabilityProvider connectedAvailability() {
        return () -> session.isConnected()
                ? Availability.available()
                : Availability.unavailable(
                        "you are not connected to a remote host");
    }
}
~~~

This is only an example of migrating the availability mechanism. When upgrading the full command set, migrate options, arguments, packages, and test APIs according to the Spring Shell 4 migration guide. Do not mix v3's `@ShellMethodAvailability` with v4's `@Command` in the same example.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `remote list` is always unavailable | State holder is not shared between command and availability method | Inject the same `RemoteSession` bean |
| `remote list` is always available | Availability method is not discovered or annotation points to wrong name | Check method name and `@ShellMethodAvailability` |
| `connect` still runs when already connected | Separate availability not bound to connect | Add `connectAvailability()` |
| `status` also gets locked | Wildcard `*` used for all commands in the class | List only commands that truly require a connection |
| Command is enabled even when connection fails | State set to connected before handshake succeeds | Update state only after connection succeeds |
| Command runs but service has no connection | Availability checked only at the UI layer | Call `requireConnection()` on the business path |
| Tests pass and fail intermittently | State bean shared across tests | Reset state or use `@DirtiesContext` |
| Different users see each other's connection state | Single singleton state used for multiple sessions/users | Store state keyed by principal or session ID |
| Unavailable message reads awkwardly | Reason capitalized or ends with a period | Write reason as a continuation after "because" |
| Stale connection still treated as valid | State not updated on timeout or network loss | Clear connection and close client when errors occur |

## 13. Practice Completion Checklist

- A dedicated bean stores connection state.
- Initial state is disconnected.
- `connect` is available only when disconnected.
- `disconnect`, `remote list`, and `remote download` are available only when connected.
- `status` is always available.
- Failed connections do not transition state to connected.
- Disconnect clears connection info.
- Dependent commands call `requireConnection()` before processing.
- Availability reasons are short, clear, and contextual.
- Unit tests verify state transitions in both directions.
- Shell integration tests verify commands are blocked and enabled at the right times.
- Test context is reset so state does not leak across tests.
- State scope matches the actual number of users/sessions.
- Plans exist for handling timeouts, disconnects, and reconnects.

## 14. Extension Exercises

Extend the remote administration application:

1. Add a `remote upload --file` command available only when connected.
2. Add a `connect` check preventing duplicate connections when a session is active.
3. Add a `status` output showing host, username, and connection timestamp.
4. Add an `EXPIRED` state when connection duration exceeds a simulated limit.
5. When a session expires, automatically transition back to disconnected and update availability.
6. Add a `reconnect` command available only when the session was lost or expired.
7. Write tests confirming command availability updates after each state transition.
8. Try running commands before connecting, after connecting, and after disconnecting.
9. Add a test for the `offline` host error and verify state remains unchanged.
10. Design a multi-user version storing state per user ID instead of a single global field.

When finished, explain why availability is part of the command experience while connection checks and access control must still reside in the business service.

## References

- [Spring Shell 3.3 – Command Availability](https://docs.spring.io/spring-shell/reference/3.3/commands/availability.html): `Availability`, `@ShellMethodAvailability`, shared availability methods, and unavailable messages.
- [Spring Shell 3.3 – Testing Basics](https://docs.spring.io/spring-shell/reference/3.3/testing/basics.html): `@ShellTest`, `ShellTestClient`, interactive sessions, and screen assertions.
- [Spring Shell 3.3.0 – ShellMethodAvailability API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/ShellMethodAvailability.html): mapping availability methods to command names or aliases.
- [Spring Shell 3.3.0 – Availability API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/Availability.html): available/unavailable states and reasons.
- [Spring Shell – v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): migrating from legacy annotations to `@Command` and `availabilityProvider`.
