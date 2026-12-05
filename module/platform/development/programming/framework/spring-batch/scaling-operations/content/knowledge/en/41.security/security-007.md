# Never Log Tokens When Operating Distributed Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Identify **access tokens, refresh tokens, API keys, session cookies, passwords, client secrets, signed URLs, connection strings containing credentials**, and other secrets that must never enter logs, traces, metrics, or metadata.
- Understand why risks multiply when **multi-threaded steps, parallel steps, partitioning, remote chunking/partitioning**, multiple worker JVMs, and Kubernetes environments share a logging pipeline.
- Distinguish data safe to log for **job observability** (application-controlled job names, statuses, record counts, durations, classified error codes) from **secrets that must be stripped** from every recording path.
- Keep tokens out of `JobParameters`, `JobExecutionContext`, `StepExecutionContext`, partition manifests, broker payloads, and command-line arguments.
- Use secret providers/workload identities and the **least-privilege** principle so workers fetch credentials when needed instead of passing tokens through metadata and logs.
- Write Java 17/Spring Batch 5.x code with **SLF4J allowlist logging, safe listeners, HTTP clients that do not dump headers/bodies**, and proper MDC management when thread pools reuse threads.
- Understand the limits of **regex masking**: it is only a fallback layer, not a substitute for stopping secrets from being logged at the source.
- Design JUnit 5 tests using **synthetic tokens**, log capture, and checks for exceptions, MDC, structured JSON, HTTP debug output, retries, and restarts.
- Establish an incident response workflow when a token has appeared in logs: restrict access, revoke/rotate, scope exposure, preserve evidence, and handle dispersed copies.
- Preserve **troubleshooting capability, throughput, retry/restart, and business correctness** without sacrificing information security.

## 1. Real-World Problem: One Log Line Exposes All Worker Permissions

The **SPRING_BATCH_SCALING_OPERATIONS** module focuses on scaling Spring Batch for high data volumes through multi-threaded steps, parallel steps, partitioning, and distributed models. As worker counts rise, the number of processes, threads, messages, and log collection points rises with them.

Suppose a worker needs an access token to call an order validation service. A developer adds:

~~~java
// ANTI-PATTERN – never use this with a real token.
log.info("Starting worker, token={}", accessToken);
~~~

In production, this line does not stay inside a single process console. It can spread across:

~~~mermaid
flowchart LR
    W["Spring Batch worker"] --> O["stdout / log file"]
    O --> F["Log agent / sidecar"]
    F --> C["Centralized log collector"]
    C --> I["Index / dashboards / alerts"]
    C --> A["Archive / backup"]
    I --> X["Users, integrations, exports"]
~~~

If the token is still valid, anyone able to read that log line may gain the opportunity to exercise the permissions it represents. Masking the token in the dashboard UI **does not** prove the original entry in the collector, archive, or alerts was deleted or protected.

**Core rule:** Never write tokens to logs at the source. Design observability around **explicitly allowlisted safe fields**, instead of dumping objects and hoping a masking layer catches every secret format.

## 2. What Does "Token" Cover in This Lesson?

| Data Type | Structural Example (Not a Real Value) | Why Is It Sensitive? |
| --- | --- | --- |
| OAuth access token | Header `Authorization: Bearer [REDACTED]` | Grants API permissions during its validity window |
| OAuth refresh token | Field `refresh_token` | Can mint new access tokens; often longer-lived and more sensitive |
| API key | `X-API-Key` / `api_key` | Permissions follow the key's scope/quota |
| Client secret | `client_secret` | Allows applications to authenticate to an identity provider |
| Session cookie | `Cookie` / `Set-Cookie` | Enables session reuse/hijacking |
| Signed URL | URL carrying signature/access query params | Self-authorizing URL, even without an Authorization header |
| DB password / JDBC credentials | `spring.datasource.password` | Access to business databases / `JobRepository` |
| Broker credentials | SASL password, connection secret | Permission to publish/consume queues/topics |
| Private key / certificate key | PEM private key, service account key | Can sign payloads or impersonate workload identity |
| Secret-bearing request body | JSON holding password, OTP, token | Can leak through body logging/exceptions |
| One-time setup token | Enrollment/bootstrap token | Even short-lived, usable within its validity window |

**Never use "the token only lives 5 minutes" to justify logging it.** Collectors can retain logs for months; an attacker watching alerts in real time can still exploit the token during those 5 minutes.

### Classification by Purpose

- **Secret:** never log its value; you may log the *secret type* or a non-disclosing error code.
- **Restricted identifier:** `jobExecutionId`, `partitionName`, tenant/reference IDs may be needed for investigation, subject to authorization and data policies. Never put PII-bearing identifiers into metric labels.
- **Allowed observability data:** fixed application step names, `BatchStatus`, controlled `ExitStatus`, read/write/skip/rollback counts, HTTP status codes, latency, and error categories.
- **Business payload:** not synonymous with a token, yet may still contain personal/confidential data; **do not dump** by default.

### Never Log Partial, Hashed, or Encoded Tokens Without Justification

Do not arbitrarily log the first/last 8 characters, Base64, or SHA-256 of a token and call it "safe." A token prefix can reveal structure; a deterministic hash becomes a **secret correlation identifier**, enabling brute-force matching against low-entropy token sets. When correlation is needed, generate a **dedicated request ID/trace ID** unrelated to the secret.

## 3. Threat Model for a Multi-Machine Job

In a distributed job, tokens can cross multiple trust boundaries:

~~~mermaid
flowchart TD
    A["Scheduler / JobLauncher"] --> B["JobRepository"]
    A --> M["Manager"]
    M --> Q["Broker / Middleware"]
    Q --> W1["Worker JVM A"]
    Q --> W2["Worker JVM B"]
    W1 --> S["External API / DB"]
    W2 --> S
    W1 --> L["Logs / traces / metrics"]
    W2 --> L
    M --> L
    Q --> DLQ["DLQ / retained messages"]
    B --> BK["Metadata backup"]
    L --> OBS["Central logging + archives"]
~~~

Primary risks:

1. **Multiple write points:** one debug line in a worker can be replicated across log agents, exporters, tracing, and alerts.
2. **Asymmetric read permissions:** a developer might lack Secret Manager access yet still view log dashboards.
3. **Long retention:** a job runs for minutes, whereas metadata backups and log archives persist much longer.
4. **Remote payloads:** the manager dispatches work to workers over a broker; any secret inside the payload can be recorded on retries or DLQs.
5. **Crashes/exceptions:** stack traces, exception messages, framework debug logs, or dumps can expose headers/queries.
6. **Thread reuse:** MDC carrying tokens or sensitive tenant data can remain on a thread when the worker processes the next item.
7. **Restarts/rolling deploys:** old metadata and logs from retired nodes linger even after secret rotation.

### Protection Goals

- Workers receive only **least-privilege permissions** needed for their work.
- Tokens live only inside the runtime needing them—never shipped through metadata/messaging when they can be fetched securely.
- Zero secrets in logs, metric labels, tracing baggage, task parameters, file paths, exception payloads, or operational reports.
- When tokens rotate, workers fetch new tokens per lifecycle while retries/restarts stay business-correct.

## 4. Common Leak Locations in Spring Batch

