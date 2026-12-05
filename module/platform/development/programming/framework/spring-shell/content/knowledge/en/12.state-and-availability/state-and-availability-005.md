# Availability of Annotation or Builder Commands in 3.x

In Spring Shell 3.x, a command may be registered yet only executable when the application is in an appropriate state. For example, a user may only invoke `download` after connecting to a server; the `deploy` command should only run once an environment has been selected; the `publish` command is only available when the build has finished.

Spring Shell provides the **Availability** mechanism to describe that state. The application returns `Availability.available()` when the command can run, or `Availability.unavailable(reason)` when the command is temporarily unable to run and needs to explain why.

With Spring Shell 3.x's new command model, there are two common ways to declare availability:

- Using the `@Command` annotation combined with `@CommandAvailability` and an `AvailabilityProvider` bean.
- Using the programmatic API `CommandRegistration.Builder.availability(...)` with a `Supplier<Availability>`.

This lesson uses the Spring Shell 3.3.4 API as its baseline. This mechanism should be distinguished from `InteractionMode`, from hiding commands in help, and from business authorization checks.

## 1. What problem does availability solve?

A registered command means the shell knows the command name and how to route to its handler. That does not mean the command can always be executed.

Suppose a CLI manages a remote connection:

| Command | Condition |
|---|---|
| `connect` | Can be invoked when disconnected |
| `disconnect` | Can only be invoked when connected |
| `download` | Can only be invoked when connected |
| `server status` | Can be invoked in either state |

Without availability, a user could invoke `download` while disconnected. The command would still be found, but execution would fail at a deeper step, potentially producing a confusing error.

Availability allows the shell to check conditions before executing the command. When preconditions are not met, the shell can explain that the command exists but cannot currently be invoked.

### 1.1. Two basic states

`Availability` is an object describing current availability:

| API | Meaning |
|---|---|
| `Availability.available()` | The command can execute |
| `Availability.unavailable(reason)` | The command is temporarily unable to execute; provides a reason |
| `isAvailable()` | Reads the availability status |
| `getReason()` | Reads the reason when unavailable |

Example:

```java
Availability.available();

Availability.unavailable("not connected to the server");
```

The reason should be short, clear, and describe the missing condition. Spring Shell interpolates the reason into a message of the form “Command ... exists but is not currently available because ...”. Therefore, write the reason as a clause starting with a lowercase letter and without a trailing period.

### 1.2. Availability does not delete the command

When a command is unavailable:

- The command remains registered in the shell.
- Users can still discover that the command exists via help.
- The shell can display the status or reason why the command cannot run yet.
- When application state changes, the command can become available without re-registering.

This differs from `hidden`. The hidden attribute controls whether a command appears in regular help listings; availability describes whether the command can execute at the current moment.

## 2. Using `@Command` and `@CommandAvailability` annotations

In the new annotation model of Spring Shell 3.x, `@Command` declares a command on a method. You can add `@CommandAvailability` to specify the bean providing the availability status.

The `provider` attribute of `@CommandAvailability` is the name of the bean supplying `Availability`. That bean has type `AvailabilityProvider`, a functional interface extending `Supplier<Availability>`, so it can be implemented with a lambda.

### 2.1. Example: only downloading data after connecting

First, create a service holding the connection state:

```java
import org.springframework.stereotype.Component;

@Component
public class RemoteSession {

    private volatile boolean connected;

    public boolean isConnected() {
        return connected;
    }

    public void connect() {
        // Connect to the server in a real application.
        connected = true;
    }

    public void disconnect() {
        connected = false;
    }

    public void download() {
        if (!connected) {
            throw new IllegalStateException("Not connected to the server");
        }

        // Perform data download.
    }
}
```

Commands using this service:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.CommandAvailability;
import org.springframework.stereotype.Component;

@Component
public class RemoteCommands {

    private final RemoteSession session;

    public RemoteCommands(RemoteSession session) {
        this.session = session;
    }

    @Command(command = "connect")
    public String connect() {
        session.connect();
        return "Connected to the server";
    }

