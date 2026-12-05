# Checking Command Availability and State

A command may already be registered in Spring Shell yet not be executable at a particular moment. For example, an application has a `download` command, but the user must connect to the server before downloading data. If the command is invoked while disconnected, the application should explain the missing precondition instead of letting the user run into a confusing error during business processing.

Spring Shell provides the **command availability** mechanism to describe whether a command can currently be invoked, while returning a reason when it is unavailable. This mechanism is especially useful for CLIs with session state such as connecting, logging in, selecting a project, opening a transaction, or initializing resources.

This lesson explains how to represent availability state, how to write an availability provider in the modern command model, how to organize application state, how to observe commands from the shell, and how to test state transitions. It also distinguishes availability status from execution outcome status and notes differences across Spring Shell API generations.

## 1. Distinguishing Registered Commands from Available Commands

There are three different questions when a user enters a command:

1. **Does the command exist?** Does Spring Shell know the command name and can it map the input to that command?
2. **Is the command available right now?** Have the required conditions for executing the command been met?
3. **Did the command execution succeed?** Once processing starts, did the business operation complete as required?

These three states are not synonymous:

| Scenario | Meaning | Appropriate response |
|---|---|---|
| Command not found | The command name is not registered or does not match | Report that the command does not exist |
| Command exists but is unavailable | The command is known, but execution preconditions are currently unmet | Clearly report the missing condition |
| Command is available but processing fails | Initial conditions appeared satisfied, yet business execution raised an error | Return an execution error or appropriate exit code |
| Command executes successfully | Business operation completed | Return success result |

For example, a remote server management application has the commands:

- `connect`: establishes a connection.
- `disconnect`: closes the connection.
- `download`: downloads data from the server.
- `status`: displays the current session state.

Before connecting, `download` is still a registered command. The user can see that the command exists, but it is not yet available because no connection exists. After `connect` succeeds, availability changes and `download` can be invoked.

~~~mermaid
stateDiagram-v2
    [*] --> Disconnected
    Disconnected --> Connected: connect succeeds
    Connected --> Disconnected: disconnect succeeds
    Connected --> Connected: download
    state Disconnected {
        [*] --> DownloadUnavailable
    }
    state Connected {
        [*] --> DownloadAvailable
    }
~~~

The states in the diagram represent the application's connection session state. Command availability is computed from that state. A command does not need to be re-registered every time state changes; the provider answers whether the command can currently run.

## 2. Availability in Spring Shell

Spring Shell represents availability with an `Availability` object. Fundamentally, results take two forms:

- `Availability.available()`: the command can currently be executed.
- `Availability.unavailable(reason)`: the command cannot currently be executed and needs an explanatory reason.

In Spring Shell 4.x, the API resides in package:

~~~java
org.springframework.shell.core.command.availability.Availability
org.springframework.shell.core.command.availability.AvailabilityProvider
~~~

`AvailabilityProvider` is a functional interface supplying an `Availability` value. Therefore, it can be implemented with a lambda or method reference.

A simple example:

~~~java
AvailabilityProvider provider = () -> connected
        ? Availability.available()
        : Availability.unavailable("you are not connected");
~~~

When `connected` is `false`, the provider returns an unavailable status. Once the connection succeeds and state becomes `true`, the next evaluation returns available.

The unavailable reason is used by Spring Shell to explain why the command cannot run. Keep reasons concise, direct, and suitable for appending to a message sentence, such as `you are not connected`, `no project is selected`, or `the transaction is already closed`. According to Spring Shell guidelines, the reason should start in lowercase and omit a trailing period because the shell may append it after an introductory phrase.

## 3. Determining Availability Conditions from Business State

Availability should reflect the business conditions genuinely required to start a command. For example:

| Command | Availability condition to check |
|---|---|
| `download` | Connected to the server |
| `disconnect` | Connection session is active |
| `deploy` | Environment is selected and build package exists |
| `commit` | An open transaction exists |
| `publish` | Draft has passed review |
| `delete project` | Project exists and the user has permission to perform the action |

