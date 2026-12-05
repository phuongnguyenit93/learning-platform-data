# Testing Availability, Session State, and Post-Error Paths

A command may be registered in Spring Shell yet only be valid when the application is in the right state. For example, a user must connect to a server before downloading data, select an environment before deploying, or authenticate before viewing private records. Testing only the command body is not enough to prove these preconditions are enforced in a real shell session.

Spring Shell provides `Availability` to indicate whether a command can currently run, `@ShellMethodAvailability` to bind that condition to commands, and terminal testing utilities to simulate an interactive session. Combining them lets you verify the full lifecycle: the command is locked before connecting, unlocked after a successful connection, locked again on disconnect, and behaves safely when an operation throws an error.

This article uses Spring Shell 3.4.x with the legacy `@ShellMethod` annotation model. Examples focus on `@ShellTest`, `ShellTestClient`, `InteractiveShellSession`, `Availability`, and `@ExceptionResolver`.

## Distinguishing Availability from Execution Outcomes

Availability is a precondition indicating whether a command is permitted to start at the moment it is checked. It is evaluated before Spring Shell invokes the command body. If the command is unavailable, the shell rejects the invocation and explains why.

For example, before connecting:

```text
shell:> artifact download
Command 'artifact download' exists but is not currently available because you are not connected
```

After a successful connection, the same command runs:

```text
shell:> remote connect staging
Connected to staging

shell:> artifact download
Data downloaded
```

These two concepts must be tested separately:

| Concept | Question | Example |
| --- | --- | --- |
| Availability | Is the command allowed to start right now? | Is there an active connection session? |
| Execution outcome | How did the command run and finish? | Did the download succeed or did the server drop the connection? |

Availability does not guarantee that the operation will succeed. State can change between the moment the shell checks availability and the moment the service performs the work. Commands and services must still enforce business preconditions at execution time and handle exceptions if a connection drops.

## Declaring Conditions with `Availability`

In the 3.4.x legacy model, `Availability` lives in package `org.springframework.shell`. Two factory methods are commonly used:

```java
Availability.available();
Availability.unavailable("you are not connected");
```

When a command method is named `download`, Spring Shell can automatically discover a zero-argument `downloadAvailability()` method returning `Availability`. You can also name the method explicitly using `@ShellMethodAvailability`:

```java
import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellMethodAvailability;

@ShellComponent
public class RemoteCommands {

    private final RemoteSession remoteSession;

    public RemoteCommands(RemoteSession remoteSession) {
        this.remoteSession = remoteSession;
    }

    @ShellMethod(key = "remote connect", value = "Connect to the server")
    public String connect(String endpoint) {
        remoteSession.connect(endpoint);
        return "Connected to " + endpoint;
    }

    @ShellMethod(key = "remote disconnect", value = "Disconnect from the server")
    public String disconnect() {
        remoteSession.disconnect();
        return "Disconnected";
    }

    @ShellMethod(key = "artifact download", value = "Download data from the server")
    @ShellMethodAvailability("downloadAvailability")
    public String download() {
        remoteSession.download();
        return "Data downloaded";
    }

    public Availability downloadAvailability() {
        return remoteSession.downloadAvailability();
    }
}
```

The name passed to `@ShellMethodAvailability` must match the availability check method name. An availability method takes no parameters and returns `Availability`. If you do not need a custom name, you can rely on the `downloadAvailability()` naming convention without adding the annotation.

The reason passed to `Availability.unavailable(...)` should be a short lowercase clause without a trailing period, because Spring Shell appends it after the word "because". Write text explaining the condition to satisfy, such as `you are not connected` or `the active profile is read-only`.

Spring Shell 3.4.x also provides a newer command annotation model. In that model, you can place `@CommandAvailability(provider = "downloadAvailability")` on a command and register an `AvailabilityProvider` bean with that name. That is the provider wiring mechanism for the `@Command` model; do not mix it with the legacy `@ShellMethodAvailability` annotation on the same command declaration.

### One Condition for Multiple Commands

When several commands depend on the same state, place `@ShellMethodAvailability` on the availability method and list the commands it governs:

```java
@ShellMethodAvailability({"artifact download", "artifact list", "artifact delete"})
public Availability remoteCommandsAvailability() {
    return remoteSession.isConnected()
            ? Availability.available()
            : Availability.unavailable("you are not connected");
}
```

