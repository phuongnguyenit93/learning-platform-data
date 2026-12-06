# Redacting Credentials in Logs, Traces, and Error Messages

RSocket can carry authentication credentials in metadata, `SETUP` data, or transport-level information. These values must remain confidential throughout the request lifecycle. If an application writes raw payloads, metadata, headers, or exceptions into logs and traces, credentials can escape the security boundary even when the connection is encrypted with TLS.

In module `INTEGRATION_REALTIME_RSOCKET`, protecting credentials goes beyond validating tokens on incoming requests. Applications must also control what gets written to logs, exported to tracing/APM systems, and returned in error messages. This article explains how to identify leak paths, select safe observability fields, redact sensitive values, and test to prove credentials never surface unintentionally.

## 1. Where Can Credentials Appear in an RSocket Session?

RSocket exchanges frames over TCP or WebSocket. Credentials can be placed in several locations depending on the chosen security mechanism:

- **SETUP metadata:** authentication or session credentials sent when opening the logical connection.
- **Request metadata:** credentials or tokens sent with each interaction if the application implements request-level authentication.
- **Composite metadata:** a single metadata frame can hold routes alongside other metadata entries, including sensitive ones.
- **Transport handshake:** WebSocket may carry `Authorization`, `Cookie`, or authentication headers during HTTP Upgrade.
- **URI:** query parameters like `access_token` can be recorded in access logs, proxy logs, or exceptions if tokens are placed in URLs.
- **Payload data:** passwords, OTPs, API keys, or personal data may inadvertently appear inside business DTOs.
- **Exceptions:** authentication, codec, or transport errors may embed header values, URIs, metadata, or payloads inside message/cause strings.

Values that must normally be treated as secrets include access tokens, refresh tokens, bearer tokens, API keys, client secrets, passwords, session cookies, OTP codes, private keys, and database credentials. Do not rely on field names alone to assume a value is safe; free-form text can also contain credentials.

## 2. Common Leak Paths

Credentials often enter observability systems due to overly broad logging or automatic telemetry collection:

| Source | Risk Example | Control |
|---|---|---|
| Application logs | Logging `request`, `payload`, `metadata`, or DTOs holding tokens. | Log selected fields only; never log raw objects or bodies. |
| Exception logs | Logging full messages and cause chains containing headers/URIs. | Classify errors, use safe error codes, and log only controlled exceptions. |
| Reactor/Netty wiretap | Recording raw bytes/frames or WebSocket HTTP handshakes. | Disable payload-level wiretap in production; enable controlled diagnostics only. |
| Distributed traces | Attaching tokens, headers, or metadata as span attributes. | Use an attribute allowlist and filter before exporting. |
| Baggage/MDC | Placing credentials into context propagated across services. | Propagate only correlation IDs and non-sensitive attributes. |
| Metrics | Using tokens or user identifiers as labels. | Use only low-cardinality, non-sensitive labels. |
| Proxy/access logs | Logging URI queries or WebSocket request headers. | Keep tokens out of URLs; strip sensitive headers from logs. |

TLS protects data in transit between endpoints. TLS does not hide credentials from the application after decryption, nor from endpoint logs, tracing agents, crash dumps, or APM backends receiving decrypted telemetry.

## 3. Designing Logging with an Allowlist

Rather than logging entire requests and attempting to scrub secrets afterward, predefine which fields are allowed to be logged. For an RSocket request, logs typically only need:

- Normalized route template or operation name.
- Interaction model: Request-Response, Fire-and-Forget, Request-Stream, or Request-Channel.
- Correlation ID or trace ID containing no credentials.
- Processing outcome and standardized error code.
- Processing duration, byte counts, or item counts if operationally needed.
- Internal/pseudonymous principal identifier only if data policy permits.

Never log raw `Payload`, `ByteBuf`, `DataBuffer`, metadata maps, authentication objects, DTOs containing secrets, or unvetted `Principal` objects. Even calling `toString()` on an apparently harmless object can print all of its fields.

Example safe logging in a handler:

```java
@MessageMapping("devices.status.get")
public Mono<DeviceStatus> status(
        @Payload StatusQuery query,
        Principal principal) {

    String correlationId = Correlation.currentId();
    String route = "devices.status.get";

    log.info(
        "RSocket request received route={} interaction={} correlationId={}",
        route,
        "request-response",
        correlationId
    );

    return deviceService.getStatus(query.deviceId(), principal);
}
```

