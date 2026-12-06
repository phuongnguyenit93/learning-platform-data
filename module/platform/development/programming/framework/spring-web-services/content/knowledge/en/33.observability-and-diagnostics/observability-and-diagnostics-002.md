# Spring-WS Message Tracing on the Server and Client

## Learning Objectives

In the **SPRING_WEB_SERVICES** module, SOAP requests flow through transport, message factory, interceptors, endpoint mapping, JAXB, and application services. When a partner reports a request timeout or the server returns a Fault, operations teams need to know how far the message got, which endpoint processed it, which response was produced, and how long it took. Spring Web Services (Spring-WS) provides message tracing through logging categories and interceptor extension points on both sides. This lesson guides you on combining them with correlation IDs, structured logging, metrics, and distributed tracing while still protecting SOAP data.

After this lesson, you will be able to:
1. Enable message tracing on the server and client.
2. Distinguish between payload logging and full SOAP message tracing.
3. Understand the lifecycle of `EndpointInterceptor` and `ClientInterceptor`.
4. Propagate correlation IDs via HTTP, SOAP Headers, and JMS metadata.
5. Use MDC and structured logging to correlate events.
6. Measure latency and Fault rates without putting sensitive data into metric labels.
7. Combine logs, traces, and metrics.
8. Handle context propagation across async/JMS boundaries.
9. Redact payloads, tokens, certificates, and attachments.
10. Test tracing/interceptors across success, Fault, and exception paths.

## 1. Why Is Message Tracing Needed?

A SOAP call can fail due to an incorrect QName/namespace, WS-Security validation, endpoint mapping, database/downstream latency, a 502 proxy error, a SOAP version mismatch, or a client timeout while the server has already committed. A generic log such as "SOAP failed" does not tell you whether the failure occurred in transport, dispatcher, security, endpoint, or response parsing.

Message tracing shows what messages were sent/received at the Spring-WS boundary. A correlation ID links events belonging to the same invocation. Interceptors enrich telemetry with operation, partner, lifecycle, and timing details. Distributed traces reveal the path across multiple services; metrics show error frequencies and volumes.

## 2. Logs, Traces, and Metrics

| Signal | Question | Appropriate Data |
| --- | --- | --- |
| Logs | What specifically happened? | Event, operation, endpoint, partner alias, correlation, Fault category. |
| Traces | Which services/spans did the request traverse and where was it slow? | Trace/span ID, parent-child spans, duration, status. |
| Metrics | How frequently is this happening? | Request count, latency histogram, Fault/error count, in-flight requests. |

Spring-WS message tracing is primarily message logging; it does not automatically produce distributed traces or metrics. You need instrumentation or OpenTelemetry/Micrometer integration for the other two signals. Do not use the SOAP Body, `orderId`, user ID, correlation ID, or trace ID as metric labels due to cardinality and privacy.

## 3. Where Tracing Fits in the Spring-WS Flow

```mermaid
flowchart TD
 C["SOAP client"] --> CI["ClientInterceptor"]
 CI --> WT["WebServiceTemplate / transport"]
 WT --> H["HTTP or JMS"]
 H --> SI["EndpointInterceptor"]
 SI --> D["MessageDispatcher"]
 D --> E["@Endpoint"]
 E --> A["Application service"]
 A --> E
 E --> D
 D --> SI
 SI --> H
 H --> WT
 WT --> CI
 L["MessageTracing loggers"] -.-> CI
 L -.-> SI
```

The client and server log in separate processes. Sharing the same logger category names does not automatically correlate a request/response pair; correlation context must be propagated via the transport/header contract.

## 4. MessageTracing on the Server Side

Commonly used Spring-WS server-side logger categories:

| Logger | Meaning |
| --- | --- |
| org.springframework.ws.server.MessageTracing | General category. |
| org.springframework.ws.server.MessageTracing.received | Messages received by the server. |
| org.springframework.ws.server.MessageTracing.sent | Messages sent by the server. |