In practice, the values must match the command names or aliases recognized by Spring Shell in your application. Whenever you rename a `key` or alias, update this list and re-test all three commands.

## Availability Does Not Replace Service-Level Checks

Availability primarily helps the shell UI give early feedback explaining why a command cannot run yet. It is not a security boundary. A command could be invoked while state is changing, or a service could be called from another entry point outside the shell.

Therefore, business services must still verify state and permissions right before executing an operation:

```java
public void download() {
    if (!sessionState.isConnected()) {
        throw new RemoteUnavailableException("connection session is no longer valid");
    }

    remoteGateway.download(sessionState.endpoint());
}
```

Availability checks should read in-memory state or a fast state store. Never make network calls to ping a server every time the shell evaluates availability, because availability may be queried frequently—including when the user runs `help` or lists commands.

## Modeling Session State

A single boolean may suffice for a tiny example, but a real session typically tracks an endpoint, connection timestamp, user identity, and error state. Place session state inside a dedicated service shared by both commands and availability methods.

```java
import org.springframework.shell.Availability;
import org.springframework.stereotype.Service;

@Service
public class RemoteSession {

    private final RemoteGateway gateway;

    private String endpoint;
    private boolean connected;

    public RemoteSession(RemoteGateway gateway) {
        this.gateway = gateway;
    }

    public synchronized void connect(String endpoint) {
        try {
            gateway.connect(endpoint);
            this.endpoint = endpoint;
            this.connected = true;
        }
        catch (RemoteUnavailableException exception) {
            clear();
            throw exception;
        }
    }

    public synchronized void disconnect() {
        try {
            if (connected) {
                gateway.disconnect(endpoint);
            }
        }
        finally {
            clear();
        }
    }

    public synchronized void download() {
        if (!connected) {
            throw new RemoteUnavailableException("connection session is no longer valid");
        }

        try {
            gateway.download(endpoint);
        }
        catch (RemoteUnavailableException exception) {
            clear();
            throw exception;
        }
    }

    public synchronized Availability downloadAvailability() {
        return connected
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }

    public synchronized boolean isConnected() {
        return connected;
    }

    public synchronized String endpoint() {
        return endpoint;
    }

    private void clear() {
        connected = false;
        endpoint = null;
    }
}
```

Critically, `connected = true` is set only after `gateway.connect(...)` succeeds. If a connection attempt starts and the handshake fails, the session must never transition to connected. When a connection drops during a download, the service clears state before rethrowing the exception so subsequent calls do not rely on a broken session.

`synchronized` in this example keeps state reads and updates consistent within a single process. If an application serves multiple terminal sessions or concurrent users, do not share a single `connected`/`endpoint` singleton pair across everyone. Key session state by session ID or principal, and pass the session identifier into the service on each command execution.

### States Worth Distinguishing

In more complex applications, an enum avoids the ambiguity of a lone boolean:

| State | Meaning | Download Command Availability |
| --- | --- | --- |
| `DISCONNECTED` | No active session | Unavailable |
| `CONNECTING` | Connection handshake in progress | Unavailable |
| `CONNECTED` | Connection verified | Available |
| `DISCONNECTING` | Session closing | Unavailable |
| `EXPIRED` | Session timed out | Unavailable |
| `FAILED` | Last operation failed and requires recovery | Depends on policy, typically unavailable |

You do not need all of these states for a small CLI. Only introduce states when they represent distinct execution branches in the application.

## Testing Failure and State Recovery Paths

There are at least three distinct failure paths to test:

| Path | Does Command Body Run? | Expected Session State |
| --- | --- | --- |
| Availability rejects | Command body does not run | Preserves current state |
| Connection fails | `connect` ran but did not finish | Remains disconnected |
| Connection drops mid-operation | Command entered business logic | Clears broken session and locks session-dependent commands |

Business errors do not always invalidate a session. For instance, a server returning "permission denied" may indicate the connection itself is still healthy; do not wipe the session on every exception indiscriminately. Only transition back to `DISCONNECTED` when the failure proves the session or transport channel is no longer valid.

### Handling Typed Exceptions Clearly

Create a dedicated exception for connection failures:

```java
public class RemoteUnavailableException extends RuntimeException {

    public RemoteUnavailableException(String message) {
        super(message);
    }
}
```

