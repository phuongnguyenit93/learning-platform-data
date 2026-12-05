# Bean Lifecycle and Limits of Storing State in Command Objects

In Spring Shell, command methods are declared inside classes managed by Spring. This allows multiple commands to share dependencies and state belonging to the same object. For example, a `connect` command can update the connection state, while a `download` command reads that state to decide whether it can run yet.

This sharing capability depends on the bean lifecycle. By default, Spring creates beans with `singleton` scope: one instance per bean definition within an `ApplicationContext`. Consequently, fields in a command class can retain values across multiple command invocations within the same process. That state has limits: it belongs to the current instance and application context, does not automatically survive an application restart, and is not automatically isolated per user or per invocation.

## 1. Command classes are Spring beans

In Spring Shell 4's annotation model, `@Command` marks a method as a command. The class containing the method must be a Spring bean, typically registered via component scanning. With Spring Boot, command scanning is enabled by auto-configuration; when not using Spring Boot, `@EnableCommand` must be configured to register command classes.

Example:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class GreetingCommands {

    @Command(name = "hello", description = "Greet the user")
    public String hello() {
        return "Hello!";
    }
}
```

Spring Shell registers commands based on the methods and the beans containing them. When a command is invoked, Spring Shell executes the method on the registered target object. A user invoking a command does not mean Spring creates a new command object for that invocation.

With Spring Shell 4, related commands are commonly placed in the same class. `@CommandGroup` groups them by feature and adds a common prefix. This organization also lets methods share state within the bean.

## 2. Bean lifecycle in a CLI application

A command bean typically goes through the following stages:

```mermaid
flowchart TD
    A[Spring creates ApplicationContext] --> B[Discover command beans]
    B --> C[Instantiate object]
    C --> D[Inject dependencies and process bean]
    D --> E[Run initialization callbacks]
    E --> F[Bean ready]
    F --> G[Spring Shell registers commands]
    G --> H[User invokes commands multiple times]
    H --> I[Method executes on target object]
    I --> H
    H --> J[ApplicationContext closes]
    J --> K[Bean destruction callbacks and resource release]
```

Key milestones:

1. **Bean discovery:** Spring locates command classes via component scanning or bean configuration.
2. **Instance creation:** the container instantiates the object according to its bean definition and scope.
3. **Dependency injection:** services, repositories, or configuration are wired into the bean.
4. **Initialization:** `@PostConstruct`, `afterPropertiesSet()`, or init methods are called per the configured lifecycle mechanism.
5. **Usage:** Spring Shell registers the commands; subsequent command invocations use the corresponding target object.
6. **Destruction:** when the `ApplicationContext` closes, singleton beans are destroyed and callbacks such as `@PreDestroy` are invoked to release resources.

In a typical CLI application, the `ApplicationContext` is created when the process starts and closed when the application exits. Therefore, state placed in a singleton command typically lives across multiple commands within a single program run.

## 3. `singleton` scope: state shared across commands

`singleton` is Spring's default scope. A bean definition has one shared instance within a Spring container. This is a singleton per container and bean definition, not a global instance across every JVM or every application context.

Spring Shell illustrates this usage with a command group class holding an `authenticated` field: the `login` command sets the field to `true`, the `logout` command sets it to `false`, and another command can read that value. All methods operate on the same command bean.

Example:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(name = "Remote Session", prefix = "remote")
class RemoteCommands {

    private boolean connected;

    @Command(name = "connect", description = "Connect to the server")
    public String connect() {
        connected = true;
        return "Connected";
    }

    @Command(name = "status", description = "View connection status")
    public String status() {
        return connected ? "CONNECTED" : "DISCONNECTED";
    }

    @Command(name = "disconnect", description = "Disconnect")
    public String disconnect() {
        connected = false;
        return "Disconnected";
    }
}
```

An example session:

```text
shell:>remote status
DISCONNECTED

shell:>remote connect
Connected

shell:>remote status
CONNECTED

shell:>remote disconnect
Disconnected
```

The `connected` field is not recreated after each command. Thus, the change made by `remote connect` is visible to `remote status`. When the bean is recreated in a new application context, the field resets to its initial value.

## 4. Using state to control command availability

Spring Shell provides `AvailabilityProvider` to describe whether a command can run in the current state. This is the right way to tell users that a command is only usable after connecting or logging in.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(name = "Remote Session", prefix = "remote")
class RemoteCommands {

