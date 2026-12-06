# Designing Diagnostic Error Messages Without Leaking Sensitive Data

In an RSocket system, errors can occur while opening a connection, establishing a session, processing a stream, or executing business logic. A good error message should help the client know what to do next and help operations teams pinpoint the right incident. However, returning raw exceptions, stack traces, SQL queries, or internal details to the client can inadvertently expose sensitive data and internal architecture.

Safe design separates two goals: public information for the peer, and internal diagnostic data for logs, metrics, and tracing. Both parts can reference the same correlation ID or error ID, but their levels of detail must differ.

## 1. Distinguishing Errors by Scope in RSocket

Before designing messages, determine which scope the error belongs to. RSocket distinguishes connection-level errors from stream-level errors using `stream ID` in the `ERROR` frame.

| Scope | Protocol indicator | Impact |
| --- | --- | --- |
| Connection-level | `ERROR` with `stream ID = 0` | Error affects the connection; peer typically closes the connection |
| Stream-level | `ERROR` with non-zero `stream ID` | Corresponding interaction terminates; other streams on the connection can continue |
| Application error (error category) | Errors from validation, permissions, business state, or data processing | Typically represented as an application error on a stream or as an error payload per application contract |
| Cancellation | `CANCEL` frame or corresponding cancel signal | Stops interaction on request; does not equate to a business error |

For example, connection-level errors can occur when `SETUP` is invalid, protocol version or MIME type is unsupported, the connection is closed, or resume is rejected. A stream-level error can be an invalid request or an exception thrown while processing a command.

An `ERROR` frame carries an error code and error data. The code indicates the protocol error group, while error data is accompanying content; do not use arbitrary error data strings as a machine-readable contract unless a stable format is defined. Application errors commonly use `APPLICATION_ERROR`; setup, connection, or rejected-request errors have corresponding protocol code groups. Let the RSocket library handle protocol codes and map business codes only at the application layer.

When a `Flux` emits `onError`, that is a terminal signal for the publisher. Subscribers receive no more `onNext` items from that publisher after the error. In RSocket, stream errors are transmitted within the corresponding stream's scope; do not assume every single-stream error breaks the entire connection.

`CANCEL` is a cancellation signal, not a substitute for an error message. For instance, if a user leaves a screen and cancels the stream, the server should clean up resources; there is no need to record it as an application incident if no actual error occurred.

## 2. Distinguishing Protocol, Transport, and Business Errors

A system is easier to diagnose when errors are classified before deciding how to respond:

| Error group | Examples | Handling approach |
| --- | --- | --- |
| Transport | TCP reset, WebSocket close, network timeout | Monitor connection lifecycle, consider reconnect and bounded retry |
| Setup / protocol | Setup rejected, unsupported MIME type, invalid frame | Log connection error, fix configuration or compatible version |
| Authentication | Expired or invalid token | Return safe error code, request re-authentication if appropriate |
| Authorization | Peer lacks permission to control device | Reject operation, do not disclose out-of-scope resources |
| Validation | Missing field, wrong type, or value out of bounds | Return stable error code and indicate safe field to fix |
| Business state | Device under maintenance, command state conflict | Return business error handleable by workflow |
| Dependency | Database or downstream service temporarily unavailable | Log internal cause and decide retry per policy |
| Internal | Programming bug or unexpected state | Return generic message, keep details in internal diagnostics |

Do not lump every error into a single `Something went wrong` message. The client needs to know whether the error can be fixed by modifying the request, re-authenticating, waiting and retrying, or requires operator intervention. Conversely, you do not need to return exception class names, database hostnames, or stack traces for the client to make that decision.

## 3. Designing a Public Error Contract

Information returned to the peer should be concise, stable, and structured. An application contract may include:

| Field | Purpose |
| --- | --- |
| `code` | Machine-readable error code, stable across versions |
| `message` | Brief explanation containing no internal details |
| `correlationId` | ID for cross-referencing logs or traces |
| `retryable` | Hint indicating whether the error may be retried per policy |
| `field` | Name of the field to fix, used only for validation errors and containing no sensitive values |

Example of a business error represented as a JSON payload:

```json
{
  "code": "DEVICE_NOT_READY",
  "message": "The device is currently not ready to execute the command.",
  "correlationId": "req-8f31c2",
  "retryable": true
}
```