| Location | How It Leaks | How to Avoid |
| --- | --- | --- |
| `JobParameters` | `toString`/logging or persisted in `BATCH_JOB_EXECUTION_PARAMS` | Store only safely classified snapshot IDs/manifest keys, never tokens |
| `JobExecutionContext` | Serialized into `BATCH_JOB_EXECUTION_CONTEXT`; debug dumps | Store safe references, minimal checkpoints |
| `StepExecutionContext` | Partition state/restart metadata; custom `toString` | Never store access tokens, API keys, or signed URLs |
| `StepExecution` / `JobExecution` | Logging the entire object or nested contexts | Log allowlisted fields: IDs/statuses/counters |
| `ItemReader` / `ItemProcessor` | Logging input items/payloads with embedded credentials | Log counts/error categories, never dump items |
| `ItemWriter` | Logging request bodies/SQL bindings | Log only operation type, SQLSTATE, affected row counts |
| HTTP client | `Authorization`, `Cookie` headers, URL queries, raw bodies | Disable wiretap/raw logging; never log request objects |
| JDBC/Hikari | URLs with passwords/queries, driver debug, bind values | Keep passwords out of JDBC URLs, restrict SQL parameter logging |
| Remote partition request | Message headers/context carrying secrets | Workers fetch their own tokens; messages carry only safe identifiers |
| Remote chunk request | Item payloads containing secrets or full HTTP DTOs | Sanitized contracts, schema allowlists, encryption/retention |
| Broker retry/DLQ | Writing raw messages/headers to troubleshooting logs | Log message ID/type/status; restrict payload viewing rights |
| Listeners | Logging `Throwable`, `ExitStatus.exitDescription`, or context | Log normalized error codes, never raw exception messages |
| Structured logging/MDC | `MDC.put("token", ...)` with encoder dumping all MDC keys | Keep only safe correlation fields in MDC; clean up after scope |
| Tracing/APM | `http.request.header.authorization`, full URLs, request bodies | Never capture secrets in span attributes/events/baggage |
| CI/test reports | JUnit failures printing raw requests/fixtures | Use synthetic tokens and sanitizers; never store real-secret fixtures |
| Kubernetes events | Command args/env dumps, application startup output | Never pass tokens on command line; protect runtime configs |

**"Having no direct log statement" does not guarantee safety.** An HTTP library set to `DEBUG/TRACE` can log the Authorization header on its own without application code calling a logger.

## 5. Never Put Tokens into JobParameters

`JobParameters` identify a `JobInstance` and hold job launch arguments; in a JDBC `JobRepository`, they are **persisted** for auditing and restarts. They may also surface in logs, `toString()`, or admin endpoints depending on the application.

~~~java
// ANTI-PATTERN: token becomes a persisted job parameter.
JobParameters unsafe = new JobParametersBuilder()
        .addString("accessToken", token, true)
        .addString("snapshotId", "snap-demo", true)
        .toJobParameters();
~~~

Even with `identifying=false`, the parameter value can still be persisted in metadata. Flipping the flag does not make a token safe.

### What Should JobParameters Contain?

~~~java
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.JobParametersBuilder;

JobParameters safeParameters = new JobParametersBuilder()
        .addString("snapshotId", "snapshot-demo-001", true)
        .addString("sourceType", "orders", false)
        .toJobParameters();
~~~

`snapshotId` and `sourceType` here are dummy values classified as **non-sensitive**. In production, even snapshot IDs or customer names may be restricted data; apply data policies accordingly. Tokens belong neither in job parameters nor disguised under another parameter name like `trackingId`.

### Job APIs and Command Lines

- Never pass `--accessToken=...` via command-line args when launching Spring Boot; command lines can show up in process listings and operational logs.
- Never use URL query `?access_token=...` on job-launch endpoints; URLs get recorded in access logs and proxies.
- Never allow callers to smuggle an "embedded token" inside `JobParameters` under arbitrary fields and log the whole request.
- Use scheduler/worker identities to authorize launches and downstream calls, decoupled from business parameters.

## 6. Never Store Tokens in ExecutionContext or Partition Manifests

`ExecutionContext` stores **recovery state**, not secrets. With a PostgreSQL/JDBC JobRepository, state is serialized into metadata tables and can survive across restarts, exports, and backups.

~~~java
// ANTI-PATTERN: persisted and easily dumped during debugging.
stepExecution.getExecutionContext()
        .putString("bearerToken", accessToken);
~~~

Safer design:

~~~java
// Store non-secret data sufficient to reconstruct the work.
stepExecution.getExecutionContext()
        .putString("snapshotId", "snapshot-demo-001");
stepExecution.getExecutionContext()
        .putLong("startInclusive", 1001L);
stepExecution.getExecutionContext()
        .putLong("endExclusive", 2001L);
~~~

Keys like `snapshotId`, `startInclusive`, and `endExclusive` enable accurate restarts/partitioning without recording tokens. When a worker restarts, it requests fresh credentials from the secrets management system.

### Remote Partitioning

When a `Partitioner` builds context maps for multiple workers, include only assignment metadata such as **partition name, immutable input key/range, and snapshot version**. Never send `Authorization`, `client_secret`, or signed URLs inside `StepExecutionRequest`/payloads that managers might log or brokers retain.

### Signed URLs Are Also Tokens

An object-storage URL with a query signature and expiration is itself a bearer credential. If signed URLs must be used, never persist the raw URL in `ExecutionContext`/JobParameters and never log `URI.toString()`. Prefer object keys combined with a least-privilege worker identity. If the workflow cannot avoid signed URLs, apply a dedicated security-reviewed storage/transport mechanism rather than assuming "it's just a path."

## 7. Secret Providers on Workers: Provision Credentials Just-in-Time

A common design:

~~~mermaid
sequenceDiagram
    participant J as JobRepository
    participant M as Manager
    participant W as Worker
    participant P as Secret Provider / Workload Identity
    participant A as Downstream API
    M->>J: Store snapshotId, partition state (no token)
    M->>W: Dispatch input key / partition ID
    W->>P: Request token by identity + scope
    P-->>W: Short-lived token (over secure channel)
    W->>A: Authorization header (never logged)
    A-->>W: HTTP status
    W->>J: Update progress/checkpoint (no token)
~~~

Principles:

- Each worker has a securely managed **workload identity** or bootstrap credential; the manager never distributes raw downstream tokens.
- Credentials carry the **minimum scope/TTL** for the APIs that worker needs.
- The provider supports refresh/rotation and contract-defined retries on expiration; 401 auth errors must not be retried infinitely with an expired token.
- Developers must not add secrets to logs to "verify refresh works"; monitor **token source category/refresh outcome**, never token values.
- Secret Manager/Vault/IAM permissions must prevent worker A from fetching tokens belonging to tenants or services A is not assigned to handle.

### Java Interface: No Accidental Token Logging

~~~java
public interface AccessTokenProvider {
    // Returns a token for an authorized scope based on workload identity.
    String obtainForScope(String audience);
}
~~~

A clean interface alone does not make `String` memory-safe. Java Strings can linger on the heap until GC and show up in crash dumps/debuggers. **Primary defenses remain access control, short lifetimes, zero persistence, and zero logging.** Do not claim `char[]` wipes every copy, since HTTP clients commonly convert values internally.

### Never Stuff Tokens into a Mutable Singleton Field to "Optimize"

A singleton holding a `currentAccessToken` field shared across multiple tenants/scopes easily causes cross-tenant token mix-ups under multi-threaded/parallel steps. The secret provider should manage caches safely keyed by scope/audience/workload with explicit expiration/refresh. Never use `ThreadLocal` for long-lived token caching, especially when thread pools reuse threads.

## 8. Write SLF4J Logs Using an Allowlist, Never Log Whole Objects

**Allowlist logging** means each log event records only fields explicitly vetted as safe. Do not stringify Java objects hoping all nested fields are masked.

~~~java
// ANTI-PATTERN: request or jobExecution may contain tokens.
log.debug("HTTP request={}", request);
log.info("Job execution={}", jobExecution);
log.warn("Failed context={}", stepExecution.getExecutionContext());
~~~

Better example:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SafeBatchEvents {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeBatchEvents.class);

    public void recordStepCompleted(
            String stableStepType,
            long readCount,
            long writeCount,
            String normalizedStatus) {

        // stableStepType and normalizedStatus must come from
        // fixed enumerations, never free-form input text.
        LOG.info(
                "event=batch_step_completed step_type={} " +
                "status={} read_count={} write_count={}",
                stableStepType,
                normalizedStatus,
                readCount,
                writeCount);
    }

    public void recordDownstreamCall(
            String fixedServiceName,
            String fixedOperation,
            int httpStatus,
            long elapsedMillis) {

        LOG.info(
                "event=downstream_call service={} operation={} " +
                "http_status={} elapsed_ms={}",
                fixedServiceName,
                fixedOperation,
                httpStatus,
                elapsedMillis);
    }
}
~~~

### Verify the *Values* of Allowlisted Fields Too

A field named `operation` sounds safe, yet if populated from a full URL or request body it can still leak a token. Supply only **controlled** service/operation names like `orders-api`/`fetchSnapshot`; never pass raw URLs, SQL, request headers, response bodies, or exception messages.

