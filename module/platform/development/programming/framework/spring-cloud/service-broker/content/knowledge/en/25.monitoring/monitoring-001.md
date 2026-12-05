# Structured Logging by Platform, Instance, Binding, and Operation

In the **SPRING_CLOUD_SERVICE_BROKER** module, an Open Service Broker API (OSB API) request may pass through multiple components before completion: the platform sends an HTTP request, the broker authenticates and checks permissions, the application service updates state, the database stores the instance/binding/operation, an asynchronous worker processes it, and then the provider adapter calls the infrastructure. When a timeout or error occurs, a log line that only states “provision failed” is not enough to identify which foundation, instance, binding, or operation the request belongs to.

Structured logging solves this problem by recording each event as fields with stable names and data types, typically serialized to JSON. Instead of parsing free-form message strings, operators can filter by platform, service instance, binding, operation, trace, or outcome. This organization is especially useful when the broker serves multiple tenants, multiple Cloud Foundry foundations or Kubernetes clusters, and handles asynchronous operations.

This lesson covers the log schema for the OSB lifecycle, how to correlate requests with operations and provider calls, how to propagate context across threads and queues, logging configuration in Spring, protecting sensitive data, and operating logs at scale. The goal is to trace an incident across the entire system without turning logs into a storage location for credentials or personal data.

## 1. How Does Structured Logging Differ from Free-Form String Logging?

Free-form string logging typically records information as a single message:

~~~text
Provision failed for instance instance-7f3a on production because provider timed out
~~~

Humans can read it, but systems struggle to filter accurately if each class writes messages differently. Field names, word order, ID formatting, and error formats can change between versions.

A structured log represents the same event using fields:

~~~json
{
  "timestamp": "2026-11-27T10:30:12.451Z",
  "level": "ERROR",
  "event.name": "osb.provision.provider_timeout",
  "platform.id": "cf-prod",
  "service.instance.id": "instance-7f3a",
  "service.id": "service-postgresql",
  "plan.id": "plan-standard",
  "operation.id": "op-92b1",
  "provider.name": "postgresql",
  "outcome": "RETRYABLE_FAILURE",
  "duration_ms": 30000
}
~~~

Fields with stable names enable queries such as:

- Find all provision errors for a given platform.
- Track a service instance across updates and deprovision.
- Find bindings associated with an instance.
- Aggregate logs for an asynchronous operation.
- Compare timeouts by provider or operation type.
- Identify which request triggered a provider call and its final outcome.

Structured logging does not require every log to contain every field. Each event has a set of common fields and a set of event-specific fields. The schema must define which fields are required, which are optional, and which values are allowed.

## 2. Distinguishing Platform, Tenant, Instance, Binding, and Operation

The broker must keep identifiers at the right level. Do not use a single generic ID to represent multiple entities.

| Field | Represents | Example |
|---|---|---|
| **platform.id** | Authenticated or normalized platform/foundation | cf-prod |
| **platform.instance_id** | A platform instance if the integration supports this identifier | foundation-prod-01 |
| **tenant.id** | Internal tenant owning the resource | tenant-payments |
| **service.instance.id** | Service instance ID provided by the platform | instance-7f3a |
| **service.id** | Offering in the catalog | service-postgresql |
| **plan.id** | Selected plan | plan-standard |
| **service.binding.id** | Binding ID provided by the platform | binding-billing |
| **operation.id** | Token/ID of an asynchronous operation | op-92b1 |
| **request.id** | Identifier of a specific HTTP request | req-a81d |
| **trace_id** | Distributed trace linking multiple spans | 4bf92f... |
| **provider.resource.id** | Actual resource at the provider | db-991 |

These IDs are related but not interchangeable. A service instance can have multiple bindings and multiple operations over time. One operation can generate multiple provider requests. A retried HTTP request can be linked to an existing operation if idempotency determines it represents the same intent.