Inside a `@ShellComponent`, use `@ExceptionResolver` to turn exceptions into clear user messages:

```java
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.annotation.ExceptionResolver;

@ExceptionResolver
public CommandHandlingResult handleRemoteUnavailable(
        RemoteUnavailableException exception) {
    return CommandHandlingResult.of(
            "Unable to perform remote operation: "
                    + exception.getMessage() + "\n",
            5);
}
```

`@ExceptionResolver` in the annotation model handles exceptions thrown by command methods in the `@ShellComponent`. Returning `CommandHandlingResult` lets you control both the message and the exit code. Exit codes matter in non-interactive runs; in the REPL, the primary concerns to verify are the displayed message and post-error state.

Spring Shell also includes a `stacktrace` command to inspect details of the latest exception when troubleshooting. Standard messages should stay concise; reserve stack traces for development or explicit operator inspection.

## Testing with `@ShellTest` and `ShellTestClient`

Spring Shell 3.4.x provides two test support modules:

| Module | Role |
| --- | --- |
| `spring-shell-test` | Client, session, and assertion APIs for the shell |
| `spring-shell-test-autoconfigure` | Annotations and auto-configuration for Spring Shell tests |

With Maven, add the test dependencies matching your application's Spring Shell version:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-test-autoconfigure</artifactId>
    <scope>test</scope>
</dependency>
```

`@ShellTest` constructs a test context for commands. `ShellTestClient` creates interactive or non-interactive sessions, simulates input, and lets you inspect terminal content via `ShellScreen`. `ShellAssertions` provides screen content assertions.

### Testing Availability Transitions Within One Session

The key to testing session state is reusing the same `InteractiveShellSession` across consecutive commands. Do not spin up a new shell after every command when your goal is verifying that state persists across the session.

```java
import static java.util.concurrent.TimeUnit.SECONDS;
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.ShellTestClient.InteractiveShellSession;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class RemoteAvailabilityTests {

    @Autowired
    ShellTestClient client;

    @Autowired
    RemoteSession remoteSession;

    @Autowired
    DemoRemoteGateway gateway;

    @Test
    void downloadAvailabilityFollowsSessionState() {
        InteractiveShellSession shell = client.interactive().run();

        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(shell.screen()).containsText("shell"));

        send(shell, "artifact download");
        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(shell.screen())
                        .containsText("not currently available because you are not connected"));
        assertThat(gateway.downloadCalls()).isZero();

        send(shell, "remote connect local");
        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(shell.screen()).containsText("Connected to local"));
        assertThat(remoteSession.isConnected()).isTrue();

        send(shell, "artifact download");
        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(shell.screen()).containsText("Data downloaded"));
        assertThat(gateway.downloadCalls()).isEqualTo(1);

        send(shell, "remote disconnect");
        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(shell.screen()).containsText("Disconnected"));
        assertThat(remoteSession.isConnected()).isFalse();

        send(shell, "artifact download");
        await().atMost(2, SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(shell.screen())
                        .containsText("not currently available because you are not connected"));
        assertThat(gateway.downloadCalls()).isEqualTo(1);
    }

    private static void send(InteractiveShellSession shell, String command) {
        shell.write(shell.writeSequence()
                .text(command)
                .carriageReturn()
                .build());
    }
}
```

This test verifies both output and side effects. Before connecting, the command is rejected and `downloadCalls()` stays at 0. After connecting, the command runs and the counter increments. After disconnecting, the command locks again and the service receives no extra calls.

`@DirtiesContext(AFTER_EACH_TEST_METHOD)` recreates the Spring context after each test method. This prevents singleton state in one test from leaking into another. In larger suites, you can use explicit fixtures or state-reset beans, yet never skip isolating session state.

### Testing Failed Connections

Suppose `DemoRemoteGateway` rejects an endpoint named `offline` by throwing `RemoteUnavailableException`:

```java
@Test
void failedConnectKeepsDownloadUnavailable() {
    InteractiveShellSession shell = client.interactive().run();

    send(shell, "remote connect offline");
    await().atMost(2, SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(shell.screen())
                    .containsText("Unable to perform remote operation"));

    assertThat(remoteSession.isConnected()).isFalse();

    send(shell, "artifact download");
    await().atMost(2, SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(shell.screen())
                    .containsText("not currently available because you are not connected"));
    assertThat(gateway.downloadCalls()).isZero();
}
```

This test proves that a failure during connect does not accidentally transition state to connected. After the error, session-dependent commands remain unavailable.

### Testing Dropped Connections Mid-Command

Suppose the `flaky` endpoint allows connecting, yet the subsequent download throws `RemoteUnavailableException`:

```java
@Test
void lostConnectionClearsSessionAndLocksNextDownload() {
    InteractiveShellSession shell = client.interactive().run();

    send(shell, "remote connect flaky");
    await().atMost(2, SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(shell.screen()).containsText("Connected to flaky"));

    send(shell, "artifact download");
    await().atMost(2, SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(shell.screen())
                    .containsText("Unable to perform remote operation"));

    assertThat(remoteSession.isConnected()).isFalse();

    send(shell, "artifact download");
    await().atMost(2, SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(shell.screen())
                    .containsText("not currently available because you are not connected"));
}
```

This test exercises both layers: the first download is allowed to start because the session is connected, yet the network error causes the service to clear state; the second invocation is blocked by availability before entering business logic.

## Creating a Fake Gateway to Control Failure Paths in Tests

You do not need a live server to test failure paths. A fake gateway can produce deterministic outcomes per endpoint:

```java
public interface RemoteGateway {

