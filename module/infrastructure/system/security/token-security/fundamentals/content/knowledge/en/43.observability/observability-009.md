# Tracing Token Exchange: Distributed Tracing of the Token Exchange Flow

## 1. Objectives and Scope

An OAuth 2.0 Token Exchange typically spans multiple components: an API client, a business service, an Authorization Server or Security Token Service (STS), a key store, a source-token verification system, and a target resource server. When a request is slow, rejected, or receives a token with the wrong permissions, individual service logs are often insufficient to reconstruct the full path. **Tracing token exchange** uses distributed tracing to link processing steps with a trace ID and spans, pinpointing which component handled the call, how long it took, and where decisions occurred.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, tracing must provide visibility into the token lifecycle while keeping credentials confidential. We need to know which exchange requests were processed, whether the STS verified the subject/actor, evaluated audience/scope, and issued a token—while distinguishing technical traces from security audits. Traces do not authenticate tokens, grant permissions, or replace audit logs.

After this lesson, learners will be able to:

- Explain traces, spans, parent-child relationships, trace context, and correlation IDs.
- Design traces for an exchange flow across client, STS, key service, and resource server.
- Use OpenTelemetry and W3C Trace Context to propagate context across services.
- Choose safe span attributes to troubleshoot latency and policy errors.
- Prevent bearer tokens, refresh tokens, client secrets, sensitive claims, and personal data from entering traces.
- Test propagation, sampling, downstream errors, and trace querying in observability platforms.

## 2. Traces, Spans, and Correlation in Token Exchange

A **Trace** is the end-to-end path of a request across services. A **Span** represents an operation with start/end timestamps and may carry a parent span, attributes, events, status, and links. Each trace has a trace ID; each span has its own span ID. Parent-child relationships indicate execution structure, not component identity or authorization.

Example where an Orders application needs to call an Inventory service:

1. The API client sends a business request to the Orders API.
2. The Orders API asks the STS to exchange the current access token for a token whose audience is the Inventory API.
3. The STS authenticates the client, validates the subject token, actor/delegation, and policy.
4. The STS may call introspection, check source-token state, or contact the key store.
5. The STS issues a new token with permitted scopes.
6. The Orders API calls the Inventory API using the new token.

A trace can represent these operations:

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant O as Orders API
    participant S as STS / Authorization Server
    participant I as Introspection / Key Service
    participant V as Inventory API
    C->>O: POST /orders/{id}/reserve
    Note over C,O: Trace T, span orders.reserve
    O->>S: OAuth token exchange
    Note over O,S: Child span token.exchange
    S->>I: Validate subject token
    Note over S,I: Child span token.validate
    I-->>S: active / claims metadata
    S->>S: Evaluate audience and scope policy
    S-->>O: Issued token with reduced scope
    O->>V: POST /inventory/reservations
    Note over O,V: Child span inventory.reserve
    V-->>O: Result
    O-->>C: Business response
~~~

In practical tracing, each service creates a server span when receiving an HTTP request and a client span when calling a dependency. Auto-instrumentation can create HTTP spans automatically; applications add business spans such as `token.exchange` or `token.policy.evaluate` to explain decisions. Never generate different span names per user, token, or request; span names must remain stable for querying and aggregation.

### 2.1 Trace ID, Exchange ID, and Audit Event ID Are Distinct

| Identifier | Purpose | Characteristics |
| --- | --- | --- |
| Trace ID | Links spans along a single distributed path | Per W3C Trace Context/OpenTelemetry; propagated across services |
| Span ID | Identifies a specific operation | Pinpoints which step introduced latency or error |
| Exchange ID | Links records of the same token exchange operation | Can be generated at the STS; kept stable across retries per contract |
| Request/Correlation ID | Correlates requests at the application layer | May differ from trace ID; useful for matching gateways and logs |
| Audit Event ID | Identifies a single audit event | Unique per event; supports deduplication and investigation |
| Token fingerprint | Links token usage without storing the raw token | Use only if needed, generated via keyed HMAC with access controls |

