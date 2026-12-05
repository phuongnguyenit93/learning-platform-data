# Checking for leaks via log correlation

> **Chapter:** Security  
> **Context:** Spring Modulith helps observe application module boundaries and interactions between parts of a Spring Boot application. Micrometer Tracing can place `traceId` and `spanId` into MDC so logs across multiple modules can be searched under the same trace. This capability shortens investigation time, yet log correlation can also expose sensitive data, carry untrusted data across service boundaries, or allow log forging. This lesson explains how to design safe correlation and test for leaks across the entire log path.

## Learning objectives

After this lesson, you will be able to:

1. Explain how Spring Boot places `traceId` and `spanId` into log correlation.
2. Distinguish trace context, baggage, correlation IDs, and authenticated identities.
3. Identify points where secrets, PII, or business data can leak through logs.
4. Prevent log injection and log entry forging from input data.
5. Maintain accurate MDC/context when requests cross executors, async listeners, and Reactor.
6. Design allowlisting, redaction, access control, retention, and auditing for the log pipeline.
7. Test for leaks using synthetic requests, log scanning, and concurrent workloads.

## 1. What problem does log correlation solve?

A request may traverse multiple modules:

```text
POST /orders
  -> orders.CheckoutService
  -> pricing.QuoteService
  -> payments.PaymentService
  -> publish OrderPlaced
  -> inventory.OrderPlacedListener
```

Each module may write logs at different times. Without linking metadata, operators must search by timestamp, thread, or message text and can easily mix up concurrent requests.

With Micrometer Tracing, Spring Boot can place `traceId` and `spanId` into MDC. The default log correlation ID is built from these two values, helping to:

- Find logs belonging to the same trace.
- Distinguish individual spans/operations within a trace.
- Cross-reference logs with the trace backend.
- Follow calls across module or service boundaries.
- Investigate async failures when context is propagated properly.

Example:

```text
2026-11-27 10:15:20.100 INFO [shop-service,4bf92f3577b34da6a3ce929d0e0e4736,00f067aa0ba902b7] orders.CheckoutService : Order accepted
2026-11-27 10:15:20.125 INFO [shop-service,4bf92f3577b34da6a3ce929d0e0e4736,8a3f4e1c2d9b7a10] payments.PaymentService : Payment authorized
```

Both logs share the same `traceId` but have different `spanId` values because they belong to two different spans. This is normal behavior. Do not require every log in a trace to have the same pair of values.

## 2. How does Spring Boot generate correlation IDs?

When Micrometer Tracing is configured, Spring Boot includes a correlation ID in logs by default. The correlation ID is constructed from MDC values:

- `traceId`: trace identifier.
- `spanId`: current span identifier.

Spring Boot 3.5 and 4.x can customize the format via `logging.pattern.correlation`.

Example:

```yaml
logging:
  pattern:
    correlation: "[shop-service,%X{traceId:-},%X{spanId:-}] "
  include-application-name: false
```

The trailing space in the pattern separates the correlation ID from the logger name in the default format. If the custom pattern already includes the application name, disable the default application name field to avoid duplication.

If using custom MDC key names, the pattern must reference the actual keys. Some tracer/bridge setups have their own MDC conventions; verify the log output of your running version rather than assuming all implementations behave identically.

### 2.1. A correlation ID is not an access token

`traceId` and `spanId` are observability identifiers:

- They do not prove the caller is logged in.
- They do not prove permission to access a resource.
- They do not replace a session ID or authentication principal.
- They must not be used as authorization keys or for business decisions.

Knowing a `traceId` does not grant someone permission to view traces or logs. Backends must still enforce access control by user/team/tenant and data policy.

### 2.2. Correlation IDs can appear even if a trace is not stored

Sampling decides which traces/spans are recorded or exported. Log correlation and trace export are two separate data paths. Depending on tracer and sampling configuration, logs may carry a correlation ID while the trace does not appear in the backend due to sampling or export failures.

Conversely, a log lacking a correlation ID may come from startup/shutdown, a scheduler, or code running outside a trace scope. Do not treat every log missing a correlation ID as a security bug; define which logs are required to carry context.

## 3. Distinguishing trace context, baggage, and correlation metadata