    private boolean connected;

    @Command(name = "connect", description = "Connect to the server")
    public void connect() {
        // Perform the actual connection here.
        connected = true;
    }

    @Command(name = "download", availabilityProvider = "downloadAvailability")
    public void download() {
        // Download data after connecting.
    }

    @Bean
    AvailabilityProvider downloadAvailability() {
        return () -> connected
                ? Availability.available()
                : Availability.unavailable("you are not connected");
    }
}
```

When `connected` is `false`, Spring Shell still knows the `remote download` command exists, but reports that the command is currently unavailable. After `remote connect` updates state, the provider can return `Availability.available()`.

Availability provides usage guidance and interactive flow control. It does not replace permission or business condition checks inside services. If the data download service can also be called from an API, batch job, or another command, the service must still verify the connection and required permissions on its own.

## 5. Distinguishing bean state from per-invocation local variables

Instance fields and local variables have different lifecycles:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class CounterCommands {

    private int totalCalls;

    @Command(name = "counter next")
    public String next() {
        int currentCallNumber = 1;
        totalCalls++;
        return "Local=" + currentCallNumber + ", total=" + totalCalls;
    }
}
```

- `totalCalls` is a bean field. Its value is retained after the method finishes and can be read by other commands in the bean.
- `currentCallNumber` is a local variable. Each time `counter next` is called, the method creates a new variable initialized to `1`.

If you run the command multiple times, `totalCalls` increments while `currentCallNumber` always starts at `1`. Use local variables for data needed only during a single execution; only use fields when you genuinely want to retain state across invocations.

## 6. What are the limits of state inside a command object?

### Exists only within the current application context

Singleton fields live alongside the bean instance. When the application exits or the context closes, in-memory state is lost. Starting a new CLI process creates a new application context and new beans.

If data must be remembered across runs, store it in a configuration file, database, or suitable repository. Do not use command fields to store long-term history, job status, or data that needs crash recovery.

### Commands in the same bean see the same state

This is an advantage when commands belong to a cohesive business group, but it can also cause unintended side effects. If one command modifies a field, other commands in the same bean see the new value. A command invoked again later also observes state updated from the previous run.

Name fields clearly, provide reset/logout operations, and avoid mutating state inside read-only commands.

### State is not automatically isolated per user or login session

A singleton is one shared instance within the container. If multiple users or multiple threads access the same application context, fields in a command are shared. One person setting `connected = true` can change command availability for someone else.

A local CLI usually serves one interactive user at a time, but do not assume that model if the application is embedded in a service, exposes commands to multiple clients, or executes commands concurrently. When isolation is needed, design a session model with explicit identifiers and store state per session instead of a global boolean.

### Mutable state can suffer from race conditions

If multiple threads invoke commands or services simultaneously, field reads and writes can interleave. For example, one thread is downloading data while another calls `disconnect`. The outcome depends on execution order if the application lacks proper synchronization.

For shared state:

- Prefer immutable state or atomic update operations whenever possible.
- Use `synchronized`, locks, or concurrent data structures if multiple threads genuinely access it concurrently.
- Keep state operations inside a dedicated service instead of scattering mutable fields across many commands.
- Clearly define which commands can run concurrently and which must run sequentially.

Do not assume `singleton` automatically makes an object thread-safe. Scope only controls instance count, not thread synchronization of methods or fields.

### State can cause tests to depend on each other

If tests share an `ApplicationContext`, singleton beans may also be reused across tests. One test calling `connect` can leave `connected = true` for the next test.

Reset state in setup/teardown, create independent fixtures, or design the state service with a reset method for testing. Each test must establish a clean initial state instead of relying on execution order.

## 7. Extracting state out of command classes as the application grows

For a small example, a field inside the command class is a simple way to share state. When you have multiple commands, multiple services, or multiple lifecycle rules, move state into a separate bean.

```java
import org.springframework.stereotype.Component;

@Component
class RemoteSessionState {

    private boolean connected;
    private String account;

    public synchronized void markConnected(String account) {
        this.account = account;
        this.connected = true;
    }

    public synchronized void clear() {
        this.account = null;
        this.connected = false;
    }

    public synchronized boolean isConnected() {
        return connected;
    }

    public synchronized String account() {
        return account;
    }

    public synchronized String status() {
        return connected ? "Connected as " + account : "Disconnected";
    }
}
```

