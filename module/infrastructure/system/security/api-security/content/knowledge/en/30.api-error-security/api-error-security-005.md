# Correlation IDs Must Not Contain Sensitive Information

In the **API error security** chapter of the `SECURITY_API_SECURITY` module, correlation IDs help link logs, traces, and events belonging to the same request or processing flow across multiple services. They support error investigation and request tracking across gateways, applications, and message consumers. However, a correlation ID is system observability metadata, not a place to embed identities, tenants, credentials, or business data.

An ID like `user-12345-order-98765` might seem easy to search in logs, yet it exposes user identifiers and business structure to anyone viewing response headers, logs, or traces. An ID containing an email, phone number, access token, or session ID poses an even greater risk: sensitive data gets replicated across multiple observability systems, which typically have broader access permissions and longer retention. A correlation ID should be an opaque, random value with format constraints, generated or controlled at the trust boundary.

## 1. What Is a Correlation ID Used For?

A correlation ID is a reference identifier that links records belonging to the same request or workflow. For example, a request passing through an API gateway, Order Service, Payment Service, and message consumer may generate logs in multiple places. When every component logs the same correlation ID, operators can trace the entire trail without putting emails, user IDs, or order numbers into log strings.

```mermaid
flowchart LR
    C[Client] --> G[API Gateway]
    G --> O[Order API]
    O --> P[Payment Service]
    O --> Q[Message Broker]
    Q --> W[Async Worker]
    G -. request ID .-> O
    O -. request ID / trace context .-> P
    O -. correlation metadata .-> Q
    Q -. correlation metadata .-> W
```

A correlation ID generally answers the question "do these logs belong to the same flow?". It does not answer "who is calling?", "what permissions does the caller have?", or "is the request authenticated?". Those questions must rely on the principal, token/session, workload identity, and authorization policy.

### 1.1. How Correlation IDs Differ from Other ID Types

Systems typically have multiple IDs with dedicated purposes. Avoid using a single value for all purposes.

| ID type | Scope | Purpose | Should it contain PII/secrets? |
|---|---|---|---|
| Request ID | A single request reception at a service/edge | Looking up logs for the request | No |
| Correlation ID | A business flow or related processing chain | Linking logs across multiple services | No |
| Trace ID | A distributed trace | Linking spans in a tracing system | No; must be an opaque value |
| Span ID | An operation/span in a trace | Identifying a processing segment | No |
| Message ID | A specific message | Deduplication, delivery, and audit | Do not embed sensitive data |
| Workflow/Job ID | A long-running business process | Tracking job status | Should be opaque; do not encode user data |
| User/Tenant/Order ID | Business identifier | Querying resources and authorization | May be sensitive by context; do not use as correlation ID |
| Idempotency key | An operation requiring duplicate prevention | Ensuring safe retries | Do not use tokens/sessions; bound and manage separately |

A trace can span multiple requests and multiple services; a single request can also generate multiple traces during asynchronous calls or retries. A correlation ID can group activities under a business definition, but does not replace trace IDs, message IDs, or workflow IDs.

### 1.2. A Correlation ID Is Not a Credential

Do not use correlation IDs to authenticate, authorize, open files, access orders, or download data. Do not treat knowing an ID as proof of permission to view the corresponding request. If an endpoint allows looking up status by correlation ID, that endpoint must still authenticate the principal and verify permissions on the returned data.

Correlation IDs may appear in response headers, support tickets, logs, or operations screens. Therefore, they are not secrets and must not be used like bearer tokens or capability URLs.

## 2. Why Sensitive Information Must Not Be Embedded in IDs

A correlation ID is routinely copied across multiple systems: reverse proxies, application logs, tracing backends, message headers, dashboards, alerts, error responses, and support tools. If an ID contains sensitive data, that data is replicated everywhere the ID travels.

Unsafe examples:

```text
correlationId = "alice@example.com-order-93827"
correlationId = "tenant-acme-user-10021"
correlationId = "session-eyJhbGciOi..."
correlationId = "+84901234567-2026-11-18"
correlationId = "Bearer-eyJhbGciOiJIUzI1NiJ9..."
```

These examples can expose emails, tenants, user IDs, phone numbers, sessions, or access tokens. Even when IDs are stored only in internal logs, logs may be shipped to SaaS providers, downloaded to developer machines, or retained longer than the original business data.

