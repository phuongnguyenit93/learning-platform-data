# Connection, Login, Environment Selection, and Resource Selection States

A CLI application often has commands that are only valid after the user completes certain prior steps. For example, the user must connect to a server, log in, select an environment, and select a resource before running a deployment command. If a command is invoked too early, the application should explain the missing state so the user knows what to do next.

Spring Shell provides the **command availability** mechanism to express these conditions. Each command can be bound to an availability provider (`AvailabilityProvider`). The provider returns `Availability.available()` when the command is allowed to run, or `Availability.unavailable(reason)` when preconditions are not yet met. Spring Shell can reject invocations of unavailable commands and include the reason in its message.

In this lesson, connection, login, environment, and resource states are stored in an application state component. Commands update state after their corresponding operations succeed; availability providers read that state to determine which commands can run.

## Distinguishing application state from command availability

Application state describes what situation the system is currently in. Availability is the result of evaluating whether a specific command can run in that situation.

For example, `connected = true` only states that the CLI is connected to the server. It does not mean the user has logged in or selected an environment. The `deploy` command might require all four conditions simultaneously:

1. Connected to the server.
2. Logged in successfully.
3. Target environment selected.
4. Target resource to deploy selected.

Another command might require only a connection. Therefore, availability must be computed according to each command's requirements based on current state.

| State | Meaning | Commands that may depend on it |
|---|---|---|
| Connected (`connected`) | The CLI session has established a connection to the remote service | `login`, `server-status`, `environment-list` |
| Authenticated (`authenticated`) | Credentials have been accepted | `environment-use`, `resource-list`, `deploy` |
| Selected environment (`environment`) | Working environment is defined, e.g. `staging` or `production` | `resource-use`, `deploy`, `environment-info` |
| Selected resource (`resource`) | Target resource in the current environment is defined | `resource-info`, `deploy`, `resource-delete` |

State should be updated based on actual operation outcomes. Do not set `connected = true` before the connection succeeds or mark logged in before the service verifies credentials.

## State flow in operational order

A workflow can be organized as follows:

```mermaid
flowchart TD
    A[CLI startup] --> B[Disconnected]
    B -->|connect succeeds| C[Connected]
    C -->|login succeeds| D[Logged in]
    D -->|environment-use| E[Environment selected]
    E -->|resource-use| F[Resource selected]
    F -->|deploy| G[Execute deployment]
    G --> F
    D -->|logout| C
    E -->|switch environment| E
    F -->|switch environment| E
    C -->|disconnect| B
```

Each step unlocks commands appropriate to the new state. On logout or disconnect, dependent selections must be cleared. When switching environments, a resource selected in the previous environment must be cleared because it may not exist in the new environment.

## Availability and the Availability data class

In Spring Shell 4.x, the two primary types reside in the `org.springframework.shell.core.command.availability` package:

- `Availability`: record describing whether a command is available and holding the reason when unavailable.
- `AvailabilityProvider`: functional interface extending `Supplier<Availability>`, used to supply status when the shell checks a command.

Two commonly used factory methods:

```java
Availability.available();
Availability.unavailable("you are not connected");
```

`Availability.available()` indicates that the command can run. `Availability.unavailable(reason)` creates an unavailable status with a reason. In 4.x, you can check status via `isAvailable()` and read the reason via `reason()`.

The reason should be a short phrase, lowercase, and without a trailing period, because Spring Shell inserts it into a message like “Command ... is not currently available because ...”. For example:

- `you are not connected`
- `you are not logged in`
- `you have not selected an environment`
- `you have not selected a resource`

Do not return `unavailable` without a reason. Users need to know which condition is blocking the command.

## Managing state in a single service

Do not let each command hold its own copy of boolean flags. Centralize shared state in one bean so commands and availability providers read and update a single source of truth.

The following example models the state of a CLI session:

```java
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.stereotype.Component;

@Component
public class CliSessionState {

    private boolean connected;
    private boolean authenticated;
    private String environment;
    private String resource;

    public synchronized void markConnected() {
        connected = true;
    }

    public synchronized void markAuthenticated() {
        authenticated = true;
    }

    public synchronized void selectEnvironment(String name) {
        environment = name;
        resource = null;
    }

    public synchronized void selectResource(String name) {
        resource = name;
    }

    public synchronized void logout() {
        authenticated = false;
        environment = null;
        resource = null;
    }

    public synchronized void disconnect() {
        connected = false;
        authenticated = false;
        environment = null;
        resource = null;
    }

    public synchronized String selectedEnvironment() {
        return environment;
    }

    public synchronized String selectedResource() {
        return resource;
    }

    public synchronized Availability loginAvailability() {
        return connected
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }

    public synchronized Availability environmentAvailability() {
        if (!connected) {
            return Availability.unavailable("you are not connected");
        }
        if (!authenticated) {
            return Availability.unavailable("you are not logged in");
        }
        return Availability.available();
    }

    public synchronized Availability resourceAvailability() {
        Availability environmentStatus = environmentAvailability();
        if (!environmentStatus.isAvailable()) {
            return environmentStatus;
        }
        if (environment == null) {
            return Availability.unavailable("you have not selected an environment");
        }
        return Availability.available();
    }

    public synchronized Availability deployAvailability() {
        Availability resourceStatus = resourceAvailability();
        if (!resourceStatus.isAvailable()) {
            return resourceStatus;
        }
        if (resource == null) {
            return Availability.unavailable("you have not selected a resource");
        }
        return Availability.available();
    }
}
```

The `markConnected()` and `markAuthenticated()` methods should only be called after the remote service confirms the operation succeeded. In a real application, you can replace the booleans with session objects, principals, connection handles, or richer state types.

`selectEnvironment()` clears the previous resource selection because that resource belonged to the prior environment. `logout()` and `disconnect()` clear dependent selections. Cleaning up state avoids situations where a deployment command uses a resource selected from an old login session or old environment.

Methods are synchronized in the example so state reads and writes cannot interleave arbitrarily. If the application supports multiple sessions or concurrent processing, store state per user session rather than using one singleton shared across all users.

## Attaching availability providers to commands in Spring Shell 4.x

In the 4.x annotation model, the `availabilityProvider` attribute of `@Command` takes the bean name of an `AvailabilityProvider`. Spring Shell invokes the provider to determine whether the command can be executed.

First, declare the provider beans. Each provider references an evaluation method in `CliSessionState`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

@Configuration
class CommandAvailabilityConfiguration {

    @Bean("loginAvailability")
    AvailabilityProvider loginAvailability(CliSessionState state) {
        return state::loginAvailability;
    }

    @Bean("environmentAvailability")
    AvailabilityProvider environmentAvailability(CliSessionState state) {
        return state::environmentAvailability;
    }

    @Bean("resourceAvailability")
    AvailabilityProvider resourceAvailability(CliSessionState state) {
        return state::resourceAvailability;
    }

    @Bean("deployAvailability")
    AvailabilityProvider deployAvailability(CliSessionState state) {
        return state::deployAvailability;
    }
}
```

Next, attach the matching provider name to each command:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class EnvironmentCommands {

    private final CliSessionState state;
    private final RemoteSessionService remoteSession;
    private final DeploymentService deploymentService;

    EnvironmentCommands(
            CliSessionState state,
            RemoteSessionService remoteSession,
            DeploymentService deploymentService) {
        this.state = state;
        this.remoteSession = remoteSession;
        this.deploymentService = deploymentService;
    }

    @Command(name = "connect", description = "Connect to the server")
    public void connect() {
        remoteSession.connect();
        state.markConnected();
    }

    @Command(name = "login", availabilityProvider = "loginAvailability")
    public void login() {
        remoteSession.login();
        state.markAuthenticated();
    }

    @Command(name = "environment-use",
            availabilityProvider = "environmentAvailability")
    public void useEnvironment(@Argument(index = 0) String name) {
        remoteSession.verifyEnvironment(name);
        state.selectEnvironment(name);
    }

    @Command(name = "resource-use",
            availabilityProvider = "resourceAvailability")
    public void useResource(@Argument(index = 0) String name) {
        remoteSession.verifyResource(state.selectedEnvironment(), name);
        state.selectResource(name);
    }

    @Command(name = "deploy", availabilityProvider = "deployAvailability")
    public void deploy() {
        deploymentService.deploy(
                state.selectedEnvironment(),
                state.selectedResource());
    }
}
```

`RemoteSessionService` and `DeploymentService` are business services defined by the application. The `connect`, `login`, `environment-use`, and `resource-use` commands update state after their corresponding operations succeed. `deploy` is only called when the provider confirms all preconditions are met.

When not connected, a user invoking `login` receives a message similar to:

```text
shell:>login
Command 'login' exists but is not currently available because you are not connected.
```