Not every condition belongs in an availability provider. Use providers for state conditions that can be checked before execution, especially those that help users understand why a command is locked.

Rules depending on input data still need to be handled in validation or business logic. For example, `download --file report.csv` may be available once connected, yet the file name still needs checking when the user supplies the argument. Availability does not replace validation.

Similarly, access control checks are a security responsibility of the service or business layer. Hiding a command or returning unavailable must not be treated as the sole authorization mechanism. Services must enforce permissions where sensitive actions are executed.

## 4. Declaring AvailabilityProvider in Spring Shell 4.x

In Spring Shell 4.x's annotation-based model, a command method is marked with `@Command`. The `availabilityProvider` attribute points to the bean name of the `AvailabilityProvider` that Spring Shell uses to evaluate the command's state.

The example below simulates an application that downloads data from a server. Connection state is managed by a separate bean so both commands and providers read from a single source of truth.

### 4.1. Connection State Bean

~~~java
package com.example.cli.session;

import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.stereotype.Component;

@Component
public class ConnectionState {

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
~~~

`ConnectionState` holds the current session state. In a real application, this state should be updated only after the connect or disconnect operation genuinely succeeds. Do not mark connected before the client confirms the connection.

`AtomicBoolean` keeps reading and updating the boolean value thread-safe when multiple threads access it. Even if the application runs on a single shell thread, choose a state management approach that matches the application's real lifecycle.

### 4.2. Commands That Change and Display State

~~~java
package com.example.cli.command;

import com.example.cli.session.ConnectionState;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommands {

    private final ConnectionState connectionState;

    public RemoteCommands(ConnectionState connectionState) {
        this.connectionState = connectionState;
    }

    @Command(name = "connect", description = "Connect to the remote server")
    public void connect() {
        // Call the remote client and update state only when connection succeeds.
        connectionState.markConnected();
    }

    @Command(name = "disconnect", description = "Disconnect from the remote server")
    public void disconnect() {
        // Call the remote client and update state only when disconnection succeeds.
        connectionState.markDisconnected();
    }

    @Command(name = "status", description = "Show the current connection state")
    public String status() {
        return connectionState.isConnected()
                ? "Connected"
                : "Disconnected";
    }

    @Command(
        name = "download",
        description = "Download data from the remote server",
        availabilityProvider = "downloadAvailability"
    )
    public String download() {
        // Re-check the condition before performing the actual operation.
        if (!connectionState.isConnected()) {
            throw new IllegalStateException("Remote session is no longer connected");
        }

        // Call the data download service in a real application.
        return "Download completed";
    }
}
~~~

The `status` command is always callable so the user can inspect the state. The `download` command references the provider named `downloadAvailability`. When the connection changes, the provider reads the updated state from the same `ConnectionState` bean.

The remote client call in this example is simplified. In a real application, update state after the client completes the operation successfully and handle unexpected connection drops separately.

### 4.3. Registering the Provider Bean

~~~java
package com.example.cli.config;

import com.example.cli.session.ConnectionState;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Configuration
public class CommandAvailabilityConfiguration {