    void connect(String endpoint);

    void download(String endpoint);

    void disconnect(String endpoint);
}
```

```java
import java.util.concurrent.atomic.AtomicInteger;

public class DemoRemoteGateway implements RemoteGateway {

    private final AtomicInteger downloadCalls = new AtomicInteger();

    @Override
    public void connect(String endpoint) {
        if ("offline".equals(endpoint)) {
            throw new RemoteUnavailableException("server did not respond");
        }
    }

    @Override
    public void download(String endpoint) {
        downloadCalls.incrementAndGet();
        if ("flaky".equals(endpoint)) {
            throw new RemoteUnavailableException("server closed the connection");
        }
    }

    @Override
    public void disconnect(String endpoint) {
        // Fake gateway has no external resources to close.
    }

    public int downloadCalls() {
        return downloadCalls.get();
    }
}
```

`RemoteGateway` is the application interface with three operations: `connect`, `download`, and `disconnect`. In production, an adapter might call an HTTP client, SSH, or a remote system SDK. In tests, the fake simulates errors per endpoint so tests remain independent of networks or live server state.

Register the fake in the test context using a nested `@TestConfiguration` inside the test class:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
static class GatewayTestConfiguration {

    @Bean
    @Primary
    DemoRemoteGateway demoRemoteGateway() {
        return new DemoRemoteGateway();
    }
}
```

Placing this configuration inside the test class ensures the fake is only registered in that test context. If the application already has a production `RemoteGateway` implementation, `@Primary` selects the fake for tests simulating errors.

## Checking Unavailable Commands in `help`

Spring Shell can surface availability information inside the `help` listing. This helps users see that a command exists even when it cannot run yet. Tests can verify:

- The command still appears in the listing when unavailable.
- The screen or template distinguishes available commands from unavailable ones.
- The displayed reason matches the current condition.
- After connecting, the availability indicator updates on the next `help` invocation.

Avoid coupling tests to exact whitespace or alignment in `help` output. Assert on the command name, description, and required unavailability marker. Help templates can be customized and formatting may change across versions.

## How Non-Interactive and Interactive Testing Differ

`ShellTestClient` supports two session modes:

| Mode | How to Create | Best Suited For |
| --- | --- | --- |
| Interactive | `client.interactive().run()` | State persisting across multiple commands in one REPL, prompts, and post-error continuation |
| Non-interactive | `client.nonInteractive("help").run()` | Single-shot command execution, output, and batch execution paths |

For non-interactive sessions, `nonInteractive(...)` is the current API name starting in Spring Shell 3.4.2; the older `nonInterative(...)` method is deprecated. Use the new name in tests.

Do not use non-interactive tests to prove state persists across multiple commands in a single REPL, because that runner is designed to execute one command and exit. Conversely, interactive tests do not replace packaged process tests when JVM exit codes must be verified.

## Testing Exception Paths Separately from Availability

Separate these scenarios into distinct tests:

| Scenario | What to Verify |
| --- | --- |
| Unavailable command | Command body does not execute; reason is displayed |
| Successful connect | State transitions to connected and dependent commands unlock |
| Failed connect | State stays disconnected; dependent commands remain locked |
| Successful download | Service is invoked and success output is displayed |
| Download loses connection | Resolver handles exception; session state is cleared |
| Business error without losing connection | State remains connected when the error is unrelated to session health |
| Successful disconnect | State is cleared and dependent commands lock again |
| Parser/option error | Command method does not run; parser error is shown via shell mechanisms |
| Unknown command | Shell reports unregistered command |

Availability and exception resolvers are two separate paths. An unavailable command is rejected before invoking the method, so `@ExceptionResolver` inside the component does not handle that case. Resolvers only handle exceptions thrown after an invoked command begins executing.

## Isolating Session State in Tests

A `@Service` or `@Component` bean is a singleton by default in the Spring application context. If it holds `connected = true`, that state is visible to every command sharing that bean in the same process.

This works fine for a single-user CLI. However, if an application hosts multiple terminal sessions or serves concurrent users, singleton state is not isolated per session. In that case:

- Key state by session ID or principal.
- Move state into a session manager instead of holding a global boolean.
- Enforce permissions in the service on every operation.
- Never treat `@DirtiesContext` as a runtime mechanism; it exists solely for test context isolation.
- Test two independent sessions to confirm one user disconnecting does not drop another user's session.

In simple tests, `@DirtiesContext(AFTER_EACH_TEST_METHOD)` resets singletons between tests. When running tests in parallel, ensure they do not share mutable state or configure test execution to avoid race conditions.

## Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only the command method directly | Never verifies whether availability actually blocks execution | Invoke commands via `ShellTestClient` |
| Creating a new shell after every command | Fails to test state persistence within one REPL | Reuse one `InteractiveShellSession` across the sequence |
| Marking connected before handshake finishes | Connection fails yet dependent commands unlock anyway | Update state only after gateway call succeeds |
| Failing to clear state on lost connection | Subsequent commands still appear available | Clear session whenever an error proves the channel is broken |
| Clearing session on every exception | Routine business errors log the user out | Classify exceptions by root cause |
| Making network calls in availability provider | `help` and command checks become sluggish | Read cached state and let services handle live errors |
| Using availability for access control | Easily bypassed if services are invoked elsewhere | Enforce authorization and state checks inside services |
| Sharing singleton state across multiple users | One user's session affects others | Key state by session/principal |
| Depending on live servers in tests | Flaky, hard-to-reproduce test runs | Use fake gateways or deterministic mocks |
| Asserting raw full-terminal output | Tests break easily on prompt, color, and format changes | Assert on meaningful text substrings |
| Checking only the message after an error | Fails to verify whether state recovered properly | Assert on both service state and the next command invocation |
| Using interactive tests to verify process exit codes | Never exercises the actual JVM exit status | Add end-to-end tests running non-interactive processes |

## Workflow for Testing Availability and Post-Error Paths

1. Identify session states and every command depending on them.
2. Place state inside a service that can be inspected and updated consistently.
3. Declare `Availability` and attach it to commands with `@ShellMethodAvailability`.
4. Keep state guards inside the service to protect operations if state shifts after the availability check.
5. Classify which exceptions invalidate the session versus pure business errors.
6. Use `@ExceptionResolver` to render clear error messages for classified exceptions.
7. Write interactive tests executing multiple consecutive commands within one session.
8. Verify output, service state, and side effects before and after each step.
9. Use a fake gateway to deterministically reproduce failed connects and mid-operation disconnects.
10. Isolate contexts between tests and add non-interactive tests for batch/exit-code verification.

When you thoroughly test availability, session state, and post-error recovery together, your tests prove that commands lock at the right times, unlock at the right times, and fall back safely when connections fail. Combining terminal output assertions with state and side-effect assertions catches defects that output-only checks miss.

## References

- [Command Availability – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/commands/availability.html)
- [Basics – Spring Shell Testing 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/testing/basics.html)
- [ShellTestClient API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/test/ShellTestClient.html)
- [ShellMethodAvailability API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/standard/ShellMethodAvailability.html)
- [@ExceptionResolver – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/commands/exceptionhandling/annotation.html)
- [Exception Resolving – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/commands/exceptionhandling/resolving.html)
- [Stacktrace – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/commands/builtin/stacktrace.html)