`Correlation.currentId()` is an illustrative application API. Correlation IDs must be generated or validated at a trust boundary; never accept an arbitrary client-supplied value as a safe identifier. Note that `query`, `principal`, metadata, and tokens are omitted from the log.

### 3.1. Logging Authentication Outcomes Without Logging Credentials

When authentication fails, logs should record a categorized reason rather than credential data:

```java
void logAuthenticationFailure(String route, String correlationId,
                              AuthenticationFailure failure) {
    log.warn(
        "RSocket authentication rejected route={} code={} correlationId={}",
        route,
        failure.safeCode(),
        correlationId
    );
}
```

`safeCode()` only returns predefined codes such as `TOKEN_EXPIRED`, `TOKEN_INVALID`, or `PRINCIPAL_NOT_ALLOWED`. Never pass tokens, headers, raw exception messages, or metadata contents as log arguments. When deep investigation is needed, use an event ID and a restricted diagnostic store; never copy credentials there.

### 3.2. Redaction as a Second Line of Defense

Some systems must log dynamic attribute maps. In those cases, filter sensitive keys before logging:

```java
private static final Set<String> SENSITIVE_KEYS = Set.of(
    "authorization",
    "proxy_authorization",
    "password",
    "passwd",
    "token",
    "access_token",
    "refresh_token",
    "client_secret",
    "api_key",
    "cookie",
    "set_cookie"
);

static Object safeLogValue(String key, Object value) {
    String normalized = key.toLowerCase(Locale.ROOT).replace('-', '_');

    if (SENSITIVE_KEYS.contains(normalized)
            || normalized.endsWith("_token")
            || normalized.endsWith("_secret")) {
        return "[REDACTED]";
    }

    return value;
}
```

This is only a minimal example for a flat map. In real applications, filters must handle case insensitivity, nested maps, collections, varied field naming conventions, and free-form strings that may embed secrets. Do not treat this snippet as a complete filter for all data structures.

Key-based redaction cannot catch every token embedded inside strings like `"request failed for Bearer ..."`. Thus, a field allowlist remains the primary defense; key-based and pattern-based redaction serve only as secondary layers.

## 4. Never Log Raw RSocket Metadata or Payloads

Metadata can contain routes, authentication metadata, MIME types, or custom contexts. Payload data can contain business DTOs. Never log full metadata/payloads for debugging convenience:

```java
// Avoid: may expose credentials or business data.
log.debug("RSocket metadata={}", metadata);
log.debug("RSocket payload={}", payload);
```

Extract only approved fields, such as normalized routes and interaction models. If metadata is composite/opaque or contains unknown entries, treat the entire section as sensitive and do not log it. Never decode credentials solely to log them.

Never put tokens in routes, URI query strings, or stream names. Routes should be stable operation names; resource identifiers may appear in payloads or route variables per application contract, though PII and cardinality still require review before logging.

## 5. Redacting Credentials in Distributed Traces

Traces connect spans across clients, servers, and downstream services. Spans should describe the operation and outcome without carrying the secrets used to perform it.

Attributes that are generally safer once normalized:

| Trace Attribute | Recommended Value |
|---|---|
| Route | Normalized route template or operation name. |
| Interaction | `request-response`, `fire-and-forget`, `request-stream`, `request-channel`. |
| Transport | `tcp` or `websocket`. |
| Outcome | `success`, `error`, or standardized internal error code. |
| Duration | Processing duration or wait time. |
| Correlation | Trace ID/span ID managed by the tracing system. |

Never attach these values to span attributes, events, or baggage:

- `Authorization`, bearer tokens, API keys, passwords, cookies, or refresh tokens.
- Raw `SETUP` metadata, request metadata, or payload data.
- URIs containing credentials in query strings.
- Unsanitized exception messages.
- Baggage carrying authentication secrets to propagate to downstream services.

Example setting span attributes from selected fields:

```java
span.setAttribute("rsocket.route.template", "devices.status.get");
span.setAttribute("rsocket.interaction", "request-response");
span.setAttribute("rsocket.transport", "tcp");
span.setAttribute("rsocket.outcome", "error");
span.setAttribute("error.code", "AUTHENTICATION_FAILED");
```

Avoid using raw routes containing dynamic values or principal emails as labels unless strictly necessary. Dynamic values inflate cardinality, expose personal data, and complicate trace querying.