Spring-WS documentation distinguishes payload-level logging at `DEBUG` and full-message tracing at `TRACE`. Verify the exact behavior for your application's version and logging backend.

Spring Boot configuration:

```yaml
logging:
  level:
    org.springframework.ws.server.MessageTracing.received: DEBUG
    org.springframework.ws.server.MessageTracing.sent: DEBUG
```

`TRACE` may contain the entire Envelope/Headers/security metadata/payload. Only enable it in controlled environments or investigation windows; do not enable it by default for all production traffic.

## 5. MessageTracing on the Client Side

Corresponding client-side categories:

| Logger | Meaning |
| --- | --- |
| org.springframework.ws.client.MessageTracing | General category. |
| org.springframework.ws.client.MessageTracing.sent | Requests sent by the client. |
| org.springframework.ws.client.MessageTracing.received | Responses received by the client. |

```yaml
logging:
  level:
    org.springframework.ws.client.MessageTracing.sent: DEBUG
    org.springframework.ws.client.MessageTracing.received: DEBUG
```

Client sent and server received can be compared to determine whether a request reached the server; server sent and client received help determine whether a response was lost/altered on the return path. Without a correlation ID, concurrency makes pairing error-prone.

## 6. Payload-Only vs. Full SOAP Message

| Mode | Purpose | Risk |
| --- | --- | --- |
| Metadata-only | Operation, QName, status, size, duration. | Does not show detailed XML. |
| Payload DEBUG | Inspect Body, namespace, fields. | May contain business data/PII. |
| Full TRACE | Inspect Envelope, Header, Fault, protocol details. | May contain tokens, UsernameToken, BinarySecurityToken, signatures, attachment metadata. |

Production should default to metadata-only. When payload tracing is required, enable it only for a specific endpoint/partner/time window, use synthetic/masked data, limit bytes, and apply sampling and retention limits. Never log SOAP attachment contents.

## 7. EndpointInterceptor on the Server

`EndpointInterceptor` wraps the endpoint invocation:

| Callback | Timing | Purpose |
| --- | --- | --- |
| handleRequest | Before endpoint | Validate/resolve correlation, record start event. |
| handleResponse | After endpoint, on normal response | Record response outcome/metadata. |
| handleFault | When response is a SOAP Fault | Record normalized category/code. |
| afterCompletion | End of entire invocation | Close timer/span, clean up context. |

Skeleton example:

```java
public final class SoapServerObservabilityInterceptor
        implements EndpointInterceptor {

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        String id = resolveOrCreateCorrelationId(context);
        RequestObservation.start(id, endpoint);
        MDC.put("correlationId", id);
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        RequestObservation.response(endpoint);
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        RequestObservation.fault(endpoint);
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint, Exception ex) {
        RequestObservation.finish(ex);
        MDC.remove("correlationId");
    }
}
```

`RequestObservation` is an application helper. Production code must keep context per invocation, clean up across normal/Fault/exception paths, and not rely solely on MDC as request storage. Verify callback signatures against your Spring-WS BOM.

### 7.1. Registering the Interceptor

You can register `EndpointInterceptor` via a version-appropriate `WsConfigurer`:

```java
@Override
public void addInterceptors(List<EndpointInterceptor> interceptors) {
    interceptors.add(soapServerObservabilityInterceptor);
}
```

Register only within the required scope. An observability interceptor must not mutate payloads, swallow exceptions, or alter business semantics.

## 8. ClientInterceptor on the Client

`ClientInterceptor` wraps `WebServiceTemplate` request-response execution:

| Callback | Role |
| --- | --- |
| handleRequest | Attach correlation/trace metadata and record start. |
| handleResponse | Record normal response. |
| handleFault | Record SOAP Fault. |
| afterCompletion | Finish observation and clean up. |