    @Command(command = "disconnect")
    public String disconnect() {
        session.disconnect();
        return "Disconnected";
    }

    @Command(command = "download")
    @CommandAvailability(provider = "downloadAvailability")
    public String download() {
        session.download();
        return "Data downloaded";
    }
}
```

The class containing `@Command` must be registered as a command target. In a Spring Boot application, place `@CommandScan` on the application class to scan commands in that class's package and subpackages:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.shell.command.annotation.CommandScan;

@SpringBootApplication
@CommandScan
public class ProjectCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(ProjectCliApplication.class, args);
    }
}
```

If you do not use package scanning, you can declare specific command classes with `@EnableCommand(RemoteCommands.class)` on a configuration class. `@Component` lets Spring create the bean for dependency injection; `@CommandScan` or `@EnableCommand` handles registering targets in the new annotation model.

Next, declare the bean providing availability:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.Availability;
import org.springframework.shell.AvailabilityProvider;

@Configuration
public class AvailabilityConfiguration {

    @Bean("downloadAvailability")
    public AvailabilityProvider downloadAvailability(RemoteSession session) {
        return () -> session.isConnected()
            ? Availability.available()
            : Availability.unavailable("not connected to the server");
    }
}
```

In this example:

1. `@Command(command = "download")` registers the `download` command.
2. `@CommandAvailability(provider = "downloadAvailability")` links the command to the availability bean named `downloadAvailability`.
3. The bean returns an `AvailabilityProvider`.
4. The provider reads the current state from `RemoteSession`.
5. If connected, the provider returns `Availability.available()`.
6. If not connected, the provider returns `Availability.unavailable(...)` with a reason.

The name in `provider` must match the bean name registered with Spring. Using an explicit bean name in `@Bean` avoids relying on method naming rules.

### 2.2. Output when invoking the command

Before connecting:

```text
shell:>download
Command 'download' exists but is not currently available because not connected to the server
```

After connecting:

```text
shell:>connect
Connected to the server

shell:>download
Data downloaded
```

The `download` command does not need to be re-registered. The provider is queried for the current state and returns the corresponding result.

## 3. AvailabilityProvider and organizing beans

`AvailabilityProvider` is the interface used to supply availability status. It extends `Supplier<Availability>`, so you only need to implement the `get()` method.

A lambda can be used directly:

```java
@Bean("downloadAvailability")
AvailabilityProvider downloadAvailability(RemoteSession session) {
    return () -> session.isConnected()
        ? Availability.available()
        : Availability.unavailable("not connected to the server");
}
```

If the condition is more complex, you can write a dedicated implementation class:

```java
import org.springframework.shell.Availability;
import org.springframework.shell.AvailabilityProvider;

public class DownloadAvailabilityProvider implements AvailabilityProvider {

    private final RemoteSession session;

    public DownloadAvailabilityProvider(RemoteSession session) {
        this.session = session;
    }

    @Override
    public Availability get() {
        if (!session.isConnected()) {
            return Availability.unavailable("not connected to the server");
        }

        return Availability.available();
    }
}
```

Register the provider as a bean:

```java
@Bean("downloadAvailability")
AvailabilityProvider downloadAvailability(RemoteSession session) {
    return new DownloadAvailabilityProvider(session);
}
```

Use a lambda for short conditions. Use a separate class when logic has multiple branches, depends on multiple services, or needs standalone unit testing.

### 3.1. A provider can be reused

If multiple commands depend on the same state, you can share a single provider or define separate providers per command. For instance, `download`, `upload`, and `sync` all require a connection.

When sharing, give the bean a name that reflects the condition, such as `connectedAvailability`. When using dedicated providers, the bean name should reflect the command it controls. Either way, each provider should have a single clear responsibility and return a reason suited to the corresponding command.

## 4. Using CommandRegistration.Builder in the programmatic model

When registering commands via the programmatic API, there is no need for `@CommandAvailability`. Instead, `CommandRegistration.Builder` provides the `availability(...)` method, which accepts a `Supplier<Availability>`.

Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.Availability;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class DownloadCommandConfiguration {

    @Bean
    public CommandRegistration downloadCommand(
            CommandRegistration.BuilderSupplier builder,
            RemoteSession session) {

        return builder.get()
            .command("download")
            .description("Download data from the server")
            .availability(() -> session.isConnected()
                ? Availability.available()
                : Availability.unavailable("not connected to the server"))
            .withTarget()
                .consumer(context -> session.download())
                .and()
            .build();
    }
}
```

