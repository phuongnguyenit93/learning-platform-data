# Correlation Identifiers and Evidence-Collection Workflows Without Leaking Secrets

## 1. Why Does a SOAP Service Need Correlation Identifiers?

In the **SPRING_WEB_SERVICES** module, a SOAP operation may traverse a reverse proxy, servlet container, Spring-WS `MessageDispatcher`, endpoint interceptors, JAXB marshallers, application services, databases, and multiple partner systems. When a failure occurs, a single isolated log line is rarely enough to determine where the request started, which layers it crossed, and where it stopped.

Correlation identifiers link events belonging to the same processing flow without logging the entire SOAP Envelope. When a client sends a request, the server can accept or generate a correlation ID; trace context can connect services over HTTP; spans record per-step timing; and application logs record operation, mapping outcomes, fault categories, and dependency outcomes.

However, observability is not a license to collect everything. SOAP Headers can contain `UsernameToken`, signatures, and certificate references; SOAP Bodies can contain customer, financial, or sensitive data; attachments can contain private documents. Logging raw requests "to make debugging easier" turns the logging system into a secret leakage channel.

This lesson establishes an evidence-collection workflow that supports investigation, reconciliation, and auditing while minimizing sensitive data:

1. Generate and propagate stable correlation IDs across layers.
2. Use trace IDs/span IDs to observe execution paths and latency.
3. Write structured logs with useful yet bounded fields.
4. Redact or strip secrets before data reaches logs/traces.
5. Collect SOAP metadata, Faults, and payload evidence under least-data principles.
6. Preserve incident evidence with timestamps, provenance, access control, and integrity.
7. Investigate systematically, document hypotheses, and separate verified facts from speculation.
8. Test logging/redaction to prevent secrets from reappearing.

### Learning Objectives

After this lesson in the **Observability and Diagnostics** chapter, you will be able to:

- Distinguish correlation ID, trace ID, span ID, message ID, and business identifiers.
- Design correlation context for HTTP, SOAP Headers, asynchronous messages, and retries.
- Integrate MDC/log context and OpenTelemetry tracing in Java/Spring.
- Select log fields sufficient for investigation without recording raw credentials, tokens, or sensitive payloads.
- Redact data at the proper boundary before log/trace serialization.
- Safely collect SOAP Faults, QNames, actions, payload sizes, and timing.
- Design evidence bundles with provenance, timestamps, access controls, and integrity.
- Build incident timelines, test redaction, and establish incident response procedures when secrets leak.

## 2. Distinguishing Common Identifiers

The following identifiers serve different purposes. Never use a single field to replace all of them.

| Identifier | Scope | Purpose | May Contain Personal Info? |
| --- | --- | --- | --- |
| Correlation ID | A business interaction/request chain | Correlate logs across client, SOAP service, and dependencies | Should not |
| Trace ID | A distributed trace | Group spans across an end-to-end observability flow | Should not |
| Span ID | An operation/span within a trace | Identify a specific processing segment | Should not |
| SOAP Message ID | A message per contract/WS-Addressing | Identify a SOAP message | May link to a transaction; govern as metadata |
| Idempotency key | A business command | Prevent duplicate side effects | Can be sensitive if poorly designed |
| Business ID | Order/customer/invoice/partner | Identify business entities | Often sensitive |
| HTTP request ID | An HTTP request at gateway/server | Link access logs and application logs | Should not |

### 2.1. Correlation ID

A correlation ID is an identifier generated or accepted by the system per policy to link events belonging to a single business interaction. For example, an order cancellation request for `ORD-1001` is assigned correlation ID `c-7f4e4a9d` by the gateway; the SOAP service, inventory client, and event consumer all log that same value.

A correlation ID should have sufficient entropy and not be predictably sequential; have a fixed and bounded format/length; contain no email, username, order ID, tenant name, or arbitrary user-supplied info; never serve as an authorization credential; never be trusted verbatim if clients can supply it; and have a TTL/retention aligned with log retention.

If the client sends `X-Correlation-ID`, the server must validate length/character set, reject abnormal values, and potentially generate a new ID. Policy must prevent collisions and log injection. Client-supplied values are correlation metadata only, not proof of identity.

### 2.2. Trace ID and Span ID

Distributed tracing uses trace IDs to link spans. Each span has its own span ID along with a parent span ID representing parent/child relationships.

~~~text
Trace: 4bf92f3577b34da6a3ce929d0e0e4736
  ├── gateway.http.server       span=01
  ├── orders.soap.server        span=02 parent=01
  │    ├── ws.security.validate span=03 parent=02
  │    ├── order.endpoint       span=04 parent=02
  │    └── inventory.http       span=05 parent=04
  └── order.outbox.publish      span=06 parent=02
~~~

A trace ID locates a distributed trace; a correlation ID can exist independently to support business interactions across systems without tracing support. Correlation IDs can be attached as span attributes or log fields, but never force a correlation ID into a place violating W3C Trace Context.