```java
public final class SoapClientObservabilityInterceptor
        implements ClientInterceptor {

    @Override
    public boolean handleRequest(MessageContext context) {
        String id = currentOrCreateCorrelationId();
        addSoapCorrelationHeader(context, id);
        MDC.put("correlationId", id);
        return true;
    }

    @Override
    public boolean handleResponse(MessageContext context) {
        recordClientResponse(currentCorrelationId());
        return true;
    }

    @Override
    public boolean handleFault(MessageContext context) {
        recordClientFault(currentCorrelationId());
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Exception ex) {
        recordClientCompletion(ex);
        MDC.remove("correlationId");
    }
}
```

The helpers are application-specific. If the caller already has a valid correlation ID, preserve it rather than generating a new ID every time it passes through an interceptor. Transmit the ID via SOAP Header/transport metadata according to a clear convention.

## 9. Correlation ID, Trace ID, and Span ID

| ID | Scope | Role |
| --- | --- | --- |
| Correlation/request ID | A single invocation or business interaction | Correlate logs and support cases. |
| Trace ID | Distributed trace | Link multiple spans/services. |
| Span ID | A processing segment | Identify a client/server/internal operation. |
| Business ID | Order/payment/case | Business domain; often sensitive. |

A correlation ID can accompany a trace but does not replace W3C Trace Context. Do not invent arbitrary trace ID strings and treat them as W3C compliant.

## 10. Propagation Over HTTP, SOAP Headers, and JMS

HTTP headers, SOAP Headers, and JMS properties are distinct layers:

| Channel | Sample Metadata | Notes |
| --- | --- | --- |
| HTTP | traceparent, request ID | Gateways may strip/rewrite; trust boundaries must be clear. |
| SOAP Header | CorrelationId, WS-Addressing MessageID | Must be permitted by contract/policy. |
| JMS | JMSCorrelationID, application properties | Does not automatically become a SOAP Header/traceparent. |

Design explicit mappings among inbound HTTP context, SOAP Headers, and JMS properties. Do not copy all headers into SOAP; avoid forwarding Authorization/cookies or unvalidated caller-controlled values.

A correlation ID from a caller is untrusted data. Enforce length/charset limits, strip control characters, and prevent newline/log injection. If policy does not trust caller IDs, generate a new server-side ID and store the sanitized inbound value separately.

## 11. Context Propagation Across Async/JMS

MDC is bound to the current thread. JMS listeners, task executors, `@Async`, and Reactor may execute on different threads; MDC does not follow the request automatically. Distributed tracing instrumentation has its own context propagation mechanism, whereas MDC is only a projection for logging.

When enqueuing a JMS message, propagate correlation/trace context via properties by convention. The consumer extracts context, creates a new consumer/server span with the proper relationship, and cleans up after processing. Use `TaskDecorator` or tracing instrumentation when crossing executors. Always clear context so the previous request's ID does not leak to the next message on the same thread.

## 12. Structured Logging and MDC

Log by event with stable fields:

```json
{
  "event": "soap.server.response",
  "service": "orders-soap",
  "endpoint": "GetOrder",
  "contract_version": "v1",
  "partner": "partner-a",
  "correlation_id": "c-7e12",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "duration_ms": 42,
  "outcome": "success"
}
```

This is a JSON log example, not a SOAP payload. Partner must be an authenticated alias; operation/version should come from an allowlist. Never log raw customer identifiers, tokens, or the complete SOAP Body.

MDC is convenient for correlation fields on the same thread; clean it up in `finally`/`afterCompletion`. Do not use MDC as a substitute for request-scoped business context.

## 13. Measuring Duration and Latency

Measure separately:
- Client total duration from before send until response/Fault/error.
- Server processing duration from dispatcher receive to completion.
- Endpoint/application duration.
- Downstream dependency duration.
- JMS queue wait and consumer processing duration.
- Serialization/marshalling if supported by instrumentation.

