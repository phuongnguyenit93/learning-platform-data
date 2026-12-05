# Recording Command Name, Duration, and Outcome While Masking Sensitive Data

In a command-line application, logs help answer critical operational questions: which command did a user or service account run, in what context did it start, how long did it take, and did it succeed or fail? This information is valuable when investigating incidents, tracking administrative actions, and correlating activity across systems.

However, the command line frequently carries sensitive data such as tokens, passwords, email addresses, customer IDs, private file paths, or file contents. Logging the entire command line, arguments, `CommandContext`, or return values can accidentally turn logs into a secret store.

The right design is creating a compact audit event with an explicit allowlist of fields: command name, actor reference, correlation ID, duration, outcome, and a standardized error code. Never put raw arguments, raw output, or exception messages into audit events. This article uses Spring Shell 4.0.4 APIs.

## 1. Distinguishing Audit Logs, Application Logs, and Metrics

These three data types serve different purposes:

| Type | Question Answered | Example |
|---|---|---|
| Audit event | Who performed what action and what was the result? | Actor `usr_8f2a` ran `customer import`, succeeded in 820 ms |
| Application log | What problem did the app encounter and how to diagnose it? | Database timeout while writing batch 4 |
| Metric | How fast/slow and reliable is the system over time? | p95 duration of `customer import` is 1.2 seconds |

Do not use a single log line containing all inputs and stack traces to serve all three goals. Audit events need a stable, minimal schema; application logs can hold diagnostics in controlled systems; metrics need labels with bounded cardinality.

## 2. Selecting Permitted Fields

Before implementing, define the audit event schema. For example:

| Field | Contents | Rules |
|---|---|---|
| `event` | Event type | Fixed value `shell.command.completed` |
| `command` | Command name | Static name declared in the application |
| `actor_ref` | Executing user or service account | Pseudonymous ID or approved reference code |
| `correlation_id` | Links logs from the same execution | App/tracing-generated ID, containing no user data |
| `duration_ms` | Execution duration | Measured with a monotonic clock |
| `outcome` | Overall outcome | `SUCCESS` or `FAILURE` |
| `error_code` | Error category | Fixed code such as `VALIDATION_FAILED`, `UNEXPECTED` |

An audit event might look like this:

```json
{
  "event": "shell.command.completed",
  "command": "customer import",
  "actor_ref": "usr_8f2a",
  "correlation_id": "01J9Q8K7Z5M2",
  "duration_ms": 820,
  "outcome": "SUCCESS",
  "error_code": "NONE"
}
```

The event contains no customer names, emails, tokens, file paths, argument values, or return data. If operations needs additional fields, add each field only after classifying its sensitivity and defining its intended use.

## 3. Why Not Log the Full Command Line?

A command may carry secrets directly inside options:

```bash
customer api configure --token "secret-value"
```

Logging the raw command line can expose secrets in log collectors, artifacts, shell history, or backups. Similarly, commands may receive emails, case IDs, paths containing usernames, or personal data.

Sources that easily leak data unintentionally include:

- `String[] args` at process startup.
- Raw command lines read by the terminal.
- `CommandContext.parsedInput()` and parsed options/arguments.
- `CommandOption.value()`.
- `CommandContext.toString()`.
- Parameter arrays passed to command methods or `ProceedingJoinPoint.getArgs()`.
- Command result strings, exception messages, and stack traces.
- Shell history or script files containing secret values.

In Spring Shell 4, `CommandContext` is a record containing `ParsedInput`, `CommandRegistry`, `PrintWriter`, and `InputReader`. The Java record's generated `toString()` exposes the record's components, so logging `CommandContext` or `parsedInput` can leak inputs. `CommandOption` also has a `value` field holding the runtime option value.

The safe rule is never to serialize the entire context or iterate through all arguments to log them. Build audit events exclusively from pre-selected allowlisted fields.

## 4. Keep Secrets Out of Logs Starting at Command Design

Whenever possible, never pass passwords, access tokens, or private keys as ordinary options. Command-line values may be captured in shell history, process listings, CI logs, or runtime telemetry.

Prefer these approaches:

- Retrieve secrets from a secret manager or platform credential management mechanism.
- Inject secrets into processes using CI/CD or container runtime security mechanisms.
- Read from mounted secret files with minimal permissions and short lifetimes.
- For interactive sessions, use an input reader with proper password prompting that does not echo characters to the terminal.
- Pass a non-sensitive reference to the secret rather than the secret value itself.

Example command accepting only a credential configuration name:

```text
customer api configure --credential-ref production-customer-api
```

The service uses `credential-ref` to look up the secret from a protected store. The audit event can record the command name and outcome, without recording the secret or decrypted configuration contents.

Environment variables must also be protected: never dump the entire environment into logs and never print secret values when reporting configuration errors.

## 5. Measuring Duration with a Monotonic Clock

Do not use `LocalDateTime.now()` or `Instant.now()` to compute elapsed duration. The system clock can be synchronized or adjusted while a command is running. `System.nanoTime()` is suitable for measuring elapsed intervals because it is a monotonic clock and does not represent wall-clock time.

```java
long startedAt = System.nanoTime();

try {
    customerService.importCustomers();
}
finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    long durationMs = elapsedNanos / 1_000_000;
}
```

If start/end wall-clock timestamps are needed, use `Instant.now()` separately for timestamps. Use `nanoTime()` to calculate elapsed time and `Instant` to record calendar timestamps.

## 6. Choosing the Right Audit Boundary

There are several stages in a command's lifecycle:

```text
Receive input
    |
    v
Parse and resolve command
    |
    v
Check availability / bind arguments
    |
    v
Invoke command method
    |
    v
Process result and render output
    |
    v
Finish execution
```

An aspect around a `@Command` method records the method's duration and the outcome of that method call. It does not automatically cover parse errors, unknown commands, unavailable commands, or errors occurring after the method returns during output rendering.

Decide which scope needs recording:

- **Command method audit:** suitable for recording business operations that reach the command method.
- **Command dispatch audit:** requires a wrapper around the command executor if you want outcomes after Spring Shell returns `ExitStatus`.
- **Process/attempt audit:** requires a runner or process supervisor layer if parse errors, unknown commands, and startup failures must also be recorded.

Do not describe a method-level aspect as capturing every user command attempt. For comprehensive audit requirements, cover error paths both before and after the method invocation.

## 7. Using AOP to Record `@Command` Method Duration

Spring Shell 4 marks commands with the `org.springframework.shell.core.command.annotation.Command` annotation on methods of a Spring bean. You can use Spring AOP to wrap methods carrying this annotation.

Add the AOP starter if the application does not already have it:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-aop")
}
```

Create an audit record containing only safe fields:

```java
public record CommandAuditEvent(
        String command,
        String actorRef,
        String correlationId,
        long durationMs,
        String outcome,
        String errorCode) {
}
```

Define an interface to obtain the current actor. Implementations may integrate with Spring Security or application service accounts, returning only an approved reference code:

```java
public interface AuditActorProvider {

    String currentActorReference();
}
```

Aspect measuring duration and recording outcome:

```java
import java.util.concurrent.TimeUnit;

import org.aspectj.lang.ProceedingJoinPoint;
import org.aspectj.lang.annotation.Around;
import org.aspectj.lang.annotation.Aspect;
import org.aspectj.lang.reflect.MethodSignature;
import org.slf4j.MDC;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Aspect
@Component
class CommandAuditAspect {

    private final CommandAuditSink auditSink;
    private final AuditActorProvider actorProvider;

    CommandAuditAspect(
            CommandAuditSink auditSink,
            AuditActorProvider actorProvider) {
        this.auditSink = auditSink;
        this.actorProvider = actorProvider;
    }