### Parameterized Logging Is Not a Sanitizer

`log.info("token={}", token)` still exposes the token despite using the `{}` placeholder. Placeholders defer string formatting; they **do not** mean the logger automatically redacts arguments.

## 9. Never Log Exception Messages or Stack Traces Blindly

Exceptions thrown by HTTP clients, JDBC drivers, identity providers, and serializers can contain:

- Request URLs with signed query strings.
- Full response bodies containing `access_token` or `client_secret` fields.
- `Authorization`/`Cookie` headers if middleware embeds them in exceptions.
- JDBC URLs containing usernames/passwords or SQL literals holding secrets.
- User-controlled input data that itself contains secrets.

~~~java
// ANTI-PATTERN: e.getMessage() or Throwable toString
// may include unsanitized requests/URLs/headers/data.
log.error("Call failed: {}", exception.getMessage());
log.error("Call failed", exception);
~~~

Replace with **safe error classification** and log only approved fields:

~~~java
import java.io.IOException;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.CannotAcquireLockException;

public final class SafeFailureReporter {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeFailureReporter.class);

    public static String category(Throwable failure) {
        if (failure instanceof CannotAcquireLockException) {
            return "DB_LOCK";
        }
        if (failure instanceof IOException) {
            return "DOWNSTREAM_IO";
        }
        if (failure instanceof IllegalArgumentException) {
            return "INVALID_INPUT";
        }
        return "UNCLASSIFIED";
    }

    public void record(String fixedOperation, Throwable failure) {
        LOG.warn("event=step_failure operation={} error_category={}",
                fixedOperation, category(failure));
        // Never pass failure, failure.getMessage(), or stack traces
        // into logging calls on sensitive paths.
    }
}
~~~

This is a **logging risk reduction** technique, not an excuse to hide diagnostic info needed for troubleshooting. You can keep trace IDs, error codes, HTTP statuses, DB SQLSTATEs (after review), and references to an appropriately permissioned audit store; raw exception details should only be captured via a dedicated, access-controlled/retention-bounded mechanism with tested secret filtering if security policy allows.

### A Logging Framework Trap

In SLF4J, `log.warn("Failed {}", safeId, exception)` treats the trailing `Throwable` argument as an exception and prints its stack trace, even though the format string has only one placeholder. Tests must assert **log events carry no Throwable proxy**, not just check the formatted message string.

## 10. HTTP Clients: Authorization Headers Go Only Downstream, Never to the Logger

Java 17 `java.net.http.HttpClient` example using a token to call an API while logging only HTTP status, duration, and a fixed operation name:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OrdersApiClient {

    private static final Logger LOG =
            LoggerFactory.getLogger(OrdersApiClient.class);

    private final HttpClient httpClient;
    private final URI endpoint;
    private final AccessTokenProvider tokens;

    public OrdersApiClient(
            HttpClient httpClient,
            URI endpoint,
            AccessTokenProvider tokens) {
        this.httpClient = httpClient;
        this.endpoint = endpoint;
        this.tokens = tokens;
    }

    public int postOrderBatch(String jsonPayload)
            throws IOException, InterruptedException {

        String accessToken = tokens.obtainForScope("orders.write");

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(20))
                .header("Authorization", "Bearer " + accessToken)
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(jsonPayload))
                .build();

        long started = System.nanoTime();
        try {
            var response = httpClient.send(
                    request, HttpResponse.BodyHandlers.discarding());

            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);

            LOG.info(
                    "event=orders_api_call service=orders-api " +
                    "operation=postBatch status={} elapsed_ms={}",
                    response.statusCode(),
                    elapsedMs);

            return response.statusCode();
        } catch (IOException failure) {
            LOG.warn(
                    "event=orders_api_failure service=orders-api " +
                    "error_category=IO_FAILURE");
            throw failure;
        }
    }
}
~~~

**Important:** this snippet illustrates **keeping tokens out of application logs**. It does not handle retries, idempotency, rate limiting, token refresh, or HTTP 429/503; design that logic separately to fit batch requirements. The token still exists transiently in the runtime header, yet is never logged or persisted.

### URLs and Headers Must Be Controlled Too

- Never log `endpoint.toString()` if the endpoint can carry queries, credentials, or sensitive paths.
- Never log raw `HttpRequest`, `HttpResponse`, or headers since they can include Authorization/Cookie.
- Never turn on HTTP wire logging in production to "debug retries faster."
- When distinguishing endpoints, log a **fixed route name** or operation enum, not the full URL.
- Never log bodies since JSON may carry credentials and customer data.
- If the underlying HTTP library logs independently, inspect its logger configuration separately; having application code log only status **does not block** unintended wiretapping.

## 11. MDC and Thread Pools: Prevent Data Leaks Across Reused Threads

SLF4J's `MDC` (Mapped Diagnostic Context) attaches correlation fields to a thread's logs. When Spring Batch uses a `TaskExecutor`, the pool can reuse the same thread across multiple chunks, partitions, or steps. Without cleanup, MDC entries from previous work can appear in later logs.

~~~java
// ANTI-PATTERN.
MDC.put("authorization", accessToken);
MDC.put("tenant", rawTenantName);
processChunk();
// Missing cleanup in finally.
~~~

Even if the current encoder hides MDC, tokens inside MDC can later be serialized by another appender or tracer. **Never store tokens in MDC, baggage, or ThreadLocals for logging.**

### Setting Safe Correlation IDs and Always Restoring State

~~~java
import java.util.Objects;
import org.slf4j.MDC;

public final class BatchMdcScope {

    private static final String JOB_EXECUTION_ID =
            "batch.job_execution_id";

    private BatchMdcScope() {}

    public static void withJobExecutionId(
            long jobExecutionId, Runnable action) {

        Objects.requireNonNull(action);

        String previous = MDC.get(JOB_EXECUTION_ID);
        try {
            // Internal numeric ID must be approved by observability policy.
            MDC.put(JOB_EXECUTION_ID,
                    Long.toString(jobExecutionId));
            action.run();
        } finally {
            if (previous == null) {
                MDC.remove(JOB_EXECUTION_ID);
            } else {
                MDC.put(JOB_EXECUTION_ID, previous);
            }
        }
    }
}
~~~

This restores only the key it modified rather than calling `MDC.clear()` globally, avoiding wiping correlation fields belonging to an outer caller. `MDC.clear()` can make sense at boundaries fully owned by the application, yet should not be called blindly where other libraries manage trace fields.

### With TaskExecutor and Thread Switching

- `MDC` is thread-bound; async tasks do not automatically inherit the caller's context.
- If a `TaskDecorator` copies MDC, **filter strictly to safe keys** and clean up when the task finishes.
- Never copy `MDC.getCopyOfContextMap()` wholesale when the map might hold user data or tokens.
- When remote workers live in separate JVMs, pass a **safe correlation ID** in the message contract; never serialize raw MDC.
- Test with a single-thread executor: run task A, then task B, and assert A's key never leaks into B.

### Why Not Log the Entire MDC?

Log patterns with `%X` or JSON encoders that dump all MDC fields automatically can leak a new key added by another team later. Prefer explicit allowlisted keys like `%X{batch.job_execution_id}` once approved, and verify config using synthetic sentinels.

## 12. Spring Batch StepExecutionListener: Log Status, Never Log Context

Listeners commonly track step timing and outcomes. Never log whole `StepExecution` or `JobExecution` objects because nested state, exception/exit descriptions, and custom `toString()` methods may contain sensitive data.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;

public final class SafeStepExecutionListener
        implements StepExecutionListener {

    private static final Logger LOG =
            LoggerFactory.getLogger(SafeStepExecutionListener.class);

    @Override
    public void beforeStep(StepExecution execution) {
        LOG.info(
                "event=batch_step_started step_name={} step_id={}",
                execution.getStepName(),
                execution.getId());
    }

    @Override
    public ExitStatus afterStep(StepExecution execution) {
        LOG.info(
                "event=batch_step_finished step_name={} " +
                "step_id={} status={} read_count={} " +
                "write_count={} skip_count={} rollback_count={}",
                execution.getStepName(),
                execution.getId(),
                execution.getStatus().name(),
                execution.getReadCount(),
                execution.getWriteCount(),
                execution.getSkipCount(),
                execution.getRollbackCount());

        // Do not alter the ExitStatus determined by the step/framework.
        return null;
    }
}
~~~