Client duration is typically greater than server duration due to network, broker, queue wait, proxies, and serialization. Use a monotonic clock such as `System.nanoTime()` for in-process durations; use wall-clock time for timestamps/event ordering, not for measuring elapsed time across clock adjustments.

## 14. Metrics for SOAP

Useful metrics include:
- `soap_server_requests_total` by operation/version/outcome.
- `soap_client_requests_total` by target alias/operation/outcome.
- `soap_request_duration_seconds` histogram.
- `soap_faults_total` by normalized category/code.
- `soap_in_flight_requests`.
- `soap_message_size_bytes` histogram.
- `soap_security_failures_total` by category.
- JMS queue wait, redelivery, and expired-message counters.

Keep label cardinality bounded. Do not use correlation ID, trace ID, `orderId`, raw URL, or raw fault detail as labels. Normalize Fault codes through an allowlist before using them as dimensions.

## 15. Trace Spans Around SOAP

Create a client span around the `WebServiceTemplate` invocation and a server span at the transport/dispatcher boundary. Span attributes may include service/operation, destination alias, SOAP version, contract version, outcome, and HTTP status if available.

Use OpenTelemetry/Micrometer instrumentation compatible with your stack version. Do not add full SOAP Bodies, credentials, PII, or attachments to span attributes/events. Propagate W3C trace context according to the standard instead of inventing custom IDs.

## 16. Fault and Exception Diagnostics

Record normalized metadata:
- Fault category: Client/Sender, Server/Receiver, Security, Validation, Business.
- Fault code/subcode and public error code.
- Detail QName if safe.
- SOAP/contract version.
- Correlation/trace ID.
- Endpoint and authenticated partner alias.
- Processing stage and duration.

Distinguish a successfully parsed SOAP Fault from an HTTP non-SOAP error, malformed XML, timeout, connection reset, and TLS failure. Never send stack traces or internal server paths in Fault details to partners. Internal stack traces are logged only according to a redacted/access-controlled policy.

## 17. Protecting Payloads and Security Headers

SOAP messages may contain PII, payment data, UsernameToken, bearer tokens, BinarySecurityToken, signatures, certificate metadata, and MTOM parts. Production defaults to metadata-only.

If payload sampling is needed:
1. Scope by endpoint/partner/incident window.
2. Use synthetic or masked data.
3. Redact using a schema/parser-aware allowlist.
4. Limit bytes/size and sampling rate.
5. Restrict access permissions and retention.
6. Disable verbose tracing after investigation.

Regex on serialized XML is not reliable redaction because prefixes, namespaces, encoding, and structure can vary. Never log attachment bytes.

## 18. Interceptor Ordering and Cleanup

When security, validation, correlation, metrics, and audit interceptors coexist, ordering matters:
- Resolve correlation early so all events share the same ID.
- Identity/partner is only trusted after authentication.
- Payload logging occurs only after redaction/sanitization.
- Completion cleanup runs on success, Fault, and exception.
- Interceptors must not mutate the SOAP body just to log it.
- Exceptions are not swallowed unless explicitly designed and tested.

Document ordering explicitly in configuration and tests. A callback may halt the chain or endpoint invocation depending on its contract; test return values and failure behavior.

## 19. Testing Tracing and Correlation

Tests should verify:
- Inbound without correlation creates an ID per policy.
- Valid inbound IDs are preserved if policy allows.
- IDs are mapped properly to SOAP Header/HTTP/JMS properties.
- Client/server events link to the same invocation.
- Fault and exception paths still record outcomes and clean up.
- Concurrent calls do not leak IDs across threads.
- Async/JMS consumers extract context and clean up.
- Sentinel secrets do not appear in logs.
- Metric labels do not contain IDs or payload values.

You can use Logback `ListAppender`, fake tracers/observation registries, and mock JMS properties. Assert on event fields/schema rather than the full formatted log string when structured schema is the contract.

## 20. Workflow for Investigating a Slow or Failing Request