| Component | Purpose | Security rule |
| --- | --- | --- |
| `traceId` | Link spans within a trace | Use for search, not as identity |
| `spanId` | Identify an operation/span | Do not use as credential or authorization |
| `traceparent` | Propagate trace ID, parent ID, and flags across boundaries | External data must still be treated as untrusted |
| `tracestate` | Propagate vendor-specific trace state | Accept only formats/sizes supported by the propagator |
| Baggage | Propagate key/value metadata across services | Allowlist fields only; no secrets/PII |
| Custom request/correlation ID | Aid finding requests in logs | Validate, bound size, and separate client-supplied IDs |
| Authenticated principal | Identity verified by the security layer | Record per separate audit policy, do not infer from trace context |

### 3.1. Do not write all baggage to logs

Baggage can be propagated automatically across instrumented HTTP requests. A field added at ingress can reach downstream services or third-party APIs.

Do not place the following values into baggage:

- Access tokens, API keys, passwords, or session secrets.
- Emails, phone numbers, addresses, or unnecessary personal data.
- Payment data or request contents.
- Customer IDs/tenant IDs without a valid purpose, legal basis, and controls.

Only propagate approved fields necessary for telemetry. Baggage has no built-in integrity mechanism proving a value came from a trusted service. Never use baggage to make access decisions or trust an actor.

### 3.2. Trace context from clients is untrusted data

External requests may send `traceparent`, `tracestate`, or custom correlation headers. Propagators validate format structure, yet a valid header format does not prove a trusted sender.

At public ingress:

- Accept only propagation formats supported by your system.
- Do not log arbitrary trace/baggage headers verbatim.
- Do not use a client-sent trace ID as audit identity proof.
- Establish an explicit policy on whether to continue a remote trace context or start a new trace at the trust boundary.
- Cap the size and count of forwarded metadata.
- Do not let external sampled flags or metadata exceed telemetry budgets uncontrolled.

If a client-supplied correlation ID must be kept, record it in a distinct field whose name reflects its origin, after validation and length bounding. Do not overwrite the internal `traceId` with an arbitrary string.

## 4. Common leak paths

### 4.1. Logging full HTTP requests/responses

Middleware, filters, or debug interceptors may log:

- Authorization headers.
- Cookie and Set-Cookie headers.
- Query parameters.
- Request/response bodies.
- Multipart upload metadata or file paths.
- Exception messages containing input.

These fields can contain tokens, passwords, personal data, payment data, or business contents. Do not enable full request/response logging in production as a default way to improve correlation.

### 4.2. Logging custom baggage or MDC

A field placed into baggage or MDC can appear in many downstream logs. If the field contains an email, user ID, tenant secret, or token, a convenient correlation setting can expand the leak across multiple services.

Check:

- MDC keys created by the tracing bridge.
- MDC keys added by the application.
- Baggage fields bridged into MDC.
- Structured logging customizers.
- Logging patterns/layouts.

### 4.3. Logging exceptions and SQL

Stack traces may contain:

- SQL queries and bind parameters.
- Internal URLs or connection strings.
- File paths.
- Header/request metadata.
- Exception messages containing input data.

Do not assume stack traces are automatically safe data. Keep diagnostic information while redacting/formatting where appropriate; do not log entire objects or request payloads just for extra context.

### 4.4. Log injection and log forging

If input containing CR/LF or control characters is concatenated into log text, attackers can inject fake log lines or corrupt event structure.

Unsafe example:

```java
logger.warn("Login failed for user " + username);
```

Parameterized logging is better at preserving the message template:

```java
logger.warn("Login failed for user {}", username);
```

However, placeholders do not automatically strip CR/LF or control characters. Use structured logging encoders/layouts that escape values properly for the format, cap length, and validate/sanitize fields from other trust zones.

## 5. Designing safe logs

### 5.1. Use a field allowlist

A business log typically only needs:

| Field | Example | Notes |
| --- | --- | --- |
| `timestamp` | UTC timestamp | Use consistent timestamps |
| `service.name` | `shop-service` | Fixed service name |
| `module.identifier` | `orders` | Bounded module ID |
| `event.name` | `order.accepted` | Stable event name |
| `traceId` | Trace identifier | Use for correlation when present |
| `spanId` | Span identifier | May differ across logs in the same trace |
| `actor.type` | `customer`, `service`, `admin` | Record actor type only if useful |
| `actor.ref` | Approved reference | Do not log email/username by default |
| `result` | `success`, `denied`, `failed` | Bounded values |
| `error.type` | Standardized exception class/type | Avoid dynamic messages |

