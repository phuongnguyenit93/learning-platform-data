# Managing Timeouts for Connections, Queries, and Long-Running Tasks

A Spring Shell command may call a remote API, acquire a connection from a pool, execute a SQL query, and then process a large dataset. Each step can slow down at a different layer. If you set a timeout only at the command level or only on the HTTP client, the remaining steps can still block longer than expected.

Spring Boot and Spring Framework provide timeouts at multiple layers: HTTP connect/read, connection pool wait time, SQL statement execution time, transactions, and waiting on asynchronous tasks. A CLI application needs to combine these limits into a time budget for each command.

## 1. Distinguishing Timeout Types

| Timeout Type | What Does It Bound? | Configuration/API Example |
| --- | --- | --- |
| HTTP connect | Time to establish a connection to the server | spring.http.client.connect-timeout |
| HTTP read | Time waiting for response data | spring.http.client.read-timeout |
| Pool acquisition | Time waiting to borrow an idle connection from the pool | spring.datasource.hikari.connection-timeout |
| Connection validation | Time to verify a connection is still alive | spring.datasource.hikari.validation-timeout |
| SQL query | Execution time of a JDBC statement | spring.jdbc.template.query-timeout |
| JPA query | Timeout hint for a JPA query | jakarta.persistence.query.timeout |
| Transaction | Maximum duration of a new transaction | @Transactional(timeout = ...) |
| Task wait/deadline | Time a command waits for a task to finish | Future.get(timeout, unit) |

These limits solve different problems. Pool acquisition timeout does not limit SQL execution time. Query timeout does not limit API call time. Transaction timeout is not a deadline for the entire command. Spring Shell has no single property that automatically limits all work inside a command.

## 2. Designing a Time Budget for a Command

Before configuring individual layers, decide the maximum time operators are willing to wait. Illustrative example:

| Activity | Budget |
| --- | ---: |
| Entire sync command | 30 seconds |
| Acquiring connection from pool | 2 seconds |
| Single SQL query | 5 seconds |
| Establishing HTTP connection | 2 seconds |
| Waiting for HTTP response | 5 seconds |
| Processing and writing results | Remaining time |

These numbers illustrate how to allocate a budget, not default values suitable for every application. If a command calls three APIs sequentially, total time can exceed a single request's read timeout. Account for call counts, retries, backoff, and result processing time.

When a command has multiple steps, use a shared deadline. After each step, compute remaining time rather than resetting the full initial timeout. Use `System.nanoTime()` to measure elapsed intervals because this clock does not jump when the OS adjusts wall-clock time:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

long deadlineNanos =
        System.nanoTime() + Duration.ofSeconds(30).toNanos();

long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new TimeoutException("Command timed out");
}
```

Resource-layer timeouts should be shorter than or equal to the command's remaining time. An overall deadline still needs to be checked between steps because individual timeouts do not automatically add up to an overall limit.

## 3. Configuring HTTP Client Timeouts

Spring Boot 3.4 provides unified properties for auto-configured HTTP clients. Two commonly used properties are connect-timeout and read-timeout:

```yaml
spring:
  http:
    client:
      connect-timeout: 2s
      read-timeout: 5s
