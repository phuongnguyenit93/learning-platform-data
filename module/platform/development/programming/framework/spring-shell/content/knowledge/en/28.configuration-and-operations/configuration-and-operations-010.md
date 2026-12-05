# Closing Context, Connections, and Executors on Shutdown

A Spring Shell command may finish in a few seconds, yet the Java process stays alive because a connection pool, HTTP client, scheduler, or executor was never stopped. Conversely, closing the `ApplicationContext` too early can strip running commands of the repositories, connections, or services they need to finish.

Proper shutdown management means knowing who owns each resource, stopping new work intake, waiting for in-flight work to finish within a reasonable deadline, and then closing resources in dependency order. Spring Framework provides lifecycle callbacks, `Lifecycle`, and `SmartLifecycle`; Spring Boot registers a shutdown hook for the application context and supports executor configuration. This article applies those mechanisms to one-shot CLIs, interactive REPLs, and background tasks.

## 1. What Stages Make Up a Shutdown?

When a user exits the CLI or the OS sends a stop signal, the application should perform ordered steps:

```text
User types quit / process receives SIGTERM
                 |
                 v
       Stop accepting new commands
                 |
                 v
       Stop creating new tasks/schedules
                 |
                 v
       Wait for running tasks to finish
          or cancel on timeout
                 |
                 v
       Close clients, connection pools,
       executors, and bean resources
                 |
                 v
       Spring ApplicationContext closes
                 |
                 v
             JVM exits
```

Not every CLI needs a complex shutdown sequence. A synchronous command that spawns no background threads and uses only Spring-managed beans can usually rely on the default shutdown hook. However, when commands launch background imports/exports, open sockets, create executors, or hold connection pools, an explicit lifecycle design is necessary.

## 2. Distinguishing Context, Beans, and Resources

`ApplicationContext` is the container owning singleton beans. When the context closes, Spring invokes bean destruction callbacks according to lifecycle rules. Each bean may own one or more resources:

| Object | Example | Who Should Close It? |
|---|---|---|
| `ApplicationContext` | Spring Shell/Spring Boot container | Bootstrap code or the shutdown hook registered by Spring |
| Borrowed connection | JDBC `Connection` obtained from a pool | Code opening the connection or Spring transaction infrastructure |
| Connection pool | HikariCP `DataSource` | Spring bean owning the pool |
| HTTP client/socket | `CloseableHttpClient`, broker client | Bean creating and owning the client |
| Executor | `ThreadPoolTaskExecutor`, `ExecutorService` | Spring bean or component creating the executor |
| Scheduled task | `ScheduledFuture`, polling loop | Component owning the task and scheduler |
| Per-command file/stream | `InputStream`, `Reader`, `Writer` | Command/service opening that resource |

A key principle is that each resource has a single owner responsible for closing it. If Spring already manages a bean's lifecycle, do not close that same bean again from a command or another bean.

## 3. Spring Boot Already Registers a Shutdown Hook

For applications started via `SpringApplication.run(...)`, Spring Boot registers a shutdown hook for the `ApplicationContext` by default. When the JVM enters normal shutdown, the hook triggers context closure; Spring then runs lifecycle stop and destruction callbacks on singleton beans.

Typical main class:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogCliApplication.class, args);
    }
}
```

With this startup approach, do not add another shutdown hook calling `context.close()`. Two hooks closing the same context create ordering ambiguity and duplicate-close errors.

Shutdown hooks handle normal JVM termination, such as pressing Ctrl+C or receiving a stop signal handled by the JVM. They cannot run when the process is forcibly terminated via `kill -9`, `Runtime.halt()`, or power loss. Therefore, critical data must still be persisted/checkpointed regularly; never rely solely on the final hook for data integrity.

## 4. When Creating an ApplicationContext Manually, Close the Context You Own

If you construct a Spring context directly instead of using `SpringApplication.run`, close it with `try-with-resources` or register a shutdown hook. Example using `AnnotationConfigApplicationContext`:

```java
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