Do not substitute trace ID for exchange ID or audit event ID when the system involves retries, batches, queues, or multiple traces for one business operation. For example, a client retry may start a new trace yet carry the same exchange operation ID under an idempotency contract. Conversely, a single trace can contain multiple independent exchanges.

Nor is a trace ID **proof of authentication**. Trace context headers can originate from external clients and be forged; never use a trace ID to grant permissions, skip token verification, or determine actor identity.

## 3. Designing Spans for the Token Exchange Lifecycle

A useful trace must capture work boundaries and dependencies. Suggested span hierarchy:

| Span | Component | What Is Observed |
| --- | --- | --- |
| `orders.reserve` | Orders API | Overall business request |
| `oauth.token.exchange` | Orders API or SDK | Sends exchange request, receives result |
| `sts.token.exchange` | STS | End-to-end exchange processing |
| `sts.client.authenticate` | STS | Authenticates client calling the token endpoint |
| `sts.subject.validate` | STS | Verifies the subject token |
| `sts.actor.validate` | STS | Verifies actor/delegation if present |
| `sts.policy.evaluate` | STS | Evaluates audience, resource, scope, and policy |
| `sts.token.issue` | STS/key service | Signs or creates the new token |
| `inventory.reserve` | Inventory API | Resource server authenticates and handles request |

You do not need to create a span for every internal function. Split out spans only when an operation is meaningful for investigation, calls a separate dependency, or requires independent latency measurement. If introspection and token signing occur inside the STS, create child spans for dependencies when pinpointing bottlenecks. Keep span counts reasonable to control telemetry overhead.

### 3.1 Attaching Policy Outcomes to Spans

Spans can store outcomes using a bounded enum:

- `issued`
- `denied`
- `error`

Reason codes should also be a finite code set, such as `invalid_subject_token`, `audience_not_allowed`, `scope_not_allowed`, `actor_not_trusted`, `introspection_unavailable`, `signing_failed`. Avoid attaching verbatim exception messages or free-form input data to attributes.

Distinguish the three outcomes:

1. **Denied**: the STS made a policy/authentication rejection decision.
2. **Error**: the STS could not complete the operation due to a dependency or internal failure.
3. **Issued**: the STS issued a token per policy.

A successful issuance does not guarantee the target resource server accepted the new token. To verify whether token usage succeeded, observe the request at the resource server and link traces or exchange metadata as designed.

## 4. W3C Trace Context and HTTP Context Propagation

W3C Trace Context standardizes two main headers:

- `traceparent`: carries version, trace ID, parent ID, and trace flags.
- `tracestate`: carries vendor-specific data per specification rules.

Example format of the `traceparent` header:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

This is strictly a format example; it carries no tokens or identities. An OpenTelemetry propagator can inject context into outbound HTTP requests and extract it at the receiving service. With compatible instrumentation, propagation typically happens automatically.

In the token exchange flow, the Orders API propagates trace context to the STS over its HTTP client. The STS creates a server span as a child of the client span; calls to introspection/key services create further child spans. If the STS receives requests from untrusted external sources, decide whether to continue the external parent context or start a fresh trace and attach a span link per architecture. Either way, trace context remains purely observability metadata.

### 4.1 Never Put Sensitive Data into Baggage

W3C Baggage can carry key/value pairs across multiple services. Because it can be forwarded broadly, never put the following values into baggage:

- Access tokens, refresh tokens, subject tokens, actor tokens, or newly issued tokens.
- `Authorization` headers, cookies, client secrets, private keys, or signatures.
- Raw JWT claims, emails, account numbers, identifiers, or sensitive business content.
- Uncontrolled, unnormalized scopes/audiences directly from requests.

If you need to propagate an exchange ID, prefer application-generated and -controlled internal metadata; propagate via headers/baggage only after evaluating access permissions, size limits, and data policies. Never trust a caller-supplied exchange ID to establish event provenance.

## 5. Choosing Safe Span Attributes

Attributes allow filtering traces by service, outcome, and cause. They must have stable semantics, contain no secrets, and avoid excessive cardinality.