    @Around(value = "@annotation(command)", argNames = "joinPoint,command")
    public Object audit(
            ProceedingJoinPoint joinPoint,
            Command command) throws Throwable {

        String commandName = command.name().length == 0
                ? ((MethodSignature) joinPoint.getSignature()).getMethod().getName()
                : String.join(" ", command.name());

        String actorRef = currentActorReference();
        String correlationId = safeLabel(MDC.get("traceId"));
        long startedAt = System.nanoTime();
        String outcome = "SUCCESS";
        String errorCode = "NONE";

        try {
            return joinPoint.proceed();
        }
        catch (Throwable exception) {
            outcome = "FAILURE";
            errorCode = classify(exception);
            throw exception;
        }
        finally {
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedAt);

            CommandAuditEvent event = new CommandAuditEvent(
                    commandName,
                    actorRef,
                    correlationId,
                    durationMs,
                    outcome,
                    errorCode);

            try {
                auditSink.append(event);
            }
            catch (RuntimeException auditFailure) {
                // Fallback diagnostics; never log command inputs or exception messages.
                System.getLogger(CommandAuditAspect.class.getName()).log(
                        System.Logger.Level.ERROR,
                        "Unable to append shell command audit event: " + commandName);
            }
        }
    }

    private static String classify(Throwable exception) {
        if (exception instanceof CustomerValidationException) {
            return "VALIDATION_FAILED";
        }
        if (exception instanceof CustomerNotFoundException) {
            return "NOT_FOUND";
        }
        return "UNEXPECTED";
    }

    private static String safeLabel(String value) {
        if (value == null || value.isBlank()) {
            return "unknown";
        }
        String bounded = value.substring(0, Math.min(value.length(), 80));
        return bounded.replaceAll("[\\r\\n\\p{Cntrl}]", "_");
    }

    private String currentActorReference() {
        try {
            return safeLabel(actorProvider.currentActorReference());
        }
        catch (RuntimeException actorLookupFailure) {
            return "unknown";
        }
    }
}
```

`CustomerValidationException` and `CustomerNotFoundException` are application business exceptions. `classify(...)` returns a fixed code and never logs `exception.getMessage()` because messages can contain inputs, SQL, or personal data.

`safeLabel(...)` is only for application-sourced actor/correlation labels. It replaces control characters and bounds length. Do not use this method as a secret filter for raw command lines; raw inputs must not enter the event in the first place.

If the actor provider temporarily fails to resolve the principal, fall back to `unknown` and emit separate diagnostics. Do not let an actor lookup error block a business command from running, unless the use case's security policy requires an authenticated actor before execution.

The aspect above records `SUCCESS` when the method returns normally and `FAILURE` when the method throws an exception. If the application represents failures with a returned result object instead of an exception, extend the outcome classifier to inspect that result type or emit events explicitly in the command adapter.

Reading the name from `@Command.name()` assumes the annotation contains the full command name. If the class uses `@CommandGroup(prefix = "customer")` and the method declares only `@Command(name = "import")`, prepend the prefix from `@CommandGroup` or map the method to a fixed audit name so the event records `customer import`. Do not mistakenly log the short method name as the full command name.

If the project still uses Spring Shell 3.3, command methods are typically annotated with `@ShellMethod` in `org.springframework.shell.standard`. In that case, switch the pointcut to the 3.3 annotation and read the name from the `key` metadata; do not mix 4.x `@Command` with 3.x command APIs in the same example.

## 8. Creating an Audit Sink Using Structured Logging

Decoupling event construction from log output lets you test the schema independently and swap sinks later.

```java
public interface CommandAuditSink {

    void append(CommandAuditEvent event);
}
```

Implementation using SLF4J's fluent key-value API:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
class StructuredCommandAuditSink implements CommandAuditSink {

    private static final Logger log =
            LoggerFactory.getLogger("AUDIT.SHELL_COMMAND");

    @Override
    public void append(CommandAuditEvent event) {
        var builder = "SUCCESS".equals(event.outcome())
                ? log.atInfo()
                : log.atWarn();

        builder
                .addKeyValue("event", "shell.command.completed")
                .addKeyValue("command", event.command())
                .addKeyValue("actor_ref", event.actorRef())
                .addKeyValue("correlation_id", event.correlationId())
                .addKeyValue("duration_ms", event.durationMs())
                .addKeyValue("outcome", event.outcome())
                .addKeyValue("error_code", event.errorCode())
                .log("Spring Shell command completed");
    }
}
```