```

connect-timeout limits connection establishment time. read-timeout limits waiting to read the response according to the chosen HTTP client's implementation. Spring Boot can auto-detect Apache HttpClient, Jetty, Reactor Netty, JDK HttpClient, or the Simple JDK client depending on classpath dependencies. Therefore, verify the semantics and limits of the request factory in use. You can select the factory with spring.http.client.factory when needed. <Link url="https://docs.spring.io/spring-boot/3.4/reference/io/rest-client.html" title="Calling REST Services — Spring Boot 3.4"/>.

Using the `RestClient.Builder` provided by Spring Boot:

```java
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class InventoryClient {

    private final RestClient restClient;

    public InventoryClient(RestClient.Builder builder) {
        this.restClient = builder
                .baseUrl("https://inventory.example.test")
                .build();
    }

    public InventoryItem findItem(String itemId) {
        return restClient.get()
                .uri("/items/{id}", itemId)
                .retrieve()
                .body(InventoryItem.class);
    }
}
```

The builder is configured by Spring Boot with an appropriate request factory. The shared properties above apply to auto-configured clients. If one integration requires different timeouts, build a dedicated request factory using ClientHttpRequestFactoryBuilder and ClientHttpRequestFactorySettings instead of changing global timeouts for all clients. ClientHttpRequestFactorySettings was introduced in Spring Boot 3.4.0 and supports withConnectTimeout(...) and withReadTimeout(...). <Link url="https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/http/client/ClientHttpRequestFactorySettings.html" title="ClientHttpRequestFactorySettings API"/>.

## 4. Understanding HTTP Timeout Limits

Connect timeout and read timeout are not necessarily the maximum duration for the entire request. A request can connect quickly yet wait a long time for the server to process; a streaming response may send periodic chunks and not trigger a read timeout as measured between reads.

If you need to cap total duration for a single request or a chain of requests, enforce a deadline at the service layer. Also check timeouts on proxies, load balancers, and target APIs. DNS lookup, TLS handshake, connection pool acquisition, and redirects may have separate rules depending on the HTTP client.

With Reactor Netty-based WebClient, configuration may involve connect timeout and ReadTimeoutHandler; this differs from blocking RestClient. Do not copy configuration from one HTTP implementation to another without checking the corresponding API. <Link url="https://docs.spring.io/spring-boot/3.4/how-to/http-clients.html" title="HTTP Clients — Spring Boot 3.4"/>.

## 5. HikariCP Connection Acquisition Timeout

When using HikariCP, connection-timeout limits how long a thread waits to borrow a connection from the pool. If the pool has reached maximum-pool-size and no idle connection is available, the borrow call waits at most this duration before throwing SQLException.

Example:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 10
      connection-timeout: 3000
      validation-timeout: 1000
```

Both timeout values in HikariCP configuration are in milliseconds:

- connection-timeout: 3000: wait at most 3 seconds to borrow a connection from the pool.
- validation-timeout: 1000: limits how long connection liveness validation may take.

validation-timeout must be less than connection-timeout. Spring Boot binds these properties into the Hikari datasource configuration. <Link url="https://docs.spring.io/spring-boot/3.4/appendix/application-properties/" title="Common Application Properties — Spring Boot 3.4"/> · <Link url="https://github.com/brettwooldridge/HikariCP/wiki/Configuration" title="HikariCP Configuration"/>.

Do not confuse Hikari's connection-timeout with TCP handshake or database login time. Physical connection setup time also depends on the JDBC driver and network settings. Login/socket timeout options are usually passed via driver properties or JDBC URLs, and property names vary across PostgreSQL, MySQL, Oracle, and other drivers.

## 6. JDBC Query Timeout

Spring Boot supports spring.jdbc.template.query-timeout to configure the maximum execution time for statements run by JdbcTemplate:

```yaml
spring:
  jdbc:
    template:
      query-timeout: 5s
```

Without a unit suffix, Spring Boot interprets the value as seconds. The default uses the JDBC driver's default configuration. JdbcTemplate applies query timeout to JDBC statements via Statement.setQueryTimeout(...); whether a query is actually interrupted depends on the driver and database. <Link url="https://docs.spring.io/spring-boot/3.4/appendix/application-properties/" title="Common Application Properties — Spring Boot 3.4"/> · <Link url="https://docs.spring.io/spring-framework/docs/6.2.6/javadoc-api/org/springframework/jdbc/core/JdbcTemplate.html" title="JdbcTemplate API — Spring Framework 6.2"/>.

Example using JdbcTemplate:

```java
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderRepository {

    private final JdbcTemplate jdbcTemplate;

    public OrderRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public List<String> findPendingOrderIds() {
        return jdbcTemplate.query(
                "select id from orders where status = ?",
                (rs, rowNum) -> rs.getString("id"),
                "PENDING");
    }
}
```

If a query timeout is applied within an active transaction, the transaction's remaining time can override JdbcTemplate's default timeout. As a result, a query near the end of a transaction may receive a shorter timeout than the global setting.