| Suggested Attribute (custom) | Safe Example | Avoid Recording |
| --- | --- | --- |
| `app.security.token_exchange.operation` | `access_token_exchange` | Full request body |
| `app.security.token_exchange.outcome` | `issued`, `denied`, `error` | Free-form messages containing user data |
| `app.security.token_exchange.reason_code` | `scope_not_allowed` | Stack traces/messages that could contain tokens |
| `app.security.token_exchange.subject_token_type` | `access_token` | Raw subject token |
| `app.security.token_exchange.issued_token_type` | `access_token` | Raw new token |
| `app.security.token_exchange.requested_scope_count` | `2` | Arbitrary scope lists if unnecessary |
| `app.security.token_exchange.granted_scope_count` | `1` | Full token response |
| `app.security.token_exchange.audience_alias` | `inventory_api` (from allowlist) | Unnormalized arbitrary audience |
| `app.security.token_exchange.policy_version` | `v12` | Full policy document |
| `app.security.token_exchange.duration_ms` | `37` | Not applicable |

The `app.security.*` names in the table are suggested internal conventions, not mandatory OpenTelemetry semantic conventions. Standard HTTP semantic conventions can be used for method/status/server, provided instrumentation is configured not to auto-collect sensitive headers or bodies.

### 5.1 Cardinality and Identifying Data

Never use token IDs, subject IDs, emails, exchange IDs, trace IDs, or fingerprints as metric labels. Those values have very high cardinality, increase costs, and can produce linkable personal data. They can be useful in access-controlled traces or audits, though retention and read permissions still require assessment.

Scopes and audiences can form small value sets if drawn strictly from an internal allowlist. If values are client-supplied, normalize them to known aliases or record only counts/outcomes. Never allow callers to generate millions of distinct attribute values.

### 5.2 OpenTelemetry Java Span Example

Illustrative snippet creating a business span in the STS. The `Tracer` is provided by the application's OpenTelemetry configuration:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

final class TokenExchangeTracing {
    private final Tracer tracer;

    TokenExchangeTracing(Tracer tracer) {
        this.tracer = tracer;
    }

    <T> T traceExchange(
            String subjectTokenType,
            int requestedScopeCount,
            String audienceAlias,
            ExchangeOperation<T> operation) {
        Span span = tracer.spanBuilder("sts.token.exchange")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope ignored = span.makeCurrent()) {
            span.setAttribute(
                    "app.security.token_exchange.subject_token_type",
                    subjectTokenType);
            span.setAttribute(
                    "app.security.token_exchange.requested_scope_count",
                    requestedScopeCount);
            span.setAttribute(
                    "app.security.token_exchange.audience_alias",
                    audienceAlias);

            T result = operation.execute();
            span.setAttribute(
                    "app.security.token_exchange.outcome",
                    "issued");
            return result;
        } catch (ExchangeDeniedException ex) {
            span.setAttribute(
                    "app.security.token_exchange.outcome",
                    "denied");
            span.setAttribute(
                    "app.security.token_exchange.reason_code",
                    ex.reasonCode()); // reasonCode must be an enum/allowlist
            span.setStatus(StatusCode.OK);
            throw ex;
        } catch (RuntimeException ex) {
            span.setAttribute(
                    "app.security.token_exchange.outcome",
                    "error");
            span.setAttribute(
                    "error.type",
                    ex.getClass().getSimpleName());
            span.setStatus(StatusCode.ERROR, "token exchange failed");
            throw ex;
        } finally {
            span.end();
        }
    }

    @FunctionalInterface
    interface ExchangeOperation<T> {
        T execute();
    }
}
~~~

`ExchangeDeniedException` is an illustrative internal exception type; applications must define it or substitute their actual policy result type. The example intentionally avoids recording exception messages, request bodies, tokens, or claims. If a policy denial is treated as a normal business outcome, span status can remain `OK` with `outcome`/`reason_code` classifying the result, while infrastructure failures are marked `ERROR`. Keep this convention consistent across services.