`code` is what the client should use for control-flow branching. `message` can be localized or reworded without breaking integration. Do not use `message` content to decide retries or authorization.

This is an application-contract payload, not a mandatory structure of an RSocket `ERROR` frame. If the API returns an error envelope as a normal payload, the client receives a valid response and must inspect the `code` field. If the error terminates the stream, RSocket transmits the error at the stream level and the client receives an error signal. Choose one consistent convention per route and document it clearly in the API contract.

For protocol errors or unexpected internal errors, public information should be more general. For example: `INTERNAL_ERROR` with the message "Unable to complete request at this time" and a correlation ID. Actual details are stored on the server for operations lookup.

## 4. Never Put Sensitive Information in Error Messages

Never return the following data directly to clients:

- Stack traces, package names, class names, or internal file paths.
- SQL statements, table names, schema structures, or database connection info.
- Hostnames, internal IPs, ports, topology, or downstream service names.
- Access tokens, refresh tokens, API keys, cookies, passwords, or metadata secrets.
- Full payloads containing personal data, private device details, or sensitive business data.
- Authentication details that allow account enumeration, such as distinguishing existing accounts from wrong passwords when policy mandates a generic message.

Error messages must also avoid echoing untrusted input verbatim. A string containing newlines or control characters can forge multiple log lines, making inspection difficult. If an input reference must appear in a validation message, bound its length, sanitize it, and include only the safe field name or error location.

Unsafe example:

```text
Database error: password authentication failed for user app_prod
at com.company.internal.payment.DbRepository.save(DbRepository.java:184)
SQL: INSERT INTO customer_payment_card (...)
```

Safer public message:

```text
code=INTERNAL_ERROR
message=Unable to save request at this time.
correlationId=req-8f31c2
```

Stack traces and database causes can still be recorded in access-controlled internal logging systems after applying appropriate redaction policies.

## 5. Correlation IDs and Tracing Help Pinpoint Incidents

A generic message is only useful when operators can locate the corresponding event. A correlation ID connects information across client, server, and downstream services.

The processing flow can look like this:

```text
Client generates correlation ID
          |
          v
Send ID via metadata or message context
          |
          v
RSocket server receives and validates ID format
          |
          v
Write ID into logs and trace context
          |
          v
Call database / downstream service
          |
          v
Error occurs -> generate errorId, retain correlation ID
          |
          v
Return safe error code + correlation ID
```

If the client does not send a correlation ID, the server can generate a new ID. If the client sends one, the server should not trust arbitrary values: bound length and allowed characters, and never use this value as an authentication basis. For distributed tracing, prefer standard trace context and span IDs rather than building an incompatible custom ID scheme.

The correlation ID can be placed in metadata or in the message envelope per the application contract. Metadata is not automatically authenticated and should not contain secrets. When crossing multiple services, propagate standard trace context and record spans for key steps.

## 6. Structured Logging on the Server

Logs should contain enough context for diagnosis without copying entire payloads. A structured log record can include:

| Log field | Example |
| --- | --- |
| `timestamp` | Time of the incident |
| `service` | `rsocket-device-service` |
| `route` | `devices.control` |
| `interaction` | `REQUEST_CHANNEL` |
| `correlationId` | `req-8f31c2` |
| `errorId` | `err-31a0f9` |
| `errorCode` | `DEVICE_NOT_READY` |
| `streamId` | Stream ID if meaningful in logs |
| `durationMs` | Elapsed time before failure |
| `retryAttempt` | Current attempt number |
| `outcome` | `REJECTED`, `FAILED`, or `CANCELED` |

JSON log example:

```json
{
  "timestamp": "2026-11-22T11:30:00Z",
  "service": "rsocket-device-service",
  "route": "devices.control",
  "interaction": "REQUEST_CHANNEL",
  "correlationId": "req-8f31c2",
  "errorId": "err-31a0f9",
  "errorCode": "DEVICE_NOT_READY",
  "durationMs": 84,
  "outcome": "REJECTED"
}
```

Do not log access tokens, passwords, cookies, raw authentication metadata, or full payloads. For data identifying users or devices, log only approved internal identifiers or truncated/hashed forms. Logs containing stack traces must be stored with restricted access and proper retention periods.

