# Baggage and the Risk of Propagating Secrets to Other Services

OpenTelemetry Baggage allows carrying key-value pairs with the execution context and propagating them across service boundaries. For example, an application can propagate `tenant.tier=standard` or `workflow.kind=checkout` from the API gateway to downstream services to enrich context for processing and diagnostics.

Cross-service propagation also introduces security risks: any baggage injected into an HTTP request or message can traverse multiple processes, proxies, brokers, and logging systems. If a service puts an access token, session secret, email, or personal data into baggage, that information can spread beyond its original scope. Baggage is metadata for context propagation; it is not a secret store, authentication mechanism, or channel for business payloads.

## 1. What Is Baggage?

Baggage is a set of key-value pairs attached to an OpenTelemetry Context. When an appropriate propagator is configured, entries can be injected into outbound requests and extracted in the receiving process. As a result, a context value can travel with the trace across multiple services.

Example W3C Baggage header:

```http
baggage: tenant.tier=standard,workflow.kind=checkout
```

The W3C `baggage` header represents key-value members, optionally with properties. Values containing special characters must follow the specification's encoding rules. Applications should use OpenTelemetry propagators instead of manually concatenating, parsing, or encoding header strings.

Baggage differs from other context components:

| Component | Purpose | Typical Scope |
|---|---|---|
| Trace ID | Groups spans of a distributed trace | Across the trace |
| Span ID | Identifies an operation within a trace | A single span |
| Baggage | Carries key-value metadata along context | May propagate across multiple services/hops |
| Span attributes | Describes a span for querying/analysis | Specific span |
| Resource attributes | Identifies the telemetry producer | Service/process/resource |
| `tracestate` | Carries vendor-specific trace info per W3C Trace Context | Along trace context |
| Business payload | Business data that the API/message must process | Per application contract |

Baggage does not automatically become span attributes or log fields. To query a baggage value in a backend, the application or instrumentation must explicitly copy permitted values into appropriate telemetry. That copying must be controlled so sensitive data is not leaked.

## 2. How Is Baggage Propagated Across Services?

A typical HTTP flow:

1. A gateway or service creates baggage entries and places them into the current Context.
2. HTTP client instrumentation reads the Context and injects configured propagators into request headers.
3. The request carries `traceparent` and may also carry `baggage`.
4. HTTP server instrumentation extracts headers at the receiving service and places the context into execution scope.
5. Downstream code can read the current baggage; subsequent calls may continue injecting baggage if the propagator is enabled.

```mermaid
sequenceDiagram
    participant G as API Gateway
    participant O as order-api
    participant P as payment-api
    participant I as inventory-api
    G->>O: Request + traceparent + baggage
    Note over O: Extract Context
    O->>P: HTTP call + propagated baggage
    Note over P: Extract Context
    P->>I: HTTP call + propagated baggage
    Note over I: Extract Context
```

Which values are propagated depends on the propagator, instrumentation, and how Context is maintained in the execution flow. If an application does not configure a Baggage propagator or a library does not inject/extract Context, baggage may not be propagated. Conversely, if broad propagation is enabled, an entry may travel farther than intended.

## 3. Why Can Baggage Leak Secrets?

Baggage is typically transported in HTTP headers or message metadata. Headers can be inspected by many intermediary components and recorded in multiple places:

- Reverse proxies, ingress controllers, and API gateways.
- Access logs, request dumps, and debug logs.
- HTTP client/server instrumentation if header capture is enabled.
- Downstream services and libraries with access to the request context.
- Message brokers, topic retention, dead-letter queues, and consumer logs.
- Telemetry systems if the application copies baggage to span/log attributes.

A value created in service A can pass through B, C, and D. Each hop increases the number of systems that must be protected. The baggage header has no built-in encryption or authentication mechanism; TLS protects transport between connection endpoints, but does not prevent authorized endpoints, proxies, or log pipelines from reading the header.

Therefore, do not put the following values into baggage:

- Passwords, API keys, client secrets, private keys, or database credentials.
- Access tokens, refresh tokens, bearer tokens, session cookies, or CSRF tokens.
- Authorization decisions, authentication details, or data used to grant permissions.
- Payment card numbers, card security codes, bank accounts, or sensitive financial data.
- Emails, phone numbers, addresses, personal ID numbers, or health information.
- Request/response bodies, SQL bind values, or full business objects.

Do not put secrets into baggage even if you intend to pass them across only one service. Once context is injected, the application may not control all hops and places where headers are stored.

## 4. Baggage Is Not an Authentication or Authorization Mechanism

Baggage headers sent by a caller can be forged. An external client can send:

```http
baggage: tenant.tier=gold,authorization.role=admin
```

Services must not trust these values to decide tenant, access permissions, pricing, quotas, security routing, or feature entitlements. Authentication and authorization decisions must rely on a security context verified by the authentication/authorization layer, such as a token whose signature, issuer, audience, and claims have been validated.

Baggage may carry a diagnostic label such as `tenant.tier=gold` after the service authenticates the tenant and recreates the value from a trusted source. Downstream services must still treat propagated metadata as observability-support context, not proof of authority. If a value is required for business logic, pass it in the request/message contract and verify it against domain rules.

## 5. Propagate Minimal Data with an Allowlist

Safe design starts with the question: what does downstream truly need to know? If the goal is classifying traces by workflow type, an enum value such as `workflow.kind=checkout` may suffice. There is no need to propagate the entire user profile or request headers.

Examples of values that may be considered once approved:

| Key | Sample Value | Condition |
|---|---|---|
| `workflow.kind` | `checkout` | Small value set, contains no user data |
| `tenant.tier` | `standard` | Created only after tenant authentication; not used for granting permissions |
| `deployment.ring` | `canary` | Non-sensitive operational metadata |
| `request.class` | `interactive` | Controlled enum, not raw URL or payload |

Key allowlists need centralized management. Each key should have an owner, purpose, data type, creation source, permitted propagation targets, and required lifetime. Do not allow copying all inbound baggage and forwarding it verbatim.

An egress policy might keep only verified `workflow.kind` and `tenant.tier`, stripping all other keys before sending across a trust boundary. For partners or third-party services, do not forward internal baggage by default without an explicit agreement.

## 6. Configuring Propagators in Java/Spring Boot

With the Java agent or SDK autoconfigure, propagators can be declared via environment variables:

```bash
OTEL_PROPAGATORS=tracecontext,baggage
```

`tracecontext` handles W3C Trace Context such as `traceparent`/`tracestate`; `baggage` enables W3C Baggage propagation. Propagator names and configuration capabilities depend on the agent/SDK version. Check the exact version in use and enable baggage propagation only if the application has a clear need.

If using the Spring Boot starter, confirm that the starter reads this propagator configuration and that HTTP/message instrumentation uses OpenTelemetry Context. With a manually configured SDK, register the Baggage propagator in `ContextPropagators`; do not assume adding the OpenTelemetry API alone automatically injects baggage into every library.

## 7. Creating Baggage Safely with the OpenTelemetry Java API

Example creating baggage with controlled classification values:

```java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

public void processCheckout() {
    Baggage baggage = Baggage.builder()
            .put("workflow.kind", "checkout")
            .put("tenant.tier", "standard")
            .build();

    try (Scope scope = baggage.storeInContext(Context.current()).makeCurrent()) {
        performCheckout();
    }
}
```

When the scope closes, the previous Context is restored. HTTP client or messaging instrumentations supporting propagation can inject baggage when sending requests/messages within this scope while the propagator is enabled.

This example does not put `tenant.id`, email, or tokens into baggage. If tenant context is needed, evaluate whether a tier enum satisfies the observability goal. If a tenant identifier is needed for business logic, use the business contract and separate access controls.

## 8. Reading Baggage and Using Only Verified Values

A receiving service can read current baggage:

```java
import io.opentelemetry.api.baggage.Baggage;

String workflowKind = Baggage.current().getEntryValue("workflow.kind");
```

Values extracted from external requests remain untrusted input. Verify that the key is in the allowlist, the value belongs to the permitted enum set, and the length is within limits. If the value is used for telemetry, clearly distinguish whether it was caller-supplied or service-verified.

Do not use baggage as the sole data source for business decisions. Do not use `tenant.tier` from a header to decide access permissions, product pricing, or quotas. When a trustworthy value is needed, obtain it from the authentication principal or domain system after verification.

## 9. Do Not Automatically Copy Every Baggage Entry into Spans or Logs

Baggage propagation and telemetry enrichment are two distinct activities. An entry can be propagated downstream without appearing in span attributes. Conversely, when an application copies baggage into spans/logs, that value may be retained longer in the backend and accessed by many people.

If a field needs to be recorded on a span, copy selectively:

```java
import io.opentelemetry.api.baggage.Baggage;
import io.opentelemetry.api.trace.Span;

String workflowKind = Baggage.current().getEntryValue("workflow.kind");
if (workflowKind != null && ALLOWED_WORKFLOW_KINDS.contains(workflowKind)) {
    Span.current().setAttribute("workflow.kind", workflowKind);
}
```

This snippet illustrates copying only a validated enum value. Do not write a loop that dumps all baggage into attributes. If baggage contains disallowed keys or invalid values, ignore or drop them per policy.

Similarly, do not automatically dump all baggage into MDC, structured logs, or metric attributes. Metric dimensions require small value sets; dynamic identifiers can inflate cardinality. If querying by an attribute is needed, determine the appropriate signal and storage location.

## 10. Trust Boundaries: Filtering Inbound and Egress Baggage

An application should have clear policies in both directions:

- **Inbound:** do not trust baggage from the Internet or callers outside the same trust domain. Strip everything or accept only allowlisted keys after verifying the source.
- **Egress:** inject only necessary keys to target services. Do not forward internal baggage to partners or third parties by default.

```mermaid
flowchart TD
    A[External request + arbitrary baggage] --> B[Ingress gateway]
    B --> C[Strip / validate / allowlist]
    C --> D[Internal service Context]
    D --> E[Egress policy]
    E --> F[Allowed downstream]
    E --> G[Third-party: strip internal baggage]
```

At ingress, you can strip the `baggage` header from untrusted callers and let the application build new baggage from authenticated data. If certain keys must be accepted, validate key name, length, and value set; do not merely check that the header exists.

At egress, policy should depend on destination and trust domain. A request to an approved internal service may receive certain operational metadata; a request to an external payment service should not automatically receive the organization's internal baggage.

## 11. Controlling Size, Entry Count, and Cardinality

Baggage travels through HTTP headers or message metadata, increasing request size. A client can send many entries or very long values to inflate parsing CPU, memory, and network usage. Proxies/servers also enforce total header size limits.

Set limits at the relevant layers:

- Number of accepted baggage members.
- Key and value lengths.
- Total header size after encoding.
- Allowed character sets and value formats.
- Number of hops or trust boundaries baggage may cross.
- Number of keys copied to span/log attributes.

Libraries and proxies may apply different limits. Do not rely on one universal default across all Java agents, SDKs, gateways, and message brokers. Verify actual behavior and configure limits at ingress before accepting untrusted traffic.

Avoid high-cardinality values such as user ID, email, session ID, order ID, or request ID if they are not required for propagation. Baggage is not a transport bus for every identifier used to query telemetry. Use Trace ID/Span ID for trace correlation; put business IDs only into appropriate signals after evaluation.

## 12. Baggage in Asynchronous Processing and Message Brokers

Message headers can hold trace context and baggage when a message is published. Brokers may store headers across retention, replication, dead-letter queues, or backups. Consumers may read messages hours later or forward them to another system.

Consequently, baggage in messages can have a longer lifecycle than the original HTTP request. Do not put credentials, session secrets, or PII into baggage just because the message broker sits on an internal network. Verify:

- Does the producer inject baggage into message headers?
- Does the consumer extract baggage?
- How long does the broker retain headers and who can read the topic?
- Do retries/DLQs copy headers to other systems?
- Do third-party consumers or analytics pipelines receive the same message?
- Is baggage filtered before publishing or forwarding to another topic?

If a message needs business metadata such as `order.id`, place it in the payload per business schema and protect it as business data. Baggage carries only the minimal context required for propagation/observability.

## 13. What the Collector Can and Cannot Do with Baggage

The Collector receives OTLP telemetry from SDKs/agents. Baggage headers transmitted in HTTP requests between applications do not automatically become part of OTLP span/log records. If the application does not copy baggage into telemetry, the Collector typically does not have the original baggage header to filter.

Collector processors such as `attributes`, `transform`, or `filter` can delete/modify values that have already been copied into span attributes, log attributes, or supported telemetry contexts. They cannot recall headers already sent from service A to service B or delete header records already saved by a reverse proxy.

Therefore:

- Filter inbound/egress baggage at the gateway or application before injection.
- Do not copy unnecessary baggage into OTLP attributes.
- Use Collector redaction as an additional defense layer for received telemetry.
- Check proxy access logs, application logs, and broker headers separately; the Collector does not manage all those copies.

## 14. Protecting Logging and Debug Tooling

Do not log raw `baggage` headers in production. When debugging propagation, log only allowlisted key names or presence/absence status, not sensitive values.

Check request/response header capture configurations of the Java agent and HTTP instrumentation. If broad capture is enabled, `baggage` can be recorded into span attributes or logs. Capture only approved non-sensitive headers; exclude `authorization`, `cookie`, and `baggage` unless there is a specific reason and corresponding protection policy.

Debug dumps, exception messages, proxy logs, and message inspection tools can also expose headers. Restrict access permissions, debug duration, and retention for these tools.

## 15. Handling Invalid or Malicious Baggage

Receiving services must treat baggage as external input and handle it safely:

1. Limit total header size before parsing.
2. Reject or drop keys outside the allowlist.
3. Validate values against defined enums/formats.
4. Strip control characters and formatting that could cause log injection if values are logged.
5. Never use values to construct SQL, shell commands, URLs, or query expressions.
6. Disallow duplicate keys or ambiguous values unless specified by contract.
7. Never forward raw unvalidated baggage.

If a header is malformed, handle it per gateway/propagator policy; do not fail business requests merely because telemetry metadata is invalid, unless the organization has an explicit contract requiring rejection. Do not write a naive custom parser for W3C Baggage because encoding and properties have specific rules.

## 16. Example Allowlist Policy for an Internal Flow

A checkout system needs only two operational metadata items. The policy can be described as:

| Key | Trusted Source | Allowed Values | Forward to Partner? | Copy to Span? |
|---|---|---|---|---|
| `workflow.kind` | Internal API gateway after routing | `checkout`, `refund` | No | Yes, if needed for analysis |
| `tenant.tier` | Verified identity/tenant service | `standard`, `premium` | No | Yes, if policy allows |
| `authorization` | Not allowed | None | No | No |
| `user.email` | Not allowed in baggage | None | No | No |
| `session.token` | Not allowed | None | No | No |

When a request arrives from the Internet, the gateway strips caller-sent baggage. After authenticating and classifying the request, the gateway creates fresh baggage with only the two approved keys. The egress policy forwards them only to internal services within the trust domain. When calling a partner, internal baggage is stripped; the partner receives only the business payload and credentials over a separate secure channel.

## 17. Testing the Baggage Policy

Before deployment, test both valid propagation and untrusted cases:

1. Send a request with valid baggage and confirm only allowlisted keys are extracted.
2. Send simulated `authorization`, cookie, token, email, and session ID; confirm they are stripped and absent downstream.
3. Send unknown keys, duplicate keys, oversized values, and headers exceeding limits.
4. Test percent-encoding and special characters per W3C Baggage.
5. Confirm Java agent/Spring integration injects the header correctly when context is active.
6. Confirm downstream extracts valid keys and ignores caller-supplied keys.
7. Verify egress to third parties carries no internal baggage.
8. Verify message brokers, retry topics, and DLQs retain no sensitive data.
9. Verify access logs, debug logs, spans, and logs do not record raw baggage.
10. Verify Collector redaction for baggage values copied into telemetry attributes.

Use synthetic data, never production tokens or PII for testing. A test verifying only that `traceparent` works does not prove the baggage policy is safe; test the `baggage` header and each trust boundary separately.

## 18. When a Secret Has Propagated via Baggage

If credentials or sensitive data have been placed into baggage:

- Stop injecting/forwarding that key and update ingress/egress allowlists.
- Rotate or revoke credentials if the value is a usable secret.
- Identify all services, proxies, brokers, topics, DLQs, and log stores that received the header.
- Check access logs, debug dumps, trace attributes, backups, and retention.
- Delete or restrict copies per incident response procedures and retention requirements.
- Review instrumentation header capture and policies for copying baggage to attributes.
- Add regression tests so sensitive keys cannot be propagated again.

Deleting the value only at the source service is insufficient if the header was already forwarded and stored at earlier hops. Incident response must trace the entire data path.

## 19. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Putting access tokens into baggage | Tokens may reach multiple services, proxies, and log stores | Never put credentials in baggage; use a separate authentication channel |
| Trusting caller-sent `tenant.tier` | Callers can spoof context and affect logic | Strip/validate inbound baggage; derive permissions from verified identity context |
| Copying all baggage into span attributes | Secrets and PII are stored long-term in telemetry | Copy only allowlisted keys and validated values |
| Forwarding baggage to third parties | Internal metadata leaves the trust domain | Use destination-based egress allowlists |
| Logging raw baggage headers in access logs | Header values are duplicated into log storage | Redact headers and log only non-sensitive metadata |
| Putting dynamic IDs in baggage then metric labels | Cardinality surges sharply | Use trace context/exemplars; limit metric dimensions |
| Assuming the Collector can remove all baggage headers | Headers were already sent between services before the Collector | Filter at ingress/egress; Collector handles only received telemetry |
| Not limiting baggage size | Increases request size, memory, and DoS risk | Limit entry count, value length, and total header size |
| Using baggage as a business payload | Metadata lacks proper schema, retention, and validation | Use request/message contracts for business data |
| Not checking brokers/DLQs | Sensitive baggage persists long in message storage | Check headers, retention, ACLs, and redaction before publishing |

## Implementation Checklist

- [ ] Enable the Baggage propagator only when there is a specific purpose.
- [ ] Do not put passwords, tokens, cookies, credentials, PII, or payment data into baggage.
- [ ] Treat inbound baggage as untrusted data.
- [ ] Strip or validate baggage at ingress against an allowlist.
- [ ] Forward only necessary keys to downstream services within the appropriate trust domain.
- [ ] Do not forward internal baggage to third parties by default.
- [ ] Limit entry count, value length, and total header size.
- [ ] Do not use baggage for authentication, authorization, or replacing business payloads.
- [ ] Do not automatically copy all baggage into spans, logs, or metrics.
- [ ] Check whether HTTP instrumentation, proxy logs, and broker headers capture baggage.
- [ ] Use Collector redaction additionally for telemetry attributes that have been copied.
- [ ] Test malformed headers, spoofing, oversized baggage, fan-out, and egress.
- [ ] Have rotate/revoke procedures and copy cleanup processes if a secret propagates.

Baggage helps carry small metadata along Context across multiple services, but every injection expands where data can be read or stored. Propagate only allowlisted keys, derive values from verified sources, strip untrusted baggage at network boundaries, and keep secrets/PII out of headers. Keeping Baggage separate from trace identifiers, span attributes, and business payloads enables Java/Spring Boot applications to maintain useful context without turning propagation into a secret-leak channel.