public class StandaloneCliLauncher {

    public static void main(String[] args) {
        try (var context = new AnnotationConfigApplicationContext(CliConfiguration.class)) {
            context.getBean(CliJob.class).run(args);
        }
    }
}
```

`AnnotationConfigApplicationContext` implements `AutoCloseable`, so exiting the `try` block closes the context and triggers destruction callbacks on singleton beans.

If the application must remain alive after `main()` returns, call `context.registerShutdownHook()` instead of closing immediately. Do not combine both approaches blindly: pick one owner for the context lifecycle.

With Spring Boot, if a launcher needs to decide directly when the context closes, disable the default hook and close the context inside `try`:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.WebApplicationType;
import org.springframework.context.ConfigurableApplicationContext;

public class OneShotLauncher {

    public static void main(String[] args) {
        SpringApplication application = new SpringApplication(CatalogCliApplication.class);
        application.setWebApplicationType(WebApplicationType.NONE);
        application.setRegisterShutdownHook(false);

        try (ConfigurableApplicationContext context = application.run(args)) {
            // Spring Shell runner or ApplicationRunner handles commands during run.
            // Context closes when the launcher exits the try block.
        }
    }
}
```

Use this pattern only when the launcher truly owns the context. Never disable the shutdown hook unless other code guarantees the context will be closed. For REPL applications, the context must stay alive for the entire shell session and close only after the session ends.

## 5. Do Not Close ApplicationContext from an Ordinary Command

A Spring Shell command is a single execution inside the application. In interactive mode, after a command returns its result, the shell continues accepting further commands. If a command calls `applicationContext.close()` itself, other beans may be destroyed while the shell is still running.

Anti-pattern to avoid:

```java
@Command
public String importData() {
    importService.run();
    applicationContext.close(); // Closes the entire application mid-command
    return "Done";
}
```

Let commands return their results and let the shell runner/launcher control when the process exits. Only a component at the bootstrap or application lifecycle layer should own context closure.

If a `quit` command is needed, that command should request the shell loop to stop using the runner's mechanism. After the runner finishes, the JVM/launcher closes the context and resources. Never turn a business command such as `import`, `export`, or `status` into an application-wide lifecycle controller.

## 6. Using `@PreDestroy` for Bean Cleanup

Spring recommends `@PreDestroy` for cleanup work because the class does not have to implement a Spring-specific interface. When the context closes, Spring invokes this method on singleton beans before completing destruction.

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public class TemporaryWorkspace {

    private final Path workingDirectory;

    public TemporaryWorkspace(WorkspaceProperties properties) {
        this.workingDirectory = properties.workingDirectory();
    }

    @PreDestroy
    void cleanup() {
        // Delete temporary files created and owned by this bean.
    }
}
```

`@PreDestroy` is well suited for:

- Cancelling subscriptions or listeners registered by the bean.
- Stopping polling loops owned by the bean.
- Removing temporary files or releasing locks created by the bean.
- Closing external clients created and managed by the bean.
- Writing a final checkpoint if that operation is time-bounded and safe.

Do not use this callback for long-running work, tasks requiring user input, or logic depending on an already-closed bean. Cleanup should be short, bounded by timeouts, and safe to run even after partial startup failures.

With Spring Framework 6/7 and Spring Boot 3/4, use `jakarta.annotation.PreDestroy`. Older Spring projects used `javax.annotation.PreDestroy`; imports must match the running major version.

## 7. `@Bean(destroyMethod)` and Automatic Resource Closing

When declaring beans via Java configuration, Spring by default infers public `close()` or `shutdown()` methods as destruction callbacks. Thus, a bean implementing `AutoCloseable` or having a public `close()` method is normally closed when the context closes.

Example application-owned client:

```java
@Configuration(proxyBeanMethods = false)
public class ClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient apiHttpClient() {
        return HttpClients.custom()
                .setConnectionManagerShared(false)
                .build();
    }
}
```

You can omit `destroyMethod = "close"` to rely on default inference, though declaring it explicitly signals to readers that this bean owns the client and must close it.

If a resource is externally managed, prevent Spring from closing it accidentally. For example, a `DataSource` obtained from JNDI has its lifecycle managed by the application server:

```java
@Bean(destroyMethod = "")
DataSource dataSource() throws NamingException {
    return (DataSource) new InitialContext().lookup("java:comp/env/jdbc/catalog");
}
```

`destroyMethod = ""` disables `close()`/`shutdown()` inference. Use it for resources whose lifecycle belongs to an external container; never apply it to connection pools created by the application itself.

Do not configure both a `@PreDestroy` calling `client.close()` and `@Bean(destroyMethod = "close")` on the same object if both callbacks would perform a close. Choose a single mechanism.

## 8. Managing JDBC Connections and DataSource in the Right Scope

`DataSource` is a connection factory, usually wrapping a connection pool. It lives as long as the application context. A JDBC `Connection` borrowed from the pool has a short lifetime: typically a single operation or transaction.

When using plain JDBC outside a Spring transaction, close the connection with try-with-resources:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "select count(*) from customer")) {
    try (ResultSet resultSet = statement.executeQuery()) {
        resultSet.next();
        return resultSet.getLong(1);
    }
}
```