`doOnError` is suited for observing errors in a pipeline, but it does not handle or recover from errors. If an error needs to be transformed into another state, use operators like `onErrorMap`, `onErrorResume`, or let the error propagate to a higher handling layer. Do not use `onErrorComplete()` arbitrarily, as it can turn a real failure into normal completion and hide incidents.

## 7. Spring RSocket Example: Internal Logging, Safe Messages

Suppose the client calls the `devices.state` route. The server can record the internal error with a correlation ID and let the error be mapped to an application error per Spring/RSocket configuration:

```java
@Controller
public class DeviceController {

    private final DeviceService deviceService;
    private final DiagnosticLogger diagnostics;

    public DeviceController(
            DeviceService deviceService,
            DiagnosticLogger diagnostics) {
        this.deviceService = deviceService;
        this.diagnostics = diagnostics;
    }

    @MessageMapping("devices.state")
    public Mono<DeviceState> state(DeviceQuery query) {
        return deviceService.findState(query.deviceId())
                .switchIfEmpty(Mono.error(new DeviceNotFoundException()))
                .doOnError(error -> diagnostics.recordFailure(
                        "devices.state",
                        query.correlationId(),
                        error
                ));
    }
}
```

`DiagnosticLogger` is an internal application component. It must filter sensitive data and write exceptions where access is controlled. Do not put `error.getMessage()` or `error.toString()` directly into responses sent to clients.

You can map business errors to public error codes using a dedicated class:

```java
public final class SafeApplicationException extends RuntimeException {
    private final String code;

    public SafeApplicationException(String code) {
        super(code); // Contains only the public code, not internal causes.
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

Example converting a known error:

```java
return deviceService.findState(query.deviceId())
        .switchIfEmpty(Mono.error(new DeviceNotFoundException()))
        .onErrorMap(DeviceNotFoundException.class,
                error -> new SafeApplicationException("DEVICE_NOT_FOUND"));
```

For unexpected exceptions, map them to a generic code such as `INTERNAL_ERROR` at the appropriate boundary layer. Do not collapse all errors into a single code if the client needs to distinguish validation, access permission, and business state errors.

In Spring RSocket, you can use Spring's exception-handling mechanisms like `@MessageExceptionHandler` or `@ControllerAdvice` depending on version and controller scope. If a handler returns an `ErrorResponse` DTO, understand that it is a payload per the application contract; the client receives a normal response and checks the error code itself. If you want the error to terminate the stream with an RSocket application error, let the exception be mapped to a stream error by the framework mechanism. Do not mix these two conventions on the same route without clear definition.

## 8. Handling Errors on the Client Without Losing Context

The client needs to distinguish business errors displayable to users, retryable errors, and connection errors requiring session re-establishment.

Example of a request-response:

```java
Mono<DeviceState> state = requester
        .route("devices.state")
        .data(query)
        .retrieveMono(DeviceState.class)
        .timeout(Duration.ofSeconds(3))
        .doOnError(error -> clientDiagnostics.recordFailure(
                query.correlationId(), error))
        .onErrorMap(error -> classifyForClient(error));