After connecting and logging in, but before selecting an environment, `resource-use` will report why it is unavailable. Before selecting a resource, `deploy` will report that a resource must be selected first.

## Using availability with programmatic command registration in 4.x

If a command is built programmatically instead of via annotations, you can pass the provider directly to `Command.Builder.availabilityProvider(...)`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Bean
Command deployCommand(
        CliSessionState state,
        DeploymentService deploymentService) {

    return Command.builder()
            .name("deploy")
            .description("Deploy the selected resource")
            .availabilityProvider(state::deployAvailability)
            .execute(context -> {
                deploymentService.deploy(
                        state.selectedEnvironment(),
                        state.selectedResource());
            });
}
```

`state::deployAvailability` is a method reference compatible with `AvailabilityProvider`, since the method returns an `Availability`. This approach is useful when commands must be created purely in Java or configured conditionally by feature.

## Differences between Spring Shell 3.x and 4.x

The availability concept is the same across versions, but packages and how providers are attached changed:

| Model | Spring Shell 3.4.x | Spring Shell 4.x |
|---|---|---|
| Status type | `org.springframework.shell.Availability` | `org.springframework.shell.core.command.availability.Availability` |
| Provider | `org.springframework.shell.AvailabilityProvider` | `org.springframework.shell.core.command.availability.AvailabilityProvider` |
| New annotation model | `@Command` with `@CommandAvailability(provider = "...")` | `@Command(availabilityProvider = "...")` |
| Programmatic registration | `CommandRegistration.Builder.availability(Supplier<Availability>)` | `Command.Builder.availabilityProvider(AvailabilityProvider)` |
| Legacy annotation | `@ShellMethodAvailability` and `...Availability()` method | Legacy annotations have been removed |

Example of the new annotation model in Spring Shell 3.4.x:

```java
import org.springframework.shell.Availability;
import org.springframework.shell.AvailabilityProvider;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.CommandAvailability;
import org.springframework.context.annotation.Bean;
import org.springframework.stereotype.Component;

@Component
class DownloadCommands {

    private boolean connected;

    @Command(command = "connect")
    public void connect() {
        // Set true after the remote connection succeeds.
        connected = true;
    }

    @Command(command = "download")
    @CommandAvailability(provider = "downloadAvailability")
    public void download() {
        // Perform data download.
    }