Key parts:

- `CommandRegistration.BuilderSupplier` provides a builder configured according to Spring Shell settings.
- `builder.get()` obtains a new builder instance.
- `command("download")` sets the command name.
- `description(...)` provides a description for help.
- `availability(...)` attaches the supplier returning the availability status.
- `withTarget().consumer(...)` declares the execution behavior.
- `and().build()` completes the `CommandRegistration`.

In this case, the supplier is declared right where the command is built. It reads state from `RemoteSession` each time it is evaluated.

Beans of type `CommandRegistration` are added to `CommandCatalog` by Spring Shell via Spring Boot auto-configuration. Therefore, for static commands, simply declare the registration bean; you do not need to manually call the catalog to add each command.

You can use `CommandRegistration.builder()` to create a builder directly when appropriate. When working inside a Spring context, `BuilderSupplier` is the approach shown in the Spring Shell 3.3.4 documentation for command registration beans.

### 4.1. Availability is recomputed from current state

Do not compute availability once at application startup and store a fixed result. The supplier must read the current state:

```java
.availability(() -> session.isConnected()
    ? Availability.available()
    : Availability.unavailable("not connected to the server"))
```

If you store the result in a variable at startup, the command can remain marked unavailable even after the user connects.

## 5. Comparing the two declaration approaches in the new model

| Criterion | Annotation | Programmatic builder |
|---|---|---|
| Command declaration | `@Command` on a method | `CommandRegistration.Builder` |
| Availability declaration | `@CommandAvailability(provider = "...")` | `.availability(...)` |
| State source | `AvailabilityProvider` bean | `Supplier<Availability>` |
| Logic location | Inside the provider bean | Inside the supplier or provider class |
| Condition reuse | Share the provider bean | Share the supplier or helper method |
| Best suited for | Commands bound to Spring bean methods | Commands created via configuration or code |

Choose annotations when the command is naturally expressed as a Java method and you want metadata close to that method. Choose the builder when commands are created programmatically, require dynamic configuration, or the target is not an annotated command method.

Both approaches share the `Availability` result model, so the way state and reasons are expressed remains consistent across the application.

## 6. Distinguishing Availability from InteractionMode

`InteractionMode` and `Availability` both affect whether a command can be invoked, but they check two different kinds of conditions.

- `InteractionMode` specifies which shell modes a command suits, such as interactive or non-interactive.
- `Availability` checks the application's current state, such as whether it is connected, a project is selected, or an initialization step has completed.

Examples:

| Condition | Appropriate mechanism |
|---|---|
| Only run command when shell is in interactive mode | `InteractionMode.INTERACTIVE` |
| Only run command in non-interactive mode | `InteractionMode.NONINTERACTIVE` |
| Only download data after connecting | `Availability` |
| Only deploy once an environment is selected | `Availability` |
| Only allow operations after data initialization | `Availability` |

Do not use `InteractionMode` to represent login or connection state. Nor should you use `Availability` to replace shell execution-mode configuration.

## 7. Distinguishing Availability from hidden and authorization

These three concepts should be kept separate:

| Mechanism | Question answered | Impact |
|---|---|---|
| `Availability` | Can the command run right now? | Temporarily blocks execution and explains the reason |
| `hidden` | Does the command appear in regular help? | Controls command discoverability |
| Authorization | Does the user have permission to perform the operation? | Protects operations at the security/business layer |

Availability is not a security mechanism. Users could call the service from another interface without going through Spring Shell. Moreover, state can change between the moment the shell checks availability and the moment the command executes.

Therefore, the command handler or application service must still verify critical preconditions before performing the operation. If an operation requires authorization, enforce permissions in the security or business layer.

For example, the provider may check that the user has selected a project. However, the service deleting the project must still verify that the user has permission to delete that project.