In a multi-foundation environment, `service.instance.id` can collide across two platforms. When querying logs, combine it with `platform.id` or an authenticated platform namespace. Do not assume an instance ID is globally unique across the entire system.

Do not dump the entire context object into a single JSON field and expect queries to understand it. Normalize the needed attributes into separate fields, keeping only a minimal snapshot if required for audit purposes.

## 3. Designing a Common Schema for Every Event

A log event should have a common section so all services in the broker can be queried the same way.

| Group | Suggested Fields | Meaning |
|---|---|---|
| Timestamp | @timestamp or timestamp | Time the event occurred in UTC |
| Level | level | DEBUG, INFO, WARN, ERROR |
| Source | service.name, service.version, service.environment | Application and version |
| Event | event.name, event.category, event.action | Event type and action |
| Request | request.id, http.request.method, http.route, http.response.status_code | HTTP request |
| Trace | trace_id, span_id, trace_flags | Distributed tracing correlation |
| Platform | platform.id, platform.instance_id | Platform source |
| Ownership | tenant.id | Resolved tenant permitted to be logged |
| OSB resource | service.instance.id, service.binding.id, service.id, plan.id | Resource lifecycle |
| Operation | operation.id, operation.type, operation.state | Asynchronous processing |
| Provider | provider.name, provider.resource.id, provider.request.id | Infrastructure integration |
| Outcome | outcome, duration_ms, retry_count | Result and performance |
| Error | error.type, error.code, error.message | Sanitized error classification |

You can follow OpenTelemetry semantic conventions or a compatible internal schema. Most importantly, pick a consistent convention and document it. Do not let each module invent `instanceId`, `instance_id`, `sid`, or `resource` for the same concept.

### 3.1. Required Fields and Optional Fields

A schema can specify:

- Every event has timestamp, level, service name, and event name.
- HTTP events have request ID, method, route, and status code.
- Lifecycle events have platform ID and service instance ID.
- Binding events have binding ID.
- Async events have operation ID and operation type.
- Provider events have provider name; resource ID is logged only if non-sensitive and necessary.
- Error events have error type and outcome.

Do not fill every field with the string "null" or "unknown" just to make JSON uniform. Fields without values should be omitted or represented as `null` according to the schema convention. If the platform cannot be determined, log a resolution state such as `platform.resolution="UNRESOLVED"` instead of assigning a default foundation.

## 4. Event Names Should Describe Stable Actions

Event names must reflect business actions, independent of class names or free-form messages.

| Event name | When to log |
|---|---|
| osb.request.received | Broker receives a request |
| osb.request.rejected | Request is rejected before lifecycle side effects |
| osb.catalog.served | Catalog is returned |
| osb.provision.accepted | Provision is accepted |
| osb.provision.started | Worker starts provisioning |
| osb.provision.completed | Provision completes |
| osb.provision.failed | Provision fails |
| osb.instance.updated | Instance update completes |
| osb.binding.created | Binding is created |
| osb.binding.revoked | Binding has been revoked |
| osb.deprovision.completed | Deprovision completes |
| osb.operation.polled | Platform polls operation status |
| provider.request.sent | Adapter sends provider request |
| provider.request.completed | Provider returns result |
| quota.reservation.created | Reservation is created |
| quota.reservation.released | Reservation is released |

Event names should remain stable across versions. Before renaming an event, consider dashboards, alerts, queries, and downstream pipelines currently using it.

Do not use event names to embed IDs, tenants, or dynamic information. For example, `osb.provision.instance-7f3a.failed` increases event type cardinality and makes querying difficult. Use `event.name="osb.provision.failed"` and a separate `service.instance.id` field.

## 5. An OSB Lifecycle Requires Multiple Linked Events

A provision request may create a reservation, an operation, an outbox event, a provider call, and a final result. Do not log only once after completion, because if it fails midway you will not know which step was reached.

Example timeline:

~~~text
10:30:00.100  osb.request.received
10:30:00.115  osb.provision.accepted
10:30:00.130  operation.created
10:30:00.150  outbox.event.published
10:30:00.220  osb.provision.started
10:30:00.350  provider.request.sent
10:30:12.451  provider.request.completed
10:30:12.470  osb.provision.completed
~~~

Events are linked by request ID, trace ID, operation ID, platform ID, and instance ID. Each event may be emitted by a different process or worker, yet still be queried as part of the same lifecycle.

### 5.1. Request Accepted Is Different from Operation Completed

For asynchronous operations, HTTP 202 only means the broker accepted the request for processing according to the contract. It does not mean the provider has finished creating the database.

Separate events should be logged:

- `osb.provision.accepted`: the broker recorded the operation.
- `osb.provision.started`: a worker claimed the operation.
- `provider.request.completed`: the provider call returned a result.
- `osb.provision.completed`: the instance state was successfully committed.

If the provider times out, logs must show the timeout as the outcome of the provider call; do not log provision completed just because the broker returned HTTP 202.

### 5.2. Retries Must Include Attempt Metadata

For provider calls or worker retries, you can log `retry_count`, `attempt`, `next_retry_at`, and `error.type`. Do not emit a new event with a different operation ID on each retry if it is still the same operation. Keep operation identity stable and use the attempt number to distinguish executions.

## 6. Linking Request, Trace, and Operation

Three types of identifiers are typically needed:

- **request.id:** a single HTTP request arriving at the broker.
- **trace_id/span_id:** links distributed steps within the same trace.
- **operation.id:** a lifecycle operation that can outlive the HTTP request.

For example, the platform sends a provision request and receives HTTP 202. The HTTP request ends, but the worker continues running for several minutes. The worker is no longer on the same thread or process as the initial request. Therefore, the operation ID must be persisted so logs can be correlated after the request finishes.

A request event:

~~~json
{
  "timestamp": "2026-11-27T10:30:00.100Z",
  "level": "INFO",
  "event.name": "osb.provision.accepted",
  "request.id": "req-a81d",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "platform.id": "cf-prod",
  "tenant.id": "tenant-payments",
  "service.instance.id": "instance-7f3a",
  "operation.id": "op-92b1",
  "operation.type": "PROVISION",
  "outcome": "ACCEPTED"
}
~~~

A worker event:

~~~json
{
  "timestamp": "2026-11-27T10:30:00.220Z",
  "level": "INFO",
  "event.name": "osb.provision.started",
  "request.id": "req-a81d",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "platform.id": "cf-prod",
  "tenant.id": "tenant-payments",
  "service.instance.id": "instance-7f3a",
  "operation.id": "op-92b1",
  "operation.type": "PROVISION",
  "attempt": 1,
  "outcome": "STARTED"
}
~~~

Trace IDs can be propagated through message headers if tracing instrumentation supports it. Operation IDs must still exist independently because traces can end, be sampled out, or expire after retention. Logs must include the operation ID to investigate long-running lifecycles.

## 7. Client Correlation IDs and Trust Boundaries

The platform or gateway may send a correlation header, such as `X-Correlation-ID`. This header is useful for linking logs across components, but it is external input.

The broker must:

- Limit length.
- Accept only an allowed character set.
- Strip CR/LF and control characters to prevent log injection.
- Never use correlation ID for authentication or authorization.
- Generate an internal ID if the header is missing or malformed.
- Record `correlation.source` if distinguishing client-provided from generated IDs is needed.

Do not echo an arbitrary string from the request into a log message. If the gateway is responsible for overwriting the correlation ID, only trust headers from an authenticated gateway across the trust boundary.

Correlation ID and `traceparent` are also not synonymous. Correlation ID is an application query key; `traceparent` follows W3C Trace Context and is used by instrumentation to create traces/spans. Both can be stored when they serve different purposes.

## 8. Propagating MDC Across Spring Requests and Workers

SLF4J MDC typically uses `ThreadLocal` to attach key/value pairs to logs within thread scope. In Spring MVC, you can put request ID, platform ID, instance ID, or operation ID into MDC in a filter/interceptor and clear it after the request.