### 2.1. Data Types That Must Never Be Included

- Passwords, OTPs, API keys, access tokens, refresh tokens, session IDs, or cookies.
- Private keys, signatures, database credentials, and provider secrets.
- Emails, phone numbers, addresses, real names, or personal identifiers.
- Account numbers, card numbers, transaction codes, or payment identifiers.
- Tenant IDs, user IDs, order IDs, or resource IDs if they can reveal data structure or link directly to users.
- Full URLs with query strings, signed URLs, reset tokens, or parameters containing private data.
- Error contents, stack traces, SQL, or request/response payloads.

Do not "encrypt" PII and embed it into an ID assuming it is safe. Encrypted values remain decryptable data and add key management complexity. Hashing emails or phone numbers can also be guessed from common value sets; hashing does not automatically turn personal data into anonymous data.

### 2.2. Do Not Use Easily Inferred Structured IDs

Avoid building IDs from timestamp + sequence + user ID, or concatenating business fields with delimiters. Sequential IDs can leak traffic volume, operation order, or system scale; data-derived IDs help correlate behavior across systems.

Prefer a random value carrying no business semantics. UUIDv4 is a common choice. If using a different format, ensure sufficient entropy, exclude node/user info, and prevent easy prediction.

### 2.3. Do Not Use Hashes of Sensitive Data as Correlation IDs

For instance, `SHA-256(email)` still produces a stable identifier for the same email. Anyone with an email list can compute hashes to match and link logs or traces to a specific person. Keyed HMAC reduces external guessing yet still produces a persistent identifier allowing data linkage; it is not a default choice for correlation IDs.

If you need to link events to users or tenants for investigation, use dedicated fields with access control, masking/pseudonymization, and appropriate retention. Do not turn correlation IDs into identity-linking keys across all systems.

## 3. Generating Opaque and Secure Correlation IDs

A suitable correlation ID typically has these properties:

- Generated from a cryptographically secure random source or issued by a trusted gateway.
- Does not encode user, tenant, resource, or credential information.
- Has a constrained format and fixed or bounded length.
- Contains no control characters, CR/LF, or data capable of breaking log/header structures.
- Is bound to a request/workflow with clear semantics.
- Is not used to grant permissions or replace idempotency.

### 3.1. Using UUIDv4 or Random Identifiers

Example of generating a request ID in Java:

```java
String requestId = UUID.randomUUID().toString();
```

UUIDv4 generates most bits randomly and does not carry user IDs or structured timestamps like UUIDv1. It is a solid choice for correlation IDs in most applications. If using shorter IDs, use a random generator with adequate entropy and evaluate collisions at real-world scale.

Do not generate IDs using `new Random()` or global counters if unpredictability and hiding traffic volume are required. Although correlation IDs are not secrets, random values prevent enumeration and reduce the chance of callers intentionally supplying duplicate IDs to confuse investigations.

### 3.2. Generating IDs at the Trust Boundary

A common pattern is having the gateway generate a new request ID per request and overwrite any client-supplied header. The gateway then forwards this ID to internal services over authenticated connections.

If an application can be called directly bypassing the gateway, the application must generate its own ID or explicitly verify upstream identity before accepting an upstream-issued ID. Do not trust a header merely because it is named `X-Request-ID`.

In environments with multiple gateways or services, agree on who owns issuing the canonical ID. If a service accepts requests from multiple sources, it can generate a local request ID and store the external request ID separately so external clients cannot control internal identifiers.

### 3.3. Separating Client-Supplied IDs from Server-Generated IDs

Clients may send a support reference code to correlate their own logs. To support this use case, use two separate fields:

```text
X-Request-ID: <server-generated opaque ID>
X-Client-Request-ID: <optional untrusted client reference>
```

`X-Request-ID` is the canonical code generated by the trusted server/gateway. `X-Client-Request-ID` is untrusted input that must be length- and character-bounded, never used as the primary log key, never reflected verbatim unnecessarily, and never used to link access permissions. Invalid values can be ignored or flagged as invalid without storing the raw content.

If the architecture requires a gateway to accept a client-sent request ID, the gateway must overwrite that value or store it separately before generating a new internal ID. Never let clients pick another request's ID to skew investigations or mix logs across two tenants.