## 8. Designing safe and maintainable providers

An availability provider may be called multiple times by the shell when rendering help or before executing a command. Therefore, a provider should have these traits:

**Fast and side-effect-free.** The provider should read existing state in a service or session. It should not open connections, write data, or mutate state inside `get()`.

**Return an actionable reason.** Instead of a generic message like `command unavailable`, state the missing precondition clearly: `not connected to the server`, `no deployment environment selected`.

**Avoid expensive network checks on every invocation.** If remote status must be tracked, maintain connection state or use a cache with an appropriate TTL. The provider should read already-updated state instead of calling a slow API every time the shell displays help.

**Do not expose sensitive information.** The unavailability reason should explain the required precondition without displaying tokens, passwords, internal addresses, or confidential data.

**Read state from a single authoritative source.** Obtain state from the session or application-state management service. Avoid maintaining separate boolean variables across multiple command classes because they can drift out of sync.

**Re-verify in business logic.** Availability supports the user experience; the service still needs to validate conditions prior to the actual operation.

## 9. Testing availability

You can test the provider independently without running the entire shell. The goal is to confirm that the provider accurately reflects the service's state.

Example:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.shell.Availability;
import org.springframework.shell.AvailabilityProvider;

class DownloadAvailabilityTests {

    @Test
    void unavailableBeforeConnection() {
        RemoteSession session = new RemoteSession();

        AvailabilityProvider provider = () -> session.isConnected()
            ? Availability.available()
            : Availability.unavailable("not connected to the server");

        Availability availability = provider.get();

        assertFalse(availability.isAvailable());
        assertTrue(availability.getReason().contains("not connected"));
    }

    @Test
    void availableAfterConnection() {
        RemoteSession session = new RemoteSession();
        session.connect();

        AvailabilityProvider provider = () -> session.isConnected()
            ? Availability.available()
            : Availability.unavailable("not connected to the server");

        assertTrue(provider.get().isAvailable());
    }
}
```

Cases to test:

| Input state | Expectation |
|---|---|
| Disconnected | Unavailable, with reason |
| Connected | Available |
| Disconnected after having been connected | Becomes unavailable again |
| Uninitialized state service | Handled according to an explicit policy |
| State source encounters an error | Returns a safe state or lets the error be handled per application policy |

In addition to unit tests, write integration tests with the shell to confirm that the command does not execute when unavailable, help reflects the appropriate status, and the command works again once state changes.

## 10. Availability in the legacy `@ShellMethod` model

Spring Shell 3.x also supports the legacy annotation model. With `@ShellMethod`, declaring availability differs from the `@Command` model.

A command method can have an availability method with the same name plus the `Availability` suffix:

```java
import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class LegacyRemoteCommands {

    private boolean connected;

    @ShellMethod("Connect to the server")
    public void connect() {
        connected = true;
    }

    @ShellMethod("Download data from the server")
    public void download() {
        // Perform data download.
    }

    public Availability downloadAvailability() {
        return connected
            ? Availability.available()
            : Availability.unavailable("not connected to the server");
    }
}
```

If you do not want to use the default naming convention, you can attach `@ShellMethodAvailability` to the command to specify the availability method name explicitly:

```java
import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellMethodAvailability;

@ShellComponent
public class LegacyRemoteCommands {

    private boolean connected;

    @ShellMethod("Download data from the server")
    @ShellMethodAvailability("checkDownload")
    public void download() {
        // Perform data download.
    }