Commands use the state service via constructor injection:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(name = "Remote Session", prefix = "remote")
class RemoteCommands {

    private final RemoteSessionState state;

    RemoteCommands(RemoteSessionState state) {
        this.state = state;
    }

    @Command(name = "connect")
    public String connect(String account) {
        state.markConnected(account);
        return "Connected as " + account;
    }

    @Command(name = "status")
    public String status() {
        return state.status();
    }

    @Command(name = "disconnect")
    public String disconnect() {
        state.clear();
        return "Disconnected";
    }
}
```

A state service gives commands a single source of truth. You can test it independently, consume it from availability providers, and centralize synchronization rules in one place. The example above illustrates sharing state within a single process; it still does not persist state across restarts.

## 8. When should `prototype` scope be used?

Spring provides the `prototype` scope: each time the container is asked for a bean of that definition, it creates a new instance. This scope can be useful for objects carrying temporary data or tasks needing a dedicated instance.

However, do not assume that placing `@Scope("prototype")` on a command class automatically creates a new command object on every user command invocation. In the annotation model, Spring Shell adapts methods into command adapters; the `MethodInvokerCommandAdapter` API receives a specific `targetObject` to invoke the method. Thus, the command object's lifecycle is tied to how Spring Shell registers its target. Verify behavior in your target version before relying on prototype scope to isolate individual invocations.

If you truly need a fresh prototype object per execution, request it explicitly inside the method using `ObjectProvider`:

```java
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    private final ObjectProvider<ReportInvocation> invocations;

    ReportCommands(ObjectProvider<ReportInvocation> invocations) {
        this.invocations = invocations;
    }

    @Command(name = "report generate")
    public String generate(String name) {
        ReportInvocation invocation = invocations.getObject();
        return invocation.generate(name);
    }
}
```

Declare the processing object as prototype:

```java
import org.springframework.beans.factory.config.ConfigurableBeanFactory;
import org.springframework.context.annotation.Scope;
import org.springframework.stereotype.Component;

@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
class ReportInvocation {

    public String generate(String name) {
        // Temporary data belonging only to this generate invocation.
        return "Generated report " + name;
    }
}
```

Each time `getObject()` is called, Spring supplies a new prototype instance. If the prototype holds resources such as streams, sockets, or file handles, the caller requesting the instance must release those resources; Spring does not automatically invoke destruction callbacks on prototype beans when references are dropped. Do not use prototype scope merely to mask an unclear state design.

## 9. CLIs do not have built-in web request/session scopes

Spring Framework's `request`, `session`, `application`, and `websocket` scopes require a web-aware `ApplicationContext`. A typical Spring Shell CLI application uses a standard context without HTTP requests or HTTP sessions to act as state boundaries.

Therefore, `@SessionScope` does not automatically create an isolated login session for a user operating a terminal. If session logic is needed in a CLI, define your own session object or state manager, explicitly deciding when it is created, reset, and destroyed. If the application handles multiple concurrent sessions, use explicit session keys rather than a singleton boolean.

`ThreadLocal` is not a session scope either. It binds data to the current thread; tasks run via an executor may switch threads, and thread pools reuse threads for other work. If using `ThreadLocal`, ensure cleanup in `finally` and never use it as a substitute for a session model.

## 10. Managing initialization and resource release

Singleton beans can use `@PostConstruct` to validate configuration or prepare data structures after dependencies are injected. Use `@PreDestroy` to close resources managed by the bean when the application context shuts down.

```java
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
class RemoteConnectionManager {

    private AutoCloseable connection;

    @PostConstruct
    void initialize() {
        // Check required configuration; no need to open network connections here.
    }

    public synchronized void rememberConnection(AutoCloseable connection) {
        this.connection = connection;
    }