### 5.1. Controlling Automatic Instrumentation

APM agents or automatic instrumentation can capture HTTP headers, messaging metadata, exception messages, and request attributes even when application code never calls `log.info()`. Therefore:

1. Inventory active instrumentation for Spring, Reactor Netty, RSocket, and WebSocket.
2. Disable body/header/metadata capture unless there is an approved operational need.
3. Enforce an allowlist for headers and span attributes; strip `authorization`, `cookie`, `set-cookie`, and other credential fields.
4. Apply processors/filters before exporting to collectors or APM backends.
5. Verify data across the application, collector, and backend—not just local logs.

Configuration property names depend on the tracing/APM library and version in use. Configure according to your exact agent/SDK; do not assume one generic property automatically filters every RSocket metadata type.

## 6. Baggage, MDC, and Context Propagation

Baggage and MDC are often used to carry correlation IDs, tenant contexts, or diagnostic details across threads and services. This data can be automatically copied into downstream logs or traces.

Propagate only the minimal necessary data:

- Correlation IDs generated/validated at a trust boundary.
- Normalized service or operation names.
- Internal tenant references if policy permits.
- Trace context managed by instrumentation.

Never place access tokens, refresh tokens, passwords, session cookies, or API keys in MDC, baggage, or custom contexts. If downstream services require authentication, pass credentials via dedicated authentication channels; never repurpose tracing context as a secret transport channel.

When accepting correlation IDs from clients, cap length, enforce valid characters, and reject values that may contain sensitive data. Never use arbitrary client-supplied correlation IDs as unbounded metric labels.

## 7. Safe Error Messages for Clients

Error messages returned to clients should give enough information for the client to know the error type and next action, without disclosing credentials, internal structure, hosts, stack traces, or request contents.

An error response can contain:

- Stable error code, such as `AUTHENTICATION_FAILED`, `ACCESS_DENIED`, `INVALID_REQUEST`.
- Brief message without sensitive input values.
- Correlation ID so support teams can locate sanitized logs.
- Safe action hint, such as re-authenticating or contacting an administrator.

Example DTO:

```java
public record SafeErrorResponse(
    String code,
    String message,
    String correlationId
) {}
```

Example handling an authentication failure:

```java
SafeErrorResponse toSafeError(String correlationId) {
    return new SafeErrorResponse(
        "AUTHENTICATION_FAILED",
        "Authentication failed. Check your credentials and try again.",
        correlationId
    );
}
```

Never return values like `Bearer ey...`, expired token values, received headers, metadata contents, vault secret names, or underlying authentication library exception messages. Also never return stack traces or cause chains to production clients.

### 7.1. Handling Errors Without Logging Raw Exception Messages

Exceptions from underlying libraries may embed URLs, headers, or input values. Instead of logging full exceptions in every case, classify the error and record a safe code:

```java
void recordAuthFailure(Throwable error, String correlationId) {
    String code = classifyAuthenticationError(error);
    String type = error.getClass().getSimpleName();

    log.warn(
        "RSocket authentication failed code={} exceptionType={} correlationId={}",
        code,
        type,
        correlationId
    );
}
```

`classifyAuthenticationError` must map to a predefined list of codes rather than returning `error.getMessage()`. This example omits stack traces. If stack traces are needed for investigation, write them only to restricted diagnostic systems after verifying the cause chain contains no credentials; access permissions and retention must be tightly limited.

### 7.2. Distinguishing Errors by Interaction Model

| Interaction Model | How Errors Reach the Client | Protection Principle |
|---|---|---|
| Request-Response | Interaction ends with error or application error. | Return safe code and message; never return raw exception messages. |
| Fire-and-Forget | No business response payload. | Record server-side failure via safe logs; design separate receipts if acknowledgment is needed. |
| Request-Stream | Stream can terminate with an error after several payloads. | Never emit credentials in error frames; terminate with standardized error codes. |
| Request-Channel | One error can terminate the bidirectional channel. | Sanitize errors at boundaries and clean up resources in both directions. |

## 8. Preventing Debug Logging from Leaking Data

During incident troubleshooting, development teams often enable `DEBUG` or wiretap to inspect frames. This is one of the hardest leak paths to catch because logs can contain data already decrypted at the endpoint.