`StepExecutionListener.afterStep` can return `null` to leave the existing `ExitStatus` untouched. This uses Spring Batch 5.x APIs; in real wiring, register the listener on the step. `step_name` is safe only when controlled by application configuration, not constructed directly from sensitive input.

### Fields Never to Log from StepExecution

- `execution.getExecutionContext().toString()`: holds reader/partition state and may accidentally carry secrets.
- `execution.getJobExecution().getJobParameters().toString()`: metadata may hold sensitive parameters set earlier.
- `execution.getFailureExceptions()`: `Throwable`s may carry headers/bodies/URLs placed there by frameworks/drivers.
- `execution.getExitStatus().getExitDescription()`: error descriptions may hold stack traces or exception text.
- Raw failed item DTOs inside `SkipListener`: may contain tokens alongside business payloads.

Instead, log **classified error codes** and counts; for deep investigation, use trace IDs and properly protected diagnostic stores.

## 13. Logging Configuration: Never Enable Wiretap or Full MDC

Logging configuration must be reviewed at **application, library, and infrastructure levels**. A minimal Logback example limiting unintended Throwable and MDC exposure:

~~~xml
<configuration>
  <appender name="SAFE_CONSOLE"
            class="ch.qos.logback.core.ConsoleAppender">
    <encoder>
      <pattern>
        %d{yyyy-MM-dd'T'HH:mm:ss.SSSXXX} %-5level
        [%thread] %logger{36} - %msg%n%nopex
      </pattern>
    </encoder>
  </appender>

  <logger name="org.apache.hc.client5.http.wire"
          level="OFF"/>
  <logger name="reactor.netty.http.client"
          level="WARN"/>
  <logger name="org.springframework.web.reactive.function.client"
          level="WARN"/>
  <logger name="org.springframework.jdbc.core"
          level="WARN"/>

  <root level="INFO">
    <appender-ref ref="SAFE_CONSOLE"/>
  </root>
</configuration>
~~~

This is solely a **risk-reduction template**, not guaranteed safe across every appender or version. `%nopex` suppresses automatic Throwable stack traces in this Logback pattern; it **does not redact `%msg`**. A log message explicitly printing a token in `%msg` will still leak. Never eliminate all exception logging permanently if systems need forensics; combine error taxonomy, correlation, and **separately protected** detailed logging per policy.

### Practical Configuration Checklist

1. Identify the exact logger categories of the HTTP client actually used (Apache HttpClient 4/5, Reactor Netty, JDK HttpClient, OkHttp, etc.); never assume the four example loggers are exhaustive.
2. Disable wire logging or confirm configuration cannot dump raw Authorization/Cookie/query/body.
3. Never enable broad `TRACE` for `org.springframework.security`, JDBC parameter binding, Spring Integration broker adapters, or HTTP codecs.
4. With JSON encoders, inspect `mdc`, `arguments`, `exception`, and `stack_trace` fields; many encoders behave differently from console patterns.
5. Check stdout, file appenders, async appenders, and remote appenders alike.
6. If an APM agent auto-captures headers/bodies, configure **attribute denylists** at the agent/exporter and test; clean app logs do not guarantee clean traces.
7. Protect configuration/Actuator endpoints; never build an admin endpoint that "dumps config for debugging" containing secrets.
8. Review logging config changes in CI/CD, especially when toggling INFO to DEBUG during incidents.

### Never Treat Regex Masking as the Sole Barrier

If you still use a masking converter/filter to reduce damage, test it against diverse cases. Still, you can never prove it catches every possible secret when data is split across fields, encoded, truncated, or formatted differently.

## 14. JDBC, SQL, and Connection URLs: Keep Secrets Out of Statement Logs

Spring Batch can use JDBC for readers, writers, and `JobRepository`. Common credential leak spots:

~~~java
// ANTI-PATTERN: URL carries secrets in query parameters.
String jdbcUrlWithPassword =
        "jdbc:postgresql://db.internal:5432/orders" +
        "?user=some-user&password=not-a-real-password";

// ANTI-PATTERN: logging the raw URL or exception can leak the secret.
log.info("Connecting to {}", jdbcUrlWithPassword);
~~~

Safe role-based configuration example (passwords are **never** hardcoded in real config files):

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/orders
    username: batch_reader
    password: "[provided securely at runtime]"
    hikari:
      pool-name: orders-source
      maximum-pool-size: 8

logging:
  level:
    org.springframework.jdbc.core: WARN
~~~

`"[provided securely at runtime]"` is a **descriptive placeholder**, not a real credential or injection mechanism. Production uses supported secret injection, workload identity/secret managers, or appropriate credential delivery. Environment variables also risk exposure via process configs, dumps, or diagnostics and must be protected.

### Beware of SQL Bind Values

Parameterized SQL prevents SQL injection, yet `TRACE` logging in JDBC frameworks/drivers can print **bound parameter values**. If a bind parameter is a token, email, tenant ID, or sensitive payload, its value can enter logs despite `?` placeholders.

- Never log `PreparedStatement.toString()` or full SQL with literal values.
- Never turn tokens into query parameters or JDBC URL components.
- Never write `log.debug("params={}", jdbcParams)` for maps containing secrets.
- Audit datasource proxies/P6Spy/log4jdbc/SQL observability plugins if installed; they can log SQL and bindings automatically.
- Hikari metrics such as active/idle/pending **need no** username/password and are far safer for diagnosing connection pressure.

### Spring Batch Metadata Is Not a Password Vault

`BATCH_JOB_EXECUTION_PARAMS` and context tables may be backed up, queried by ops, or exported to QA environments. Database encryption at rest helps, yet **does not make tokens safe to store in metadata**, because applications, DB users, and diagnostic tools can read plaintext via application paths.

## 15. Remote Partitioning and Remote Chunking: Never Ship Secrets in Messages

In distributed Spring Batch, the two common models differ:

- **Remote partitioning:** manager assigns `StepExecution`/partition input keys to workers; workers normally read and process data themselves.
- **Remote chunking:** manager reads items and sends chunk requests; workers process/write and return replies.

Both need auth to DBs/APIs/brokers, yet credentials **should not ride inside message payloads** merely because workers live in separate processes.

### Allowlisted Message Contract

~~~json
{
  "messageType": "PARTITION_WORK_REQUEST",
  "jobExecutionId": 700,
  "stepExecutionId": 704,
  "partitionName": "workerStep:partition0004",
  "snapshotRef": "snapshot-demo-001",
  "inputRange": {
    "startInclusive": 4001,
    "endExclusive": 5001
  }
}
~~~

This is **illustrative JSON**, not necessarily Spring Batch's default wire format. Fields must still be classified before logging; e.g., `snapshotRef` could be sensitive in another domain. Never add `accessToken`, `Authorization`, signed URLs, or secret manager bearer keys.

### If Workers Need Credentials, Who Supplies Them?

Workers use workload identities/secret providers with separate permission policies. Avoid "manager calls Secret Manager once and broadcasts the same token to all workers" unless backed by a security-reviewed secret-broker architecture with proper lifecycle/rotation/auditing; even then, **never log the token**.

### Broker DLQs and Retries

A retried message can land in a broker DLQ, inspection tools, alerts, or diagnostics. If the payload contains a token, a single exception routing to a DLQ persists that token long-term. Security must be enforced in the **message schema**, not only in log lines.

~~~java
// ANTI-PATTERN: listener logs the whole message on failure.
log.error("Remote work failed, message={}", remoteMessage);
~~~

Log instead the message type, safe correlation ID, normalized attempt count, and failure category. Never dump full `MessageHeaders` or broker properties; they can hold auth tokens, tracing baggage, or custom headers.

### Broker Credentials Must Be Protected Too

Never log SASL passwords, broker connection strings containing secrets, certificate private keys, or authentication handshakes. TLS protects data in transit, not plaintext written inside the manager, workers, or log collectors.