```

`classifyForClient` should translate technical exceptions into error categories understood by the UI layer while preserving the correlation ID for support. Do not display raw messages from the server unless you know they are sanitized. For stream errors, the client must handle terminal errors and decide whether to open a new interaction or notify the user.

Do not retry every exception. A reference policy:

| Error | Retry? | Action |
| --- | --- | --- |
| Validation (`INVALID_ARGUMENT`) | No | Fix input data |
| Authentication (`UNAUTHENTICATED`) | Not infinitely automatic | Refresh credentials or prompt login |
| Authorization (`FORBIDDEN`) | No | Check permissions |
| Not found (`NOT_FOUND`) | Usually no | Verify ID or resource state |
| Conflict (`CONFLICT`) | Depends on business logic | Read fresh state then decide |
| Rate limited / quota | Possibly | Wait per policy and bound retries |
| Dependency unavailable | Possibly | Jittered backoff, bounded attempts |
| Connection reset / transient timeout | Possibly | Reconnect then retry if operation is safe |
| Unknown internal error | Do not retry infinitely | Record error ID and apply bounded policy |

For operations with side effects, retrying can produce duplicate outcomes if the server already executed the operation but the response was lost. Use an idempotency key or stable command ID, and only retry when the business contract permits.

## 9. Errors by Interaction Model

Different interaction models express results and errors differently:

| Interaction | When an error occurs | What the client should note |
| --- | --- | --- |
| Request-response | Response may terminate with a stream error or return an error envelope per contract | Distinguish terminal error from a payload with an error `code` |
| Fire-and-forget | No per-request business response | Do not rely on FNF for processing receipts; use separate logs, metrics, or verification channels |
| Request-stream | Terminal error ends the result stream | Items already received may still be valid; expect no more `onNext` after `onError` |
| Request-channel | Terminal error can terminate the channel | Determine whether it is a single-command error or full-channel failure; clean up resources on both sides |

With streams or channels, if one input item fails while subsequent items can still be processed, consider representing that failure as a data event such as `CommandEvent(status=FAILED)`. This allows the stream to continue. If the error renders the protocol or channel state unsafe, emit a terminal error rather than disguising it as a normal event.

With Fire-and-Forget, the client has no response payload to know whether the server saved or finished processing. If confirmation is required, use a separate request-response to look up status by ID, or choose an interaction model with an ACK.

## 10. Protecting Logs and Messages from Untrusted Data

Even without returning stack traces, error messages can still be exploited if they incorporate client-controlled data. Apply these principles:

- Bound the length of `message`, `field`, `correlationId`, and logged values.
- Strip or escape control characters and newlines in untrusted strings to avoid log injection.
- Never use input data as field names, logger names, or dynamic queries.
- Never echo raw payloads when validation fails.
- Redact tokens and secrets before logging; prefer an allowlist of loggable fields.
- Separate operational logs from audit logs; audit only required events per policy and minimize stored data.
- Configure retention and access controls for logs, traces, and error stores; diagnostic data also needs protection.

A correlation ID can also be peer-supplied data. Restrict characters and length, do not use this ID as proof of identity, and prevent a client from intentionally crafting IDs containing personal data or control sequences.

## 11. Testing Error Contracts

Tests should verify both public content and that internal information is written in the right place.

| Case | What to verify |
| --- | --- |
| Validation failure | Has stable code and safe field info; does not echo full input |
| Unauthorized | Message does not disclose out-of-scope resources or accounts |
| Dependency failure | Client receives generic code; server log has error ID and diagnostic context |
| Unexpected exception | No stack trace, SQL, or hostname in response |
| Valid correlation ID | ID appears consistently in logs/traces and error details |
| Malformed correlation ID | Bounded, sanitized, or replaced by server-generated ID |
| Stream error | Receives `onError` once and no items after terminal error |
| Cancel | Resources are cleaned up, not mislogged as an application error |
| Server-side FNF failure | Appropriate logs/metrics or verification channel exist; client does not assume ACK |
| Side-effect retry | Idempotency key prevents duplicate processing per contract |

Example testing a validation error in a service:

```java
StepVerifier.create(deviceService.validateAndLoad(invalidQuery))
        .expectErrorSatisfies(error -> {
            assertThat(error).isInstanceOf(InvalidDeviceQueryException.class);
        })
        .verify();
```

For RSocket integration tests, invoke real routes and verify the client receives the defined error category or error envelope. Also check a test log appender to ensure the correlation ID is logged and mock secrets do not appear. Do not merely assert that "an exception occurred"; verify the error code, stream/connection scope, and that content is not leaked.

## 12. Error Message Design Checklist

- [ ] Classify errors as transport, setup/protocol, application, validation, authorization, or dependency.
- [ ] Identify whether the error is connection-level or stream-level.
- [ ] Use stable public error codes for clients to handle.
- [ ] Keep messages short and free of stack traces, SQL, hostnames, or secrets.
- [ ] Attach a correlation ID or error ID for log/trace lookup.
- [ ] Write structured server logs and redact before storing.
- [ ] Distinguish error frames from error envelopes sent as normal payloads.
- [ ] Handle `onError` properly; do not swallow errors arbitrarily with `onErrorComplete()`.
- [ ] Retry only transient errors and protect side effects with idempotency keys.
- [ ] Handle FNF, stream, channel, and cancellation individually per each interaction's semantics.
- [ ] Test that responses do not leak sensitive data.

Good error messages do not need to expose full technical root causes. Clients only need an error code and safe guidance on next steps; operations teams need a correlation ID along with sufficiently detailed logs, metrics, and traces in a protected environment. Separating these two layers of information makes RSocket systems easy to diagnose, keeps contracts stable, and limits sensitive data leaks.