- Never leave payload-level wiretap or continuous raw frame dumping enabled in production.
- Check log levels for `io.rsocket`, `reactor.netty`, HTTP client/server, and codec libraries.
- When diagnostics are required, use synthetic test data and strictly limit duration, service scope, and access.
- Avoid logging raw WebSocket handshake headers or URI query strings.
- Turn off diagnostic modes immediately afterward and purge temporary data per retention policy.
- Never paste logs containing credentials into tickets, chats, emails, or external support tools.

A `DEBUG` log level does not automatically guarantee credentials are logged; risk depends on which loggers/wiretaps are configured. Still, inspect actual output before enabling it and never assume TLS protects logs once data reaches the endpoint.

## 9. Redaction Workflow Across Boundaries

Apply controls across multiple layers:

1. **Upon receiving requests:** never log raw headers, `SETUP` metadata, composite metadata, or payloads; extract only approved route/operation fields.
2. **Inside services:** never place credentials into loggable DTOs, `toString()`, exception messages, or MDC.
3. **When logging:** use structured logging with allowlists; apply redaction as a second line of defense.
4. **When building traces:** add only normalized attributes; filter headers and events before export.
5. **When returning errors:** map to safe error codes/messages; never return causes or stack traces.
6. **In infrastructure:** configure proxies, collectors, APMs, and log backends not to store sensitive headers/queries; restrict access and retention.

Do not rely on a regex filter at the end of the pipeline to fix everything. By the time a log or trace is created, credentials may already be copied across multiple systems. Preventing sensitive data from entering telemetry at the source is far more reliable.

## 10. Testing Against Credential Leakage

Security tests must demonstrate that a synthetic credential never appears in logs, traces, or error responses on either success or failure paths.

A test suite can generate a unique canary secret per run:

```java
String canaryToken = "test-secret-DO-NOT-LOG-7f31";

// Send request with synthetic credential and intentionally trigger auth failure.
// Capture logs, span attributes/events, and response body from the test harness.

assertThat(capturedLogs).doesNotContain(canaryToken);
assertThat(exportedSpans).doesNotContain(canaryToken);
assertThat(errorResponse).doesNotContain(canaryToken);
```

This snippet illustrates what to assert; `capturedLogs`, `exportedSpans`, and `errorResponse` represent data collected from the application's test harness.

Scenarios to test:

1. Valid and invalid tokens in authentication metadata.
2. Credentials in `SETUP` metadata and request metadata.
3. WebSocket `Authorization`/`Cookie` headers and URIs with sensitive query parameters.
4. Payloads carrying passwords, OTPs, or API keys sent by a client violating the contract.
5. Errors from decoders, authentication providers, transports, and downstream clients.
6. Exceptions whose cause chain contains the canary string; verify stack traces are not exported to standard logs/traces.
7. Enabling `DEBUG`/wiretap in test environments; confirm policies avoid capturing raw credentials or keep dumps controlled.
8. Inspecting log backends, trace collectors, and APM exports—not only in-memory logs in unit tests.

Beyond `doesNotContain` assertions, confirm safe operational fields remain present, such as route template, error code, and correlation ID. The goal is preserving investigability without storing secrets.

## 11. Pre-Deployment Checklist

- Credentials never appear in routes, URL query strings, log messages, or metric labels.
- `SETUP`/authentication metadata and WebSocket headers are treated as sensitive data.
- Raw `Payload`, `ByteBuf`, `DataBuffer`, secret-bearing DTOs, or auth objects are never logged.
- Structured logs use allowlists, with key-based redaction only as a backup layer.
- Trace attributes/baggage/MDC contain no credentials; auto-instrumentation has been audited.
- Exception messages/cause chains are never returned verbatim to clients.
- Error responses carry only error codes, safe messages, and correlation IDs.
- Wiretap/raw frame logging is disabled or tightly restricted.
- Canary secret tests cover logs, traces, exceptions, and error responses.
- Log/trace backends enforce proper access controls, retention, and incident procedures.

## 12. Conclusion

Effective credential redaction starts by keeping secrets out of telemetry. Use allowlists for logs and traces, avoid raw payloads/metadata/headers, keep tokens out of baggage/MDC/URLs, and map errors to safe codes and messages. Key-based redaction, instrumentation filters, and backend controls provide supporting layers. Finally, run canary secret tests across the entire path from RSocket `SETUP`/requests to logs, traces, exceptions, and error responses to guarantee credentials never cross the authentication boundary.