## 16. Traces and Metrics: Tokens Can Leak Even Without `log.info`

Observability typically spans three channels (plus correlation context):

| Channel | Useful Signals | Never Attach |
| --- | --- | --- |
| **Logs** | Event type, step type, HTTP status, error category | Tokens, raw headers/bodies, signed URLs, sensitive full exceptions |
| **Metrics** | Chunk duration, retry/rollback counts, queue depth, Hikari pending | Tokens, API keys, customer emails, or item IDs as labels |
| **Traces** | Span kind, service/operation, latency, retry spans | Authorization/Cookie headers, full URLs with secrets, request/response bodies |
| **Baggage/MDC** | Safe correlation ID or trace ID | Tokens, refresh tokens, credentials, unauthorized PII |

### Metrics: Sensitive Data and Cardinality

Do not do this:

~~~java
// ANTI-PATTERN: every token spawns its own time series!
Counter.builder("batch.api.calls")
        .tag("token", accessToken)
        .register(registry)
        .increment();
~~~

Metric backends may retain labels longer than logs; the token becomes part of an **index**. Use bounded-cardinality labels:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class SafeBatchMetrics {

    public SafeBatchMetrics(MeterRegistry registry) {
        Counter.builder("batch.api.calls")
                .tag("service", "orders-api")
                .tag("operation", "submit")
                .register(registry)
                .increment();
    }
}
~~~

This snippet illustrates safe labels; in practice, store the `Counter` once and increment per call rather than registering a meter on every request. Putting `jobExecutionId`/`recordId` in labels also causes high cardinality even though they are not secrets.

### Tracing

- Record only span names such as `orders-api POST`, never full `http.url` when URLs carry signed queries.
- Disable request/response body and sensitive header capture at the instrumentation/agent level.
- Never put tokens into baggage: baggage propagates across HTTP to downstream services and shows up in their logs.
- A span attribute "masked" at the exporter does not prove **local span events/logs or pre-exporter buffers** never held the secret.
- When request correlation is needed, use a trace ID independent of tokens.

## 17. Regex Masking Helps Reduce Damage, Yet Is Never Enough

A filter can replace patterns like `Bearer xyz` with `Bearer [REDACTED]`. This is **defense in depth**; never rely on it as the primary control.

### Ways Tokens Slip Past Masks

1. Header logged as `authorization`, `AUTHORIZATION`, or custom `X-Auth`.
2. Token sits in JSON field `credential`/`session`/`refreshToken` instead of `access_token`.
3. Token sits in a query string, URL-encoded or Base64-encoded.
4. Logger logs half the token in one field and the rest in another.
5. Token sits inside a nested object's `toString()` or stack trace.
6. Log shipper/tracer records the raw entry **before** the masking filter runs.
7. A component uses a JSON encoder while the filter handles only plain text patterns.
8. JWTs split by line breaks/truncation or service-specific token formats.
9. A `Cookie` header carries multiple session tokens in one value.
10. Failed retries trigger raw request logging inside a third-party library outside the app's filter.

### Order of Defense

~~~text
1. Keep secrets out of JobParameters/ExecutionContext/messages.
2. Never log raw request/response/exception objects.
3. Log only allowlisted fields in application code.
4. Disable library wire logs and sensitive tracing capture.
5. Apply redaction/masking as a backup barrier.
6. Restrict access, retention, and exports.
7. Run synthetic secret tests across the entire log pipeline.
8. Rotate/revoke promptly if exposed.
~~~

### When Masking Must Be Used

- Review patterns against the threat model; test casing variations and encodings.
- Test structured fields before serialization if the logger supports it.
- Never log raw secret values inside masking diagnostics to "show what was masked."
- Evaluate memory/CPU overhead under multi-threaded logging.
- Use immutable precompiled patterns or thread-safe implementations; avoid global mutable `lastSeenToken` state that can leak across threads.
- Never claim **100% masking** because you cannot cover every secret format and every logger without restricting data at the source.

## 18. Logging Contract for Chunks, Retries, and Restarts

A scaled job needs enough observability to debug throughput, retries, and restarts **without logging tokens**.

| Event | Fields to Log | Fields NOT to Log |
| --- | --- | --- |
| Job started | job type, safe job execution ID, snapshot category | Full JobParameters, tokens, raw launch request |
| Step started | step type, step execution ID, worker role | Full ExecutionContext, reader credentials |
| Chunk committed | step ID, item count, duration, retry count | Raw items, SQL bind values, auth headers |
| Retry attempt | error category, attempt index, backoff ms, dependency type | Unreviewed exception messages/stacks, raw API responses |
| Worker redispatch | safe partition name, owner epoch, delivery number | Broker message bodies/headers holding secrets |
| API call | fixed operation, status code, duration | Full URL/query, Authorization, Cookie, request body |
| Job failed | JobExecution ID, status, normalized error code | `Throwable.toString`, raw ExitDescription, context secrets |
| Job restarted | same job identity, recovery outcome, checkpoint category | Serialized context, key/secret provider responses |
| Credential refreshed | audience category, success/fail, refresh latency | Old/new tokens, refresh tokens, token hashes |
| Reconciliation | expected/actual counts, mismatch count | Sensitive payload lists in global logs |

### Useful Log Examples

~~~text
INFO event=batch_step_finished step_type=orders-import status=COMPLETED read_count=250000 write_count=250000 rollback_count=0

WARN event=downstream_call_failure service=orders-api operation=postBatch error_category=HTTP_503 attempt=2

INFO event=worker_credential_refresh audience=orders.write result=SUCCESS elapsed_ms=75
~~~

These lines contain zero real secrets. In production, also check which identifiers/metrics are permitted to be shared across tenants and log aggregators.

## 19. Unit Testing: Use Synthetic Tokens and Log Capture to Verify

Never use **real production tokens** to test loggers—there is zero need. Substitute an obvious sentinel string **with no real access**, intentionally placing it inside exception messages or fixtures; tests must assert loggers never emit that string.

JUnit 5 example with Logback `ListAppender` (requires `logback-classic` on test classpath):

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.stream.Collectors;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

class SafeFailureReporterTest {

    // Synthetic value with zero authentication validity.
    private static final String SYNTHETIC_TOKEN =
            "SYNTHETIC-DO-NOT-LOG-TEST-ONLY-7fa2";

    @Test
    void doesNotExposeSecretInsideExceptionMessage() {
        Logger logger = (Logger) LoggerFactory.getLogger(
                SafeFailureReporter.class);

        var captured = new ListAppender<ILoggingEvent>();
        captured.start();
        logger.addAppender(captured);

        try {
            Throwable failure = new IOException(
                    "Authorization: Bearer " + SYNTHETIC_TOKEN);

            new SafeFailureReporter().record(
                    "orders.submit", failure);

            assertFalse(captured.list.isEmpty());

            String messages = captured.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .collect(Collectors.joining("\n"));

            assertFalse(messages.contains(SYNTHETIC_TOKEN));
            assertTrue(messages.contains(
                    "error_category=DOWNSTREAM_IO"));

            // Guard against Throwable attached separately to the event
            // and later serialized by a JSON encoder or another appender.
            assertTrue(captured.list.stream()
                    .allMatch(e -> e.getThrowableProxy() == null));
        } finally {
            logger.detachAppender(captured);
            captured.stop();
        }
    }
}
~~~

**What this test proves:** it proves calling `SafeFailureReporter.record(...)` neither logs raw exception messages nor attaches Throwables to **Logback events within unit-test scope**. It **does not prove** HTTP clients, Spring Batch, brokers, OpenTelemetry, or log collectors are all safe. Those layers require dedicated integration tests.

### Expanding Fixtures Across Secret Shapes

A test suite can inject **synthetic non-real sentinels** into:

- `Authorization: Bearer SYNTHETIC...`, refresh token fields, API key headers.
- `Cookie` or `Set-Cookie`.
- Signed query strings/URLs inside exception messages.
- Nested JSON body field `credentials.accessToken`.
- JDBC URLs containing `password=SYNTHETIC...`.
- Test fixtures where code mistakenly places a sentinel in `ExecutionContext`.
- Broker request/reply/DLQ messages containing sentinels.
- MDC/baggage containing forbidden fields.