### 3.4. Bounding Format and Length

Define an explicit format, such as a 36-character canonical UUID. When accepting external IDs, enforce a small length limit (e.g., 64 or 128 characters per contract), allowlist safe ASCII characters, and reject CR, LF, tabs, or control characters. Disallow multi-line strings or duplicate headers not explicitly handled.

Bounds prevent log injection, header abuse, memory waste, and metric cardinality explosion. Do not use an unbounded string as a key in MDC, tracing attributes, or caches.

## 4. Distinguishing Correlation ID, traceparent, and baggage

Distributed tracing has standards for propagating context across services. W3C Trace Context defines `traceparent` and `tracestate` headers; many systems also use `baggage` to propagate extra attributes. These headers are useful, yet must be treated as telemetry context, not identity.

### 4.1. Trace ID and Span ID

`traceparent` carries the trace ID, parent span ID, and flags in a standard format. The trace ID is the random identifier of the trace; the span ID identifies a span within the trace. Frameworks like OpenTelemetry typically manage generating and propagating these values.

Do not embed user IDs, tenant IDs, or order numbers into trace IDs. Do not hand-roll parsers or modify `traceparent` strings with regex; use standards-compliant tracing libraries and keep SDK versions checked.

### 4.2. Client Trace Context Remains Untrusted for Authorization

Clients may send `traceparent` or `tracestate`. The system may continue a valid trace context per policy or start a new trace at the trust boundary. Either way, a trace ID does not prove a request is authenticated and must not be used as a permission key.

Attackers can send a fixed trace ID to make many requests appear as one trace, or send context inducing high tracing costs. Limit formats, sampling, and external context acceptance policies. Never allow trace context to determine tenant or user.

### 4.3. Baggage Risks Carrying Sensitive Data

`baggage` is designed to propagate attributes across multiple services. If an application puts emails, account IDs, JWT fragments, tenant secrets, or business data into baggage, those values can appear in telemetry and travel to numerous dependencies.

Place only minimal, non-sensitive, purposeful attributes in baggage. Enforce a key/value allowlist, cap total size, and strip unauthorized fields at the trust boundary. Do not copy full request headers or security principals into baggage.

### 4.4. Correlation ID and Trace ID Can Coexist

A system can return `X-Request-ID` for support while simultaneously using `traceparent` for tracing. Both can be recorded in structured log fields while keeping their meanings distinct. A correlation ID can span workflows across queues or multiple traces; a trace ID serves a specific distributed trace.

There is no need to invent an extra correlation ID if the trace ID already satisfies support use cases and broader linkage is unnecessary. Avoid creating redundant IDs that leave operators unsure which field to search.

## 5. Propagating IDs Safely Across HTTP and Service Boundaries

Correlation IDs are helpful when propagated consistently, yet propagation needs rules. Headers from the Internet do not automatically become trusted metadata in internal services.

### 5.1. Choose One Canonical Header

Document the header name and semantics, such as `X-Request-ID` for server-issued request IDs. Do not let each service use a different name like `Request-Id`, `Correlation`, or `X-Correlation-ID` without clear mapping. If legacy header compatibility is needed, the gateway should normalize once.

