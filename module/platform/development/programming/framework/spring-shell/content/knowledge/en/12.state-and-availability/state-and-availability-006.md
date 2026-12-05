# AvailabilityProvider and the availabilityProvider Attribute in 4.x

In a CLI, a command may be registered yet only executable when the application is in the right state. For example, a user must connect to a server before downloading data, select a workspace before running reports, or log in before viewing account information. Spring Shell provides the command availability mechanism to express these conditions.

In Spring Shell 4.x, this mechanism revolves around two components: `AvailabilityProvider` computes the current status, and `Availability` describes whether the command is available or not. For commands declared with annotations, the `availabilityProvider` attribute of `@Command` points to the bean supplying the status. For programmatically built commands, call `.availabilityProvider(...)` on `Command.Builder`.

## 1. A registered command is not necessarily ready to run

Command registration defines which commands the application supports. Availability describes whether the preconditions for running a command are satisfied at the current moment.

For example, a server management application has two commands:

- `connect`: connects to the server.
- `download`: downloads data from the connected server.

`download` always exists in the application, but before a successful connection, the user cannot execute it yet. In that case Spring Shell can report:

~~~text
shell:> download
Command 'download' exists but is not currently available because you are not connected.
~~~

The user knows the command exists and understands the missing condition. After `connect` succeeds, the state changes and `download` can be invoked.

Availability is useful for runtime state-dependent conditions such as:

- Whether a session is logged in or connected.
- Whether a workspace, project, or deployment environment has been selected.
- Whether background data has been loaded or a prerequisite process has completed.
- Whether an operation is only permitted in a specific application state.

For invalid user input, use arguments, options, and validation. Availability is meant for runtime command readiness conditions.

## 2. Availability and AvailabilityProvider in Spring Shell 4.x

Both types reside in the `org.springframework.shell.core.command.availability` package:

| Type | Role |
|---|---|
| `Availability` | Result indicating whether a command is available; if not, holds the reason |
| `AvailabilityProvider` | Contract supplying an `Availability` result based on current state |

`Availability` provides two factory methods:

~~~java
Availability.available()
Availability.unavailable("you are not connected")
~~~

When the command is ready, return `Availability.available()`. When it is not ready yet, return `Availability.unavailable(reason)` with a concise reason.

`AvailabilityProvider` is a functional interface and can be implemented with a lambda. The provider supplies an `Availability` when invoked. Thus, conditions are evaluated based on current state rather than a fixed value determined at application startup.

If a command does not declare an availability provider, by default the command is considered always available.

## 3. Attaching AvailabilityProvider to annotation-declared commands

For commands using `@Command`, the `availabilityProvider` attribute accepts the bean name of an `AvailabilityProvider`. The bean can be declared with `@Bean` in a Spring configuration class:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Configuration
class AvailabilityConfiguration {