With `JdbcTemplate` or Spring Data, let the framework manage borrowing and returning connections. `JdbcTemplate` and `DataSourceUtils` coordinate with the transaction manager, keeping connections bound to transactions and releasing them at the right time.

If you must use `DataSourceUtils` directly, call `releaseConnection()` in `finally`:

```java
Connection connection = DataSourceUtils.getConnection(dataSource);
try {
    // Perform JDBC operation; connection may be bound to a transaction.
}
finally {
    DataSourceUtils.releaseConnection(connection, dataSource);
}
```

Do not arbitrarily call `connection.close()` on a connection obtained via `DataSourceUtils` inside a transaction. `releaseConnection()` knows whether the connection is held by an active transaction.

Never store a `Connection` in a singleton bean field or open a connection in a constructor and hold it until context shutdown. That exhausts the pool, leaks connections on command failures, and breaks transaction management.

## 9. Closing Connection Pools When the Context Closes

If using HikariCP or another application-created pool, register the pool as a Spring bean. A Spring Boot auto-configured `DataSource` is managed alongside the application context. When the context closes, the pool shuts down and releases physical connections.

Example manually declaring a Hikari pool:

```java
@Configuration(proxyBeanMethods = false)
public class DatabaseConfiguration {

    @Bean(destroyMethod = "close")
    HikariDataSource dataSource(DataSourceProperties properties) {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(properties.getUrl());
        config.setUsername(properties.getUsername());
        config.setPassword(properties.getPassword());
        config.setMaximumPoolSize(8);
        config.setPoolName("catalog-cli-pool");
        return new HikariDataSource(config);
    }
}
```

In real applications, prefer `spring.datasource.*` configuration and Spring Boot auto-configuration unless special requirements dictate otherwise. The example above illustrates ownership: the bean creates the pool, so the bean/context closes the pool.

Never call `dataSource.close()` after every command. Close the pool when the whole application terminates, not when a command or transaction finishes. For JNDI DataSources, the lifecycle belongs to the application server and destroy inference must be disabled as shown earlier.

## 10. Closing HTTP Clients, Broker Clients, and File Resources

External clients should also be declared as beans if shared across commands. One bean owns the client, and Spring closes it at context shutdown.

Example client with `close()`:

```java
@Configuration(proxyBeanMethods = false)
public class RemoteClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerClient() {
        return HttpClients.createDefault();
    }
}
```

If a command opens a file or stream for a single execution, use try-with-resources inside the command/service instead of holding the resource until context shutdown:

```java
public ImportSummary importFile(Path file) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(file)) {
        return importService.importRows(reader);
    }
}
```

Distinguish clearly:

- Short-lived per-command resource: close when the command finishes.
- Application-wide shared client/pool: close when the context closes.
- Resource owned by an application server or external container: do not close it yourself unless the lifecycle contract delegates ownership to the application.