### 2.3. SOAP Message ID Is Not a Correlation ID

WS-Addressing `MessageID` identifies a single message. On reply, `RelatesTo` links the response message to the request. A retry may generate a new message ID while remaining part of the same business interaction. In async workflows, one correlation ID can connect multiple SOAP messages, events, and retry attempts.

Never use `MessageID` as an idempotency key unless contract semantics guarantee it. Two messages with different `MessageID` values can still represent the same command.

## 3. Designing Correlation Context Across Layers

### 3.1. End-to-End Flow

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant G as API gateway
    participant S as Spring-WS service
    participant E as Endpoint / application service
    participant D as Downstream
    participant Q as Async consumer
    C->>G: HTTP + SOAP, optional correlation metadata
    G->>G: Validate or generate correlation ID
    G->>S: Forward request + trace context + correlation ID
    S->>S: Establish diagnostic context
    S->>E: Dispatch SOAP operation
    E->>D: Outbound call with propagated context
    D-->>E: Response / error
    E-->>S: Result
    S->>Q: Publish event with correlation metadata
    Q->>Q: Restore context for message processing
    S-->>G: SOAP response / Fault
    G-->>C: HTTP response
~~~

The gateway can generate a correlation ID if the request lacks a valid one. If the client needs the ID for support cases, the response can return it via an HTTP response header and/or an application SOAP Header defined by the contract. Never add arbitrary Headers if client interoperability depends strictly on WSDL/WS-Policy.

### 3.2. Context Must Be Cleaned Up

Thread pools reuse threads. If MDC or `ThreadLocal` is not cleared, the next request may write logs carrying the previous request's correlation ID.

~~~java
String previous = MDC.get("correlation_id");
try {
    MDC.put("correlation_id", validatedCorrelationId);
    filterChain.doFilter(request, response);
} finally {
    if (previous == null) {
        MDC.remove("correlation_id");
    } else {
        MDC.put("correlation_id", previous);
    }
}
~~~

This is a pattern for servlet filters; explicitly decide whether nested contexts are allowed. In a normal top-level filter, clearing the entire MDC may be appropriate if the application owns all keys; if other filters share MDC, only restore/remove the keys you own.

For async tasks, MDC does not automatically propagate across thread pools. Capture context at submission, restore upon execution, and clear upon completion. Avoid copying an entire request context that might hold sensitive data.

### 3.3. Never Derive Identity from Correlation Metadata

Correlation ID, `traceparent`, and `baggage` do not prove who the caller is or what permissions they hold. The authentication principal must come from a verified authentication mechanism; authorization must rely on verified identity/authorities. Never place user IDs or roles in a correlation ID for downstream services to trust.

## 4. Propagating Trace Context via W3C Trace Context

### 4.1. HTTP Headers

Modern HTTP services can propagate:

- `traceparent`: version, trace ID, parent ID, and trace flags;
- `tracestate`: standardized vendor-specific tracing state;
- `baggage`: key/value metadata forwarded when permitted by policy.

Example `traceparent` format:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Never manually parse/concatenate `traceparent` strings to fabricate trace IDs. Use an OpenTelemetry propagator or tracing instrumentation. Invalid values must be handled by the propagator; never trust caller-sent flags to grant privileges or bypass security policies.

### 4.2. SOAP Over HTTP

SOAP typically runs over HTTP, so trace context can be injected/extracted at the HTTP transport layer like any other HTTP request. However, Spring-WS `WebServiceTemplate` uses `WebServiceMessageSender`; automatic propagation depends on the OpenTelemetry agent/instrumentation and the underlying HTTP client implementation.

Verify that the client HTTP sender is instrumented; the gateway preserves or replaces parent context per policy; servlet server instrumentation extracts inbound context; `WebServiceTemplate` outbound calls create child spans; and no custom interceptor accidentally strips or overwrites trace context.

Do not assume a SOAP action or QName automatically creates a trace span. Instrumentation at the server/transport or application layer is required.

### 4.3. SOAP Header for Correlation ID

If the contract requires a correlation ID inside the SOAP Header, use a dedicated versioned namespace:

~~~xml
<soap:Header
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:diag="https://example.com/diagnostics/v1">
    <diag:CorrelationId>c-7f4e4a9d</diag:CorrelationId>
</soap:Header>
~~~

The example value is illustrative. Headers must be validated for length, character set, and policy. Never use this Header to replace W3C `traceparent`; the two metadata types have distinct lifecycles and semantics.

If the correlation ID travels in a SOAP Header, the server must read it via SOAP APIs/interceptors and store it in context. Never extract it via regex on raw XML; prefixes can vary and XML namespaces must be handled properly.

## 5. Establishing Correlation Context in Spring-WS

### 5.1. Using EndpointInterceptor

`EndpointInterceptor` can read the SOAP Header and attach correlation metadata to `MessageContext` or the diagnostic context:

~~~java
public final class CorrelationInterceptor
        implements EndpointInterceptor {
    private static final String CORRELATION_KEY =
        "diagnostic.correlationId";

    @Override
    public boolean handleRequest(
            MessageContext context, Object endpoint) {
        String correlationId =
            readAndValidateCorrelationHeader(context.getRequest());
        if (correlationId == null) {
            correlationId = generateCorrelationId();
        }
        context.setProperty(CORRELATION_KEY, correlationId);
        MDC.put("correlation_id", correlationId);
        return true;
    }

    @Override
    public boolean handleResponse(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public boolean handleFault(
            MessageContext context, Object endpoint) {
        return true;
    }

    @Override
    public void afterCompletion(
            MessageContext context, Object endpoint,
            Exception exception) {
        MDC.remove("correlation_id");
    }
}
~~~

This is a skeleton, not a complete production-ready implementation. Handle nested contexts, exceptions inside `handleRequest`, async handoffs, and multi-interceptor ordering. If an interceptor returns `false`, the framework halts the endpoint chain; ensure MDC cleanup aligns with the lifecycle of your Spring-WS version. It can be safer to place context management in a Servlet filter or use `try`/`finally` in the component owning the full request lifecycle.

Another option is a Servlet filter generating the correlation ID early before `MessageDispatcherServlet`, while the endpoint interceptor simply reads the context. This ensures the correlation ID still appears in logs when SOAP parsing or endpoint mapping fails before interceptors run.

### 5.2. Servlet Filter as an Early Context Entry Point

Example filter generating a correlation ID if the request lacks a valid one:

~~~java
public final class CorrelationIdFilter extends OncePerRequestFilter {
    private static final String HEADER = "X-Correlation-ID";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {
        String supplied = request.getHeader(HEADER);
        String correlationId = validate(supplied)
            ? supplied
            : UUID.randomUUID().toString();

        response.setHeader(HEADER, correlationId);
        String previous = MDC.get("correlation_id");
        try {
            MDC.put("correlation_id", correlationId);
            chain.doFilter(request, response);
        } finally {
            if (previous == null) {
                MDC.remove("correlation_id");
            } else {
                MDC.put("correlation_id", previous);
            }
        }
    }

    private boolean validate(String value) {
        return value != null
            && value.length() <= 64
            && value.matches("[A-Za-z0-9._-]+");
    }
}
~~~

This filter is an example; configure its ordering relative to Spring Security and other filters. If an HTTP authentication filter blocks a request before this filter runs, the correlation ID may not yet exist. Placing the filter before or after security depends on goals: if you want correlation on 401/403 responses too, place it early enough while still never trusting caller input and never bypassing security.

Never use a client-supplied value as a log key without validation. Header names must be standardized across gateway, client, and service; avoid accepting multiple headers with the same name and conflicting values.

## 6. Structured Logging: Record Enough to Investigate

### 6.1. Log Events Instead of Arbitrary String Concatenation

Structured logging enables querying by fields and aggregating by operation/outcome:

~~~json
{
  "timestamp": "2026-11-27T08:15:30.125Z",
  "level": "WARN",
  "service.name": "orders-soap",
  "event.name": "soap.endpoint.mapping.failed",
  "correlation_id": "c-7f4e4a9d",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "soap.version": "1.1",
  "soap.payload_qname": "{https://example.com/orders/v1}GetOrderRequest",
  "soap.action": "GetOrder",
  "http.route": "/ws",
  "outcome": "no_endpoint_mapping",
  "duration_ms": 12
}
~~~

This is an illustrative schema. In practice, follow your system's telemetry conventions (e.g., OpenTelemetry semantic conventions) and avoid creating multiple keys with the same meaning.

### 6.2. Commonly Useful Fields

| Group | Suggested Fields |
| --- | --- |
| Service | service name, version, environment, instance |
| Request | correlation ID, trace ID, span ID, method, route |
| SOAP | SOAP version, payload QName, action, attachment count/bytes |
| Mapping | mapping type, endpoint identifier, mapping outcome |
| Security | authentication outcome/category, policy name; never log credentials |
| Dependency | dependency name, operation, timeout/retry outcome |
| Result | success/fault/rejection category, HTTP status |
| Timing | queue wait, parse/security/endpoint/dependency duration |
| Integrity | log event ID, evidence source, collection timestamp |

Not every request needs every field. Pick a consistent schema, use enums or bounded values for labels, and avoid high cardinality.

### 6.3. Never Use Raw Identifiers as Metric Labels

Never place correlation ID, trace ID, order ID, customer ID, email, or full URL in Prometheus/Micrometer labels. Every unique value creates a separate time series, exploding cardinality and potentially leaking information.

Correlation ID/trace ID belong in logs or trace attributes under controlled sampling/retention. Metric labels should hold finite values such as operation name, outcome, dependency name, fault category, and partner tier.

## 7. Collecting SOAP Evidence Without Storing Raw Envelopes

### 7.1. Metadata Usually Suffices for Initial Triage

When a SOAP operation fails, most initial diagnostics can rely on correlation ID and trace ID; HTTP route, method, status, and content type; SOAP version; payload root QName; validated `SOAPAction` or WS-Addressing `Action`; attachment count/size; endpoint mapping result; SOAP Fault code/subcode and error category; per-stage processing durations; and downstream dependency and outcome.

You do not need to log the full Body to answer these questions.

### 7.2. QNames and Actions Can Be Logged More Safely Than Payloads

Payload QNames are usually contract metadata, yet you should still cap length and avoid logging arbitrary caller-controlled strings. Action URIs should also be normalized against published operations or truncated/bucketed when unrecognized.

If an unknown QName must be logged, write a bounded/escaped representation and keep the correlation ID to locate related events. Never log the full XML merely because a QName was unrecognized.

### 7.3. SOAP Fault Evidence

You can record fault code (`Sender`/`Receiver` or `Client`/`Server` per SOAP version); subcode if permitted by contract; mapped internal error category; mapping/resolver stage; correlation ID; presence/absence of Detail or the QName of the detail root if safe.

Avoid logging full Fault Details by default. Fault details sometimes contain SQL text, hostnames, class names, stack traces, filesystem paths, or data returned by dependencies.

### 7.4. Attachment Evidence

For MTOM/MIME, record part count, allowlisted content types, size buckets, and scan outcomes; never dump raw bytes, Base64, or filenames that may contain personal data; if an attachment must be preserved as evidence, place it in an evidence vault with dedicated encryption/access control/retention rather than application logs; record the evidence file's checksum when an appropriate preservation procedure exists.

## 8. Redaction and Data Minimization

### 8.1. Classify Data Before Logging

| Data | Recommended Handling |
| --- | --- |
| Password, UsernameToken password/digest, nonce | Never log; strictly redact |
| Authorization header, bearer token, cookie | Never log; strictly redact |
| Private key, secret, keystore password | Never log; exclude from traces |
| XML SignatureValue, encrypted key material | Never log raw |
| Certificate private material | Never log |
| Certificate fingerprint/serial | Log only when operationally needed, privacy-reviewed, and retention-limited |
| SOAP Body/PII/financial values | Never log by default; use allowlisted derived fields |
| Attachment | Never log bytes/base64; minimal metadata only |
| Correlation ID/trace ID | Safe to log; must contain no business data |
| Fault code/outcome/duration | Usually safer; still control cardinality |

### 8.2. Redact Before Logging

Redaction must happen **before the sink**, not after logs have already been shipped to ELK/SIEM. If an appender receives raw messages and a downstream pipeline redacts later, secret data has already left the process.

Prefer never serializing secrets into log events in the first place; use field allowlists to construct diagnostic records; when XML processing is unavoidable, use a namespace-aware parser and strip/mask specific fields; never rely on regex replacement over raw XML as the sole security control; and test output after all appenders/encoders.

Regex on XML is error-prone because prefixes change, default namespaces may apply, elements nest, and text can be escaped/CDATA. Faulty redaction can miss tokens or mask the wrong fields.

### 8.3. Example: Creating a Safe Diagnostic Summary

Never log raw requests:

~~~java
log.info("Received SOAP request: {}", rawEnvelope);
~~~

Build an allowlisted summary instead:

~~~java
log.info(
    "SOAP request received operation={} soapVersion={} "
        + "payloadBytes={} attachmentCount={} correlationId={}",
    operationName,
    soapVersion,
    payloadSize,
    attachmentCount,
    correlationId
);
~~~

`operationName` must be derived/bounded from the parsed QName; `payloadSize` and `attachmentCount` are numeric metrics; `correlationId` is validated. In real code, use structured arguments/JSON encoders rather than string-concatenated messages; fields are emitted separately for querying.

Never log payload `orderId`, customer name, authentication tokens, or raw SOAP messages in this event. The correlation ID allows locating related events without copying business data into the log line.

### 8.4. Do Not Hash a Token and Assume It Is Safe

Hashing a token or identifier can still yield a long-lived linkable value, enabling unintended correlation or dictionary attacks on low-entropy values. Never replace raw secrets with hashes in logs unless backed by an approved threat model, keyed HMAC, key rotation, and operational justification.

For credentials, it is best to log no variant at all. For business IDs needing reconciliation, consider tokenization or separately managed keyed pseudonyms rather than direct hashing.

## 9. MDC and Structured Logging in Spring

### 9.1. Where Is MDC Useful?

SLF4J MDC lets log encoders automatically attach context such as correlation ID and tenant tier:

~~~java
MDC.put("correlation_id", correlationId);
MDC.put("soap_operation", operation);
try {
    log.info("SOAP request accepted");
    process(request);
} finally {
    MDC.remove("correlation_id");
    MDC.remove("soap_operation");
}
~~~

Never put raw SOAP Headers, `Authorization`, `UsernameToken`, or Body into MDC. MDC is normally emitted on every log event within scope, so one sensitive field gets replicated across every log entry.

### 9.2. Async Boundaries

When submitting work to an executor:

~~~java
String correlationId = MDC.get("correlation_id");
executor.execute(() -> {
    try {
        if (correlationId != null) {
            MDC.put("correlation_id", correlationId);
        }
        processAsync();
    } finally {
        MDC.remove("correlation_id");
    }
});
~~~

This is a minimal pattern propagating a single key. In real systems, use `TaskDecorator`, Micrometer Context Propagation, or OpenTelemetry Context storage. Capture only the necessary keys/contexts, and always restore/clear them to prevent leaking into subsequent tasks.

### 9.3. Do Not Rely on MDC to Propagate Security Principals

MDC is strictly for diagnostics. Never use an MDC user field to authorize or determine tenant. `SecurityContext` must be propagated via mechanisms supported by the security framework with its own lifecycle.

## 10. Distributed Tracing with OpenTelemetry

### 10.1. Spans at Meaningful Boundaries

A SOAP trace may include an HTTP server span at the gateway/servlet; a SOAP dispatch span; a security validation span; an endpoint/application span; a DB client span; outbound SOAP/HTTP client spans; and async producer/consumer spans if context propagation is active.

Do not create spans for every line of code. Spans should represent actionable boundaries: mapping, security validation, database calls, downstream operations, attachment scanning.

### 10.2. Keep Attributes Bounded

Attributes may include operation QName, SOAP version, endpoint mapping type, partner tier, fault category, retry attempt, and dependency name. Avoid body text, usernames, emails, order IDs, certificate contents, or tokens.

Never put dynamic high-cardinality business IDs into span names. Span names should remain stable, e.g., `SOAP GetOrder` rather than `SOAP GetOrder ORD-1001`.

### 10.3. Sampling and Evidence Gaps

Sampling means not every request has a stored trace. Therefore correlation IDs and structured logs must still be retained per retention policy; aggregate metrics must remain complete; error sampling can increase capture probability for failing traces while controlling cost/PII; and never treat the absence of a trace as proof a request did not occur.

Tail sampling in a collector can retain high-error/high-latency traces, provided the collector has bounded capacity and memory. Trace exporter outages must never fail SOAP requests; use bounded batch/export queues with controlled retry/drop policies.

## 11. Collecting Safe Evidence Layer by Layer

### 11.1. HTTP/Gateway Evidence

Collect UTC timestamp; correlation/request ID; route name (not necessarily full URL); HTTP method, status, content type; request/response byte counts; client network identity per privacy policy; and upstream timing, retry count, proxy route.

Do not store full query strings, cookies, authorization headers, or request bodies by default.

### 11.2. Spring-WS Evidence

Collect SOAP version; payload QName; bounded `SOAPAction`/WS-Addressing `Action`; mapping type/result; stable endpoint identifier; interceptor decision category; Fault code/subcode; and parse/mapping/endpoint durations.

### 11.3. Application/Database Evidence

Collect business operation name; safe resource reference/pseudonymous key if needed; transaction outcome; DB operation duration and affected row count; outbox/event record ID; and idempotency outcome. Never log full SQL parameter values or PII.

### 11.4. Downstream Evidence

Collect dependency service name; operation; correlation/trace context; connect/read durations; HTTP status or SOAP Fault category; and retry attempts, circuit state, timeouts/rejections. Never copy downstream response bodies into default logs.

## 12. Preserving an Incident Evidence Bundle

### 12.1. What Should an Evidence Bundle Contain?

A bundle sufficient for investigation may contain:

1. Incident ID and incident timeline;
2. Correlation IDs, trace IDs, or a list of related request IDs;
3. Redacted structured log events;
4. Trace/span exports if available;
5. Allowlisted HTTP status/headers and timings;
6. SOAP metadata summary (QName, action, version, fault category);
7. Metrics snapshots before/during/after the incident;
8. Dependency status/change events;
9. Deployment/config versions and release identifiers;
10. Collector identity, timestamp, source, and bundle checksum.

Never include raw production SOAP Envelopes or secrets in bundles by default. If sample payloads are mandatory for forensics, obtain approval, apply verified redaction, encryption, access logging, short retention, and store in an evidence vault separate from general log search.

### 12.2. Integrity and Chain of Custody

For significant incidents:

- Preserve original files from authoritative sources when collection is authorized;
- Create a separate redacted working copy;
- Record a cryptographic hash (e.g., SHA-256) of stored artifacts;
- Record UTC timestamp, source system, collector, and tool/version;
- Log every transformation/redaction step;
- Store in an access-controlled location with encryption at rest/in transit;
- Maintain access/audit logs;
- Lock down retention/disposal per policy.

A hash proves a file has not changed since hashing; it does not prove the initial content was accurate or the sender authentic. Chain of custody requires source provenance, access controls, and collection procedures, not just checksums.

### 12.3. Clock Synchronization

Servers must synchronize clocks using NTP/managed time services. Record UTC timestamps and timezone/clock metadata when relevant. Trace timestamps across multiple hosts can be hard to order under large clock skew; span parent-child links clarify causality without completely eliminating clock issues.

Never use an unverified client timestamp as the server event time. Clearly distinguish server-observed event times from client timestamps if present in the contract, keeping sources separate.

## 13. Incident Workflow: From Symptom to Conclusion

### 13.1. Step 1 — Record Symptoms

Record start/end times, affected operations, partner scope, error rates, latency percentiles, and user impact. Never conclude root cause from a single log sample.

### 13.2. Step 2 — Create an Incident ID

Create an incident ID independent of correlation IDs. An incident can span thousands of requests/correlations. Under the incident ID, maintain a list of related correlation IDs/traces in an access-controlled evidence index.

### 13.3. Step 3 — Select Representative Request Samples

Select several successful and failing requests of the same operation/version/partner class within a narrow time window. Use correlation IDs to locate logs/traces; if traces are missing due to sampling, rely on logs and metrics.

### 13.4. Step 4 — Build a Timeline

| UTC | Source | Event | Evidence |
| --- | --- | --- | --- |
| 08:15:30.100 | Gateway | Received POST /ws | Request ID, 2.1 KB |
| 08:15:30.105 | SOAP server | Parsed envelope | SOAP 1.1, QName GetOrderRequest |
| 08:15:30.108 | Endpoint mapping | Mapping succeeded | Endpoint GetOrder |
| 08:15:30.112 | Inventory client | Read timeout | 800 ms |
| 08:15:31.001 | Application | Returned dependency Fault | Category TEMPORARY_UNAVAILABLE |
| 08:15:31.006 | Gateway | HTTP response | Status per SOAP binding |

Timestamps and numbers are illustrative. Real timelines must rely on event timestamps and trace relationships, never inferring ordering solely from log ingestion time.

### 13.5. Step 5 — Separate Facts, Hypotheses, and Unknowns

Example:

- **Fact:** logs recorded `inventory.timeout` inside a child span of the SOAP request.
- **Hypothesis:** slow inventory service caused the request to exceed its deadline.
- **Unknown:** whether the inventory timeout began before or after DB lock contention.

Continue collecting DB pool/wait metrics or additional traces to verify. Never promote a hypothesis to root cause in a report before gathering evidence.

### 13.6. Step 6 — Document Remediation and Verification

After making changes, record deployment versions/config diffs, timestamps, redacted request samples, before/after metrics, and regression test results. Retain correlation IDs of reproducing requests for comparison.

## 14. Example: A Safe Structured Diagnostic Event

~~~java
public void logMappingFailure(
        String correlationId,
        String soapVersion,
        QName payloadName,
        String mappingType,
        long durationMs) {
    log.warn(
        "SOAP endpoint mapping failed correlationId={} "
            + "soapVersion={} payloadNamespace={} "
            + "payloadLocalPart={} mappingType={} durationMs={}",
        correlationId,
        soapVersion,
        safeNamespace(payloadName.getNamespaceURI()),
        safeLocalPart(payloadName.getLocalPart()),
        mappingType,
        durationMs
    );
}
~~~

`safeNamespace` and `safeLocalPart` must enforce length and character limits and strip CR/LF/control characters to prevent log injection. In real code, use structured arguments/JSON encoders instead of string-concatenated messages; fields are emitted separately for querying.

Never log payload `orderId`, customer name, authentication tokens, or raw SOAP messages in this event. The correlation ID allows finding related events without copying business data into log lines.

## 15. Testing Correlation and Redaction

Observability must be tested just like a security feature. Common failures include losing correlation IDs at async boundaries, MDC leaking to subsequent requests, another appender logging raw SOAP Bodies, or exception messages embedding tokens.

### 15.1. Correlation Propagation Tests

Verify:

- Requests lacking a correlation ID receive a server-generated ID;
- Requests with a valid ID preserve or map it per policy;
- Oversized IDs/control characters are rejected or replaced;
- Responses return the ID per contract/header policy;
- Downstream calls receive the same trace context;
- Async consumers restore correlation metadata;
- Threads clear context after requests finish.

### 15.2. MDC Cleanup Tests

Simulate two consecutive requests running on the same worker thread:

1. Request A uses ID A;
2. Request A completes even when the endpoint throws an exception;
3. Request B has no inbound ID;
4. B's logs must use ID B, not A.

Add a test where an async task throws an exception to ensure `finally` always clears/restores context.

### 15.3. Redaction Canary Tests

Create a synthetic test secret with a recognizable string:

~~~text
CANARY-SECRET-DO-NOT-LOG-9d4b
~~~

Place this string in turn inside the HTTP Authorization header; SOAP UsernameToken password; sensitive SOAP Body field; SOAP Fault Detail; Exception message; and Attachment filename/metadata.

Send requests through the entire logging pipeline in tests and assert the canary string **does not appear** in log events, MDC, trace attributes, exception telemetry, metric labels, or exported diagnostic bundles.

Never use production secrets to test redaction. Tests must inspect actual appenders/encoders and exporters rather than asserting a single logger call.

### 15.4. Structured Log Schema Tests

Verify events include required fields; field types match; enums/bounded values are valid; no PII/secrets appear; UTC timestamps parse cleanly; correlation IDs contain no CR/LF; and trace/span IDs match expected formats when present.

## 16. Procedure When Secrets Are Found in Logs

If tokens/passwords/private keys or sensitive payloads appear in logs:

1. Identify affected log sinks, indices, buckets, replicas, archives, and export destinations.
2. Restrict access immediately per incident procedure; stop sharing links/screenshots containing secrets.
3. Determine secret type, exposure timeframe, and access scope.
4. Rotate/revoke credentials, keys, tokens, or certificates based on impact.
5. Temporarily disable the leaking logger/appender/payload tracing after assessing impact.
6. Delete/expire copies per retention/legal hold policy; do not delete evidence that must be preserved for investigation.
7. Record who accessed, exported, or downloaded artifacts.
8. Add canary regression tests and audit all other sinks.

Do not only redact the view in a dashboard. Data may still exist in underlying indices, replicas, backups, object storage, message queues, or vendor support bundles.

## 17. Common Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Logging full SOAP Envelope | Exposes PII, tokens, signatures, and business data | Log allowlisted metadata |
| Using order ID as correlation ID | Exposes business identity and is guessable | Generate a separate opaque random ID |
| Using trace ID as authorization token | Trusts caller-controlled data | Use a dedicated `SecurityContext` |
| Failing to clear MDC | Subsequent request carries previous request's context | `try`/`finally` and async context wrappers |
| Regex masking passwords in XML | Misses namespace/prefix/CDATA variants | Avoid raw XML logs; parser-aware allowlist |
| Redacting in SIEM after ingest | Secrets already left the application | Redact before the logging sink |
| Writing full exception stack into SOAP Fault | Leaks internals to consumers | Safe public fault mapping |
| Hashing tokens and logging them | Still linkable / vulnerable to dictionary attacks | Never log tokens |
| Using trace ID as metric label | Cardinality explosion | Keep trace IDs in logs/traces |
| Concluding no request occurred when trace missing due to sampling | Misinterpreted evidence gap | Combine logs/metrics/gateway access records |
| Using ingestion time for event ordering | Pipeline delays scramble timelines | Event timestamps + span relationships |
| Evidence bundle without provenance | Hard to verify origin | Source, collector, timestamp, hash, audit |

## 18. Safe Evidence Collection Checklist

### Correlation

- [ ] Correlation IDs are opaque, bounded, and validated.
- [ ] Trace context is extracted/injected via standard propagators.
- [ ] Message ID, idempotency key, and business ID have distinct semantics.
- [ ] Correlation context crosses HTTP, SOAP, downstream, and async boundaries.
- [ ] MDC/`ThreadLocal` is restored/cleared on all paths.

### Logging and Tracing

- [ ] Structured logs include operation, outcome, correlation, and stage timing.
- [ ] Payload QNames/actions are bounded and validated.
- [ ] SOAP Envelopes, credentials, tokens, signatures, and attachment bytes are not logged by default.
- [ ] Dynamic IDs are never placed in metric labels/span names.
- [ ] Export queues/sampling have finite capacity and failure policies.

### Redaction and Access

- [ ] Fields are allowlisted before the log sink.
- [ ] Redaction is tested with canary secrets across all appenders/exporters.
- [ ] Log/evidence stores have encryption, role-based access, and audit logging.
- [ ] Retention/deletion matches data policy.
- [ ] Diagnostic exports contain no raw secrets or unnecessary PII.

### Incident Evidence

- [ ] Incident IDs are separate from correlation IDs.
- [ ] Bundles record source, UTC timestamp, collector, and version.
- [ ] Originals and redacted copies are separated when policy requires.
- [ ] Integrity checksums and access chains are recorded.
- [ ] Facts, hypotheses, and unknowns are clearly separated.
- [ ] Remediation records deployment/config versions and verification results.

## 19. Self-Check Questions

1. How do correlation IDs and trace IDs differ in purpose?
2. What does a span ID represent within a distributed trace?
3. Do SOAP `MessageID` and WS-Addressing `RelatesTo` replace correlation IDs?
4. Why is a correlation ID not a credential?
5. When should a server generate a new correlation ID instead of keeping the client-supplied value?
6. How is trace context propagated over HTTP SOAP transport?
7. Why does a SOAP Header correlation ID not replace W3C `traceparent`?
8. How can MDC leak context when threads are reused?
9. Why do async executors require explicit context propagation/cleanup?
10. Which fields suffice to diagnose a mapping failure without logging payloads?
11. Why can raw SOAP Fault Details also contain secrets?
12. Why must redaction occur before events reach the log sink?
13. What are the limitations of regex masking on XML?
14. Does hashing a token guarantee it cannot be linked or inferred?
15. Why should trace ID/correlation ID not be used as a Prometheus label?
16. What source provenance and integrity metadata does an evidence bundle need?
17. What does a file hash prove, and what does it not prove?
18. Why can ingestion timestamps distort timelines?
19. How can canary tests detect secrets already leaking into logs?
20. What should be done when production tokens are discovered in a log archive?

## 20. Hands-On Exercise

**Context:** A `SubmitOrder` SOAP service calls inventory, payment, and publishes events. A partner reports some requests timing out after being sent; support needs to trace the execution flow, while security review forbids logging raw SOAP Bodies, `UsernameToken`, or attachments.

### Part A — ID Design

1. Choose an opaque correlation ID format; validate inbound `X-Correlation-ID`.
2. Define trace context following W3C Trace Context.
3. Specify whether a SOAP Header `CorrelationId` is needed in the contract or if HTTP metadata suffices.
4. Distinguish SOAP `MessageID`, idempotency key, and business order ID.

### Part B — Propagation

5. Implement a servlet filter that generates/validates correlation IDs.
6. Add an endpoint interceptor to record QName/action and attach to `MessageContext`.
7. Instrument outbound inventory/payment clients.
8. Propagate context through outbox events and consumers.
9. Test MDC cleanup across request success, Fault, and exception paths.

### Part C — Safe Diagnostics

10. Define a JSON log schema for request received, mapping, security outcome, dependency calls, and response.
11. Log only payload QName, sizes, fault category, and operation; never log raw Body/Header secrets.
12. Add redaction/allowlisting before appenders/exporters.
13. Seed canary secrets in `Authorization`, `UsernameToken`, Body, Fault Detail, and attachment metadata.
14. Assert that canaries never appear in logs, traces, metric labels, or diagnostic bundles.

### Part D — Evidence and Incident

15. Create a sample evidence bundle containing incident ID, correlation IDs, trace IDs, redacted logs, metrics, and deployment version.
16. Record source/UTC timestamp/collector/hash/access metadata.
17. Construct a timeline for a request timeout and classify facts/hypotheses/unknowns.
18. Simulate a token accidentally logged; write a procedure for containment, rotation, archive review, and regression prevention.

**Acceptance criteria:** Support can connect gateway, Spring-WS, downstream, and async events via correlation/trace context; stage/time/fault category are identifiable; zero canary secrets appear in any diagnostic output; evidence bundles carry provenance and integrity; context never leaks to subsequent requests.

## 21. Official References

- [W3C Trace Context](https://www.w3.org/TR/trace-context/): format and propagation of `traceparent`/`tracestate`.
- [W3C Baggage](https://www.w3.org/TR/baggage/): metadata propagation and considerations/limits.
- [OpenTelemetry Specification — Context](https://opentelemetry.io/docs/specs/otel/context/): context propagation and execution context.
- [OpenTelemetry Java](https://opentelemetry.io/docs/languages/java/): instrumentation, SDK, propagation, and tracing for Java.
- [SLF4J Manual — MDC](https://www.slf4j.org/manual.html#mdc): mapped diagnostic context.
- [Spring Framework — Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): Micrometer Observation and context propagation in Spring.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): what to/not to log, protection, and event handling.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting, rotating, and managing secrets.
- [Spring Web Services Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): `MessageContext`, `EndpointInterceptor`, `WebServiceTemplate`, and endpoint processing.

Specific APIs/instrumentation depend on your project's Spring, SLF4J, Micrometer, OpenTelemetry agent, and HTTP sender versions. Verify actual dependencies and test propagation and redaction across the entire logging/export pipeline before enabling in production.

## 22. Summary

**Correlation identifiers link events; distributed traces explain relationships and timing across steps; structured logs supply operational evidence; evidence bundles preserve provenance and integrity.** These mechanisms are only effective when context propagates consistently, cleans up properly per lifecycle, and contains no secrets.

With Spring-WS, start correlation at the HTTP boundary early enough to cover parse/mapping errors, use endpoint interceptors to enrich SOAP metadata, standard propagators for outbound HTTP calls, and explicit context propagation for async work. Log QName, action, fault category, timing, and sizes instead of raw Envelopes. Redact before the log sink, test with canary secrets, and restrict permissions/retention on evidence stores.

**Remember:** a SOAP request can be investigated using correlation IDs, trace/span IDs, QNames, actions, stage outcomes, and timings without storing passwords, tokens, or full payloads. Good evidence is evidence that is sufficient, traceable to its source, and protected.