Do not dump entire domain objects into logs. Select individual fields with a clear operational or audit purpose.

### 5.2. Structured log example

With the SLF4J 2 fluent API:

```java
log.atInfo()
    .addKeyValue("event.name", "order.accepted")
    .addKeyValue("module.identifier", "orders")
    .addKeyValue("result", "success")
    .addKeyValue("order.ref", safeOrderReference)
    .log("Order accepted");
```

Select a JSON encoder/layout supporting structured key-values so values are encoded properly. `safeOrderReference` should be an approved reference, not raw sensitive data.

Example Spring Boot structured console logging configuration on supported versions:

```yaml
logging:
  structured:
    format:
      console: ecs
```

Structured logging does not perform redaction automatically. You still need allowlists, data classification, size limits, and inspection of actual output.

### 5.3. Do not log the following fields

- Passwords, access tokens, refresh tokens, API keys, private keys.
- `Authorization`, `Cookie`, `Set-Cookie`, or session secrets.
- Payment card data and bank credentials.
- Request/response bodies containing customer data.
- Emails, phone numbers, addresses, or government identifiers without proper justification and controls.
- SQL bind values, connection strings, or secrets inside exceptions.
- Full baggage or full request headers.

If linking to an actor or customer is necessary, use an approved/pseudonymized reference per data policy. Do not simply hash a sensitive value and assume it is anonymous; stable hashes can still link an individual across multiple systems.

## 6. Context propagation and the risk of MDC leaking across requests

Spring Boot/Micrometer manages trace scopes and MDC correlation. When code hops to another thread, context may not propagate if the executor/callback does not support propagation.

Distinguish two bugs:

1. **Lost context:** logs in a worker lack `traceId`/`spanId`.
2. **Leaked context:** a reused worker thread retains MDC from a prior request and logs a new request under the wrong correlation ID.

The second bug is more severe because it can attach User A's logs to User B's trace, misleading investigations and potentially exposing activity relationships.

### 6.1. Use context propagation for executors