1. Obtain the correlation ID/trace ID from the client.
2. Find the client sent event with the matching endpoint alias/contract version.
3. Find the server received event with the same ID.
4. Inspect interceptor start/completion, security/validation, and endpoint events.
5. Compare server duration with client duration; differences may lie in transport/queue/proxy/serialization.
6. Find the server sent or Fault event.
7. Find the client received event or exception category.
8. If there is no server receive, check DNS/TLS/gateway/auth/routing.
9. If server sent exists but client received does not, check proxy/connection/timeout/content-type.
10. If server processing succeeded but the client timed out, check business state/idempotency before retrying.

Do not paste raw SOAP payloads into support tickets/chats unless masked and authorized for sharing.

## 21. Anti-Patterns to Avoid

- Enabling full SOAP `TRACE` for all production traffic.
- Using correlation ID/trace ID as a metric label.
- Copying Authorization/cookies into SOAP Headers or JMS properties.
- Trusting caller correlation IDs without validation.
- Using MDC as request storage across threads.
- Failing to clean up MDC after a Fault/exception.
- Writing full Fault details/stack traces into responses.
- Logging attachment/MTOM bytes.
- Having only client tracing without server correlation.
- Generating non-standard trace IDs.
- Using wall clock time to measure duration.
- Attaching partner alias before authentication.
- Logging interceptors mutating payloads or hiding exceptions.

## 22. Observability Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| O01 | Client sends request | Client sent event has correct operation. |
| O02 | Server receives request | Server received has matching correlation. |
| O03 | Server returns response | Server sent has outcome success. |
| O04 | Client receives response | Client event belongs to same invocation. |
| O05 | Inbound missing ID | ID generated per policy. |
| O06 | Inbound valid ID | Preserved if policy allows. |
| O07 | ID with newline/too long | Rejected/sanitized/new ID generated. |
| O08 | SOAP Fault | Fault category/code recorded, no leaked details. |
| O09 | HTTP non-SOAP error | Distinct stage/status/type. |
| O10 | Endpoint exception | Completion/cleanup occurs. |
| O11 | Concurrent requests | No correlation mixing. |
| O12 | Async executor | Context propagated/cleaned up. |
| O13 | JMS request/reply | Clear correlation mapping. |
| O14 | WS-Security failure | Security category, token not logged. |
| O15 | Sensitive sentinel | Absent from public logs. |
| O16 | Large attachment | No binary logged; size metric recorded. |
| O17 | Metric labels | No IDs/payloads/raw URLs. |
| O18 | Trace spans | Valid context/parent-child hierarchy. |
| O19 | Timer | Uses monotonic clock. |
| O20 | Interceptor order | Proper correlation/security/cleanup order. |

## 23. Exercises and Answers

1. **Server received/sent loggers?** `org.springframework.ws.server.MessageTracing.received` and `.sent`.
2. **Client sent/received loggers?** `org.springframework.ws.client.MessageTracing.sent` and `.received`.
3. **DEBUG/TRACE?** Typically `DEBUG` for payload, `TRACE` for full message; verify exact Spring-WS version.
4. **Does MessageTracing create distributed traces?** No; it is logging.
5. **Where does EndpointInterceptor run?** Around server-side endpoint invocation.
6. **Where does ClientInterceptor run?** Around client-side `WebServiceTemplate` invocation.
7. **Fault callbacks?** `handleFault` and completion cleanup.
8. **Order ID as correlation?** No; business IDs differ from invocation IDs.
9. **Trace ID as metric label?** No; high cardinality.
10. **Does MDC automatically cross a JMS listener?** No; context propagation is required.
11. **Is JMSCorrelationID the same as WS-Addressing ID?** No, explicit mapping is required.
12. **Log the entire WS-Security header?** Avoid; may contain tokens/signatures/cert data.
13. **Measure duration with currentTimeMillis?** Use a monotonic clock.
14. **Correlation contains newline?** Reject/sanitize to prevent log injection.
15. **No server receive event?** Check before the server boundary: DNS/TLS/proxy/auth/route.
16. **Server sent exists, client received missing?** Check network/proxy/timeout/parse.
17. **Interceptor swallows exceptions?** No, unless explicitly designed behavior.
18. **Production payload needs debugging?** Mask, scope, sample, apply size/retention limits, and obtain approval.