    public Availability checkDownload() {
        return connected
            ? Availability.available()
            : Availability.unavailable("not connected to the server");
    }
}
```

You can place `@ShellMethodAvailability` on the method returning `Availability` itself to apply to one or more commands. The default value `*` means it applies to every command in that legacy class.

Do not mix annotations from the two models:

| Model | Declaration style |
|---|---|
| New annotations in 3.x | `@Command` + `@CommandAvailability` |
| Programmatic in 3.x | `CommandRegistration.Builder.availability(...)` |
| Legacy annotations | `@ShellMethod` + `@ShellMethodAvailability` |

When upgrading from legacy to the new model, migrate both the command registration mechanism and the availability declaration style. In Spring Shell 4.x, annotation availability configuration is consolidated into the `availabilityProvider` attribute of `@Command`; do not copy `@CommandAvailability` verbatim from 3.x into 4.x.

## 11. Common pitfalls

**Confusing provider name with command method name.** `provider` in `@CommandAvailability` references the `AvailabilityProvider` bean name. Ensure the bean name matches the declared value.

**Returning boolean instead of Availability.** The provider must return `Availability.available()` or `Availability.unavailable(reason)`, not just `true`/`false`.

**Omitting a reason when unavailable.** `Availability.unavailable(...)` requires a reason displayable to the user. The reason should be short, clear, and free of sensitive data.

**Evaluating state once and storing a fixed value.** This prevents the command from updating its availability after the application changes state. Always read current state inside the provider.

**Putting side effects inside the provider.** The provider can be called multiple times. Never use it to connect, write data, or perform business operations.

**Using availability instead of authorization.** A provider is not a security boundary. Permission checks must still be performed in the service or security layer.

**Using InteractionMode for business state.** Interaction mode and application state are two distinct kinds of conditions.

**Using annotations from the wrong version.** Spring Shell 3.x uses `@CommandAvailability(provider = "...")`; Spring Shell 4.x moves the provider to the `availabilityProvider` attribute of `@Command`. The legacy model uses `@ShellMethodAvailability`.

## 12. Implementation checklist

- [ ] Identify the application state that determines whether the command can run.
- [ ] Choose the appropriate new annotation model or programmatic builder.
- [ ] With annotations, declare `@CommandAvailability(provider = "...")`.
- [ ] Register an `AvailabilityProvider` bean whose name matches `provider`.
- [ ] With the builder, use `.availability(Supplier<Availability>)`.
- [ ] Return `Availability.available()` when conditions are met.
- [ ] Return `Availability.unavailable(reason)` when conditions are not met.
- [ ] Write a short, clear reason that exposes no sensitive information.
- [ ] Ensure the provider reads current state rather than caching a fixed result.
- [ ] Keep the provider fast and side-effect-free.
- [ ] Distinguish Availability from `InteractionMode`, `hidden`, and authorization.
- [ ] Re-verify business conditions in the service at execution time.
- [ ] Test state before and after changes.
- [ ] Verify help output and messages when a user invokes an unavailable command.
- [ ] Do not mix 3.x APIs, legacy APIs, and 4.x APIs.

## 13. Official references

- [Spring Shell 3.3.4 — Command Availability](https://docs.spring.io/spring-shell/reference/3.3/commands/availability.html): how to use `@CommandAvailability`, `AvailabilityProvider`, `CommandRegistration.Builder.availability(...)`, and legacy availability.
- [Spring Shell 3.3 API — CommandAvailability](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/annotation/CommandAvailability.html): annotation linking a command to a provider bean.
- [Spring Shell 3.3 API — CommandRegistration.Builder](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandRegistration.Builder.html): the `availability(Supplier<Availability>)` method.
- [Spring Shell 3.3 API — Availability](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/Availability.html): status and unavailability reason.
- [Spring Shell 3.3 API — AvailabilityProvider](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/AvailabilityProvider.html): functional interface supplying `Availability`.
- [Spring Shell 3.3 API — CommandScan](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/annotation/CommandScan.html) and [EnableCommand](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/annotation/EnableCommand.html): registering command targets in the new annotation model.
- [Spring Shell 3.3 — Execution and Interaction Mode](https://docs.spring.io/spring-shell/reference/3.3/execution.html): distinguishing interactive and non-interactive modes.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): migration from `@CommandAvailability` to the `availabilityProvider` attribute of `@Command` in 4.x.

Availability helps a CLI reflect the application's current state and explain why a command cannot run yet. Use `@CommandAvailability` when commands are declared via annotations; use `.availability(...)` when creating a `CommandRegistration` with the builder. Whichever approach you choose, keep the provider strictly read-only on state, keep reasons clear, and enforce business rules in the executing service.