Illustrative filter example:

~~~java
public class OsbLoggingFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String requestId = validatedOrGeneratedRequestId(request);
        MDC.put("request.id", requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("request.id");
            MDC.remove("platform.id");
            MDC.remove("service.instance.id");
            MDC.remove("service.binding.id");
            MDC.remove("operation.id");
        }
    }
}
~~~

This is pseudocode: add helpers to validate headers, resolve platform scope after authentication, and handle exceptions according to your actual configuration. Do not take a platform ID directly from a query string and write it into MDC before authenticating the principal.

MDC does not automatically propagate safely across all thread pools, `@Async`, schedulers, or message listeners. When threads are reused, leftover MDC from a previous task can cause new request logs to be tagged with the wrong tenant or instance.

### 8.1. TaskDecorator for Executors

A Spring `TaskDecorator` can copy normalized context to an async task and restore the previous MDC after the task completes.

~~~java
public class MdcTaskDecorator implements TaskDecorator {

    @Override
    public Runnable decorate(Runnable task) {
        Map<String, String> captured = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
~~~

Copy only allowlisted and sanitized fields. Do not put raw authorization headers, access tokens, originating identity payloads, or the entire request context into MDC. For long-running queue workers, it is better to store normalized correlation/operation/platform/resource identifiers in message metadata, then build a fresh MDC in the consumer.

### 8.2. Reactor and Reactive Pipelines

`ThreadLocal`-based MDC does not naturally follow the Reactor Context when execution switches threads. If the broker uses WebFlux/Reactor, use context propagation mechanisms compatible with your Spring/Reactor version and OpenTelemetry instrumentation. Do not assume `MDC.put` at the start of a pipeline will be present in operators after `publishOn` or `subscribeOn`.

## 9. Propagating Context Through Message Queues

An asynchronous worker needs to know which operation is running and which platform owns the resource. Messages should contain the necessary identifiers, not the entire HTTP request.

Example message metadata:

~~~json
{
  "event_id": "evt-881a",
  "event_type": "osb.provision.requested",
  "platform_id": "cf-prod",
  "tenant_ref": "tenant-payments",
  "instance_id": "instance-7f3a",
  "operation_id": "op-92b1",
  "correlation_id": "corr-19f2",
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
  "created_at": "2026-11-27T10:30:00.150Z"
}
~~~

Message metadata should be re-validated at the consumer. The queue is another trust boundary; do not assume every message was created by a trusted producer. The consumer should verify event type, schema version, platform namespace, and operation ownership before performing provider side effects.

Do not serialize passwords, provider tokens, or binding credentials into messages just for logging convenience. Workers can fetch secrets via references stored in a secret manager after verifying access permissions.

## 10. Logging Bindings Without Exposing Credentials

A binding response may contain usernames, passwords, endpoints, certificates, or tokens. These values must never be logged verbatim.

A safe binding event:

~~~json
{
  "timestamp": "2026-11-27T10:31:14.002Z",
  "level": "INFO",
  "event.name": "osb.binding.created",
  "platform.id": "cf-prod",
  "tenant.id": "tenant-payments",
  "service.instance.id": "instance-7f3a",
  "service.binding.id": "binding-billing",
  "credential.mode": "PER_BINDING",
  "permission.profile": "read_write",
  "secret.reference.id": "vault-ref-71a2",
  "outcome": "SUCCESS"
}
~~~

You may log a secret reference ID if it does not reveal sensitive paths or access permissions. Do not log secret values, credential JSON, `Authorization` headers, private keys, or connection strings containing passwords.

Do not log full request/response bodies of the bind endpoint in production. If needed for debugging, log allowlisted fields such as role, provider type, and permission profile after validation; omit fields that may contain secrets.

## 11. Redaction and Sensitive Data Classification

Before writing logs, fields must be classified:

| Data Category | Examples | Policy |
|---|---|---|
| Technical identifiers | instance ID, binding ID, operation ID | Can be logged per access policy |
| Platform/tenant | foundation, tenant reference | Log normalized values, restrict access |
| Non-sensitive config | plan, role, storage tier | Allowlist by schema |
| PII | email, username, user GUID | Restrict or pseudonymize |
| Secret | password, token, private key, private certificate part | Never log |
| Network detail | host, internal IP, connection string | Log only when needed and reviewed |
| Raw payload | request body, full context | Do not log by default |
| Provider response | raw body/headers | Parse into safe error codes |

Redaction should happen before events reach appenders or collectors, rather than relying on dashboards to mask values after storage. If the framework supports structured arguments, use a field allowlist instead of serializing entire domain objects.

Do not rely on generic regexes to catch every secret. It is best not to pass secrets into logging calls in the first place. Redaction is an additional defense layer for cases where messages or exceptions accidentally include sensitive data.

## 12. Preventing Log Injection and Untrusted Data

Fields such as correlation ID, context namespace, provider error message, or originating identity may contain externally supplied strings. If placed directly into log messages, an attacker could inject newlines or control characters to forge log lines or break JSON structure.

Countermeasures:

- Use a JSON encoder with proper escaping.
- Validate length and allowed characters for identifiers.
- Do not concatenate raw strings into messages.
- Strip CR, LF, and control characters in text fields that do not allow them.
- Normalize Unicode when needed to avoid misleading representations.
- Limit exception/provider message length.
- Do not serialize raw HTTP headers.
- Retain original values only when justified for investigation and properly encoded/controlled.

Do not hand-roll JSON via string concatenation. Use the logging framework and encoder to handle escaping.

## 13. Logging in Spring Boot

Spring Boot allows configuring log levels, patterns, and appenders. To emit JSON, you can use a Logback-compatible encoder, such as a JSON encoder library chosen by the project. The library version must be compatible with your current Spring Boot/Logback version.

Illustrative Logback configuration example:

~~~xml
<configuration>
    <appender name="JSON_CONSOLE"
              class="ch.qos.logback.core.ConsoleAppender">
        <encoder class="net.logstash.logback.encoder.LogstashEncoder">
            <includeMdcKeyName>request.id</includeMdcKeyName>
            <includeMdcKeyName>platform.id</includeMdcKeyName>
            <includeMdcKeyName>tenant.id</includeMdcKeyName>
            <includeMdcKeyName>service.instance.id</includeMdcKeyName>
            <includeMdcKeyName>service.binding.id</includeMdcKeyName>
            <includeMdcKeyName>operation.id</includeMdcKeyName>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="JSON_CONSOLE"/>
    </root>
</configuration>
~~~

This is an encoder-dependent configuration example. Verify syntax and supported properties for the exact library version chosen. If using built-in Spring Boot structured logging in newer versions, prefer native support instead of adding another encoder. Avoid configuring two encoders that both serialize MDC, causing nested or duplicate fields.

### 13.1. Use Parameterized Logging

Use placeholders to avoid string construction when the log level is disabled:

~~~java
log.info(
    "OSB operation completed: type={}, state={}, durationMs={}",
    operationType,
    operationState,
    durationMs
);
~~~

With structured arguments, emit separate fields according to the chosen encoder. Do not embed all data into one long message. The message should explain the event; fields provide queryable data.

### 13.2. Controlled Exception Logging

When logging exceptions, record `error.type`, a normalized internal error code, and the stack trace in internal logs with appropriate access controls. Do not return stack traces to the platform in error responses.

Provider exceptions may contain URLs, request headers, or bodies. Before logging an exception message, verify whether the library or provider adapter includes credentials in the message. You can log the exception class, provider status code, and a safe error category instead of the raw message.

## 14. Distinguishing Logs, Metrics, Traces, and Audits

The four types of telemetry serve different goals:

| Type | Primary Question | Example |
|---|---|---|
| Log | What happened at a specific point in time? | Instance provision failed due to provider timeout |
| Metric | How do events/values change over time? | Provision failure rate over 5 minutes |
| Trace | Which components did a request traverse? | HTTP → service → DB → queue → worker → provider |
| Audit | Who performed a significant action and what was the outcome? | Actor A was permitted to deprovision instance B |

Do not use logs as metrics for high-volume dashboards. Also do not treat regular logs as an immutable audit trail. Audits may require separate storage, append-only write permissions, dedicated retention, and stricter access procedures.

Traces help analyze latency across services, but they do not replace operation IDs. An operation can span multiple traces or retries. Operation IDs must be preserved in the database and logs to connect the lifecycle over time.

## 15. Log Levels and Granularity

A log-level policy helps control volume and signal:

| Level | When to Use | Example |
|---|---|---|
| ERROR | Operation failed and requires action | Provider could not create resource after retry policy |
| WARN | Abnormal condition but system recovers | Second provider retry, reconciliation detected drift |
| INFO | Significant lifecycle events | Provision accepted/completed, binding revoked |
| DEBUG | Technical details during investigation | Query timing, sanitized policy decision details |
| TRACE | Extremely detailed data, enabled short-term only | Controlled protocol diagnostics |

Do not log the same error at `ERROR` in every layer. If the provider adapter already logged `ERROR` and the application service logs the same exception at `ERROR`, a single incident generates multiple identical records. Define which layer owns the final error log, while other layers can add context at `DEBUG` or rethrow a typed exception.

Do not leave `DEBUG`/`TRACE` enabled long-term in production if it could expose payloads or generate high volume. Dynamic log levels require authorization, auditing, and automatic expiration.

## 16. Querying Logs by Lifecycle

With a stable schema, operators can trace an incident from multiple angles.

### 16.1. By Platform and Instance

Find all events for an instance in a foundation:

~~~text
platform.id = "cf-prod"
AND service.instance.id = "instance-7f3a"
~~~

If the same instance ID appears across multiple foundations, the platform condition is mandatory to avoid mixing them up.

### 16.2. By Binding

~~~text
platform.id = "cf-prod"
AND service.instance.id = "instance-7f3a"
AND service.binding.id = "binding-billing"
~~~

This reveals binding creation, credential reference, retrieval, and revocation without viewing secret values.

### 16.3. By Operation

~~~text
operation.id = "op-92b1"
~~~

This query can connect the initial request, worker attempts, provider calls, and terminal state. If the operation was retried, filter further by attempt or event name to distinguish each execution.

### 16.4. By Provider Error

~~~text
provider.name = "postgresql"
AND error.type = "ProviderTimeoutException"
AND outcome = "RETRYABLE_FAILURE"
~~~

Use normalized fields instead of parsing free-form messages. This helps detect provider outages and compare across adapter versions.

## 17. Cardinality and Storage Costs

Logs can contain many unique IDs. That is normal for log indexes, but be careful when putting IDs into metric labels or dashboard dimensions.

| Field | Log field | Metric label |
|---|---|---|
| platform.id | Yes | Usually suitable if platforms are bounded |
| service.id | Yes | Suitable if catalog is small |
| plan.id | Yes | Suitable if plans are bounded |
| service.instance.id | Yes when needed | Avoid high-cardinality labels |
| service.binding.id | Yes when needed | Avoid |
| operation.id | Yes | Avoid |
| request.id | Yes | Avoid |
| tenant.id | Yes per policy | Usually avoid or use tenant group |
| provider.name | Yes | Suitable if providers are bounded |

Log volume grows with request rate, event count, and payload size. You should:

- Avoid logging the same event at every layer.
- Limit stack traces for high-frequency repeated errors.
- Use sampling for non-essential diagnostic events.
- Never sample mandatory audit events.
- Set retention per log type.
- Compress and partition by time.
- Monitor dropped logs, queue backlog, and ingestion delay.
- Separate security/audit logs from application debug logs if required by policy.

Do not drop critical lifecycle logs just to cut costs. Remove redundant fields, raw payloads, and duplicate events first.

## 18. Correlation Across Multiple Replicas and Platforms

The broker may run multiple replicas on Kubernetes. A request can hit pod A, create an operation, and then a worker on pod B processes it. Thus MDC is only temporary in-process context; identifiers needed for tracing must be stored in the database or message.

Principles:

- Request ID is generated at the API boundary.
- Trace context is propagated via HTTP and messaging instrumentation.
- Operation ID is persisted durably.
- Platform ID and tenant scope are normalized after authentication.
- Instance/binding IDs are extracted from the route and verified for ownership.
- Workers rebuild logging context from the operation record.
- Provider request ID is stored when returned by the provider.
- All replicas use the same field schema and UTC timezone.

Do not rely on pod name or thread name as the primary key to look up a lifecycle. They can be useful as `service.instance` or `process.thread.name` in diagnostics, but they do not replace OSB identifiers.

## 19. Testing Structured Logging

The logging schema also needs tests. Some bugs only appear when a field is missing, the encoder fails to serialize MDC, or async context leaks into another task.

| Test Group | What to Verify |
|---|---|
| Schema | Event has timestamp, level, event name, and required fields |
| Platform scope | Log includes authenticated platform ID |
| Resource scope | Instance/binding ID matches the request |
| Async propagation | Worker logs retain operation ID and appropriate trace context |
| MDC cleanup | Subsequent requests do not inherit MDC from previous requests |
| Secret redaction | Passwords/tokens/private keys never appear |
| Error safety | Provider exceptions do not leak raw secrets |
| Injection | CR/LF in correlation/context does not forge log entries |
| JSON encoding | Every event is valid JSON with stable field types |
| Cardinality | Dynamic IDs are not placed into metric labels |
| Retry | Attempt number increments while operation ID remains unchanged |
| Multi-platform | Same instance ID on two platforms is distinguished |

A useful test is sending two concurrent requests for two different platforms using the same instance ID but different platform IDs. After processing, inspect the log output and verify each event is tagged with the correct namespace. Another test runs two tasks on the same executor to confirm MDC is cleared or restored after the first task finishes.

Do not merely assert that the logger was called. Inspect the final JSON output after encoding because field naming, escaping, and MDC serialization may differ from what was passed to the logging API.

## 20. Implementation Checklist

Before releasing structured logging, confirm:

- [ ] A common schema and event naming convention are documented.
- [ ] Platform, tenant, instance, binding, and operation are separate fields.
- [ ] Request ID, trace ID, and operation ID are not used interchangeably.
- [ ] Platform ID is logged after authentication and normalization.
- [ ] Instance/binding IDs are scoped by platform when necessary.
- [ ] Accepted, started, provider result, and completed events are distinct.
- [ ] Async workers receive operation/correlation context from messages or the store.
- [ ] MDC is cleared after requests/tasks and propagated across executors in a controlled way.
- [ ] Reactive contexts use compatible propagation mechanisms instead of assuming `ThreadLocal`.
- [ ] `Authorization` headers, credentials, private keys, and raw binding bodies are never logged.
- [ ] Correlation/context fields are validated and protected against log injection.
- [ ] Provider errors are normalized before logging.
- [ ] Logs, metrics, traces, and audits have separate purposes and retention.
- [ ] High-cardinality IDs are not placed into metric labels.
- [ ] Tests cover JSON schema, async propagation, redaction, and multi-platform isolation.
- [ ] Volume limits, retention, access controls, and alerts for dropped logs are in place.

Structured logging makes it possible to trace an OSB lifecycle from the platform request to the database, worker, and provider. When every event carries verified platform, instance, binding, and operation identifiers, operators can query incidents across replicas without relying on free-form messages. Combining a stable schema, trace/correlation, properly lifecycle-managed MDC, and pre-write redaction allows Spring Cloud Service Broker to deliver deep observability while protecting credentials and tenant data.