## 24. Implementation Checklist

- [ ] Identify client/server logger categories per Spring-WS version.
- [ ] Default production to metadata-only.
- [ ] Enable payload `DEBUG` only per scope/time window.
- [ ] Use full `TRACE` only during controlled investigations.
- [ ] Generate/validate correlation ID at the boundary.
- [ ] Document HTTP/SOAP/JMS mappings.
- [ ] Propagate W3C Trace Context via standard/instrumentation.
- [ ] `ClientInterceptor` and `EndpointInterceptor` handle success/Fault/exception.
- [ ] Clean up MDC on every path.
- [ ] Extract/propagate async/JMS context.
- [ ] Assign partner alias only after authentication.
- [ ] Never log tokens/cookies/private keys/PII/attachments.
- [ ] Keep metric labels bounded; no request/trace/business IDs.
- [ ] Timers use a monotonic clock.
- [ ] Fault/error categories are normalized.
- [ ] Validate correlation charset/length to prevent log injection.
- [ ] Test interceptor ordering.
- [ ] Include concurrent, async, and Fault tests.
- [ ] Enforce sampling, retention, and access control for verbose logs.
- [ ] Incident runbook connects client/server events by correlation.

## 25. Official References

1. [Spring Web Services 4.1.4 Reference](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/) — Message tracing, client/server interceptors, transport.
2. [EndpointInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/server/EndpointInterceptor.html) — server interceptor lifecycle.
3. [ClientInterceptor API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/support/interceptor/ClientInterceptor.html) — client lifecycle.
4. [MessageContext API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/context/MessageContext.html) — request/response context.
5. [WebServiceTemplate API](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/client/core/WebServiceTemplate.html) — client execution boundary.
6. [W3C Trace Context](https://www.w3.org/TR/trace-context/) — `traceparent`/`tracestate` propagation.
7. [OpenTelemetry Specification](https://opentelemetry.io/docs/specs/otel/) — traces, metrics, context propagation.
8. [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation.html) — metrics/tracing observations.
9. [SLF4J MDC](https://www.slf4j.org/manual.html#mdc) — mapped diagnostic context.
10. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — safe logging/sensitive data.
11. [OWASP Web Service Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html) — service interaction security.
12. [W3C SOAP 1.1](https://www.w3.org/TR/SOAP/) and [SOAP 1.2](https://www.w3.org/TR/soap12-part1/) — Envelope/Header semantics.

**Example scope:** This lesson targets Spring-WS 4.1.4, Java 17+, and a logging/tracing stack with MDC/OpenTelemetry/Micrometer. The interceptor code is a skeleton; helpers/context stores must be implemented in your project. Logger levels, callback signatures, and API overloads should be verified against your actual BOM. STEP 4 did not execute Maven/Gradle/JUnit and did not verify runtime instrumentation.

## Summary

**Spring-WS message tracing shows SOAP messages received/sent on the client and server; interceptors add correlation, lifecycle events, and timing; distributed tracing/metrics provide cross-service and trend visibility.** These tools complement each other. Correlation must be intentionally propagated across HTTP, SOAP Headers, and JMS metadata; async boundaries require dedicated context propagation.

Production should default to metadata logging, restrict payload tracing, and redact sensitive data. Use `EndpointInterceptor`/`ClientInterceptor` to record outcomes and clean up across success, Faults, and exceptions; use trace spans and bounded metrics to pinpoint latency/errors by operation/version. Correlation IDs tie client sent, server received, endpoint completion, server sent, and client received into a clear diagnostic chain without exposing the entire SOAP payload.