Spring Boot supports JSON structured logging formats such as ECS, GELF, and Logstash. Example enabling ECS for console:

```yaml
logging:
  structured:
    format:
      console: ecs
```

Structured logging lets log collectors parse individual key-value pairs rather than parsing free-form strings. You must still restrict which values are logged; JSON does not automatically make sensitive data safe.

## 9. Correlation ID and Actor Reference

Correlation IDs connect a command to related logs in services, database gateways, or HTTP clients. If the application uses tracing, read the existing trace ID from tracing/MDC rather than generating multiple unlinked IDs.

Actor references identify the principal performing the action. They can be pseudonymous user IDs, service account IDs, or labels like `scheduler`. Avoid logging full usernames/emails if the audit only needs to distinguish principals.

If stable linkage to a sensitive ID is required, use an HMAC with a system-managed secret key. Unkeyed hashes of emails or phone numbers are often vulnerable to dictionary attacks; do not treat plain SHA-256 as anonymization.

Never put correlation IDs, actor IDs, or session IDs into metric tags. Those values create unbounded cardinality. They belong in logs/tracing, while metrics should use tags with small, bounded value sets.

## 10. Do Not Log Raw Output or Business Results

Command methods can return a `String`, DTO, table, or another object for Spring Shell to render. Never log `result.toString()` indiscriminately.

Results may contain:

- Emails, names, addresses, or record IDs.
- Newly generated tokens or credential details.
- File contents, queries, or customer data.
- Absolute paths containing usernames or internal project names.
- Error payloads returned by external systems.

In audit events, record `outcome=SUCCESS` or `outcome=FAILURE`. If aggregate metrics are needed, log only approved fields such as `records_processed` or `records_rejected`, after confirming they do not reveal personal information in the application context.

Do not use output length or a leading substring of output by default. Even a short snippet can contain a secret.

## 11. Mask, Omit, or Pseudonymize?

Not all sensitive data should be redacted in the same way:

| Approach | When Appropriate | Notes |
|---|---|---|
| Omit | Value is not needed for audit purposes | Best default choice |
| Mask | Operators need to recognize part of a value | Remaining characters may still constitute personal data |
| Pseudonymize | Need to correlate multiple events for the same actor | Use HMAC or controlled reference tokens |
| Encrypt | Requirement to store recoverable sensitive fields | Keys and access permissions must be managed separately |

For example, a masked email might look like `a***@example.com`, yet even the domain or first character can identify someone in a small system. Log masked forms only when the purpose and data policy allow it.

Do not rely on regexes trying to find every token or PII inside a free-form log line and redact after the fact. It is much safer to construct events from an allowlist and never put raw values into events.

## 12. Preventing Log Injection

User-controlled input may contain newlines, carriage returns, or control characters. When written directly to plain-text logs, attackers can forge log lines or corrupt log structure.

Principles to apply:

- Prefer structured logging with a compliant JSON encoder.
- Keep message templates fixed and use key-value/placeholders.
- Sanitize all untrusted strings before logging.
- Strip CR/LF and control characters from free-form labels.
- Bound the length of variable fields.
- Never concatenate raw input into messages via string concatenation.
- Validate event fields; if a field is invalid, drop or replace it while preserving the remaining safe audit facts.

Parameterized logging reduces formatting bugs but does not by itself prevent CR/LF injection. Structured encoders must escape properly, and the application still needs to constrain input data.

## 13. Exception Messages and Stack Traces Must Be Handled Separately

Exception messages sometimes contain input values, SQL statements, file paths, internal hostnames, or responses from external systems. Therefore, audit events should record only a standardized error code.

Detailed diagnostics can go to a separate logger with tighter access controls, appropriate retention, and separate redaction rules. Do not automatically copy full exception messages into audit events.

An example convention:

| Situation | Audit Event | Diagnostics Log |
|---|---|---|
| Validation failed | `VALIDATION_FAILED` | Filtered field name and violated rule, if permitted |
| Resource not found | `NOT_FOUND` | Resource type and safe reference code |
| Database timeout | `DEPENDENCY_TIMEOUT` | Stack trace and dependency name in restricted log |
| Programming error | `UNEXPECTED` | Stack trace in diagnostics system |