## 11. Stopping Executors Before Closing Dependencies

An executor may still have tasks running when the user requests exit. If a database pool or HTTP client is closed before tasks finish, running tasks can fail trying to access closed dependencies.

A sensible sequence:

1. Stop accepting new commands or jobs.
2. Stop schedulers/pollers from generating new tasks.
3. Call `shutdown()` so the executor rejects new tasks while letting already-submitted tasks continue.
4. Wait up to a defined timeout.
5. If the timeout expires, call `shutdownNow()` to interrupt running tasks and drain queued tasks.
6. Once workers have stopped, close HTTP clients, connection pools, and resources used by workers.

Background tasks must include interrupt checks and I/O timeouts. `shutdownNow()` only sends interrupts; it cannot force a task that ignores interrupts or is stuck in a blocking native call to exit immediately.

## 12. Using Spring-Managed ThreadPoolTaskExecutor

For shared task executors, prefer `ThreadPoolTaskExecutor` declared as a bean. Spring manages initialization and shutdown of the executor.

```java
import java.util.concurrent.ThreadPoolExecutor;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class CliExecutorConfiguration {

    @Bean("cliWorkerExecutor")
    ThreadPoolTaskExecutor cliWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("cli-worker-");
        executor.setRejectedExecutionHandler(new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        return executor;
    }
}
```

Do not call `initialize()` inside the factory method: Spring runs lifecycle initialization on the bean after creation. Also do not add a `@PreDestroy` calling `shutdown()` again; `ThreadPoolTaskExecutor` already implements lifecycle management.

`setWaitForTasksToCompleteOnShutdown(true)` instructs the executor to wait for accepted tasks to finish during shutdown. `setAwaitTerminationSeconds(20)` caps the wait duration. Choose timeouts based on task duration and what the process manager permits; never let an unbounded task keep the process alive forever.

## 13. When Creating a Private ExecutorService Inside a Bean

If a bean creates its own private executor and does not share it with other Spring executors, that bean must close its executor itself. Example:

```java
import jakarta.annotation.PreDestroy;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.springframework.stereotype.Component;

@Component
public class LocalExportWorker {

    private final ExecutorService executor = Executors.newFixedThreadPool(2);

    public void submit(Runnable task) {
        executor.submit(task);
    }

    @PreDestroy
    void shutdown() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
        catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`shutdown()` stops accepting new tasks while letting submitted tasks finish. If 20 seconds elapse, `shutdownNow()` sends interrupts. If the thread running shutdown is interrupted, the code restores the interrupt flag after requesting shutdown.

If the executor is its own bean, you can let Spring infer `shutdown()` as the destroy method or declare `@Bean(destroyMethod = "shutdown")`. When you need to await task completion, use an abstraction supporting await termination such as `ThreadPoolTaskExecutor` or a dedicated lifecycle bean. Never let two beans co-own an `ExecutorService` and both try to close it.

## 14. SmartLifecycle for Workers Requiring Phased Shutdown

`@PreDestroy` works well for brief cleanup once context bean destruction begins. For a background worker that must stop accepting work, finish in-progress items, and signal once stopped, `SmartLifecycle` provides an asynchronous stop protocol:

- `isAutoStartup()` controls whether the worker starts automatically on context refresh.
- `start()` starts the worker.
- `stop(Runnable callback)` tells the worker to stop and invokes the callback once it has actually stopped.
- `getPhase()` defines start/stop ordering relative to other lifecycle beans.

Lower phases start earlier and stop later; higher phases start later and stop earlier. For example, when a scheduler feeds tasks to a worker: the scheduler should stop scheduling new work first, then the worker drains its queue, and finally the connection pool closes.

In `stop(Runnable callback)`, do not invoke the callback immediately upon sending the stop signal if the worker is still running. Invoke the callback only after the worker has finished or cancelled according to policy. The lifecycle processor waits for callbacks per phase up to a timeout; if the callback is never invoked, shutdown stalls until the timeout expires.

Plain `Lifecycle` provides only synchronous `start()`/`stop()` and does not auto-start on refresh. Use `SmartLifecycle` when you need auto-start, phase ordering, and timed stops. Do not implement `SmartLifecycle` merely to close a simple file; `@PreDestroy` or `@Bean(destroyMethod=...)` suffices.

## 15. Configuring Shutdown Timeout

Spring Framework's `DefaultLifecycleProcessor` waits on `SmartLifecycle` beans in each phase. Spring Boot allows configuring the timeout:

```yaml
spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