    @Bean
    AvailabilityProvider downloadAvailability() {
        return () -> connected
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
```

In the 3.x legacy model, Spring Shell can locate an availability method by naming convention. For a command named `download`, a zero-argument `downloadAvailability()` method returning `Availability` is recognized. You can use `@ShellMethodAvailability` to specify a method explicitly or bind one provider to multiple commands. When upgrading to 4.x, migrate to `@Command(availabilityProvider = "...")`; do not continue using legacy annotations.

## Availability differs from authorization and command registration

Availability answers the question: **is the command suitable to run in the current state?** It does not answer whether the user has permission to perform the business action.

| Mechanism | Question | Example |
|---|---|---|
| Availability | Have current state preconditions been met to run? | Connected, logged in, and resource selected? |
| Authorization | Does the user have permission to perform this action? | Does the account have permission to deploy to production? |
| Registration | Does the command exist in the shell? | Is the deploy feature configured and registered? |

A command may be available while the user still lacks permission to deploy to the production environment. Enforce authorization in the service or security layer on every action execution. Do not use availability as a security boundary, because state can change after the check or the command can be invoked through another path.

Availability also differs from removing a command from the registry. When a command is unavailable, the command still exists and Spring Shell can explain why. When a command is unregistered or removed, the shell has no command to resolve.

## Designing reliable providers

An availability provider should read application-managed state and return a fast, consistent result. Several helpful principles:

1. **Do not perform state-mutating operations inside the provider.** The provider only evaluates conditions; commands perform connecting, logging in, or selecting resources.
2. **Avoid slow network calls on every check.** Persist connection/session state after operations succeed and update it when sessions expire or connections drop. When remote status must be verified, use an explicit refresh mechanism.
3. **Check conditions in dependency order.** If disconnected, report connection first; only then check login, environment, and resource.
4. **Clear dependent state when root state changes.** Disconnect must clear login, environment, and resource; switching environments must clear the old resource.
5. **Use actionable messages.** The reason should clearly state the next step, e.g., `please select an environment first`.
6. **Re-check critical preconditions at execution time.** Especially for operations that mutate data, the service must verify the environment and permissions right before calling the target system.

If connection state can change outside the CLI, such as token expiration or the server closing the connection, there must be a way to update `CliSessionState` when that event is detected. Otherwise, the provider may return results based on stale state.

## Testing the state sequence

Test every state transition and dependent command, not just a single return value from a provider:

| Session state | Command | Expected result |
|---|---|---|
| Disconnected | `login` | Unavailable: not connected |
| Connected, not logged in | `environment-use` | Unavailable: not logged in |
| Logged in, no environment selected | `resource-use` | Unavailable: no environment selected |
| Environment selected, no resource selected | `deploy` | Unavailable: no resource selected |
| Both environment and resource selected | `deploy` | Available; service is invoked |
| Switched environment after selecting a resource | `deploy` | Unavailable until a resource is selected again |
| Logout | `deploy` | Unavailable; environment and resource have been cleared |
| Disconnect | `login`, `deploy` | Unavailable because not connected |

Test groups to include:

1. Unit tests for `CliSessionState` across every combination of connected/authenticated/environment/resource.
2. Unit tests for each provider, verifying the returned reason matches the first unmet condition.
3. Integration tests for commands: an unavailable command does not invoke the business target.
4. Integration tests for the flow connect → login → select environment → select resource → deploy.
5. Tests that logout/disconnect and switching environments clear dependent state.
6. Independent authorization tests: an available command invoked by a user without sufficient permissions is still rejected by the service/security layer.
7. Tests for connection loss or session expiration occurring while the shell is running.

In integration tests, assert both the message shown to the user and the invocation count on the service. This catches bugs where a provider returns the right status yet the shell mistakenly invokes the target anyway.

## Common pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Command always unavailable | Provider reads a state variable that is never updated | Update state after connect/login succeeds and verify the right state bean |
| Command stays available after disconnect | Login, environment, or resource state was not cleared | Clear all dependent state inside the disconnect operation |
| Selected a new environment but deploy uses old resource | Resource was not reset when switching environments | Clear resource in `selectEnvironment()` and require re-selection |
| Unclear error reason | Provider returns a generic or empty reason | Return a short phrase describing the missing condition |
| Provider bean not found | Name in `availabilityProvider` does not match bean name | Use an explicit bean name via `@Bean("...")` and match it exactly |
| `Availability` fails to compile after upgrade | Using 3.x package in a 4.x project | Switch to `org.springframework.shell.core.command.availability` |
| Using `@CommandAvailability` in 4.x | Keeping the separate 3.x model annotation | Move the provider into the `availabilityProvider` attribute of `@Command` |
| User lacks permission yet command is available | Confusing availability with authorization | Check permissions in the service/security layer at execution time |

## Implementation workflow

When adding a state-dependent command, follow this order:

1. List the preconditions before running the command, such as connection, login, environment, and resource.
2. Identify which state is stored and which component is responsible for updating it.
3. Identify state transitions that invalidate previous selections, such as logout, disconnect, or switching environments.
4. Write an availability provider that only reads state and returns `available()` or `unavailable(reason)`.
5. Attach the provider to the command using the API for your Spring Shell version.
6. Keep authorization and business checks in the service.
7. Test both the full state-transition sequence and individual commands when preconditions are unmet.

When state is managed centrally and availability is computed per command, users understand which step must be completed before continuing. Commands also avoid repeating the same precondition checks, while the business layer retains control over critical operations.

## References

- [Spring Shell 4.0.4 — Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html): configuring availability via annotations and programmatic registration in 4.x.
- [Spring Shell 4.0.4 API — Availability](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/Availability.html): availability status and reason.
- [Spring Shell 4.0.4 API — AvailabilityProvider](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/availability/AvailabilityProvider.html): functional interface supplying `Availability`.
- [Spring Shell 4.0.3 API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html): the `availabilityProvider` attribute in 4.x annotations.
- [Spring Shell 3.4.3 — Command Availability](https://docs.spring.io/spring-shell/reference/3.4/commands/availability.html): new annotation model, programmatic registration, and legacy annotations in 3.x.
- [Spring Shell 3.4.3 API — CommandAvailability](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/CommandAvailability.html): provider annotation in 3.4.x.
- [Spring Shell 3.4.3 API — Availability](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/Availability.html): the `Availability` class in the 3.x package.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): migrating `@CommandAvailability` to the `availabilityProvider` attribute of `@Command`.