    @PreDestroy
    synchronized void close() throws Exception {
        if (connection != null) {
            connection.close();
            connection = null;
        }
    }
}
```

`@PostConstruct` runs during bean initialization; do not use it to auto-login or open remote connections if those actions should be user-initiated. `@PreDestroy` is the right place to close connections, streams, or executors when the context closes.

For singletons, Spring manages destruction callbacks when the context closes. For prototypes, Spring creates and configures the instance but does not manage the full destruction phase; the code retrieving the prototype is responsible for releasing resources. This is a critical distinction if temporary objects hold OS resources.

## 11. Choosing where to store state by required lifetime

| Requirement | Appropriate storage | Limitation |
|---|---|---|
| Only within a single command call | Local variable or invocation object | Lost when the method returns |
| Shared across commands in the same CLI process | Singleton command field or singleton state service | Shared across the context; lost when context closes |
| Isolated temporary data per execution | New object via factory or prototype `ObjectProvider` | Caller is responsible for cleaning up prototype resources |
| Data that must survive across runs | File, database, or persistent store | Requires formatting, error handling, and sync policies |
| Multiple logical sessions in the same process | Session manager storing state by session ID | Requires explicit creation, destruction, timeouts, and isolation |
| Secrets | Secret manager or appropriate credential store | Avoid printing to shell, logging, or holding raw in long-lived fields |

Do not retain passwords or tokens longer than necessary. An availability provider may need to know whether the user is authenticated, yet usually only needs an authentication flag or session reference; there is no need to retain raw passwords in command objects.

## 12. Testing lifecycle and state

State tests should cover both command ordering and lifecycle boundaries:

1. Initialize a new application context and verify the initial state is `DISCONNECTED`.
2. Invoke `connect`, then `status`, and verify state is shared.
3. Invoke `download` before connecting and verify availability returns the appropriate reason.
4. Invoke `connect`, then verify `download` becomes available.
5. Invoke `disconnect` and verify availability returns to the unavailable state.
6. Create a new application context and verify singleton state resets to initial values.
7. If using prototype invocation objects, verify two `ObjectProvider.getObject()` calls return two distinct instances.
8. If a bean holds connections or resources, close the context and verify the resource-release callback is invoked.
9. Run tests in varied orders to uncover tests that depend on leftover state.

For shared state, include tests for repeated invocations and mid-operation failures. For example, if `connect` fails, state must not be set to `connected = true`. Update state only after the underlying operation succeeds.

## 13. Practice exercise

Build a CLI managing a connection to a remote server with these commands:

- `remote connect --endpoint <url>`: establishes the connection.
- `remote status`: displays current status and account.
- `remote download --file <path>`: only available when connected.
- `remote disconnect`: disconnects and clears session state.

Implement the following:

1. Register the commands in a Spring bean class and group them with `@CommandGroup`.
2. Store connection state in a singleton state service.
3. Configure an `AvailabilityProvider` for the `download` command.
4. Ensure the file download service still checks connection state before performing the operation.
5. Add `@PreDestroy` to close the connection when the application context shuts down.
6. Verify state is shared between commands in the same process.
7. Start a new process and verify in-memory state is no longer present.
8. Write tests for successful connection, failed connection, disconnection, and context shutdown.
9. Explain why a `connected` field inside a command is unsuitable for persisting connection history across runs.

**Deliverables:** command and state service classes, availability configuration, lifecycle tests, a state transition diagram, and a description of state lifetime boundaries.

## 14. Checklist for designing command state

- [ ] Command class is registered as a Spring bean.
- [ ] Actual bean scope is identified and `singleton` is understood as the default.
- [ ] Fields only hold state that needs to be shared across command invocations.
- [ ] Data used only for a single execution is placed in local variables or invocation objects.
- [ ] Defined when state is lost and whether durable persistence is required.
- [ ] Identified which commands read or mutate the same state.
- [ ] Synchronization is handled if multiple threads can access state.
- [ ] Availability provider reflects state while the service still verifies business preconditions.
- [ ] Reset/logout/disconnect operations exist when state needs to be cleared.
- [ ] Do not assume a prototype command bean creates a new instance per call without verifying target registration behavior.
- [ ] Prototype objects are requested explicitly when a fresh instance is needed each time; prototype resources are released by the caller.
- [ ] Web session scopes are not used in a standard CLI context.
- [ ] `@PreDestroy` closes resources when the context shuts down.
- [ ] Tests are order-independent and do not leak state between tests.

## References

- [Spring Shell Reference — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell Reference — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell Reference — Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell API — `MethodInvokerCommandAdapter`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/adapter/MethodInvokerCommandAdapter.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Framework Reference — Bean Scopes](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html)
- [Spring Framework Reference — Lifecycle Callbacks](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [Spring Framework Reference — `@PostConstruct` and `@PreDestroy`](https://docs.spring.io/spring/reference/7.0/core/beans/annotation-config/postconstruct-and-predestroy-annotations.html)