This timeout applies per shutdown phase, not as a single overall limit for the entire shutdown. With multiple phases, total wait time can exceed a single timeout value.

Spring Boot also offers graceful shutdown for embedded web servers. That mechanism targets web applications: stopping new requests and waiting for active requests during a grace period. A non-web CLI has no web server draining requests; focus instead on the shell session, workers, executors, and application-created resources.

Align Spring timeouts with systemd, container orchestrator, or service manager timeouts. If the process manager allows only 10 seconds while Spring waits 30 seconds, the process may be killed before cleanup completes.

## 16. Handling `quit` and Stop Signals in a CLI

In an interactive shell, `quit`/`exit` tells the shell to exit its loop. Only after the runner finishes does the application enter context shutdown. Do not close connection pools or executors inside the `quit` command if the shell still needs those beans to print a final message or finish the runner.

For non-interactive CLIs that run one command and exit, `SpringApplication.run(...)` typically returns the context once the runner completes. When `main()` returns and the JVM shuts down, the default hook closes the context. If non-daemon background threads remain, the JVM may stay alive; in that case, stop workers or use a one-shot mode with explicit context ownership.

Upon receiving `SIGTERM`, stop accepting new work and run lifecycle shutdown. Avoid catching the signal and calling `Runtime.halt()` or `System.exit()` from a worker thread before Spring completes cleanup. `System.exit()` triggers JVM shutdown where hooks can run; `Runtime.halt()` skips shutdown hooks and destruction callbacks altogether.

## 17. Testing Context and Resource Shutdown

Test cleanup callbacks at the Spring context level rather than only verifying that a command prints "Goodbye".

Example verifying `@PreDestroy` runs when the context closes:

```java
import jakarta.annotation.PreDestroy;
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ContextShutdownTests {

    @Test
    void callsDestroyCallbackWhenContextCloses() {
        try (var context = new AnnotationConfigApplicationContext(TestConfig.class)) {
            CleanupProbe probe = context.getBean(CleanupProbe.class);
            assertThat(probe.isClosed()).isFalse();
        }
        // Context is closed after exiting try-with-resources.
        assertThat(CleanupProbe.closed.get()).isTrue();
    }

    @Configuration(proxyBeanMethods = false)
    static class TestConfig {
        @Bean
        CleanupProbe cleanupProbe() {
            return new CleanupProbe();
        }
    }

    static class CleanupProbe {
        static final AtomicBoolean closed = new AtomicBoolean();

        @PreDestroy
        void close() {
            closed.set(true);
        }

        boolean isClosed() {
            return closed.get();
        }
    }
}
```

In a real test suite, reset static state before each test or use a retained probe instance to avoid order-dependent tests.

A test matrix should include:

| Case | What to Verify |
|---|---|
| Normal context close | `@PreDestroy` and destroy methods are invoked |
| Command running when quit arrives | Command completes or cancels per timeout |
| Executor with queued work | Accepted tasks complete or are reported cancelled |
| Task fails to finish on time | Timeout triggers and interrupt is sent |
| DataSource pool | Pool closes once after workers have stopped |
| JNDI DataSource | Spring does not close the externally owned resource |
| HTTP/broker client | Client closes once tasks no longer use it |
| Cached test context | Tests do not manually close contexts managed by Spring TestContext |
| SIGTERM | Shutdown hook/lifecycle runs and process exits within grace period |
| SIGKILL or process crash | Do not assume cleanup callbacks run; checkpoints protect data |