Responses can return the request ID for users to share with support:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
X-Request-ID: 7b2a3d4e-5f60-4a71-8b92-1c3d4e5f6071
```

The ID in this example is an illustrative random value. The response body should contain only public error codes and the request ID; never put stack traces, SQL, internal hosts, or sensitive data into the body/headers.

### 5.2. Overwrite or Strip Headers from Untrusted Sources

A public gateway should strip client-sent canonical request ID headers and generate a new value. If keeping an external reference, store it in a separate validated field. Services should only trust request IDs passed over authenticated upstream connections configured to ensure the proxy overwrites the header.

If a service is directly reachable, apply the same validation at the service. Never assume every request passes through the gateway; misconfigurations, internal load balancers, or debug paths can create alternate entry points.

### 5.3. Do Not Blindly Forward All Headers

When calling downstream services, pass only required headers. Avoid copying all request headers, as that can forward `Authorization`, `Cookie`, `X-Forwarded-*`, client-supplied correlation IDs, or inappropriate internal headers. Correlation metadata must be created/propagated via a dedicated allowlist.

Do not let downstream services use the correlation ID to identify the user/tenant. If principal context is needed, pass it via service-to-service credentials with proper audience/scope or architecturally verified context; never stuff principals into correlation headers.

### 5.4. Handling Redirects and Outbound Requests

Do not put correlation IDs into query strings or URLs for tracking convenience. URLs can be saved in browser history, proxy logs, analytics, `Referer`, or third-party telemetry. When sending to downstream services, use controlled headers and stay within the appropriate trust boundary.

Do not send correlation headers containing internal data to arbitrary user-supplied hosts. For URL fetchers, outbound requests must pass SSRF policy; header propagation must use an allowlist and never leak internal metadata to external domains.

## 6. Propagating Correlation Metadata Across Message Queues

In asynchronous systems, HTTP requests can produce events or commands processed later. Correlation IDs can be passed as message metadata to link producer and consumer logs.

### 6.1. Place in Headers/Metadata, Not Embedded in Business Payloads

Example message metadata:

```text
messageId: 2f5e...
correlationId: 7b2a...
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
schemaVersion: 2
```

Business payloads still contain business data per schema. Keeping observability metadata separate prevents accidentally leaking correlation IDs into API responses or persistence domain models.

### 6.2. Keep Correlation IDs While Creating New Traces/Spans When Appropriate

A message may be processed minutes or hours later. Consumers can continue trace context per tracing propagation standards or start a new trace linked to the prior trace via a span link, depending on semantics and trace backend retention.

Correlation IDs can be retained across a workflow if they genuinely represent the same workflow. If a message fans out into multiple independent workflows, consider generating new workflow IDs and recording explicit parent/reference links instead of reusing a single ID for everything.

### 6.3. Do Not Trust Arbitrary Producer Metadata

Producers can write arbitrary correlation IDs. Consumers should validate format/length and identify which producer sent the message via broker identity/ACLs. Do not use correlation IDs to determine tenant, actor, or permissions. If tenant context is needed, verify producer grants and server-side mappings.

For external messages, the gateway/ingestion service should generate an internal correlation ID and keep external references separate. Never let an untrusted producer intentionally reuse IDs to mix tenant logs or disrupt investigations.

## 7. Including Correlation IDs in Logs Without Leaking Data

Correlation IDs are commonly added to structured logs for fast search. Log them as a separate field rather than concatenating raw input into free-form messages.

### 7.1. Structured Logging

Example JSON log:

```json
{
  "timestamp": "2026-11-18T10:15:30Z",
  "level": "ERROR",
  "service": "order-api",
  "event": "payment_authorization_failed",
  "request_id": "7b2a3d4e-5f60-4a71-8b92-1c3d4e5f6071",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "error_code": "PAYMENT_PROVIDER_UNAVAILABLE"
}
```

This log contains an opaque ID, service, event, and stable error code. No email, phone number, token, or full request body is needed to search logs. When user correlation is required for investigation, use an audit system with separate access controls and retention rather than embedding identifiers into the correlation ID.

### 7.2. Preventing Log Injection

If accepting external correlation references, never write raw strings that might contain newlines, tabs, escape sequences, or control characters directly. Structured loggers usually escape values properly, yet length bounds and validation are still mandatory. Never concatenate strings into log lines or terminal output.

Dangerous input example:

```text
client-request-id = "abc\r\nlevel=INFO event=admin_login_success"
```

If a logger writes raw strings, an attacker can forge fake log lines and mislead investigations. Use separate fields, safe serializers, character allowlists, and discard invalid values.

### 7.3. Redact Sensitive Data Across All Log Paths

A clean correlation ID does not guarantee clean logs. Redact Authorization, Cookie, passwords, OTPs, query tokens, signed URLs, PII, and sensitive payloads. Redaction must apply across application logs, gateway logs, exception logs, trace attributes, message metadata, and audit exports.

Do not rely solely on post-processing regex if secrets can appear in varied formats. Avoid logging full requests/responses; log an allowlist of necessary fields and standardized error codes.

### 7.4. Do Not Put Correlation IDs into Unbounded Metric Labels

Every request can have a unique ID. Using correlation IDs as Prometheus or time-series metric labels causes labels to grow with request count, causing high cardinality and exhausting monitoring memory/costs.

Metrics should use bounded-domain labels such as service, route template, status class, error code, and dependency. Correlation IDs belong in logs/traces or supported exemplars, not regular labels.

## 8. MDC and Context Propagation in Java/Spring

In Java applications, SLF4J MDC is often used to attach request IDs to logs without passing parameters through every method. However, MDC is typically bound to the current thread. Without proper cleanup or context propagation across thread pools/async execution, request IDs can leak to other requests or vanish from logs.

### 8.1. Filter Generating Server-Side Request IDs

Example `OncePerRequestFilter` generating a new ID per request and returning it via response header:

```java
@Component
public class RequestIdFilter extends OncePerRequestFilter {
    public static final String HEADER = "X-Request-ID";
    public static final String MDC_KEY = "requestId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        try {
            MDC.put(MDC_KEY, requestId);
            response.setHeader(HEADER, requestId);
            filterChain.doFilter(request, response);
        } finally {
            MDC.remove(MDC_KEY);
        }
    }
}
```

This filter intentionally ignores the client's `X-Request-ID` header. If a trusted gateway has issued a canonical ID and the application needs to preserve it, accept it only after authenticating the upstream path, verifying the proxy overwrites the header, and validating the format. Without that proof, generate a fresh local ID.

Place the filter at the proper position in the servlet filter chain so authentication/authorization errors also receive a request ID. If the response might commit before the filter sets the header, set the header before invoking the chain as shown. For async servlet dispatches, verify the lifecycle so IDs and MDC are bound/cleared correctly per dispatch.

### 8.2. Always Clean Up MDC in finally

Thread pools reuse threads across multiple requests. Without calling `MDC.remove()` or restoring context before returning a thread to the pool, subsequent requests can log the previous request's ID by mistake. Do not blindly call `MDC.clear()` if the application has other framework-managed MDC fields; save/restore only keys owned by the filter.

If filters are nested or multiple components set request IDs, designate a single owner and restoration semantics for previous values. Never let a filter overwrite context and wipe out valid data from an outer component.

### 8.3. Propagating Context Across Executors

MDC is not automatically propagated safely across all thread pools, `@Async`, `CompletableFuture`, or reactive pipelines. Use a `TaskDecorator` or the framework/observability SDK's context propagation mechanism. Propagate only allowlisted fields like request ID and trace context; do not copy entire security principals or credentials into MDC.

Example simple `TaskDecorator` for MDC:

```java
public class MdcTaskDecorator implements TaskDecorator {
    @Override
    public Runnable decorate(Runnable task) {
        Map<String, String> context = MDC.getCopyOfContextMap();
        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (context == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(context);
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
```

This example targets MDC-based executors; reactive stacks should use Reactor Context or appropriate context propagation instead of relying on thread-locals. Do not propagate context to tasks outliving the request lifecycle if that ID no longer accurately represents the workflow; use a separate workflow/job ID.

## 9. Error Responses and Customer Support

Correlation IDs let users report errors without sending full request data. Error responses should return an opaque reference code and a public error code.

Example:

```json
{
  "type": "https://api.example.test/problems/internal-error",
  "title": "An error occurred while processing the request",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "requestId": "7b2a3d4e-5f60-4a71-8b92-1c3d4e5f6071"
}
```

Do not return stack traces, class names, SQL, internal hostnames, filesystem paths, access tokens, or payloads. Users can provide `requestId` to support; support uses controlled log systems to investigate. Never create a public endpoint allowing anyone to submit a request ID and read raw logs or traces.

### 9.1. Avoid Turning IDs into Data Lookup Oracles

If there is a support UI to look up by request ID, require staff authentication, tenant/customer-scoped permissions, audit the lookup, and display minimal data. Random request IDs do not replace authorization. Do not return "ID exists" or details to unauthorized callers, as that can become an oracle for others' activity.

### 9.2. Limit Information in Response Headers

Response headers should contain only the opaque request ID and published operational headers. Do not return trace baggage, service topology, internal span attributes, or IDs containing tenant/user info. Check which headers the gateway/CDN keeps and ensure headers are not duplicated or reflecting client input.

## 10. Protecting Correlation Metadata in Log and Tracing Platforms

Even when correlation IDs contain no PII, logs and traces can still hold sensitive data in other fields. Observability platforms must be protected like production data stores.

### 10.1. Access Control and Tenant Boundaries

- Restrict log/trace viewing permissions by team, service, and environment.
- Restrict export/download privileges and broad queries.
- Do not let tenants access another tenant's traces merely by knowing a correlation ID.
- Audit support queries involving sensitive data.
- Use separate environments and indices when data requirements differ.

### 10.2. Retention and Deletion

Set retention based on operational purpose and data obligations. Unnecessary traces can generally be kept shorter than audit records. Never copy production logs into dev environments or tickets without masking. When a request ID is tied to an investigation record, retention must follow approved retention and legal hold policies.

### 10.3. Sampling Is Not a Security Control

Sampling reduces stored trace volume, yet must not be used to decide whether a request is permitted. Attackers can send trace flags or generate high request volume to skew telemetry costs; collector/SDK configurations must govern sampling and enforce ingest limits.

### 10.4. Avoiding Cardinality and Enumeration

Random IDs reduce guessability, yet you should not expose an unbounded log search API by ID. Limit query rates, search windows, and permissions by service/tenant. Metric labels use finite value sets; log/trace searches require quotas and auditing.

## 11. Testing Correlation IDs and Anti-Leakage

Tests must prove IDs are generated/propagated correctly, do not reflect dangerous input, and contain no sensitive information.

### 11.1. Testing ID Generation

- Every new request gets a valid request ID.
- Two independent requests do not reuse the same ID in real tests.
- IDs match contract format/length.
- IDs contain no user ID, tenant ID, email, phone, token, or business timestamp.
- IDs are generated even when requests fail authentication or throw application exceptions.

There is no need to prove IDs "never collide" via tiny statistical tests; use a proper generator and monitor collisions if required by architecture.

### 11.2. Testing Client-Supplied Headers

Send values including:

- Missing header.
- Valid UUID.
- Overly long string.
- CR/LF, tabs, and control characters.
- Multiple headers with the same name or comma-separated values.
- Strings containing emails, phone numbers, tokens, or SQL.
- IDs colliding with another request.

Verify the server generates a fresh canonical request ID, external references are stored separately or ignored per policy, and logs suffer no injected lines. Do not reflect raw strings into responses.

### 11.3. Testing Propagation

- Gateway overwrites client-sent headers.
- Downstream services receive the same canonical request ID across verified trust boundaries.
- Message consumers receive validated correlation metadata.
- Retries retain the original workflow/correlation reference per semantics while carrying an attempt ID if needed.
- Async executors do not drop context or leak IDs to subsequent tasks.
- Redirects/outbound calls do not send internal metadata to untrusted hosts.

### 11.4. Testing Logs and Traces

- Structured logs have a dedicated `request_id` field.
- Authorization, Cookie, OTP, signed URLs, and sensitive payloads are redacted.
- No correlation ID appears as an unbounded metric label.
- Trace baggage contains only allowlisted keys/values.
- Log/trace queries require authorization and are audited.
- Error responses contain no stack traces or internal details.

### 11.5. Recommended Testing Matrix

| Test case | Expected result |
|---|---|
| Normal request | Opaque ID generated and returned per contract |
| Unauthenticated request | Still has an ID for investigation; request denied per auth policy |
| Client sends forged ID | Canonical ID is not overwritten by client |
| Client sends CRLF | Input rejected/ignored; logs not forged |
| Request with PII in body | ID is not derived from body or principal |
| Downstream call | ID propagated in a controlled manner |
| Async worker | Context propagated properly and MDC cleaned up |
| DLQ/redrive | Metadata has source ID and redrive reference; contains no secrets |
| Metrics | No unique ID used as label |
| Support lookup | Principal lacking permissions cannot read logs by knowing ID |

## 12. Monitoring and Operations

Correlation IDs aid investigation but must not become high-cardinality metrics. Track metadata quality and propagation errors using aggregate metrics:

- Rate of requests missing request IDs before and after the trust boundary.
- Rate of malformed or oversized external IDs.
- Count of requests generating new IDs due to invalid upstream headers.
- Rate of logs/traces missing correlation context in services requiring it.
- Context propagation failures in async workers.
- Count of baggage entries stripped by policy.
- Count of support lookups by request ID and executing actor.

Do not create metric labels from the ID itself. Use bounded dimensions like service, route template, error code, environment, and outcome.

### 12.1. When a Correlation ID Cannot Be Found in Logs

Do not immediately conclude the request never reached the system. The ID may have been replaced at the gateway, dropped by log sampling, expired by retention, lost in async context, logged to a different index, or split across traces. Inspect each boundary and metadata mapping. If an external client request ID exists, search via its dedicated access-controlled field rather than altering the canonical ID to match the client.

### 12.2. When an ID Is Found to Contain Sensitive Data

1. Stop issuing IDs in that format and switch to a new opaque ID.
2. Identify all systems that received the ID: gateway logs, applications, traces, brokers, dashboards, tickets, and exports.
3. Assess the type of exposed data and who could access it.
4. Redact or delete per retention/incident policy; preserve necessary evidence under control.
5. If the ID contained credentials, revoke/rotate those credentials; removing the ID from logs does not invalidate credentials.
6. Add tests preventing IDs from being constructed from PII/secrets and verify propagation.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using email/user ID as correlation ID | Exposes identity via logs, traces, and responses | Random, opaque IDs |
| Concatenating tenant/order ID into ID | Reveals structure and links data | Store business IDs in separate access-controlled fields |
| Using token/session as ID | Credentials replicated across systems | Never put secrets in telemetry; rotate if exposed |
| Hashing PII as ID | Vulnerable to dictionary guessing and long-term linkage | Random ID with no semantics |
| Trusting client `X-Request-ID` | Spoofing, log confusion, and injection | Gateway overwrites; server validates and generates own ID |
| Unbounded length/characters | Log/header abuse and cardinality issues | Bounded length, allowlist, and control-character rejection |
| Using correlation ID as authorization key | Knowing ID can lead to unauthorized access | Independent principal and policy checks |
| Forwarding all headers to external services | Leaks metadata or credentials | Header propagation allowlist |
| Stuffing PII into baggage | Data spreads across trace collectors and vendors | Baggage allowlist, size limit, and redaction |
| Not cleaning up MDC | Old request ID leaks to new requests | `try/finally`, context restoration, and async decorators |
| Using ID as metric label | High cardinality, rising monitoring costs | Finite metric dimensions |
| Public endpoint looking up logs by ID | ID becomes a data query oracle | Authentication, authorization, and audited lookups |

## 14. Pre-Release Review Checklist

- [ ] Correlation IDs have a clear purpose and scope; request, trace, message, and workflow IDs are distinct.
- [ ] IDs are opaque, random, and contain no PII, tenant/resource IDs, or secrets.
- [ ] Hashes/encryption of PII are not used as correlation IDs.
- [ ] Canonical IDs are generated at the trust boundary or from verified upstreams.
- [ ] Client-supplied references are separated, validated, and never used as identity.
- [ ] Format/length are bounded; CR/LF and control characters are rejected or stripped.
- [ ] Gateway overwrites canonical headers from the Internet; direct-entry services enforce equivalent policy.
- [ ] Correlation IDs are not used as credentials, authorization keys, or idempotency keys.
- [ ] `traceparent`, `tracestate`, and baggage are handled via tracing SDKs and dedicated policies.
- [ ] Baggage contains only allowlisted fields, no PII/secrets, and has size limits.
- [ ] Downstream/async propagation passes only necessary metadata.
- [ ] Logs use structured fields; untrusted input cannot inject lines.
- [ ] MDC is cleaned/restored; async and reactive context propagation are tested.
- [ ] Logs, traces, and DLQs are protected by access control, encryption, retention, and auditing.
- [ ] Correlation IDs are not used as unbounded-cardinality metric labels.
- [ ] Error responses return only opaque request IDs and public error codes.
- [ ] Support lookups require authentication, authorization, and auditing.
- [ ] Tests cover spoofing, CRLF, PII, propagation, async cleanup, and redaction.

## Conclusion

Correlation IDs connect technical trails without needing to put identities or business data into logs. Generate opaque IDs, constrain formats, control headers at trust boundaries, and keep request IDs distinct from trace IDs, message IDs, and workflow IDs. Propagate metadata by allowlist, clean up MDC properly, protect logs/traces like production data, and never use correlation IDs as proof of authentication or authorization. That way, operations teams can still investigate incidents without replicating PII or credentials across the entire observability stack.