For the client span calling the STS, use `SpanKind.CLIENT` or let HTTP instrumentation create the span. Avoid creating two redundant spans for the same HTTP operation. When using Spring Boot/Micrometer Tracing or the OpenTelemetry Java Agent, verify existing instrumentation behavior before adding manual spans.

## 6. Distinguishing Tracing, Audit Logs, Metrics, and Security Events

Different telemetry signals answer different questions:

| Type | Question Answered | Used For |
| --- | --- | --- |
| Distributed trace | Where did the request go, which step was slow, which dependency failed? | Latency, dependency, propagation debugging |
| Audit event | Who requested it, what was the security decision, how were tokens issued/revoked? | Investigation, compliance, proving decisions |
| Metric | What are the rates, counts, latencies, and trends over time? | Dashboards, alerts, capacity |
| Application log | What are the specific operational details within a service? | Request- and event-level debugging |
| Security event | Are there suspicious behavioral patterns or policy violations? | SIEM, detection, and response |

Traces can be sampled, expire per retention, or be dropped by exporter errors. Therefore, **never rely on traces as the sole audit record** for token issuance, denial, revocation, or permission changes. The STS must emit durable audit events per security requirements; a trace ID may be attached as a reference if policy allows. Metrics should likewise omit subject/token IDs.

Suitable metric examples:

- `token_exchange_requests_total` broken down by bounded `outcome` and `reason_code`.
- `token_exchange_duration_seconds` histogram by service/dependency.
- `token_introspection_failures_total` broken down by upstream error type.
- `token_exchange_policy_denials_total` broken down by normalized policy rule alias.

Never create metric labels from trace ID, exchange ID, subject ID, or raw caller-supplied audiences.

## 7. Sampling and Preserving Investigative Capability

Sampling limits trace storage volume. However, storing only successful traces or sampling purely at random can leave rare security failures without traces. Design in layers:

1. Use metrics to count every request and outcome, independent of trace sampling.
2. Use durable audit events for security decisions requiring proof.
3. Configure tail sampling or policies that prioritize retaining traces with errors, high latency, or `denied` outcomes where supported by the platform.
4. Bound trace retention and read permissions; never enable full-payload capture to boost debugging convenience.
5. Monitor trace exporter/drop metrics to know whether telemetry is being lost.

Not every denial is an attack. A client requesting a disallowed scope may simply be a configuration error. Combine reason codes, frequency, client aliases, and baselines when alerting; never fire critical alerts over a single trace showing `denied`.

Sampling must never influence access control. A dropped trace never allows or denies a request. A sampled request must never receive different security handling.

## 8. Tracing Across Async Boundaries and Multiple Exchanges

A flow can transition from HTTP into a message queue or background job. When a producer emits a message, instrumentation can inject trace context into message headers; the consumer extracts context and starts a consumer span. Verify whether the queueing system enforces header size limits, protects metadata, and handles retries properly.

If a message is processed multiple times or fans out to multiple consumers, a simple parent-child tree may no longer represent reality accurately. OpenTelemetry span links can associate related operations without pretending they form one synchronous call chain.

For token exchange:

- Attach a system-generated exchange operation ID to controlled business metadata.
- Never put raw tokens or claims into message headers.
- Each retry may create a new span; preserve the idempotency key/exchange ID per contract to recognize retries.
- Record outcomes for individual attempts as well as the final operation outcome.
- If a token is exchanged multiple times, use a parent exchange reference or HMAC fingerprint in audit records when linking chains is truly necessary; a trace ID alone cannot establish token lineage.

## 9. Security Risks in Tracing

### 9.1 Header and Body Capture

HTTP instrumentation can capture headers, query strings, or exceptions. At the token endpoint, requests commonly contain `subject_token`, `actor_token`, `client_assertion`, or client authentication in headers/bodies. On resource APIs, `Authorization: Bearer` is a usable credential. If exporters store those fields, the trace backend becomes a secret distribution channel.

Mitigations:

- Disable request/response body capture for token endpoints.
- Configure a header allowlist; strictly exclude `Authorization`, `Cookie`, `Set-Cookie`, `client_secret`, and custom credential headers.
- Never record query strings containing authentication data.
- Disable or scrub exception messages that could embed request bodies, sensitive query URLs, or tokens.
- Test with distinctive dummy canary tokens and scan trace output to ensure those values never appear.

### 9.2 Trace Context from Untrusted Callers

External callers can send arbitrary `traceparent`/`tracestate` headers. Never treat trace context as an identity source; never use it to bypass authentication, authorization, rate limits, or auditing. Consider having the gateway start a fresh trace and use a span link when callers should not control parent structure. Bound header sizes and validate according to the W3C specification.

### 9.3 Trace Backend Access Controls

Traces can reveal service topology, endpoints, tenant aliases, policy versions, and behavioral timing. Restrict access by role, encrypt in transit and at rest, configure appropriate retention, and audit queries over sensitive data. Never allow every developer or tenant to read all production traces without justification.

## 10. Testing Token Exchange Tracing

Tests must verify both context propagation and sensitive data removal. Use the OpenTelemetry SDK with an in-memory exporter in unit/integration tests, or a dedicated test collector/backend for end-to-end validation.

### 10.1 Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| TR-01 | Orders API calls STS | Client span and STS server span share trace ID with correct parent relationship |
| TR-02 | STS calls introspection | Child span present for dependency when instrumentation is enabled |
| TR-03 | STS evaluates policy and issues token | Span has outcome `issued` and reason code free of arbitrary input |
| TR-04 | Disallowed audience | Outcome `denied`, reason code `audience_not_allowed` |
| TR-05 | Insufficient scope | Outcome `denied`, reason code `scope_not_allowed` |
| TR-06 | Introspection timeout | Dependency span errored, exchange span outcome `error` |
| TR-07 | Request lacks `traceparent` | Service handles normally and starts a new trace per SDK |
| TR-08 | Caller sends invalid `traceparent` | Context ignored/re-initialized per propagator; authorization unaffected |
| TR-09 | Caller sends valid but spoofed `traceparent` | Trace ID never treated as identity or permission proof |
| TR-10 | Dummy token sent in `Authorization`/body | Exported traces contain no token or secret |
| TR-11 | Trace dropped by sampling | Required metrics/audits still recorded per design |
| TR-12 | Queue retry/fan-out | Span link/parent and exchange ID accurately reflect retries rather than unrelated operations |

### 10.2 Testing Traces with `InMemorySpanExporter`

Illustrative example with the OpenTelemetry SDK. Test dependencies must match your application's OpenTelemetry version:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.testing.exporter.InMemorySpanExporter;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.SimpleSpanProcessor;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

class TokenExchangeTraceTest {
    private final InMemorySpanExporter exporter =
            InMemorySpanExporter.create();
    private final SdkTracerProvider provider =
            SdkTracerProvider.builder()
                .addSpanProcessor(SimpleSpanProcessor.create(exporter))
                .build();
    private final Tracer tracer =
            OpenTelemetrySdk.builder()
                .setTracerProvider(provider)
                .build()
                .getTracer("token-exchange-test");

    @AfterEach
    void closeProvider() {
        provider.close();
    }

    @Test
    void recordsOutcomeWithoutRecordingToken() {
        String fakeToken = "TEST_SECRET_TOKEN_DO_NOT_EXPORT";

        Span span = tracer.spanBuilder("sts.token.exchange").startSpan();
        try {
            span.setAttribute(
                    "app.security.token_exchange.outcome",
                    "denied");
            span.setAttribute(
                    "app.security.token_exchange.reason_code",
                    "scope_not_allowed");
        } finally {
            span.end();
        }

        var spans = exporter.getFinishedSpanItems();
        assertEquals(1, spans.size());
        var attributes = spans.get(0).getAttributes();
        assertEquals(
                "denied",
                attributes.get(
                    io.opentelemetry.api.common.AttributeKey.stringKey(
                        "app.security.token_exchange.outcome")));
        assertFalse(attributes.toString().contains(fakeToken));
    }
}
~~~