## 18. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| JVM does not exit after command finishes | Executor, scheduler, or non-daemon thread still running | Stop workers and close executors on context shutdown |
| Subsequent commands fail after `quit` | Business command closed context prematurely | Only launcher/runner owns closing the context |
| Connection pool closed twice | Both `@PreDestroy` and destroy method close the pool | Choose a single lifecycle owner and callback |
| Connection leak | Opened JDBC connection not released in all paths | Use JdbcTemplate or properly scoped try-with-resources |
| Transaction fails after connection close | Closed a connection held by transaction manager | Use `DataSourceUtils.releaseConnection()` or JdbcTemplate |
| Worker loses connection while finishing | Pool/client closed before executor | Stop producers, await workers, then close dependencies |
| Shutdown hangs indefinitely | Task blocked on untimed I/O or ignoring interrupts | Configure I/O timeouts, check interrupts, and cap wait time |
| Queued tasks lost on exit | `shutdownNow()` discarded queued tasks without checkpointing | Call `shutdown()` first, checkpoint, and handle cancelled tasks explicitly |
| JNDI DataSource closed unexpectedly | Spring inferred `close()` on server-managed resource | Declare `@Bean(destroyMethod = "")` |
| Cleanup skipped on process kill | Process terminated forcibly | Use normal shutdown and save progress periodically |
| `SmartLifecycle` shutdown timeout | `stop(Runnable)` never invoked the callback | Invoke callback once the worker actually stops |
| Test accidentally closes shared context | Manually calling `close()` on context cached by test framework | Let Spring TestContext manage it or scope `@DirtiesContext` properly |

## 19. CLI Pre-Release Checklist

- [ ] Identified which component owns the `ApplicationContext`.
- [ ] Spring Boot shutdown hook kept enabled unless the launcher closes the context itself.
- [ ] No business command closes the shared context.
- [ ] Each resource has exactly one owner responsible for closing it.
- [ ] `@PreDestroy` or `@Bean(destroyMethod)` used for beans needing cleanup.
- [ ] JNDI/application-server-managed resources are not closed by Spring.
- [ ] JDBC connections are returned to the pool after each operation/transaction.
- [ ] DataSource pool closes only when the context closes.
- [ ] HTTP/broker clients close after tasks using them have stopped.
- [ ] Schedulers stop dispatching new tasks before executors shut down.
- [ ] Executors have clear wait policies, timeouts, and interrupt handling.
- [ ] Long-lived workers use `SmartLifecycle` when phase ordering and async stops are needed.
- [ ] Spring timeouts align with service manager/container timeouts.
- [ ] Tests verify destroy callbacks, executor termination, and pool lifecycle.
- [ ] Checkpoints protect data if the process is killed abruptly.

## References

1. [Spring Framework – Customizing the Nature of a Bean](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html) – `@PreDestroy`, destroy method inference, `Lifecycle`, `SmartLifecycle`, and shutdown hooks.
2. [Spring Framework – Using the `@Bean` Annotation](https://docs.spring.io/spring-framework/reference/core/beans/java/bean-annotation.html) – lifecycle callbacks and `destroyMethod`.
3. [Spring Framework – Controlling Database Connections](https://docs.spring.io/spring-framework/reference/data-access/jdbc/connections.html) – `DataSource`, `DataSourceUtils`, connection pools, and transaction-aware connections.
4. [Spring Boot – Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html) – executor/scheduler auto-configuration and `ThreadPoolTaskExecutor`.
5. [Spring Boot – `SpringApplication` API](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/SpringApplication.html) – `setRegisterShutdownHook` and the default shutdown hook.
6. [Spring Boot – Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html) – graceful shutdown for embedded web servers and per-phase timeouts.

A CLI shuts down safely when new work is blocked, running tasks finish or cancel cleanly, and resources close in proper ownership and dependency order. Let Spring manage bean lifecycles, close connections per operation, await executors with bounded timeouts, and let only the launcher or shutdown hook close the `ApplicationContext`.