## 7. JPA Query Timeout

With JPA, you can set the jakarta.persistence.query.timeout query hint. The hint value is specified in milliseconds:

```java
List<Customer> customers = entityManager
        .createQuery(
                "select c from Customer c where c.status = :status",
                Customer.class)
        .setParameter("status", CustomerStatus.ACTIVE)
        .setHint("jakarta.persistence.query.timeout", 3000)
        .getResultList();
```

This hint asks the provider to limit the query to roughly 3 seconds. However, Jakarta Persistence allows providers or databases not to enforce the hint. Check Hibernate or your active provider and test against the actual deployment database. Do not treat JPA query hints as a guaranteed cancellation mechanism across all DBMSs. <Link url="https://jakartaee.github.io/persistence/latest-nightly/nightly.html" title="Jakarta Persistence — Query Timeout Hint"/>.

## 8. Transaction Timeout

Spring supports transaction timeouts via @Transactional(timeout = ...). The unit is seconds:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderUpdateService {

    @Transactional(timeout = 10)
    public void updateOrderStatus(String orderId) {
        // Read and update data inside a short transaction.
    }
}
```

Transaction timeout applies when a new transaction is started with propagation REQUIRED or REQUIRES_NEW. The transaction manager and underlying resource must support timeouts to bound operations. With JDBC, Spring can propagate remaining transaction time to statements, helping queries inside the transaction stay within the remaining budget. <Link url="https://docs.spring.io/spring/reference/6.2/data-access/transaction/declarative/annotations.html" title="Using @Transactional — Spring Framework 6.2"/>.

Transaction timeout does not automatically bound HTTP calls, CPU loops, or the entire command. Avoid opening a transaction and holding it across a multi-minute task. Split work into steps, each using a short transaction to update data and record checkpoints.

## 9. Timeouts for Long-Running Tasks

A command might generate a report, sync thousands of records, or perform work taking several minutes. If the command runs synchronously on the shell thread, operators cannot enter other commands while waiting.

There are two structural options:

- **Bounded wait:** the command submits work to an executor, waits for the result up to a deadline, then returns the result or reports a timeout.
- **Background job:** the command creates a job and returns a job ID; operators use other commands to check status or request cancellation. This suits long tasks needing progress tracking.

Spring provides TaskExecutor and ThreadPoolTaskExecutor to manage asynchronous execution. Use bounded thread pools and bounded queues to avoid accepting unbounded work when the system is overloaded. <Link url="https://docs.spring.io/spring-framework/reference/6.2/integration/scheduling.html" title="Task Execution and Scheduling — Spring Framework 6.2"/>.

## 10. Configuring a Bounded Executor

Example creating a dedicated executor for long-running tasks:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class TaskExecutionConfiguration {

    @Bean("longTaskExecutor")
    ThreadPoolTaskExecutor longTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("long-task-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

The settings above are examples. Choose thread counts based on CPU capacity, database connection pool size, and external API limits. If the executor receives more tasks when threads and queue are full, the rejection policy may throw TaskRejectedException; the command should report that the system is busy instead of silently dropping work.

## 11. Waiting on a Future with Timeout and Requesting Cancellation

Future.get(timeout, unit) limits how long the calling thread waits for a result. When time expires, the method throws TimeoutException. Call cancel(true) to request interrupting the running thread:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ReportCommands {

    private final ThreadPoolTaskExecutor longTaskExecutor;
    private final ReportService reportService;

    public ReportCommands(
            @Qualifier("longTaskExecutor") ThreadPoolTaskExecutor longTaskExecutor,
            ReportService reportService) {
        this.longTaskExecutor = longTaskExecutor;
        this.reportService = reportService;
    }

    @ShellMethod(key = "report generate", value = "Generate a report")
    public String generate(
            @ShellOption(value = "--report-id") String reportId) {

        Future<String> task =
                longTaskExecutor.submit(() -> reportService.generate(reportId));

        try {
            return task.get(10, TimeUnit.MINUTES);
        }
        catch (TimeoutException ex) {
            task.cancel(true);
            throw new IllegalStateException(
                    "Report generation task exceeded the allowed time", ex);
        }
        catch (InterruptedException ex) {
            task.cancel(true);
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Report generation command was interrupted", ex);
        }
        catch (ExecutionException ex) {
            throw new IllegalStateException("Unable to generate report", ex.getCause());
        }
    }
}
```