In this example, `fakeToken` merely represents sensitive data to test against; it is never added to the span. Real tests should send the dummy token through HTTP instrumentation, export spans to the in-memory exporter, and scan all attributes, events, resource attributes, and exception data to confirm no token appears. Checking attributes on a single manual span is insufficient if an HTTP agent automatically captures headers or bodies.

### 10.3 Testing Propagation Between Two Services

You can spin up an HTTP test server and client with the OpenTelemetry W3C propagator:

1. Create a parent span in the calling service.
2. Inject context into the HTTP request using `TextMapPropagator`.
3. Have the receiving service extract context and create a server span.
4. Export spans from both services to a test exporter/collector.
5. Assert matching trace IDs and that the server span's parent is the client span (or the expected span link per architecture).
6. Replace the header with malformed values and verify the service still handles the request safely.

Do not assert only that two spans share a trace ID; check parent span ID, span kind, and basic attributes to prevent mislinked traces. When a gateway starts a new trace, assert the span link instead of parent-child.

## 11. Investigating a Slow or Rejected Token Exchange

Suppose a user reports that the reservation API returned an error. Investigation steps:

1. Search for the trace by recorded request ID or trace ID.
2. Locate the top-level Orders API span and its processing time.
3. Open child span `oauth.token.exchange` to inspect its outcome.
4. If the outcome is `denied`, inspect the finite reason code and policy version.
5. If the outcome is `error`, inspect the introspection or key service dependency span, upstream status, and latency.
6. Correlate the audit event using the exchange ID to confirm the issuance/denial decision.
7. If a token was issued, locate the span calling the Inventory API to see whether the resource server accepted the request.

Example:

| Span | Duration | Outcome |
| --- | ---: | --- |
| `orders.reserve` | 420 ms | HTTP 502 |
| `oauth.token.exchange` | 310 ms | error |
| `sts.token.exchange` | 295 ms | error |
| `sts.subject.validate` | 280 ms | dependency timeout |
| `sts.policy.evaluate` | Not present | Never reached policy step |

The trace shows time was spent mainly validating the source token and policy evaluation was never reached. This points toward investigating the introspection dependency or network. To confirm whether the token was rejected, always check the authoritative audit/response rather than inferring solely from the absence of a policy span.

## 12. Implementation Checklist

- [ ] Span boundaries defined for client, STS, introspection/key service, and resource server.
- [ ] Trace ID/span ID and exchange ID have separate, explicit purposes.
- [ ] W3C Trace Context is properly injected/extracted across HTTP and message queues.
- [ ] Trace context is never treated as identity or access authorization.
- [ ] Span names are stable; attributes use an allowlist with controlled cardinality.
- [ ] Never log raw access/refresh/subject/actor tokens, `Authorization` headers, client secrets, private keys, or full bodies.
- [ ] Exception messages and automatic instrumentation reviewed to prevent data leakage.
- [ ] `denied`, `error`, and `issued` are classified separately.
- [ ] Audit events persist even when traces are sampled out or exporters fail.
- [ ] Metrics never use trace ID, exchange ID, subject ID, or token fingerprint as labels.
- [ ] Tail sampling/retention supports error investigation without storing sensitive payloads.
- [ ] Tests cover propagation, invalid trace context, timeouts, denials, and token redaction.
- [ ] Trace backend enforces access controls, encryption, and bounded retention.

## References

- **RFC 8693 — OAuth 2.0 Token Exchange:** exchange flow and subject/actor/audience/scope semantics.
- **W3C Trace Context:** `traceparent`/`tracestate` header standard and trace context propagation.
- **W3C Baggage:** baggage metadata propagation standard and propagation-scope considerations.
- **OpenTelemetry Specification — Traces:** traces, spans, context propagation, attributes, events, and status.
- **OpenTelemetry Java Documentation:** creating spans, context, instrumentation, and exporters in Java.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking opaque token state via the authorization server.

Tracing token exchange shows which components a request traversed, where time was spent, and what outcome occurred. When designed alongside audit events, metrics, and data-protection rules, tracing enables operations teams to diagnose token lifecycle failures without turning telemetry into a credential repository or an access-decision source.