Evidence must inspect records **both before and after serializers/appenders/collectors**, not merely formatted Java logger messages, because encoders can automatically append exceptions, arguments, or MDC to JSON.

### Test Allowlists Rather Than Blocking One Single String

If you assert only the absence of one specific sentinel, other code can still leak real tokens in another format. Combine checks across:

1. **Source:** logging APIs never accept raw secret-bearing objects.
2. **Schema:** which fields events allow and which are strictly forbidden.
3. **Data:** sentinels appear in zero output sinks.
4. **Configuration:** wiretap/SQL bind logging/sensitive trace capture are disabled or verified redacted.
5. **Authorization:** viewers of dashboards/log archives do not automatically get credential access.

## 20. Testing MDC Against Leaks Between Tasks on the Same Thread

Multi-threaded Spring Batch is prone to **context cross-contamination** because executors reuse worker threads. A unit test can run two tasks sequentially on **one real thread**.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;

class BatchMdcScopeTest {

    @Test
    void cleansCorrelationKeyOnReusedThread() throws Exception {
        var executor = Executors.newSingleThreadExecutor();
        try {
            var first = executor.submit(() -> {
                BatchMdcScope.withJobExecutionId(101L, () ->
                    assertEquals("101",
                        MDC.get("batch.job_execution_id")));

                // After scope exit, the key added by the scope
                // is no longer retained on the executor thread.
                return MDC.get("batch.job_execution_id");
            });

            assertNull(first.get(5, TimeUnit.SECONDS));

            var second = executor.submit(() ->
                    MDC.get("batch.job_execution_id"));

            assertNull(second.get(5, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(
                    10, TimeUnit.SECONDS));
        }
    }
}
~~~

**Limitation:** this test verifies one safe correlation key. If the application ever placed a raw token into a worker's MDC, you must **fix the source creating that key**; `BatchMdcScope` removing a job ID will not remove a secret field set by another component.

### Test Exceptional Paths Too

Make a task intentionally throw `IllegalStateException` inside `withJobExecutionId(...)`. Even when the task fails, the `finally` block must restore MDC; the subsequent task on that thread must not see the previous job's ID. With structured encoders, verify JSON output adheres strictly to allowlisted fields.

### Remote Workers Do Not Inherit MDC as Java Objects

A worker on another node cannot read the manager's MDC to infer tokens or permissions. Pass a **safe correlation ID** in the message contract; on the worker, populate MDC from an allowlist, clean up in `finally`, and never copy all message headers blindly into MDC.

## 21. Full-Pipeline Integration Testing: From Failure to Log Archive

Application unit tests are just the first layer. To claim "no tokens logged" operationally, test a realistic end-to-end path:

~~~mermaid
flowchart LR
    T["Synthetic token fixture"] --> J["Job + Step listener"]
    J --> H["HTTP/JDBC/Broker libraries"]
    H --> L["Logback encoder / appender"]
    L --> A["Log agent / collector"]
    A --> I["Index + dashboards + alerts"]
    I --> C["Sentinel scan + schema assertion"]
~~~

### Suggested End-to-End Scenario

1. Provision a **non-functional synthetic token** and a mock API/server in an isolated test environment.
2. Run a job Step sending requests via the real HTTP client with an Authorization header carrying the sentinel.
3. Have the mock server return HTTP 503 with a response body intentionally echoing the sentinel.
4. Have the processor/writer throw an exception whose message includes the sentinel.
5. Trigger retry/backoff and listeners; let at least one StepExecution reach FAILED and then restart.
6. Let test middleware/broker generate a redelivered message or DLQ entry with controlled payload.
7. Collect stdout/stderr, file appenders, JSON logs, collector indices, traces, diagnostic events, and alert payloads in the **test environment**.
8. Scan for the synthetic token and validate allowlisted schemas; zero sentinels or secret-bearing headers may appear.
9. Verify logs still retain event type, status, duration, error category, retry count, and safe correlation ID for debugging.
10. Repeat across multi-threaded steps, parallel steps, manager, and multiple worker JVMs—not just a single process.

### Where to Inspect to Avoid False Confidence

- **Before appender:** check event fields/Throwable/MDC.
- **After encoder:** check actual serialized JSON/text emitted.
- **After shipper:** some collectors inject metadata, request bodies, or stack traces.
- **In APM:** trace attributes/events/baggage may be captured independently of logging.
- **In DLQ:** message payloads stay retained even if absent from stdout.
- **In JobRepository:** query test metadata fixtures to spot secrets in params/context; use strictly test data and appropriate read privileges.

**Never inject real tokens into CI/CD** for testing. If a real secret ever leaks into CI logs, treat it as a security incident rather than just deleting the build artifact.

## 22. Token Rotation, Retry, and Restart: Workers Must Acquire Fresh Credentials Safely

Spring Batch jobs can run for hours; access tokens can expire mid-Step. Credential lifecycles must stay **separate** from business checkpoints:

~~~text
T0  Worker runs partition P, reading snapshot V.
T1  Worker obtains token from identity provider.
T2  Worker calls API, writes batch output.
T3  Token expires or is revoked.
T4  Provider refreshes/issues a fresh scoped token.
T5  Worker resumes partition from a valid checkpoint.
~~~

Never store token T1 in `StepExecutionContext` to resume at T5. **Checkpoints store data position**, while the provider issues credentials for the current identity.

### Distinguish Auth Failures from Business Failures

- **401:** token may be expired or lack permissions. Attempt a single controlled refresh if the contract permits; repeated 401s must fail/alert rather than retrying infinitely.
- **403:** usually a permission/scope problem—fail clearly and inspect IAM; never self-elevate worker privileges.
- **429/503:** downstream rate limiting/overload—use backoff, quotas, and bounded concurrency without logging sensitive response bodies/headers.
- **Timeout after POST:** uncertain whether the server committed; retries require idempotency keys/ledgers and validation.
- **Token provider unreachable:** fail/stop per policy; never fall back to hardcoded credentials or tokens scraped from logs/metadata.

### Multi-Threaded Credential Caching

If 32 worker threads detect token expiry simultaneously, they can trigger a "refresh storm" against the provider. Design thread-safe caching/refresh keyed by workload/audience with concurrency limits, without logging tokens to debug synchronization. Measure **refresh count, refresh latency, and result codes**, never raw tokens.

### Restarting on Another Node

When a partition is reassigned to a new worker, that worker must obtain credentials using **its own role and scope**. Never rely on stale tokens serialized inside checkpoints. If the old worker might still be alive, also enforce ownership/fencing to prevent double writes.

## 23. Operating on Kubernetes, Cloud, and Log Collectors

In Kubernetes, container stdout logs can be harvested by node agents and stored outside the cluster. Writing a token to stdout creates copies beyond the application's control.

### Areas to Review

- **Secrets as environment variables:** can leak via diagnostics/process dumps/config inspection if permissions are loose. Never print the full environment at startup.
- **Mounted secret volumes:** restrict file permissions, never print file contents; support rotation where platform/app permit.
- **ServiceAccount/workload identity:** assign least privilege; never share manager permissions across all workers.
- **HTTP ingress/service mesh/proxy logs:** disable logging raw Authorization/Cookie headers or signed queries; manage trace sampling and redaction.
- **`kubectl logs` / central dashboards:** enforce RBAC per project/team/environment; never let unrelated users read logs of privileged services.
- **Core dumps/heap dumps:** can hold tokens in RAM even when apps never log them; encrypt, restrict exports, and enforce short retention.
- **Kubernetes Events and command args:** never pass tokens in command-line launch options.
- **JobRepository backups and broker retention:** keep secrets out of metadata/messages from the start; encryption at rest does not override this principle.
- **Log archives and exports:** avoid copying logs into tickets, emails, chats, or public artifacts without controls.

### Role-Based Permission Pattern

| Component | Least Privilege |
| --- | --- |
| Scheduler | Controlled permission to invoke JobLauncher; needs no downstream tokens |
| Manager | Dispatches partitions/chunks, writes metadata; does not distribute API tokens |
| Worker reader | Reads only assigned snapshot/source scope |
| Worker writer | Writes only required target/table/topic |
| Secret provider client | Requests tokens for exact audience/scope; cannot read all secrets |
| Observability operator | Reads safe metrics/traces; holds no default Secret Manager read access |
| Security incident responder | Scoped investigation permissions under formal workflow and audit |
| Backup/retention service | Stores/encrypts/expires data per policy; never exports secrets arbitrarily |

Never confuse "logs are encrypted at rest" with "it's fine to log tokens": anyone authorized to query the index or decrypt logs still receives plaintext tokens.

## 24. Risk Assessment and Remediation Priority Table

| Risk | Potential Impact | Indicator | Priority |
| --- | --- | --- | --- |
| Direct `Authorization` header logging | Token exploitable immediately | Token appears in stdout/index | **Block immediately, revoke/rotate** |
| Token in `JobParameters` | Persists in metadata/backups | Param string has secret key | **Fix source + purge legacy data** |
| Signed URL in context | Object access exposed via snapshots | Query signature in metadata/logs | **Remove from state** |
| HTTP wiretap at DEBUG | Mass exposure across requests | Raw header/body logs | **Disable/reconfigure logging** |
| MDC token on pooled thread | Cross-job or cross-tenant leaks | MDC key bleeds into other events | **Fix source and enforce cleanup** |
| Broker DLQ holding tokens | Long retention, broad inspection access | Raw payload/headers in messages | **Fix contract + secure DLQ** |
| Tracing captures Authorization | Secrets in APM spans/baggage | Header attribute on traces | **Disable capture + purge/manage retention** |
| JDBC URL contains password | Connection secrets auto-logged | Driver/config exception with URL | **Change credential injection** |
| Overly broad log archive access | Widens exposure blast radius | Broad ACLs, unrestricted exports | **Tighten ACLs, audit accesses** |
| Masking regex misses formats | New encodings/fields leak | Synthetic leak tests fail | **Enforce allowlist at source + tests** |

This table guides **threat modeling** and does not replace formal data classification, impact analysis, and organizational policy.

## 25. Security Test Matrix for Multi-Threaded, Partitioned, and Distributed Jobs

| Scenario | Trigger | Oracle / Expectation |
| --- | --- | --- |
| Reader fetches token from provider | Synthetic token in test runtime | Token absent from params/context/logs |
| Processor handles JSON with `access_token` | Synthetic payload | Payload never dumped to logs/traces |
| Writer gets HTTP 503 | Body/exception carries sentinel | Logger records only status/category |
| JDBC connection failure | Mock config with secret sentinel | Driver exception kept out of app logs |
| StepExecution FAILED | ExitDescription carries test sentinel | Safe listener omits raw description |
| Multi-threaded chunks | Multiple threads fail concurrently | Zero token logs, zero context cross-leak |
| Parallel steps | Two flows call two distinct APIs | No audience/token or MDC mix-ups |
| Local partitioning | Distinct partition input keys | No secrets copied into `StepExecutionContext` |
| Remote partitioning | Manager dispatches 100 partitions | Request schema holds zero credentials |
| Remote chunking | Message redelivery after commit | Raw headers/bodies never printed |
| Broker DLQ | Synthetic poison chunk | DLQ contains no tokens; ACLs enforced |
| HTTP wiretap enabled in fixture | Deliberately turned on in negative test | Sentinel scan catches it and fails CI |
| Tracing/APM capture | Synthetic header/URL | Span attributes contain zero sentinels |
| Token expiry | Server returns 401 | Provider refreshes cleanly without logging old/new tokens |
| Worker crash/restart | Replay from JobRepository | Fresh token fetched from provider, never persisted |
| Rolling deploy | Old/new worker logging configs | Both versions preserve allowlist contract |
| Core/heap dump workflow | Simulate diagnostic capture | Readable only by authorized roles, retention enforced |
| Log collector export | Emit synthetic event | Indices/archives/alerts contain zero tokens |
| Logback MDC encoder | Inject forbidden field in test | Schema/review rejects field and pipeline alerts |
| Business reconciliation | Retry after lost reply | Output accurate, logs contain zero secrets |

### Concurrency Testing Goes Beyond String Search

Across multiple workers, also verify **exact permissions and audience scoping**: worker A cannot use B's token; retries never attach another tenant's token; an evicted old worker loses permissions and cannot continue writing during failover. Never log real tokens to tell them apart—use a synthetic provider logging **fake logical token IDs** in an isolated test harness.

## 26. Response Playbook When a Token Appears in Logs

If a real token is found in logs, treat it as a **secret exposure incident**, not just a "log formatting bug."

### Recommended Response Order

1. **Stop further writes:** disable the leaking logger/wiretap or isolate the log path; deploy a fix via emergency workflow.
2. **Restrict access scope:** temporarily lock down unnecessary read/export access on indices, buckets, alerts, dashboards, and known copies.
3. **Revoke/rotate secrets:** revoke the token and rotate refresh tokens/API keys/client secrets with the identity provider. Confirm downstream accepts new credentials.
4. **Verify all workers:** ensure credential caches refresh, jobs do not fail on the revoked token, and no hardcoded fallbacks exist.
5. **Scope the exposure:** determine when the token appeared, which logs/traces/backups/DLQs hold copies, and who accessed or exported them.
6. **Audit token usage:** query identity provider/downstream logs by **safe transaction IDs** to separate legitimate calls from anomalies.
7. **Preserve evidence per policy:** do not wipe everything blindly in a way that destroys forensic evidence or violates retention/legal holds.
8. **Remediate residual copies:** coordinate with owners of collectors, archives, alerts, tracing, tickets, and backups to purge/redact/expire per policy; assume the old token may have been copied.
9. **Notify/escalate:** follow security incident, privacy/compliance, and SLA notification procedures as required.
10. **Verify post-remediation:** run synthetic sentinel end-to-end tests, review ACLs, token scopes/TTLs, and dashboard schemas.
11. **Add regression tests and CI guardrails:** block raw object/header/param logging, check config diffs, and monitor TRACE activations.
12. **Document root cause and preventive actions:** never stop at "rotated token" without fixing the logging leak source.

### What NOT to Do

- Rotate `accessToken` in the app while leaving a leaked refresh token active.
- Delete one line in the dashboard UI while raw copies remain in collectors/archives.
- Paste the leaked token itself into tickets, emails, or chats to report the incident.
- Paste raw stack traces, JDBC URLs, or signed URLs into public incident reports.
- Delete `BATCH_*`/JobRepository metadata to scrub old tokens without understanding restart/data integrity impacts.
- Launch a new JobInstance with a different identifying `run.id` to sidestep old state, causing duplicate side effects.
- Claim "nobody viewed the logs" without audit evidence.

**Once a token is invalidated**, future abuse risk drops, yet you must still assess exposure prior to revocation and locate systems retaining copies.

## 27. Case Study: Access Token Logged Across 12 Remote Workers

A company runs distributed Spring Batch importing **5 million orders** nightly:

~~~text
Manager JVM: 1
Remote worker JVMs: 12
Worker threads per JVM: 4
Input: immutable snapshot, checkpoints in JobRepository
Target: orders-api, OAuth2 token TTL=15 minutes
Observability: Logback -> stdout -> Fluent Bit -> centralized logs
Broker: retries, reply queue, and DLQ enabled
~~~

A deployment introduced three changes:

1. A developer placed `accessToken` into `JobParameters` so workers could "retrieve it after restart."
2. Workers enabled HTTP debug and called `log.debug("request={}", request)`.
3. When the API returned 503, a listener called `log.error("step failed", exception)`; the exception contained a signed URL and sensitive response body.

After 20 minutes, ops spotted token-like strings in log search; several messages had already landed in the DLQ while all 12 workers kept running.

**Questions:**

1. Beyond application stdout, in which systems might the token now reside?
2. Does switching to `addString("accessToken", token, false)` make JobParameters safe?
3. Why doesn't database encryption at rest solve the risk of tokens in ExecutionContext?
4. How should a worker restarting on another JVM acquire credentials?
5. Why are logging the request object and logging the raw exception both dangerous?
6. Does turning off Logback DEBUG guarantee tokens are absent from APM and DLQs?
7. What are the risks of sharing a `currentToken` field in a singleton across multiple threads/tenants?
8. Beyond fixing the log statements, what urgent steps are needed once a token leaks?
9. After rotating the access token, why must you still inspect refresh tokens, archives, and log access permissions?
10. Propose a safe log event sufficient to analyze HTTP 503 without logging secrets.
11. Name three security tests using synthetic sentinels to run before rollout.
12. Why can changing an identifying `run.id` to "restart" produce duplicate side effects?
13. Should you log a token's prefix/suffix or hash for correlation?
14. If a chunk committed before the broker reply was lost, what must be proven before replaying?
15. When can remediation be considered complete?

### Answer Hints

- **(1)** JobRepository parameters/context, broker DLQ/payloads/headers, log agents, collectors/indices/backups, tracing/APM, alerts, tickets, and diagnostics.
- **(2)** No; non-identifying parameters can still be persisted and logged.
- **(3)** Users/tools authorized to read metadata and debug tools still see plaintext values; encryption at rest does not replace a secret manager.
- **(4)** Workload identity and a secret provider with least-privilege scope and lifecycle-aware refresh/rotation.
- **(5)** `toString`/exception messages/stack traces can expose headers, queries, cookies, signed URLs, and raw bodies.
- **(6)** No. Broker payloads, traces, and other appenders must be checked independently.
- **(7)** Cross-tenant/scope token mix-ups, data races, and using wrong or expired tokens for unrelated requests.
- **(8)** Stop further spread, restrict log access, and revoke/rotate secrets per incident procedures.
- **(9)** Other credentials may have leaked alongside it; log copies persist and may already have been exported.
- **(10)** `event=downstream_call_failure service=orders-api operation=postBatch status=503 error_category=HTTP_503 attempt=2`.
- **(11)** Logback ListAppender test with sentinel-bearing exception; MDC cleanup test on a pooled thread; end-to-end scan across collector/traces/DLQ.
- **(12)** A new JobInstance can reprocess the whole snapshot rather than resuming from checkpoint, and idempotency may not cover everything.
- **(13)** Never arbitrarily; it can leak structure or become sensitive correlation data. Use an ID independent of the token.
- **(14)** Business keys and idempotency ledger/operation identity, ownership, checkpoints, and reconciliation.
- **(15)** Synthetic tokens appear in zero test sinks, real secrets are revoked, incident exposure is scoped/handled, and regression tests pass.

### Recommended Post-Fix Architecture

~~~mermaid
flowchart TD
    J["JobLauncher: safe job parameters"] --> R["JobRepository: snapshot + checkpoint"]
    J --> M["Manager: safe partition dispatch"]
    M --> B["Broker: allowlisted message"]
    B --> W["Worker: workload identity"]
    W --> S["Secret provider: scoped, short-lived token"]
    W --> A["Downstream API: auth header, not logged"]
    W --> O["Allowlist log: status, error category, latency"]
    O --> C["Collector: RBAC, audit and retention"]
    R --> V["Restart and business reconciliation"]
    A --> V
~~~

Checkpoints continue storing exact snapshot/partition state; revoked credentials are re-acquired from the provider, never read from old metadata. Business effects still require idempotency across retries and broker redeliveries.

## 28. Pre-Production and Code Review Checklist

- [ ] Never log access/refresh tokens, API keys, client secrets, passwords, cookies, private keys, or signed URLs.
- [ ] Zero secrets in `JobParameters`, `JobExecutionContext`, `StepExecutionContext`, or partition manifests.
- [ ] Never pass credentials inside manager-to-worker messages when workers can fetch them via their own identity.
- [ ] Workload identities and secret providers restrict scope/audience/source/target per least privilege.
- [ ] TTL, rotation/refresh, and explicit failure policies exist for prolonged auth errors.
- [ ] Never log raw HTTP requests/responses, URL queries, headers, bodies, or uncontrolled `Throwable`s.
- [ ] Log only allowlisted event fields, with both **field names and value sources** reviewed.
- [ ] Correlation IDs are independent of tokens—never use token hashes, prefixes, or suffixes as IDs.
- [ ] MDC/baggage contain zero secrets; cleaned up/restored in `finally` when thread pools reuse threads.
- [ ] Batch listeners log only safe step names/statuses/counters, never dumping metadata/context/exit descriptions.
- [ ] Audited HTTP wiretap, JDBC bind parameter logging, tracing/APM capture, and JSON encoder behavior.
- [ ] Masking/redaction acts strictly as defense in depth, tested across multiple formats before/after serialization.
- [ ] Broker DLQ/retained message payloads carry zero credentials, with appropriate permissions and retention.
- [ ] Traces/metrics carry no Authorization/Cookie headers, signed URLs, or PII in labels/baggage.
- [ ] DB connection URLs, command-line args, startup logs, and diagnostic endpoints expose zero secrets.
- [ ] Production never uses real tokens in tests or CI artifacts.
- [ ] JUnit tests inspect formatted messages **and** Throwable proxies/MDC fields where applicable.
- [ ] Integration tests verify stdout, log files, collectors, APM, alerts, and DLQs using synthetic tokens.
- [ ] Tested across multiple worker threads/JVMs, retries, restarts, rolling deploys, and token rotations.
- [ ] Metadata holds only immutable input references/checkpoints for restarts, never tokens.
- [ ] Business writers are idempotent and reconcile commit–reply ambiguity.
- [ ] Central logs/backups/traces enforce RBAC, access audits, retention, and encryption per policy.
- [ ] Alerts detect forbidden fields without echoing raw secrets inside alerts.
- [ ] Incident runbook covers revocation/rotation, exposure scoping, archive cleanup, and evidence preservation.
- [ ] Logging/tracing configurations reviewed on every release, DEBUG escalation, or new integration.
- [ ] Safe logs remain sufficient to diagnose throughput, retry storms, failed partitions, and recovery.
- [ ] Never increase concurrency before verifying authentication, tenant isolation, and safe logging contracts.

## 29. References

- [Spring Batch Reference – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): JobInstance, JobParameters, StepExecution, ExecutionContext.
- [Spring Batch Reference – Job Configuration](https://docs.spring.io/spring-batch/reference/job.html): identifying parameters and restarts.
- [Spring Batch Reference – Meta-Data Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): execution metadata and context tables.
- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, and partitioning.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote partitioning/chunking.
- [Spring Batch Reference – Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): job/step observability.
- [Spring Batch Reference – Intercepting Execution](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/intercepting-execution.html): StepExecutionListener.
- [Spring Boot Reference – Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging config/levels.
- [Spring Security Reference – OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): OAuth2 client credentials/token lifecycle.
- [SLF4J User Manual](https://www.slf4j.org/manual.html): logging API, MDC.
- [Logback Manual](https://logback.qos.ch/manual/index.html): appenders, layouts, throwable and MDC output.
- [Micrometer Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): metrics, timers, tags.
- [OpenTelemetry – HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP tracing attributes.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): secure logging and data handling.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): scope, rotation, and incident response.
- [Kubernetes – Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Kubernetes secret-management boundaries.
- [Java SE 17 – HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): Java HTTP client.
- [JUnit 5 User Guide](https://docs.junit.org/5.11.4/user-guide/): unit/integration tests.

Examples and links must be cross-checked against your deployed versions of Spring Batch 5.x, Spring Boot, Logback, HTTP clients, and observability agents. Reference documentation does not replace a security audit of a specific application.

## Key Takeaways

**Keeping tokens out of logs is a design requirement across the entire data path, not merely regex replacement after logs are emitted.** In distributed Spring Batch, protect `JobParameters`, `ExecutionContext`, partition messages, remote chunks, HTTP/JDBC/broker debug logs, listeners, MDC, metrics, traces, DLQs, and log archives. Let **workers obtain short-lived credentials via workload identity**, while metadata stores only snapshots/partitions/checkpoints needed for restarts. Emit allowlisted logs containing event types, statuses, error categories, latencies, and counters; test with **synthetic** tokens across multiple layers, including concurrent threads and remote workers. If a real token leaks, treat it as an incident: **stop propagation, revoke/rotate, scope exposure, and fix the source** rather than hiding one log line. **Successful scaling preserves throughput, retry/restart, and data correctness without compromising system secrets.**