This example caps how long the command waits for the report at 10 minutes. In a real application, load this duration from configuration and compute it from the remaining deadline if the command has multiple steps.

## 12. Task Cancellation Must Be Cooperative

Future.cancel(true) sends an interrupt request. It does not forcibly kill a running thread. The task must check interrupt status and exit at safe points:

```java
import java.util.concurrent.CancellationException;

import org.springframework.stereotype.Service;

@Service
public class ReportService {

    public String generate(String reportId) {
        // loadBatches and processBatch are application business methods.
        for (ReportBatch batch : loadBatches(reportId)) {
            if (Thread.currentThread().isInterrupted()) {
                throw new CancellationException("Report generation was cancelled");
            }

            processBatch(batch);
        }

        return "Generated report " + reportId;
    }
}
```

If the task is blocked on I/O, separate timeouts for HTTP or the database are required. Interrupts do not guarantee every JDBC driver or HTTP client will abort an in-flight request immediately. Query timeouts, socket/read timeouts, and driver cancellation mechanisms must still be configured.

When catching InterruptedException, restore the interrupt flag via Thread.currentThread().interrupt() before throwing or exiting. Never swallow an interrupt and continue running work.

## 13. Data Safety on Timeout or Cancellation

A timeout only indicates that the command did not receive a result within the allowed time. It does not prove the remote operation did not happen. For example, a server might have received a deploy request, written data, and simply responded slowly.

For commands with side effects:

- Use an operation ID or idempotency key to prevent duplicate execution if users retry.
- Persist job states such as QUEUED, RUNNING, SUCCEEDED, FAILED, CANCEL_REQUESTED, CANCELLED.
- Record checkpoints after each batch so work can resume or completed portions can be identified.
- Mark CANCELLED only after the worker confirms it has stopped at a safe point.
- After a timeout, provide a status lookup command instead of encouraging immediate re-runs.

Never hold a database transaction open while calling remote APIs or waiting for user input. Separate state updates, external calls, and result persistence into clearly bounded steps.

## 14. Retries Must Stay Within the Deadline

Retries can overcome transient network failures, but if each retry receives a full timeout, total time can far exceed the command limit.

For example, a request with a 5-second read timeout and 3 retries can block for over 15 seconds, not counting backoff delays. Therefore:

1. Set an overall deadline for the command.
2. Before each retry, compute remaining time.
3. Send the request only if enough budget remains.
4. Use bounded backoff and avoid retrying once the deadline has passed.
5. Do not retry validation errors, authentication failures, or non-idempotent operations without deduplication safeguards.

Timeouts and retries must be designed together. Increasing timeouts does not always make a system more reliable; sometimes it just ties up threads and connections longer.

## 15. Displaying Timeouts in Spring Shell

Error messages should tell operators which operation timed out, what limit applied, and how to check status:

```text
Unable to fetch order list: query exceeded 5 seconds.
Try narrowing your filters or checking database status.
```

For long-running jobs:

```text
Task report-2026-004 has not finished after 10 minutes.
Job ID: job-7f31
Cancellation requested. Use job status job-7f31 to check status.
```

Do not display stack traces, JDBC URLs, tokens, or sensitive information. For commands invoked from scripts/CI, map timeouts to failure results and non-zero exit codes via the application's exit-code mechanism; merely printing an error message while returning a success code misleads automation.

## 16. Testing Timeouts

Tests must prove timeouts are enforced at the right layer:

| Scenario | How to Test |
| --- | --- |
| HTTP connect timeout | Use an endpoint or mock server that does not accept connections within the limit |
| HTTP read timeout | Use a mock server delaying the response body |
| Pool acquisition timeout | Exhaust all connections in the pool, then request one more |
| JDBC query timeout | Run a long-running SQL query on a database supporting cancellation |
| JPA query hint | Verify whether the actual provider enforces or ignores the hint |
| Transaction timeout | Run an operation exceeding the limit inside a new transaction |
| Task deadline | Use a simulated slow task and verify the command errors within the expected window |
| Cancellation | Verify the worker observes the interrupt, stops at a checkpoint, and updates status |

Do not check only the exception. Measure actual elapsed time, verify connections are returned to the pool, transactions roll back appropriately, and tasks stop writing data after cancellation is reported.

## 17. Common Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| HTTP request waits long despite connect timeout | Server accepted connection but responded slowly | Set read timeout and overall deadline |
| Connection pool exhausted | Threads hold connections too long or pool is too small | Check connection hold time, pool sizing, and pool acquisition timeout |
| Query runs longer than expected | JDBC driver does not support or enforce query timeout | Check driver/database and run an integration query test |
| Transaction timeout has no effect | No new transaction was started or manager lacks timeout support | Check propagation, transaction manager, and proxy |
| Command reports timeout while worker keeps running | Worker ignores interrupts or is stuck in un-timed I/O | Add cancellation checkpoints and resource timeouts |
| Retries drag on indefinitely | Each attempt receives a fresh full timeout | Use a shared deadline and cap retry count |
| Users rerun timed-out operations | Unclear whether server applied side effects | Use operation IDs, idempotency, and a status lookup command |
| Thread pool starves resources | Unbounded queue or accepting too many jobs | Set bounded queues, concurrency limits, and handle task rejection |

## 18. Comprehensive Practice Exercise

Build a CLI with an inventory sync command synchronizing data from an API and a database:

1. Set HTTP connect timeout to 2 seconds and read timeout to 5 seconds.
2. Set Hikari pool acquisition timeout to 3 seconds and validation timeout to 1 second.
3. Set JDBC query timeout to 5 seconds.
4. Set transaction timeout to 10 seconds for short update operations.
5. Create an executor with bounded threads and queue for long sync work.
6. Set a 30-second overall deadline for the one-shot sync command.
7. Compute remaining time before every API call, query, and retry.
8. When the deadline expires, call cancel(true) and let the worker stop at a checkpoint.
9. Persist job ID, status, and checkpoints so operators can inspect them.
10. Write integration tests for slow HTTP, slow queries, exhausted pool, and cancelled tasks.

## 19. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Timeout taxonomy | Distinguish connect, read, pool, query, transaction, and task timeouts |
| HTTP | Configure and test RestClient/WebClient timeouts for the actual client |
| Database pool | Distinguish pool wait from physical connection opening |
| JDBC/JPA | Set query timeouts and understand driver/provider limitations |
| Transaction | Use transaction timeouts for new, short transactions |
| Task execution | Use bounded executors and deadlines for long-running tasks |
| Cancellation | Understand interrupts are cooperative requests, not forced kills |
| Deadline | Share one time budget across steps and retries |
| Operations | Display clear timeouts, support job lookup, and protect side effects |
| Testing | Verify timing, rollbacks, connection return, and worker stop |

## References

- [Spring Boot 3.4 — Calling REST Services](https://docs.spring.io/spring-boot/3.4/reference/io/rest-client.html)
- [Spring Boot 3.4 — HTTP Clients](https://docs.spring.io/spring-boot/3.4/how-to/http-clients.html)
- [Spring Boot 3.4 — Common Application Properties](https://docs.spring.io/spring-boot/3.4/appendix/application-properties/)
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP/wiki/Configuration)
- [Spring Framework 6.2 — JdbcTemplate API](https://docs.spring.io/spring-framework/docs/6.2.6/javadoc-api/org/springframework/jdbc/core/JdbcTemplate.html)
- [Spring Framework 6.2 — Using @Transactional](https://docs.spring.io/spring/reference/6.2/data-access/transaction/declarative/annotations.html)
- [Spring Framework 6.2 — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/6.2/integration/scheduling.html)
- [Jakarta Persistence — Query Timeout Hint](https://jakartaee.github.io/persistence/latest-nightly/nightly.html)