Never return stack traces to terminal users merely because debug is enabled. Command messages should be concise and include a correlation ID so authorized operators can inspect diagnostics.

## 14. Recording Command Status and Duration with Metrics

Logs record individual events; metrics track trends. You can use a Micrometer `Timer` with `command` and `outcome` tags:

```java
Timer.builder("spring.shell.command.duration")
        .description("Spring Shell command execution duration")
        .tag("command", commandName)
        .tag("outcome", outcome)
        .register(meterRegistry)
        .record(durationNanos, TimeUnit.NANOSECONDS);
```

Appropriate tags are static command names, outcomes, and optionally functional groups. Never use emails, usernames, actor IDs, correlation IDs, filenames, or raw option values as tags. Each distinct tag value creates a separate time series and quickly explodes metric cardinality.

If you need alerts on command failures, use counters by `command` and `outcome`; for latency, use timers/histograms. Do not use audit logs as the sole source for performance dashboards.

## 15. AOP Limitations and Cases Requiring Broader Auditing

Spring AOP only supports method execution join points on Spring beans. The aspect above has several limitations:

- Only intercepts methods with `@Command` actually invoked through a Spring proxy.
- Calling another method within the same bean (self-invocation) bypasses the proxy, so advice may not run for that call.
- Does not catch parse errors or unknown commands because the command method is never reached.
- Does not cover result rendering time after the method returns.
- For methods returning `CompletableFuture`, the aspect finishes when the method returns the future; measuring the full async task requires recording the event when the future completes.

If you need to audit every command attempt—including malformed input or unknown commands—place instrumentation at the runner/dispatch layer or process supervisor. Spring Shell 4 has `CommandExecutor.execute(CommandContext)` returning `ExitStatus`, though you should not assume a method-level aspect covers the entire executor lifecycle.

For commands registered via `Command.Builder`, method annotation pointcuts do not apply. Wrap the execution function with an audit decorator or use a shared dispatcher layer so programmatic and annotation-based commands emit the same audit schema.

## 16. Choosing When to Write Audits and Reliability Guarantees

Audit logs can be written synchronously right after a command or shipped asynchronously to a central system. Each approach has trade-offs:

| Approach | Pros | Risks |
|---|---|---|
| Synchronous logger write | Simple, event emitted right as command finishes | Logging I/O can add latency; appender failure can drop events |
| Queue-backed delivery | Decouples commands from log storage, easy to scale | Events can be lost if the queue is non-durable or unflushed on shutdown |
| Transactional outbox | Ties business events to data transactions | Requires a worker to publish events and manage retries/deduplication |
| Append-only audit store | Easy access control and traceability | Requires operating retention, backups, and integrity |

Whether an audit failure fails the command must be stated explicitly. For standard operational telemetry, fail-open may be acceptable so sink errors do not block commands while raising a separate alert. For mandatory compliance auditing, use durable storage such as an outbox or audit store and enforce fail-closed behavior for critical operations. Do not make this policy choice accidentally simply because `logger.info()` does not throw exceptions.

## 17. Protecting Logs After They Are Written

Application-side redaction is only the first step. The log storage system also needs controls:

- Role-based read permissions tied to job function.
- Encryption in transit and at rest where required by the environment.
- Retention and deletion aligned with data policy.
- Monitoring access, exports, and logging configuration changes.
- Separating audit streams from higher-sensitivity debug logs.
- Time synchronization across nodes or explicit UTC timestamps.
- Restricting modify/delete permissions on events in critical audit systems.

Do not retain logs indefinitely without a valid purpose and basis. Logs are governed data too, not a free dumping ground for all runtime information.

## 18. Testing to Prove Secrets Never Appear

Audit testing does not stop at verifying an event was emitted. You must verify disallowed fields are truly absent.

Scenarios to test:

| Scenario | Expectation |
|---|---|
| Command succeeds | Includes command name, duration, actor ref, outcome `SUCCESS` |
| Command throws validation exception | Outcome `FAILURE`, error code `VALIDATION_FAILED` |
| Command throws unexpected error | Logs only code `UNEXPECTED`, never exception message |
| Argument contains dummy token | Token does not appear in serialized audit event |
| Input contains CR/LF | Does not forge extra log lines |
| Oversized actor reference | Truncated to bounded length or rejected |
| Missing trace ID | Uses the defined fallback value |
| Audit sink fails | Behavior follows the fail-open/fail-closed policy |
| Async command method | Duration is measured up to the documented boundary |
| Unknown command / parse error | Recorded by appropriate layer instrumentation if scope covers attempts |

Example verifying the event with a mock sink:

```java
String secret = "test-token-do-not-log";

commands.rotateCredential(secret);

ArgumentCaptor<CommandAuditEvent> captor =
        ArgumentCaptor.forClass(CommandAuditEvent.class);
verify(auditSink).append(captor.capture());

CommandAuditEvent event = captor.getValue();
assertThat(event.command()).isEqualTo("customer credential rotate");
assertThat(event.outcome()).isEqualTo("SUCCESS");
assertThat(event.durationMs()).isGreaterThanOrEqualTo(0);
assertThat(event.toString()).doesNotContain(secret);
```

Tests must invoke the command bean through its Spring proxy to confirm AOP actually applies. Beyond unit tests, add an integration test reading structured log output and asserting the dummy token appears in no field.

## 19. Practice Exercise

An application has three administrative commands:

1. `customer import --file ...` imports customer data.
2. `customer credential rotate --credential-ref ...` rotates a credential.
3. `customer delete --customer-id ...` deletes a customer.

Design audit logging with these requirements:

- Record command name, actor reference, correlation ID, duration, outcome, and error code.
- Never log raw arguments, tokens, emails, file contents, or command results.
- Use AOP for `@Command` methods and document the exact scope covered by the aspect.
- Distinguish validation failure, not found, and unexpected failure with fixed codes.
- Use structured JSON logging.
- Create duration and failure count metrics using only low-cardinality tags.
- Test CR/LF injection, secret leakage, sink failure, and command exceptions.
- Propose how to audit parser errors and unknown commands at the runner/process layer.
- Define retention, log read permissions, and fail-open/fail-closed policy.

**Deliverables:** `CommandAuditEvent` schema, `AuditActorProvider`, aspect or wrapper, structured logging sink, logging configuration, redaction tests, and an audit policy document.

## 20. Pre-Enablement Checklist for Audit Logging

- [ ] Event schema defines an allowlist of permitted fields.
- [ ] Command names come from static metadata, never raw input.
- [ ] Actors are represented by approved references.
- [ ] Duration is measured with `System.nanoTime()`.
- [ ] Outcome and error code have fixed value sets.
- [ ] Never log `CommandContext`, `ParsedInput`, `CommandOption.value()`, or `getArgs()`.
- [ ] Never log raw output, secrets, exception messages, or stack traces to the audit stream.
- [ ] Untrusted labels are sanitized and length-bounded.
- [ ] Structured logging encodes data in a compliant format.
- [ ] Correlation IDs are used consistently without inflating metric cardinality.
- [ ] Metrics use only low-cardinality tags.
- [ ] AOP limitations and out-of-scope parse/dispatch errors are documented.
- [ ] Async commands are measured through actual completion.
- [ ] Audit sink failures obey the documented policy.
- [ ] Log storage has appropriate access controls, retention, and integrity protections.
- [ ] Tests prove dummy tokens/PII never appear in audit events.

## References

- [Spring Shell 4.0.4 API — `@Command`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell 4.0.4 API — `@CommandGroup`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html)
- [Spring Shell 4.0.4 API — `CommandContext`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html)
- [Spring Shell 4.0.4 API — `CommandOption`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html)
- [Spring Shell 4.0.4 API — `CommandExecutor`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutor.html)
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Framework — Declaring a Pointcut](https://docs.spring.io/spring-framework/reference/core/aop/ataspectj/pointcuts.html)
- [Spring Framework — Declaring Advice](https://docs.spring.io/spring-framework/reference/core/aop/ataspectj/advice.html)
- [Spring Boot — Structured Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