    @Bean
    AvailabilityProvider downloadAvailability(ConnectionState connectionState) {
        return () -> connectionState.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
~~~

The default bean name of the method above is `downloadAvailability`. The command references that exact name:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class RemoteCommands {

    private final ConnectionState connectionState;
    private final RemoteClient remoteClient;

    RemoteCommands(
            ConnectionState connectionState,
            RemoteClient remoteClient) {
        this.connectionState = connectionState;
        this.remoteClient = remoteClient;
    }

    @Command(name = "connect")
    public String connect(String endpoint) {
        remoteClient.connect(endpoint);
        // Only mark success after remoteClient connects successfully.
        connectionState.markConnected();
        return "Connected to " + endpoint;
    }

    @Command(name = "disconnect")
    public String disconnect() {
        remoteClient.disconnect();
        connectionState.markDisconnected();
        return "Disconnected.";
    }

    @Command(
            name = "download",
            description = "Download data from the server",
            availabilityProvider = "downloadAvailability"
    )
    public String download() {
        return "Data downloaded.";
    }
}
~~~

The example uses `remoteClient` as the application's client. Only call `markConnected()` after connecting succeeds; if connecting fails, the state must remain disconnected. When disconnecting, update state after the client completes the operation.

The state holder class can be a shared Spring bean:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.stereotype.Component;

@Component
class ConnectionState {

    private final AtomicBoolean connected = new AtomicBoolean(false);

    boolean isConnected() {
        return connected.get();
    }

    void markConnected() {
        connected.set(true);
    }

    void markDisconnected() {
        connected.set(false);
    }
}
~~~

When the user runs `connect` successfully, the provider reads the new state and returns `Availability.available()`. Prior to that point, the provider returns the reason `you are not connected`.

The important point is that the name in `availabilityProvider = "downloadAvailability"` must match the actual bean name. If you declare an explicit bean name, such as `@Bean("remoteDownloadAvailability")`, the `@Command` attribute must also use `remoteDownloadAvailability`.

## 4. Attaching a provider when building commands programmatically

If the application builds commands using `Command.Builder`, you can pass the provider directly via `.availabilityProvider(...)`. There is no need to reference a bean by string name in this case:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.availability.Availability;

@Configuration
class ProgrammaticCommands {

    @Bean
    Command downloadCommand(ConnectionState connectionState) {
        return Command.builder()
                .name("download")
                .description("Download data from the server")
                .availabilityProvider(() -> connectionState.isConnected()
                        ? Availability.available()
                        : Availability.unavailable("you are not connected"))
                .execute(context ->
                        context.outputWriter().println("Data downloaded."))
                .build();
    }
}
~~~

Here the lambda is passed directly to the builder. Whenever Spring Shell needs to determine the command's status, the provider reads `ConnectionState` and produces the corresponding result.

Choose the registration style suited to the application's command structure:

| Registration style | Availability declaration |
|---|---|
| `@Command` annotation | `availabilityProvider = "beanName"` |
| Programmatic via `Command.Builder` | `.availabilityProvider(provider)` |

Do not create two commands with duplicate names. Pick one registration model for the command and attach availability to that command.

## 5. Availability changes with application state

A provider often checks one or more conditions. For example, the `deploy` command is only allowed to run when connected and a project is selected:

~~~java
AvailabilityProvider deployAvailability(
        ConnectionState connectionState,
        ProjectSelection projectSelection) {

    return () -> {
        if (!connectionState.isConnected()) {
            return Availability.unavailable("you are not connected");
        }
        if (!projectSelection.hasProject()) {
            return Availability.unavailable("no project is selected");
        }
        return Availability.available();
    };
}
~~~

Checking in order ensures the message points to the first condition that needs resolving. Once connected, if no project is selected yet, the next reason will be `no project is selected`.

Some states commonly used to determine availability:

| Condition | Example unavailable reason |
|---|---|
| Not logged in | `you are not logged in` |
| Not connected to server | `you are not connected` |
| No project selected | `no project is selected` |
| Configuration not loaded | `configuration has not been loaded` |
| Task in progress | `another deployment is in progress` |
| Preparation step incomplete | `the workspace is not initialized` |

The provider should read state already managed by the application, such as a session service or project context. Do not perform operations with side effects inside a provider.

## 6. Writing clear unavailability reasons

Spring Shell joins the reason into a message of the form “because ...”. Therefore, the documentation recommends writing the reason so it reads naturally after the word “because”:

- Start with a lowercase letter.
- Do not add a trailing period.
- State the missing condition or blocking state.
- Prefer short phrases and clear guidance.

Good examples:

~~~java
Availability.unavailable("you are not connected")
Availability.unavailable("no project is selected")
Availability.unavailable("the configuration has not been loaded")
~~~

Natural rendered output:

~~~text
Command 'deploy' exists but is not currently available because no project is selected.
~~~

Avoid generic reasons such as `invalid state`, `not ready`, or `error`. Users need to know whether they must connect, select a project, or wait for a task to finish.

Do not pass a full sentence starting with a capital letter and ending with a period to `unavailable(reason)`, because Spring Shell already prepends the message opening.

## 7. How does Availability differ from validation, authorization, and hidden commands?

These mechanisms solve different problems:

| Mechanism | Purpose | Example |
|---|---|---|
| Availability | Can the command run in the current state? | Only download data after connecting |
| Validation | Are the user-entered values valid? | `--limit` must be a number from 1 to 500 |
| Authorization | Does the user have permission to perform the action? | Only administrators may delete accounts |
| Hidden command | Should the command be listed in regular help? | Internal diagnostic commands |

An unavailable command is still a registered command. Availability does not mean deleting or hiding the command from the registry. When a user invokes an unready command, the shell can report that the command exists but is currently unavailable.

Availability also does not replace security permission checks. Providers primarily improve the CLI experience. State can change between check time and execution time, so services or remote systems must still verify permissions and critical preconditions right at the actual operation.

Similarly, validation must still check arguments/options even when the command is available. A command may be ready to run yet receive `--limit=abc`; that is an input error, not an availability error.

## 8. Designing stable and testable providers

A provider may be called multiple times whenever the shell needs to determine command status. Keep the check logic short, fast, and free of side effects:

- Read state from an in-memory session or state service.
- Do not connect or disconnect inside the provider.
- Avoid loading large datasets or making slow network calls on every check.
- Do not mutate application state while computing availability.
- If state depends on a server, maintain connection state or a health snapshot in a dedicated service.

Example to avoid:

~~~java
return () -> remoteClient.connect()
        ? Availability.available()
        : Availability.unavailable("unable to connect");
~~~

This provider opens a connection every time availability is evaluated. Checking state has turned into an operation with side effects that can slow down the shell.

Recommended instead:

~~~java
return () -> connectionState.isConnected()
        ? Availability.available()
        : Availability.unavailable("you are not connected");
~~~

When the command starts running, the service performs the real operation and handles connection errors if the session has expired. The provider simply informs the user of the latest state tracked by the application.

## 9. Testing availability status

Test both the provider and the shell behavior.

### Unit tests for the provider

Test the two basic states:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

class DownloadAvailabilityTests {

    private AvailabilityProvider provider(ConnectionState state) {
        return () -> state.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }

    @Test
    void isUnavailableBeforeConnection() {
        ConnectionState state = new ConnectionState();
        Availability availability = provider(state).get();

        assertThat(availability)
                .isEqualTo(Availability.unavailable("you are not connected"));
    }

    @Test
    void isAvailableAfterConnection() {
        ConnectionState state = new ConnectionState();
        state.markConnected();

        Availability availability = provider(state).get();

        assertThat(availability).isEqualTo(Availability.available());
    }
}
~~~

In integration tests, inject the configured `AvailabilityProvider` bean into the test and invoke `get()` on it. Combine this with `ShellTestClient` tests to verify both provider logic and that the command references the right bean name.

### Integration tests for commands

Use `ShellTestClient` to send the command when disconnected and verify the message:

~~~java
ShellScreen screen = client.sendCommand("download");

ShellAssertions.assertThat(screen)
        .containsText("Command 'download' exists")
        .containsText("not currently available")
        .containsText("you are not connected");
~~~

After running `connect` successfully, send `download` again and verify the command executes. The test suite should cover:

1. The command is unavailable when initial conditions are unmet.
2. The unavailable reason contains the exact missing precondition.
3. The command becomes available after state transitions successfully.
4. The command becomes unavailable again after disconnecting or deselecting a project.
5. The provider does not mutate state during evaluation.

## 10. Differences when migrating from Spring Shell 3.x to 4.x

Spring Shell 4.x simplifies command configuration. For annotation-based commands, availability is declared directly in `@Command`:

~~~java
@Command(name = "download", availabilityProvider = "downloadAvailability")
public void download() {
    // ...
}
~~~

In Spring Shell 3.x, applications used a separate `@CommandAvailability` annotation alongside the provider:

~~~java
@Command(command = "download")
@CommandAvailability(provider = "downloadAvailability")
public void download() {
    // ...
}
~~~

When upgrading to 4.x, move the provider configuration into `@Command`'s `availabilityProvider` attribute and remove the old annotation per the migration guide. For programmatically registered commands, the 4.x builder API uses `.availabilityProvider(...)`; do not copy `CommandRegistration` builder syntax verbatim from the 3.x line.

## 11. Common pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Command always unavailable | Provider always returns `Availability.unavailable(...)` or state is not updated | Check the state-update flow after connection succeeds |
| Command still available while disconnected | Command does not reference the right provider | Check the bean name in `availabilityProvider` |
| Provider bean not found | Bean name is wrong or bean is not in the Spring context | Use the exact bean name and check Spring configuration |
| Reason message reads awkwardly | Reason is a full sentence, capitalized, or ends with a period | Write a natural continuation after the word “because” |
| Provider slows down the shell | Provider makes network calls or performs heavy work | Read state already stored in a state/session service |
| Command runs even though state just changed | State changed after the availability check | Re-verify conditions in the service at execution time |
| Using availability to guard sensitive operations | Availability is treated as an authorization mechanism | Enforce authorization in the service or remote system |
| 3.x code fails to compile on 4.x | Still using `@CommandAvailability` or old APIs | Switch to `@Command(availabilityProvider = ...)` |

## 12. Practice exercise

Build a CLI for managing deployment environments with the following commands:

- `login`: logs in and updates session state.
- `select-project`: selects the active project.
- `deploy`: only available when logged in and a project is selected.
- `logout`: ends the session and clears connection state.

Requirements:

1. Create a state service storing login state and the current project.
2. Declare an `AvailabilityProvider` bean named `deployAvailability`.
3. Attach the provider to the `deploy` command using the `availabilityProvider` attribute.
4. Return reason `you are not logged in` if not logged in.
5. Return reason `no project is selected` if logged in but no project is selected.
6. Only return `Availability.available()` when both conditions hold.
7. Write tests for states before login, after login, after selecting a project, and after logout.

Try running this sequence:

~~~text
deploy
login
deploy
select-project demo
deploy
logout
deploy
~~~

Observe how the reason changes with state and verify that the `deploy` command only runs once preconditions are met.

## References

- [Spring Shell – Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell API – Availability](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/Availability.html)
- [Spring Shell API – AvailabilityProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/AvailabilityProvider.html)
- [Spring Shell API – @Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell API – Command.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.Builder.html)
- [Spring Shell – Migration Guide from 3.x to 4.x](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