With Spring Framework supporting `ContextPropagatingTaskDecorator`, you can configure an executor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncConfiguration {

    @Bean
    TaskExecutor contextAwareExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("context-aware-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

Attach the right executor to `@Async` or task submissions needing propagation. Verify your Spring Framework/Micrometer Context Propagation version and the `ThreadLocalAccessor` implementations registered in the application.

Do not manually copy the entire MDC map into a thread pool and forget to restore previous values. Thread pools reuse threads; every context scope must be closed/restored even when a task throws an exception.

### 6.2. Spring Modulith async listeners

`@ApplicationModuleListener` has asynchronous semantics and its own transaction per Spring Modulith configuration. Do not assume logs inside a listener always carry the same trace context as the event publisher.

Clarify:

- Is the listener expected to inherit trace context?
- Which executor/dispatcher runs the listener?
- Is context captured at submission and restored during execution?
- Can the listener re-run after restart/retry?
- If traces are separate, do logs carry safe metadata to relate back to the publication/event?

Do not use raw event payloads or sensitive data as correlation metadata merely to join publisher and listener logs.

### 6.3. Reactor and callbacks

Reactor uses Reactor Context; MDC is ThreadLocal-based. When switching schedulers or combining callbacks with executors, context needs appropriate propagation mechanisms. Verify:

- Automatic/context-propagation mode of your stack.
- Whether custom callbacks capture/restore context properly.
- Whether logs before and after `publishOn`/`subscribeOn` correlate accurately.
- Whether context lingers after a reactive chain completes.

Do not conclude propagation works solely because logs on the HTTP thread carry a correlation ID.

## 7. Trust boundaries when receiving correlation headers

### 7.1. W3C Trace Context

The `traceparent` header carries trace ID, parent span ID, and trace flags. Propagators parse the standard format, yet trace context remains metadata supplied by another process.

At gateways/public ingress:

- Validate and parse using a standard propagator.
- Limit header count and size.
- Do not log raw malformed values verbatim.
- Do not use trace IDs to authenticate actors.
- Do not let arbitrary baggage flow through to every downstream service.
- Decide explicitly which remote parents are trusted and set sampling policies accordingly.

### 7.2. Custom correlation headers

If the application receives `X-Correlation-ID`:

1. Determine whether the sender is trusted.
2. Validate charset and length.
3. Strip CR, LF, and control characters.
4. Keep a distinct field name, e.g. `client.correlation_id`.
5. Never use this value in place of trace ID or authenticated principal.
6. Never reflect invalid raw values verbatim into responses/logs.

If an internal ID is needed to trace requests, generate it at ingress with a suitable generator and keep it separate from client-supplied values.

### 7.3. Baggage forwarding

Baggage can be automatically sent over HTTP by instrumentation. Before enabling remote baggage fields:

- Identify which services receive each field.
- Check whether any third-party APIs or trust boundaries lie on the path.
- Allowlist only necessary keys and values.
- Never put secrets, credentials, or PII into baggage.
- Set limits on field size and count.
- Inspect downstream logs/traces to ensure no unintended fields appear.

Never use baggage to carry authorization, tenant permissions, or policy decisions.

## 8. Checking whether log correlation leaks data

A verification process must inspect source code, log output, and the log pipeline.

### 8.1. Inspect source/configuration

Look for:

- `logger.info/debug/warn/error` logging requests, responses, or domain objects.
- Logging filters/interceptors logging headers/bodies.
- Custom MDC fields or baggage correlation fields.
- Exception handlers logging `exception.getMessage()` containing input.
- SQL logging or bind parameter logging enabled in production.
- Log patterns/JSON customizers dumping the entire MDC.
- Async executors failing to propagate/restore context.

Pay special attention to debug configurations turned on temporarily during an incident and left enabled afterward.

### 8.2. Inspect actual log output

Send a synthetic request containing:

- Valid trace context.
- A fake allowlisted baggage field.
- An input value containing CR/LF and control characters.
- A long string exceeding expected limits.
- Fake markers representing token/email/password (do not use real secrets).

Then verify:

- Log records remain valid structured events.
- Control characters are encoded/sanitized.
- No sensitive markers appear in log output.
- Correlation ID matches the request's trace/span.
- No logs from other requests carry the wrong context.
- Baggage does not appear in services not permitted to receive it.

### 8.3. Concurrent testing to detect MDC bleed

Run two concurrent requests with different trace IDs and force them onto a shared executor thread pool. Log at:

- Before submitting the task.
- At the start of the task.
- After an async boundary.
- Inside finally/completion paths.
- In the next task on a thread that may be reused.

Expected results:

- Every log carries the context of the right request/task.
- No log from Request A appears under Request B's trace ID.
- Independent tasks do not inherit stale MDC.
- After exceptions/cancellation, context is restored.

Repeat the test with successful tasks, thrown exceptions, timeouts, and cancellations.

## 9. Redaction and data minimization

### 9.1. Redact at the source

Prefer not generating logs containing secrets/PII at all. Redaction at the Collector is an additional defense layer, because data may already have passed through:

- Application memory.
- Async log queues.
- stdout/container runtime.
- Local agents or sidecars.
- Network transport.
- Collector processors.

If forbidden data was already written in the application, redacting it later does not make the initial collection safe.

### 9.2. Redaction policy

| Field | Action |
| --- | --- |
| Authorization/Cookie | Remove completely |
| Password/API key/token | Remove completely; do not merely mask partially unless required |
| Request/response body | Do not log by default |
| Email/phone/address | Remove or pseudonymize per approved policy |
| SQL bind parameters | Disable or redact |
| Exception message | Standardize; do not put sensitive input into messages |
| Trace ID/span ID | Keep for correlation per access policy |
| Module ID/event name | Keep if permitted technical metadata |

### 9.3. Do not treat masking as anonymization

Partially masking an email or hashing a customer ID can still allow linking a user across logs. Evaluate re-identification risk and log store access permissions. Retain identifiers only when there is a specific purpose, basis, and retention period.

## 10. Protecting the log pipeline

### 10.1. Access permissions

Logs can reveal module structure, service names, infrastructure internals, and user activity. Restrict:

- Who can search production logs.
- Who can view raw headers/exception details if present.
- Who can export/download logs.
- Who can modify retention or logging levels.
- Who can read audit/security logs.

Separate read, write, administrative, and delete permissions. Record access audits for sensitive searches/exports per organizational policy.

### 10.2. Protecting transit and storage

- Use TLS for log transport over untrusted networks.
- Encrypt at rest per backend capabilities.
- Restrict permissions on log files/stdout collection and log stores.
- Protect logs against unauthorized modification/deletion.
- Monitor stalled or disconnected log pipelines.
- Synchronize clocks across services/hosts.
- Bound queues/disk so log floods cannot exhaust application resources.

### 10.3. Retention and disposal

Set separate retention for application logs, security audit logs, traces, and copies/backups. Do not keep logs longer than needed, nor delete them before mandatory policy retention expires. Define how data deletion requests are handled and how lifecycles apply to backups/exports.

### 10.4. Logging failures

Do not let log pipeline failures accidentally leak information via fallback console output or exceptions. For routine operational logs, usually avoid failing business requests when the log backend is temporarily down; for mandatory security audit events, establish dedicated durability/availability policies. Decide fail-open vs. fail-closed based on event type and business requirements rather than applying one rule to all logs.

## 11. Distinguishing correlation logs and security audit logs

Correlation helps find log lines belonging to the same trace; audit logs record actor, action, object, and outcome for auditing requirements.

| Criterion | Operational correlation log | Security audit log |
| --- | --- | --- |
| Goal | Debug and trace requests | Record security/accountability events |
| Trace ID | Useful to link logs/traces | Supplementary field, not actor proof |
| Actor identity | May be unnecessary | Requires verified identity per policy |
| Action/result | Technical processing description | Records controlled action and outcome |
| Retention/access | Per log operations policy | Per separate audit/security policy |
| Integrity | Protect the log store | May require stricter tamper-evidence and audit access controls |

For example, audit events should record verified actor reference, action, safe resource reference, outcome, and timestamp. Never infer the actor from `traceId`, baggage, or correlation headers.

## 12. Runbook when a leak is detected via log correlation

### Step 1 — Contain data scope

- Identify the leaked field: token, PII, baggage, request body, or correlation metadata.
- Identify the service/module, environment, and start time.
- Check whether logs were forwarded to third parties or other tenants.
- Identify indexes, archives, backups, and exports holding the data.

### Step 2 — Stop further generation

- Disable or fix the offending logger/filter/customizer.
- Remove fields from baggage propagation if unnecessary.
- Block request/response body logging in production.
- Redact fields at the source and verify structured encoders.
- Restrict log store access while remediating.

### Step 3 — Assess copy scope

- Locate log copies in central stores, sidecars, archives, and backups.
- Determine retention periods and appropriate purge procedures.
- Audit who accessed or downloaded the logs.
- If secrets/credentials were leaked, trigger rotation/revocation workflows.
- If personal data was leaked, escalate per organizational incident/privacy workflows.

Never paste leaked secret values or PII back into tickets/chat just to show evidence. Use record IDs, field names, and redacted samples.

### Step 4 — Verify the fix

- Run synthetic requests containing fake markers.
- Check log output and downstream baggage.
- Run concurrent async tests to detect MDC bleed.
- Scan new logs against approved sensitive patterns.
- Confirm the log pipeline still receives required security events.
- Record configuration/version, test results, and owner sign-off.

## 13. Example code review checklist

When reviewing logging/tracing changes:

- [ ] Message templates are fixed; never concatenate raw input strings.
- [ ] Never log authorization, cookies, tokens, passwords, or request bodies.
- [ ] Never serialize entire domain objects into logs.
- [ ] Client-sourced fields are validated, length-bounded, and encoded.
- [ ] Structured logging encoders escape CR/LF/control characters.
- [ ] MDC contains only allowlisted fields.
- [ ] Baggage contains only approved keys/values.
- [ ] Trace/correlation IDs are never used as identity or authorization.
- [ ] Executors/async listeners/Reactive flows have verified context propagation.
- [ ] Context scopes are restored after success, exceptions, timeouts, and cancellations.
- [ ] Log access, transport, retention, and exports comply with policy.
- [ ] Tests exist to detect leakage and log injection.

## 14. Self-check exercises

**Question 1.** Two logs share the same `traceId` but have different `spanId` values. Is this a correlation bug?

**Question 2.** A request carries a valid `traceparent`. Can we trust that the sender is an internal service? Why?

**Question 3.** Why should emails or access tokens not be placed in baggage and configured to appear in MDC?

**Question 4.** Does parameterized logging completely prevent CR/LF log injection?

**Question 5.** An async worker lacks a correlation ID. What should you check before concluding there is a bug?

**Question 6.** A log from Request A appears with Request B's trace ID on a shared thread pool. What kind of bug is this and what extra tests are needed?

**Question 7.** Why can a trace ID not replace actor identity in a security audit log?

**Question 8.** Is redaction at the Collector sufficient if the application already writes tokens to stdout?

**Question 9.** Sampling drops a trace from the backend. Does that necessarily mean the log correlation ID also disappears?

### Answer hints

1. No. Different operations within the same trace normally have their own span IDs; what matters is that the trace ID links properly and span relationships are constructed accurately.
2. No. The header can come from an external client; valid format does not prove origin or identity.
3. Baggage can be automatically forwarded to downstream/third-party services and appear in logs; tokens/emails create secret and personal data exposure risks.
4. No. Placeholders preserve templates but do not automatically sanitize CR/LF; structured encoders, validation, and length bounds are needed.
5. Check whether the task is expected to receive context, which executor is used, context capture/restore, async listener semantics, and Reactor/callback boundaries.
6. This is MDC/context bleed or stale ThreadLocal state. Test concurrent requests, thread reuse, exceptions, cancellations, and cleanup/restore.
7. Trace ID is only correlation metadata; it does not verify the principal, authentication, or access rights.
8. No. Data has already passed through the process, stdout, and possibly local buffers/agents before the Collector; prevent or redact at the source.
9. Not necessarily. Log correlation and trace export are two pipelines; depending on tracer/sampling configuration, MDC IDs may still be written to logs even when the trace is not stored.

## 15. Checklist for checking leaks via log correlation

- [ ] Confirmed Spring Boot/Micrometer Tracing version and MDC key names.
- [ ] Verified the actual log correlation format.
- [ ] Trace ID and span ID used strictly for correlation, never as credentials/identity.
- [ ] Never log full request/response headers or bodies.
- [ ] Never log Authorization, Cookie, tokens, passwords, API keys, or payment data.
- [ ] Baggage is allowlisted and carries no unnecessary secrets/PII.
- [ ] Client correlation headers are validated, bounded, and recorded with separate origin naming.
- [ ] Structured logging encoder escapes CR/LF/control characters.
- [ ] Logged input is length-bounded and cannot forge log records.
- [ ] MDC/context propagates properly across executors, async listeners, and Reactor.
- [ ] No MDC bleed across concurrent requests.
- [ ] Redaction occurs at the source; Collector is only an extra defense layer.
- [ ] Log stores have access controls, secure transport, retention, and auditing.
- [ ] Tested synthetic leakage markers and inspected log output/downstream services.
- [ ] Runbook exists for handling leaks, rotation/revocation, and copy purging.

## 16. Key takeaways

Spring Boot/Micrometer Tracing log correlation typically uses `traceId` and `spanId` in MDC. These IDs link logs to traces, but they do not verify identity or permissions. Baggage and correlation headers can originate externally, travel across many services, and appear in logs; allowlist only necessary metadata and never put secrets/PII inside them.

Prevent leaks at the source: never log credentials, request/response bodies, or full domain objects; use structured logging encoders, enforce length limits, and check CR/LF handling. Verify context propagation across executors, async listeners, and Reactor to avoid lost context or MDC bleed between requests. Protect log stores with access controls, TLS, retention, and auditing. When leaks are detected, contain all copies, stop further generation, rotate/revoke compromised secrets, and verify with synthetic tests.

### References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): correlation IDs in logs, MDC, and `logging.pattern.correlation`.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): logging patterns, MDC, and structured logging.
- [Micrometer Tracing — Context Propagation](https://docs.micrometer.io/tracing/reference/configuring.html): propagation across ThreadLocal, Observation, and Reactor context.
- [Micrometer Tracing — Span and Baggage Scopes](https://docs.micrometer.io/tracing/reference/context-contracts.html): managing span/baggage scopes and thread context.
- [OpenTelemetry — Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/): propagation behavior and security considerations of baggage.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): trace context across service boundaries and baggage.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to exclude, log injection, access control, and retention.