    @Bean
    public AvailabilityProvider downloadAvailability(
            ConnectionState connectionState) {

        return () -> connectionState.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
~~~

The method name `downloadAvailability` is also the default bean name. It matches the value of the `availabilityProvider` attribute in `@Command`.

When the user enters `download` before connecting, Spring Shell can return a message like:

~~~text
shell:> download
Command 'download' exists but is not currently available because you are not connected.
~~~

After connecting successfully:

~~~text
shell:> connect

shell:> status
Connected

shell:> download
Download completed
~~~

The important point is that the provider does not perform the download. It only evaluates preconditions before the command is invoked. Business logic remains inside the command method or the service used by the command.

## 5. Attaching an Availability Provider When Registering Commands Programmatically

Spring Shell 4.x also supports programmatic command registration. When using the builder, you can attach a provider with the `availabilityProvider(...)` method.

Example of configuring a provider in the builder:

~~~java
import com.example.cli.session.ConnectionState;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.availability.Availability;

@Configuration
public class ProgrammaticCommandConfiguration {

    @Bean
    public AbstractCommand downloadCommand(ConnectionState connectionState) {
        return Command.builder()
            .name("download")
            .availabilityProvider(() -> connectionState.isConnected()
                    ? Availability.available()
                    : Availability.unavailable("you are not connected"))
            .execute(context -> {
                // Call the data download service in a real application.
            });
    }
}
~~~

Spring registers commands built with the builder via `AbstractCommand` beans in the application context. The programmatic model lets you configure the name, parameters, completion, availability, and execution in one place.

Choose a consistent command registration model for each functional group. For annotation-declared commands, use the `availabilityProvider` attribute. For builder-created commands, attach the provider directly to the builder. You do not need to create two commands with the same name just to represent two states.

## 6. Grouping Multiple Commands Sharing One State

One application state can affect multiple commands. When disconnected, `download`, `upload`, and `list remote files` all cannot execute. Rather than writing disparate conditions, you can create separate providers reading from the same state source.

~~~java
@Configuration
public class RemoteAvailabilityConfiguration {

    @Bean
    AvailabilityProvider downloadAvailability(ConnectionState state) {
        return () -> state.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }

    @Bean
    AvailabilityProvider uploadAvailability(ConnectionState state) {
        return () -> state.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }

    @Bean
    AvailabilityProvider listRemoteFilesAvailability(ConnectionState state) {
        return () -> state.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
~~~

This approach lets each command evolve independently if its conditions diverge. If multiple commands share the exact same condition and reason, extract a shared helper function to avoid duplicating logic.

Example:

~~~java
private Availability remoteConnectionAvailability(ConnectionState state) {
    return state.isConnected()
            ? Availability.available()
            : Availability.unavailable("you are not connected");
}
~~~

Then each provider can call this helper. Keep bean names clear because the `@Command` annotation references providers by name.

## 7. Availability Model in Older Annotation Versions

Spring Shell versions using the older annotation model have a different API from Spring Shell 4.x's `@Command`.

In the `@ShellComponent` and `@ShellMethod` model, a method returning `Availability` can be discovered by Spring Shell via naming convention. For example, if the command method is `download`, the availability check method can be named `downloadAvailability`.

~~~java
import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellMethodAvailability;

@ShellComponent
public class LegacyRemoteCommands {

    private boolean connected;

    @ShellMethod("Connect to the remote server")
    public void connect() {
        connected = true;
    }

    @ShellMethod("Download remote data")
    public void download() {
        // Perform data download
    }

    public Availability downloadAvailability() {
        return connected
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
~~~

If you want to use a different check method name, `@ShellMethodAvailability` can link the command to the availability method:

~~~java
@ShellMethod("Download remote data")
@ShellMethodAvailability("remoteDownloadCheck")
public void download() {
    // Perform data download
}

public Availability remoteDownloadCheck() {
    return connected
            ? Availability.available()
            : Availability.unavailable("you are not connected");
}
~~~

An availability method can also be attached to multiple commands by passing command names into `@ShellMethodAvailability`. The default value `*` in this model represents all commands in the same class.

This is the API of the legacy annotation model. When upgrading, check your Spring Shell version and update imports, annotations, or provider declarations accordingly. Do not mix `@ShellMethodAvailability` from the older model with `availabilityProvider` on Spring Shell 4.x `@Command` in the same example.

## 8. Tracking Session State and Avoiding Design Mistakes

An availability provider is only valuable when it reads from the right state source. Several common bugs stem from storing state with the wrong lifecycle or updating state out of sync with actual operations.

### 8.1. Update State After the Operation Succeeds

For example, the `connect` command should perform the connection first and only then mark connected:

~~~java
public void connect() {
    remoteClient.connect();
    connectionState.markConnected();
}
~~~

If `remoteClient.connect()` throws an exception, the state does not transition to connected. If you update state before calling the client, the provider could allow `download` even when no connection exists.

Similarly, when disconnecting, update state only according to the actual operation result. The application needs a synchronization strategy when the server closes the connection or the network drops unexpectedly.

### 8.2. Do Not Keep One State Variable in Multiple Places

If the command holds one `connected` variable, the service holds another, and the provider reads a third, values can fall out of sync. Choose one state-management component with clear ownership and inject it into commands or providers that need it.

In a single-user CLI application, a singleton bean managing session state may be appropriate. If the application supports multiple concurrent sessions, accounts, or contexts, state must be tied to the right session or user. A shared singleton variable could mix state across sessions.

### 8.3. Keep Providers Fast and Side-Effect Free

Availability may be evaluated multiple times while the shell renders output or prepares to execute a command. Providers should read already-managed state and return quickly.

Avoid heavy or side-effecting work inside a provider, such as:

- Downloading full datasets from the server just to check command readiness.
- Opening a new connection every time the user asks for help.
- Mutating application state during evaluation.
- Performing write or delete operations.
- Waiting on an unbounded network call.

If you need to check external service health, consider using a health state or a controlled cache. The provider only reads existing state. Connecting or recovering a service should be a separate command or process.

### 8.4. Re-Check Conditions in Business Logic

Between the moment the provider returns available and the moment the command starts executing, state can change. For instance, the connection could drop right after availability is evaluated.

Therefore, a provider is neither a resource lock nor a guarantee that the operation will succeed. The service or client still needs to handle connection errors and verify critical invariants at execution time.

~~~mermaid
sequenceDiagram
    participant Shell as Spring Shell
    participant Provider as AvailabilityProvider
    participant State as ConnectionState
    participant Command as Download command
    participant Client as Remote client

    Shell->>Provider: Check availability
    Provider->>State: isConnected()
    State-->>Provider: true
    Provider-->>Shell: available()
    Note over State,Client: Connection may drop after the check
    Shell->>Command: Invoke download
    Command->>Client: download()
    Client-->>Command: Connection error
    Command-->>Shell: Report execution error
~~~

This example demonstrates that an available command does not mean all subsequent actions are guaranteed to succeed. Availability improves user experience and blocks clearly invalid calls; error handling in business logic remains essential.

## 9. Displaying and Checking State from the Shell

Users need to know which commands exist and how to use them. Spring Shell includes built-in help commands:

- `help`: lists known commands and short descriptions.
- `help download`: displays detailed command information, including parameters.
- `download --help` or `download -h`: displays short help if the command configuration supports help options.

When the user invokes an unavailable command, Spring Shell can report that the command exists but cannot currently be called, along with the reason from the availability provider. How unavailable status is rendered in the help listing can vary by Spring Shell generation and help configuration, so verify behavior in your actual application version.

Besides built-in help, applications should provide a status command for multi-step sessions. For example:

~~~text
shell:> status
Connection: disconnected
Selected project: none
Active transaction: none
~~~

The status command can remain always available, even when other business commands are locked. It helps users understand which step to take next.

Keep status output concise and distinguish:

- Session state: connected or disconnected.
- Resource state: whether a project is selected.
- Command state: available or unavailable.
- Outcome state: whether the latest operation succeeded or failed.

Avoid using a generic status string like `ERROR` for everything. Users need to know whether the issue is a nonexistent command, unmet precondition, invalid input, or business failure.

## 10. Distinguishing Availability from ExitStatus

Availability describes preconditions before execution. Exit status describes the outcome of a command invocation, especially useful when the application is invoked from scripts or external processes.

In Spring Shell 4.x, `ExitStatus` is a record containing a code and a description. The API provides standard values such as:

- `ExitStatus.OK`: execution succeeded.
- `ExitStatus.USAGE_ERROR`: command usage or input error.
- `ExitStatus.EXECUTION_ERROR`: error during execution.
- `ExitStatus.AVAILABILITY_ERROR`: error because the command is currently unavailable.

Do not replace an availability provider by manually returning an exit status when checking preconditions. The two mechanisms serve different phases:

| Mechanism | Timing | Purpose |
|---|---|---|
| `Availability` | Before execution | Determines whether the command can be called right now |
| `ExitStatus` | After processing the command | Reports the execution outcome to the shell or calling process |
| Exception | When an error occurs during processing | Represents an error condition and can be mapped to an exit status |

In the programmatic command model, `execute(CommandContext)` returns an `ExitStatus`. For annotated commands, how results are returned and exceptions handled depends on the adapter and configuration of the version in use.

For example, `download` being unavailable because you are not connected is an availability issue. If you are connected but the server rejects the download request, that is an execution error. If the user passes an invalid `--file` option, that is a syntax or input validation issue.

## 11. Testing Availability and State Transitions

Tests should verify both the available and unavailable branches while ensuring the provider reads the updated state after the application changes it.

### 11.1. Testing the Provider Independently

You can verify the provider with a unit test using a simulated connection state:

~~~java
class DownloadAvailabilityTest {

    @Test
    void shouldBeUnavailableWhenDisconnected() {
        ConnectionState state = new ConnectionState();

        AvailabilityProvider provider = () -> state.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected");

        Availability result = provider.get();

        assertThat(result.isAvailable()).isFalse();
    }

    @Test
    void shouldBecomeAvailableAfterConnection() {
        ConnectionState state = new ConnectionState();

        AvailabilityProvider provider = () -> state.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected");

        state.markConnected();

        assertThat(provider.get().isAvailable()).isTrue();
    }
}
~~~

This example uses the Spring Shell 4.x `Availability` and `AvailabilityProvider` APIs. `Availability` is a record in the `org.springframework.shell.core.command.availability` package; `isAvailable()` indicates the current state. JUnit, AssertJ, and Spring imports are omitted to focus on the test logic. When writing real tests, import types from your project's dependency version.

### 11.2. Testing State Transitions

A solid test suite should cover these scenarios:

1. Application startup: disconnected state, `download` unavailable.
2. Successful connection: connected state, `download` available.
3. Failed connection: state remains disconnected, `download` unavailable.
4. Successful disconnection: disconnected state, `download` unavailable.
5. Unexpected connection drop: provider reflects the new state once the session manager updates it.
6. Command starts while available but connection drops before completion: business logic handles the connection error and returns an appropriate failure result.

### 11.3. Spring Shell Integration Testing

Unit tests only verify provider logic. Integration tests need to confirm:

- The provider bean is registered with the exact expected name.
- The command annotation references the right provider.
- Spring Shell discovers the command.
- The command is rejected when the provider returns unavailable.
- The unavailable reason is displayed to the user.
- The command runs once state transitions to available.
- The command still handles errors if state changes during execution.

You can use Spring Boot tests and the shell testing toolkit matching your Spring Shell version. Test both the help command and actual command invocations to confirm users receive helpful feedback.

## 12. Common Implementation Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Provider always returns available | Command runs even when business preconditions are unmet | Read actual state and return unavailable when needed |
| Provider always returns unavailable | Command cannot run even though the application is ready | Check where state is updated and inspect the provider bean |
| Provider name in annotation does not match bean | Command cannot resolve the configured availability provider | Check bean name and the `availabilityProvider` attribute |
| Updating state before connection succeeds | Command unlocks prematurely | Update state only after the connect operation succeeds |
| Command and provider use two state sources | Displayed state and execution state drift out of sync | Share a single state-management component |
| Provider calls a slow network API | Help or shell interactions lag | Read a cached or managed health state |
| Checking only availability and skipping validation | Invalid input data still reaches business logic | Keep validation in commands/services |
| Treating availability as authorization | Users could invoke the service directly outside the shell | Enforce authorization in the business layer |
| Not handling state changes between check and execution | Command can still fail after provider reports available | Re-check conditions in the service/client |
| Mixing APIs across versions | Imports or annotations fail to compile | Match documentation and dependencies to the exact version |

When debugging, observe in sequence:

1. Is the command registered?
2. Was the bean containing the command created successfully?
3. Is the provider attached properly to the command?
4. Which state source is the provider reading?
5. Is that state updated properly after each operation?
6. Is the unavailable reason displayed properly?
7. Once available, do errors still occur in the service or client?

This sequence helps separate command registration bugs, provider configuration bugs, and business logic bugs.

## 13. Hands-On Exercise: Locking and Unlocking the download Command

Create a Spring Shell application with three commands: `connect`, `download`, and `status`.

Requirements:

1. On startup, the connection state is disconnected.
2. `status` can always be invoked and displays the connection state.
3. `download` is configured with an availability provider.
4. Before connecting, invoking `download` must return an unavailable reason.
5. After `connect` succeeds, `download` can be executed.
6. When `disconnect` succeeds, `download` becomes unavailable again.
7. If the download operation encounters a network error, the command must return an appropriate execution error.

Test scenario:

~~~text
shell:> status
Disconnected

shell:> download
Command 'download' exists but is not currently available because you are not connected.

shell:> connect

shell:> status
Connected

shell:> download
Download completed

shell:> disconnect

shell:> download
Command 'download' exists but is not currently available because you are not connected.
~~~

After completing this, add a failed-connection scenario and verify that the state does not transition to connected. Next, simulate the connection dropping right before downloading to confirm that the service still handles the execution error.

## 14. Checklist for Adding Availability to an Application

- [ ] Clearly identify the business preconditions required for each command.
- [ ] Distinguish unregistered commands from registered but unavailable commands.
- [ ] Use `Availability.available()` when preconditions are satisfied.
- [ ] Use `Availability.unavailable(reason)` with a clear reason when preconditions are unmet.
- [ ] Register `AvailabilityProvider` as a Spring bean and reference it by the exact name.
- [ ] Share a single state source between commands and providers.
- [ ] Update state only after the actual operation succeeds.
- [ ] Keep providers fast, side-effect free, and free of slow external service calls.
- [ ] Re-verify business invariants inside the service at execution time.
- [ ] Do not use availability as a replacement for validation or authorization.
- [ ] Distinguish availability from the exit status of a command execution.
- [ ] Test state transitions, unavailable messages, and execution-time errors.
- [ ] Cross-check annotations and API packages against your Spring Shell version.

## 15. Conclusion

Availability allows Spring Shell to accurately reflect whether a command can run given the current application state. A command may be registered yet become available only after the user connects, logs in, selects a resource, or completes a prerequisite step.

In Spring Shell 4.x, you can attach an `AvailabilityProvider` to a command annotation via `availabilityProvider`, or configure it directly when registering a command with the builder. Older annotation versions use `@ShellMethodAvailability` and methods returning `Availability` by naming convention.

Good design starts with a clear single source of state, updates state based on actual operation outcomes, and returns concise unavailable reasons. Availability guides users and blocks inappropriate calls at the shell layer; services must still protect business rules and handle errors that arise during execution.

## References

- [Spring Shell Reference: Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell API: Availability](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/Availability.html)
- [Spring Shell API: AvailabilityProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/AvailabilityProvider.html)
- [Spring Shell API: Command annotation](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell Reference: Help](https://docs.spring.io/spring-shell/reference/commands/builtin/help.html)
- [Spring Shell API: ExitStatus](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html)
- [Spring Shell Reference: Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
