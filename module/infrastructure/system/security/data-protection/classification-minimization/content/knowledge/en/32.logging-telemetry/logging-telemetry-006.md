# Trace context: Correlating telemetry across services without propagating sensitive data

> **Chapter:** Logging and telemetry  
> **Topic:** Trace context  
> **Module context:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Designing data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing scopes. Learners apply masking, collection restriction, retention, data deletion, and protection of logs, copies, and test data throughout the entire lifecycle.

## Learning objectives

After this lesson, learners will be able to:

1. Explain **trace, span, span context, trace ID, span ID, parent–child relationship, sampling flag, trace state, and baggage**; distinguish technical correlation data from business data.
2. Understand **W3C Trace Context** principles and propagation across HTTP, RPC, message brokers, and async workers; never treat trace headers as authentication or authorization grounds.
3. Design a **minimal trace context** supporting failure investigations without copying raw PII, secrets, access tokens, request/response bodies, or documents into telemetry.
4. Classify and constrain **trace headers, resource attributes, span attributes, events, links, baggage, log correlation IDs, exemplars, service graphs, and dashboard metadata**.
5. Identify risks of **header spoofing, trace-id collision/injection, baggage propagation, cross-tenant correlation, high-cardinality attributes, exporter/provider leakage**, and trust boundary errors.
6. Integrate context safely for **Spring Boot/Java, OpenTelemetry API, MDC, thread pools, Reactor, and messaging** following the principle of preserving correlation without preserving secrets.
7. Design **allowlists, privacy-safe attribute projections, truncation, validation, fail-safe handling, exporter/collector controls, sampling, and retention** with verifiable policies.
8. Distinguish **propagated context**, **recorded span**, **exported span**, **ingested log**, and **data actually deleted from all copies**.
9. Write **policy-as-code, sample event structures, test matrices, monitoring metrics, and case studies** in multi-service delivery systems.

## 1. What is trace context?

**Trace context** is the set of technical information enabling multiple components of a distributed system to know **which trace** a unit of work belongs to, how the current span relates to the preceding span, and certain context-propagation metadata. It enables observing request flows **without embedding full business data into logs**.

For example, a customer requests delivery status:

~~~text
Mobile App
  -> API Gateway
  -> Order Service
  -> Delivery Service
  -> Notification Service
  -> Message Broker
  -> Async Delivery Worker
~~~

When services correlate via traces, operations can see where requests slow down, which step fails, where retries occur, and the processing outcome.

However, **a trace ID is only a telemetry correlation key**. It must never substitute for **an authenticated user, authorized `tenantRef`, permission, case assignment, business purpose, or audit identity**. Trace context crosses network boundaries and can carry externally supplied inputs.

### 1.1. Right and wrong data granularity

**Enough to debug:** `operation=GetDeliveryStatus`, `route=/api/orders/{orderRef}/status`, `http.response.status_code=200`, `latency=45ms`, `peer.service=delivery-service`, random `traceId`.

**Should not appear:** customer name, phone number, shipping address, Bearer tokens, full URLs with raw queries, request bodies containing profiles, SMS payloads, document contents, AI prompts, or SQL parameters.

The goal is **preserving execution context**, not turning telemetry into a **second copy of the customer database**.

## 2. Traces, spans, and parent–child relationships

| Concept | Meaning | What not to infer |
| --- | --- | --- |
| **Trace** | Represents a linked distributed workflow | One trace does not necessarily equal one user |
| **Span** | Unit of work with duration, attributes, events, status | Spans do not carry access permissions |
| **Trace ID** | Trace identifier, typically 16 bytes in W3C context | Not a user ID, session token, or secret |
| **Span ID** | Identifier of one span, typically 8 bytes in W3C context | Not a business transaction ID |
| **Parent span ID** | Links a span to a parent span when parent–child applies | Not proof of a trusted source |
| **Span context** | Trace ID, span ID, trace flags, and related trace state | Not inherently safe when arriving from the internet |
| **Span attributes** | Attached metadata such as operation, status, service | Do not attach raw PII just because slots exist |
| **Span events** | Timestamped markers inside a span, sometimes with attributes | Not a place to dump exception bodies |
| **Span links** | Links to other span contexts, useful for async/batch | Not an authorization relationship |
| **Resource attributes** | Process/service/instance metadata | Can expose hostnames, regions, accounts, or tenants |
| **Baggage** | Key/value pairs propagated downstream with context | Not a store for user profiles or secrets |

### 2.1. A trace can contain many spans

~~~mermaid
flowchart LR
    A["API Gateway span"] --> B["Order Service span"]
    B --> C["Delivery Service span"]
    B --> D["Notification publish span"]
    D --> E["Queue consume span"]
    E --> F["Worker delivery span"]
~~~

Spans can overlap, branch, or connect via **links** instead of a simple parent–child tree. For batch consumers, there is not necessarily a single parent matching every input message.

### 2.2. Trace context vs. business correlation

A **business order reference** may need to persist for days; a trace for one API call exists only around execution and a telemetry retention window. Do not embed raw business identifiers into trace IDs or reuse the same fixed `traceId` across all activities of a customer.

When operational correlation to a specific case is needed, use a **safe internal correlation reference** with restricted permissions or **two-way lookup via an ACL-protected store**, instead of attaching customer identifiers directly onto every span and log.

## 3. W3C Trace Context: `traceparent`

In HTTP, the W3C standard uses the **`traceparent`** header to carry minimal correlation metadata.

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Typical components:

| Component | Example | Meaning |
| --- | --- | --- |
| version | 00 | Format version |
| trace-id | 4bf92f3577b34da6a3ce929d0e0e4736 | 16-byte ID encoded as 32 hex chars |
| parent-id | 00f067aa0ba902b7 | 8-byte ID encoded as 16 hex chars |
| trace-flags | 01 | Trace flags, including the sampled bit |

These example values are **illustrative technical data**, not real IDs. Accepted formats/values and handling of different versions must follow the **deployed propagator and specification version**, rather than untested custom regex parsing. Do not generate all-zero IDs when a valid context is required.

### 3.1. Headers can be sent by clients

A request from the public internet can send an arbitrary **`traceparent`**. It aids *distributed correlation* but does not authenticate the caller. **Never use trace IDs to determine sessions, tenants, billing scopes, record viewing rights, or rate-limit identities.**

### 3.2. The sampled bit is not a security policy

The sampled flag conveys a sampling hint/decision per tool semantics. It does not certify that data is safe to record or export. An external caller can set the sampled flag; the backend must still enforce its own collection and metadata-minimization policies.

### 3.3. Missing or invalid headers

If the header is absent, malformed, or rejected by trust policy, the service can **start a fresh context** appropriately. Never allow parsing errors to cause unbounded allocations, never log raw unsanitized headers for debugging, and never insert arbitrary `traceId` strings straight into indexes/dashboards.

## 4. `tracestate`: Tracing-system-specific metadata

**`tracestate`** accompanies trace context so tracing systems or vendors can pass state within spec limits. It is not a storage channel for personal records or tokens.

~~~http
tracestate: vendora=opaque-value,vendorb=opaque-value
~~~

### 4.1. Questions when evaluating `tracestate`

- Which components are allowed to add or modify entries?
- Do values contain **`customerRef`, account numbers, internal hostnames, deployment secrets, or sensitive sampling rules**?
- Should `tracestate` cross to **third-party domains**, or stay intra-service?
- Can proxies, gateways, SaaS platforms, and collectors **log the raw header** in access logs?
- Are size, entry count, and character limits enforced by the propagator?
- When the source is untrusted, what should be **dropped/replaced or selectively kept**?

Never use `tracestate` as a business data channel since it lacks proper ownership, retention, and authorization contracts.

### 4.2. Do not mistake `tracestate` for encrypted security

An “opaque” value does not mean an encrypted secret. Receiving systems and intermediaries can read headers. The baseline rule is **never place confidential data into `tracestate`** upfront.

## 5. Baggage: Benefits and risks of label propagation

**Baggage** is key/value metadata propagated across processes alongside context, suited for small pieces of information genuinely needed downstream. Because of its broad propagation, baggage is a major privacy risk.

Example **to avoid**:

~~~http
baggage: customerEmail=real.person@example.com,phone=+84123456789
~~~

Even if only one service needs the phone number, baggage can surface across **multiple HTTP requests, spans, logs, outbound clients, or provider instrumentation**.

Safer example when justified by policy:

~~~http
baggage: workload-class=interactive,traffic-zone=internal
~~~

Verify these keys do not create side channels or expose domains/tenants in your specific context. **There is no universally “100% safe” key list for every organization.**

### 5.1. Baggage does not automatically become span attributes

Not every SDK/exporter copies all baggage into span attributes by default. However, instrumentation, libraries, or an application-configured **baggage span processor** can do so. Therefore inspect **both propagation paths and collection/export paths**. Never assume baggage is risk-free just because it isn't exported yet: it still travels on the wire.

### 5.2. Baggage allowlist contract

Baggage should contain only **platform-approved keys**, bounded values, verified trusted sources, zero PII/secrets, and a clear downstream rationale. If a service does not need baggage, omit the Baggage propagator or **strip the header** at boundary crossings by design.

### 5.3. Never propagate tenant identity via baggage for authorization

Suppose a client sends `baggage: tenant-id=tenant-A`. That header is client-controlled; an API must never treat it as the **effective tenant**. Tenant must come from the **authenticated principal, resource ownership, and authorization service**. If tenant attribution is needed in telemetry, use server-verified metadata and explicitly decide whether export is allowed.

## 6. OpenTelemetry context: Carriers, propagators, and scopes

In OpenTelemetry, **Context** carries the active span and baggage per the API. **Propagators** extract context from a **carrier** (such as HTTP headers or message metadata) and inject it downstream.

~~~mermaid
flowchart TD
    A[Inbound headers / message metadata] --> B[Propagator extracts context]
    B --> C[Current execution context]
    C --> D[Span created with parent or link]
    C --> E[Instrumented outbound call]
    E --> F[Propagator injects approved headers]
    D --> G[Span processor / exporter]
    G --> H[Collector / trace backend]
    I[Security policy and trust boundary] --> B
    I --> E
    I --> G
~~~

Paths **B->C->E** represent propagation; **D->G->H** represent collection/export. A system may propagate trace context yet **not record/export every span** due to sampling; conversely, spans/logs can still collect data even if a downstream service ignores propagation.

### 6.1. Trace continuity differs from auto-attaching PII

You do not need to send **emails, phone numbers, or order details** for downstream services to know which trace a request belongs to. Trace/span IDs suffice for technical linking. When business correlation is needed, keep a **safe mapping inside an authorized system** rather than copying full business payloads onto every span.

### 6.2. Propagator configuration needs an owner

A service may enable **W3C Trace Context, Baggage, or other formats**. Inventory active propagators, usage locations, and vendor rules. Do not enable multiple propagation formats indiscriminately without reviewing header/log leakage.

## 7. Trace context is neither identity nor authorization

Serious misconceptions:

| Misconception | Why it is wrong | Proper approach |
| --- | --- | --- |
| “Same trace ID means same user.” | One trace crosses multiple actors/services; ID may be untrusted | Authenticate principals and authorize independently |
| “Valid `traceparent` means trusted request.” | Headers are not authentication | Verify identity/tokens and resource permissions |
| “Baggage tenant is a verified tenant.” | Clients can send arbitrary values | Derive tenant from server auth/ownership |
| “Span attributes are complete audit evidence.” | Sampling drops spans; attributes may be wrong/missing | Separate audit records per policy |
| “Trace ID proves who accessed raw data.” | Lacks authoritative actor/action/purpose | Audit events with identity, scope, and outcome |
| “Random trace IDs are non-sensitive.” | Can link multiple actions and dashboards | Govern access/retention/correlation |
| “Trace flags authorize export.” | Sampling flags are not policy | Separate data collection/export policies |

### 7.1. Audit trails and distributed tracing complement each other

**Traces** debug performance/error paths and may be sampled. **Security/privacy audits** must meet distinct evidentiary requirements: actor, action, resource, purpose, authorization decision/outcome, timestamp, and integrity controls per policy. Never rely on sampled traces as a complete audit ledger.

### 7.2. Trace IDs can also be linkable data

A trace ID does not directly name a customer, yet **if it can be looked up from logs alongside an account, support ticket, or request IP**, it becomes metadata linkable to an individual. Control **trace viewing permissions, dashboard sharing, retention, and cross-tenant access**; never publish IDs alongside raw snippets.

## 8. Inventorying where trace context appears

A classification/minimization program must know everywhere context reaches:

| Location | Typical data | Risk |
| --- | --- | --- |
| Incoming HTTP headers | `traceparent`/`tracestate`/baggage | Untrusted input, raw header logging |
| Reverse proxy/API gateway | Header copies, access logs | Broad log access, public trace links |
| Java thread context | Current span, MDC | Leaks on thread reuse |
| Reactor async context | Context attached to reactive chains | Lost scope or misassigned request |
| gRPC metadata | Propagated trace context | Metadata copied to logging interceptors |
| Kafka/RabbitMQ headers | Trace fields per message | Retention/replay and downstream recipients |
| Span attributes/events | Routes, statuses, exception metadata | PII/secrets from instrumentation |
| Application structured logs | `trace_id`, `span_id`, operation | User/customer correlation and log bodies |
| Metric exemplars | Trace ID attached to samples | Cross-domain trace links |
| Collector buffers | Spans before sampling/filtering | Temporary raw copies in queues/disk |
| Trace backend storage | Indexed spans and fields | Searchable data, retention |
| Support links/chat tickets | Deep links to traces | Shared outside authorized scope |
| APM/RUM SDKs | Browser routes, URLs, session metadata | Client-side PII and consent |
| Third-party observability | Exported trace payloads | Vendor purpose, region, retention |
| CI/test fixtures | Synthetic trace/log examples | Risk of accidentally using raw prod |
| Telemetry backups/snapshots | Old traces, indexes, attachments | Resurfacing old data |

### 8.1. Do not scan only application logs

An auto-generated HTTP client span can capture **URL, method, route, server address** and export them to a provider even when the logger omits bodies. Instrumentation, agent configs, collector transforms, and backend indexing all require review.

## 9. Data classification of trace fields

Classify trace data by **content and linkability**, not by calling it “observability”.

| Field/group | Typical risk | Suggested policy |
| --- | --- | --- |
| Random trace ID/span ID | Links events; not business identity | Keep when needed; proper ACL/retention |
| Operation/route template | Low sensitivity if lacking specific resources | Use templates, never raw paths |
| HTTP method/status | Usually helpful for debugging | Allow per service contract |
| Request URL query | May hold tokens, emails, `orderRef` | Do not capture raw; normalize routes |
| User/tenant IDs | Linkable identity, business scope | Avoid raw; use separate lookup if needed |
| IP/client geo | Personal linkable data | Reduce precision or drop per purpose |
| Authorization/Cookie | Credentials or sessions | Deny across all telemetry paths |
| Baggage/tracestate | Externally controllable | Allowlist/drop at boundaries |
| SQL statements/parameters | Raw PII, credentials, secrets | Do not capture binds/raw queries |
| Exceptions/stack traces | Messages holding internal data or raw values | Sanitized error types/codes |
| HTTP bodies/responses | Profiles, addresses, documents, tokens | Do not capture by default |
| Messaging payloads | Before/after values, free text | Do not log/enrich spans from payloads |
| Resource attributes | Host, cloud account, region, deployment | ACL and field allowlist |
| AI prompts/completions | PII, trade secrets, content | Do not capture raw by default |
| Third-party URLs | Bearer signed links | Keep domain/route class if needed, drop tokens |

### 9.1. An attribute's sensitivity varies by context

For instance, `/orders/{orderRef}` is a template, while `/orders/ABC123` can reveal a specific reference or tenant. `error.code=ORDER_NOT_FOUND` is far less sensitive than `error.message="Customer X phone Y..."`. Evaluate actual values and recipients, not attribute names alone.

### 9.2. Unknown fields require review

New instrumentation can introduce attributes outside your taxonomy. For sensitive telemetry egress, configure **allowlists or field-restricting processors** alongside inventory/schema reviews; never assume any custom-prefixed attribute is safe to ship.

## 10. Trust boundaries: External clients, internal services, and vendors

A trace crosses multiple boundaries:

~~~mermaid
flowchart LR
    A[Public client] --> B[API Gateway / trust boundary]
    B --> C[Internal Order Service]
    C --> D[Internal Delivery Service]
    C --> E[Partner API / external boundary]
    C --> F[Telemetry collector]
    F --> G[Observability provider]
    H[Classification and egress policy] --> B
    H --> E
    H --> F
~~~

**Propagation policies must be enforced at boundaries**, not just inside individual applications.

### 10.1. From the public internet into the system

An inbound `traceparent` is an **untrusted correlation hint**. Depending on operational needs, the gateway can:

- Accept a **validated** remote trace context without elevating any privileges.
- Start a new trace context and record a **conditional link** to the incoming context when diagnostics need it, instead of preserving a shared trace across tenants.
- Drop non-allowlisted **baggage/`tracestate`**.
- Defend against oversized headers, excessive entries, malformed values, and amplification.
- Attach server-authenticated metadata **within protected boundaries**, never echoing raw business identities back to clients.

No single rule (“always drop internet `traceparent`” or “always accept”) fits every architecture. **The threat model and distributed tracing needs** dictate handling.

### 10.2. From internal services to partners

When calling external APIs, trace headers can reveal **parts of service topology, vendor states, or correlation IDs**. Pick an **outbound propagation policy** per recipient: omit baggage/`tracestate`, or send `traceparent` only to contracted tracing partners. **Never leak internal security contexts** to recipients outside purpose.

### 10.3. From collectors to SaaS

Collector exports include not only trace IDs, but also attributes, events, errors, and resource metadata. Require **recipient/purpose/region approvals**, transport security, retention, RBAC, deletion workflows, and exporter policy checks. **TLS protects transit only; it does not authorize sharing content.**

## 11. Header spoofing, amplification, and correlation misuse

An attacker can forge fixed trace IDs, sampled flags, or huge baggage to inflate storage, mislink requests, or plant misleading log fragments.

### 11.1. Risks to test

- **Trace ID injection:** external caller picks an ID colliding with another trace to pollute correlation.
- **Baggage pollution:** arbitrary keys/values slip past the gateway and spread across services.
- **High-cardinality abuse:** trace attributes or baggage generate millions of series if promoted to metric labels.
- **Oversized headers:** exceed budgets, break proxies/collectors, or drive up costs.
- **Log injection:** newlines/control characters in baggage printed raw by loggers.
- **Cross-tenant inference:** linking trace IDs from one tenant's dashboard to another.
- **Sampling manipulation:** external headers forcing `sampled`, inflating telemetry volume.
- **Information disclosure:** trace URLs or `tracestate` leaking vendor/internal values.

### 11.2. Controls

Validate headers in propagators, cap sizes/entries, allowlist baggage, avoid logging raw headers, enforce authorization on trace search UIs, and set rate/cost budgets. Across boundaries, use **new traces or sanitized propagation** per policy. Never let trace data influence access decisions or execute directly as code/queries.

## 12. What should a minimal trace context carry?

A pragmatic contract:

| Information | Send on the wire? | Record in telemetry? |
| --- | --- | --- |
| Validated `traceparent` | Yes, along permitted tracing paths | Trace/span IDs for correlation |
| `tracestate` | Only when vendor/partner contract needs it | Do not export raw without justification |
| `baggage` | Very few keys for technical tasks | Do not auto-copy everything onto spans |
| User ID, email, phone | Never as trace context | Avoid raw; separate audit system when needed |
| Access tokens/Cookies/API keys | No | No |
| Authenticated tenant scope | Never sourced from trace headers | Server-derived metadata only with purpose/ACL |
| Business case/`orderRef` | Not by default | Safe lookup or masked ref when needed |
| Purpose/consent/permission | Never trust values in baggage | Independent audit/authorization records |
| Route template, status, latency | Not needed inside trace headers | Yes, per attribute allowlist |
| Full SQL or HTTP bodies | No | Not by default |

### 12.1. “Fewer keys” matters more than “encrypted keys”

When a service must pass data to operate, put it in a **governed API payload** under recipient-specific contracts and auth—not stuffed into baggage to bypass schema reviews. Even encrypted values in baggage face lifecycle/key/recipient issues and can be logged.

## 13. HTTP servers: Extract, validate, and start spans

An inbound HTTP flow can follow:

1. Gateway receives request and **enforces authentication/rate policies** independently.
2. Propagator parses permitted trace headers; untrusted/invalid contexts follow policy.
3. Application starts a server span using the **route template** and status code as attributes.
4. Security/IAM verifies tenant/resource/actor **without relying on trace context**.
5. Downstream calls receive selected injected headers without copying arbitrary baggage.
6. Logs include `trace_id`/`span_id` for correlation, omitting credentials/bodies.
7. Spans and logs export through collectors enforcing **field filters, access, and retention**.

### 13.1. Example of a safer request

~~~http
GET /api/orders/ORDER-DEMO-041/status HTTP/1.1
Host: api.example.test
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
Accept: application/json
~~~

In telemetry, set **`http.route=/api/orders/{orderRef}/status`**, rather than embedding **`ORDER-DEMO-041`** in span names or URL attributes. Authentication/session headers are omitted here and must never be dumped.

### 13.2. Do not echo internal headers back arbitrarily

Servers may return trace IDs to clients for contracted support purposes, yet must never echo **`tracestate`/baggage** holding internal metadata. A public trace identifier acts solely as a **support reference**, not a credential granting trace-viewing access.

## 14. HTTP clients: Controlled context injection

Outbound HTTP interceptors can inject trace context without copying business identifiers. Enforce destination policies:

| Destination | Recommendation |
| --- | --- |
| Approved internal service in same boundary | Propagate `traceparent` and approved `tracestate` |
| Partner with tracing contract | Minimal headers and scoped recipient |
| Public webhook without tracing | Start fresh trace/drop baggage |
| OAuth/token endpoints | Omit unnecessary headers; never log request/response secrets |
| External AI/OCR services | Never send raw prompts via attrs/baggage; approved propagation only |
| Untrusted redirect destination | Re-evaluate propagation; do not carry internal baggage across redirects |

### 14.1. Redirects and retries

HTTP clients may **follow redirects** to new hosts or retry requests elsewhere. Instrumentation must re-evaluate **new hosts, auth headers, and baggage**—never blindly copying all headers onto redirects. Retries create multiple spans for one business operation; avoid attaching raw idempotency keys if secret or linkable.

### 14.2. Never encode data into trace IDs

Generate trace IDs via the tracing SDK and spec to avoid collisions. Never hex-encode order IDs or customer IDs into trace IDs—that leaks business identities and makes trace IDs predictable.

## 15. Java/Spring Boot and OpenTelemetry: Safe instrumentation

A Spring Boot app can use **OpenTelemetry instrumentation/agents or compatible starters** to propagate context and create spans. Exact APIs and versions depend on your stack; the snippet below **illustrates principles**, not a complete dependency setup.

### 15.1. Manual spans avoiding raw attributes

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public final class DeliveryStatusLookup {
    private final Tracer tracer;

    public DeliveryStatusLookup(Tracer tracer) {
        this.tracer = tracer;
    }

    public void lookup(String orderRef) {
        Span span = tracer.spanBuilder("delivery.status.lookup")
                .startSpan();
        try (Scope ignored = span.makeCurrent()) {
            // Record only policy-approved attributes, never raw orderRef.
            span.setAttribute("operation.kind", "status_lookup");
            span.setAttribute("data.access_mode", "status_only");
            performAuthorizedLookup(orderRef);
            span.setAttribute("operation.outcome", "success");
        } catch (RuntimeException e) {
            span.setAttribute("operation.outcome", "error");
            // Never attach e.getMessage() if it could contain PII/secrets.
            throw e;
        } finally {
            span.end();
        }
    }

    private void performAuthorizedLookup(String orderRef) {
        // Hypothetical domain service: enforces auth and business lookup.
    }
}
~~~

If recording exceptions via the SDK, inspect whether **`e.getMessage()`, stack traces, causes, and exception attributes** contain sensitive data. Never call `recordException(e)` blindly on unvetted inputs; use **sanitized error categories/codes** per policy.

### 15.2. Auto-instrumentation still requires review

Agents create spans and attributes for HTTP/DB/messaging without application code calling `setAttribute`. Inspect **settings for capturing headers, URL queries, SQL statements, message metadata, exception events, and resource attributes**—not just manual spans.

### 15.3. Order of controls

**Minimize at instrumentation source -> sanitize pre-export -> collector defense in depth -> backend ACL/retention.** Never cite collector filtering as permission for services to buffer raw data in memory and local queues.

## 16. Extract/inject in Java: Header carriers and policy

The code below illustrates **using `TextMapPropagator`** with a carrier free of raw business data. It assumes propagators are configured appropriately in the SDK/`GlobalOpenTelemetry`.

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.util.Map;

public final class TraceHeaderPropagation {
    private static final TextMapGetter<Map<String, String>> GETTER =
        new TextMapGetter<>() {
            @Override
            public Iterable<String> keys(Map<String, String> carrier) {
                return carrier.keySet();
            }

            @Override
            public String get(Map<String, String> carrier, String key) {
                return carrier.get(key);
            }
        };

    private static final TextMapSetter<Map<String, String>> SETTER =
        (carrier, key, value) -> carrier.put(key, value);

    public static Context extract(Map<String, String> inbound) {
        // Caller must validate/sanitize headers per trust policy first.
        return GlobalOpenTelemetry.getPropagators()
            .getTextMapPropagator()
            .extract(Context.current(), inbound, GETTER);
    }

    public static void inject(Context approvedContext,
                              Map<String, String> outbound) {
        // Outbound carrier goes only to policy-approved endpoints.
        GlobalOpenTelemetry.getPropagators()
            .getTextMapPropagator()
            .inject(approvedContext, outbound, SETTER);
    }
}
~~~

### 16.1. Limitations of this example

This is not production middleware: a plain `Map` **poorly represents multi-valued headers**, case-insensitive HTTP names, and provider-specific metadata. Framework adapters and pre/post-propagation policies are required; never let users mutate carriers of requests already holding `Authorization`. **For messaging, implement dedicated setters/getters** and separate event keys.

### 16.2. Separate context from request authorization

Context extraction returns a **remote span context**, not an authenticated principal. Authorization must use verified identities/sessions; trace context remains strictly for observability.

## 17. Structured logging and MDC: Link only, never copy

Logging frameworks' MDC (Mapped Diagnostic Context) holds thread/context metadata. Include **`trace_id`/`span_id`** in structured logs to correlate with spans.

~~~json
{
  "timestamp": "2026-11-30T09:00:00Z",
  "level": "INFO",
  "service": "order-service",
  "operation": "delivery.status.lookup",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "result_code": "SUCCESS",
  "duration_ms": 45
}
~~~

This is illustrative and omits raw `orderRef`, phone numbers, or `Authorization`. If mappings to business cases are needed, store them in an **authorized investigation system** rather than printing raw identifiers on every log line.

### 17.1. MDC can leak across pooled request threads

Thread pools reuse threads. If custom code mutates MDC without proper cleanup/restoration, user B's logs can carry user A's `traceId`/tenant. Prefer instrumentation/framework-managed correlation; when manual, use **`try/finally` and restore previous MDC**, rather than clearing blindly and wiping upstream caller context.

### 17.2. Log attributes also need classification

Trace IDs, span IDs, and operation codes are helpful, yet **`logger.error("Failed for " + customerEntity)`** copies raw data into logs. Never let loggers stringify domain entities, DTOs, or exceptions carrying PII.

### 17.3. Trace links in tickets

Tickets linking to a trace backend must respect **backend RBAC**; deep links are neither credentials nor authorization to share. Never paste screenshots showing raw span attributes into public channels.

## 18. Context propagation across thread pools and async tasks

During async execution, tasks run on different threads. **Current context is not automatically preserved across all executor types**, and `ThreadLocal`-backed MDC risks getting dropped or misattributed. An API request might trace cleanly while worker spans break into unlinked traces.

### 18.1. Two distinct problems

- **Lost correlation:** workers lack parent context and fail to link into the trace.
- **Cross-user context leakage:** workers inherit leftover context/MDC from prior tasks, tagging tenant B logs with tenant A traces/metadata.

The second flaw can even corrupt query scopes if developers treat MDC/baggage as authoritative; sound designs **never use MDC for tenant authorization**.

### 18.2. Safe scoping with Java Executors

Concept of **capturing and restoring OpenTelemetry Context**:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.Executor;

public final class ContextAwareTasks {
    public static void executeWithCurrentTrace(
            Executor executor, Runnable task) {
        // Capture on the submitting thread.
        Context parent = Context.current();
        executor.execute(() -> {
            // Scope automatically restores prior context afterward.
            try (Scope ignored = parent.makeCurrent()) {
                task.run();
            }
        });
    }
}
~~~

This illustrates OpenTelemetry **`Context`**, not MDC across every logging framework or full request lifecycles. With Java virtual threads, `CompletableFuture`, scheduled jobs, custom thread pools, or third-party executors, test on your exact instrumentation and version.

### 18.3. Do not capture raw request entities

Pass **technical context references** rather than capturing entire HTTP requests, authentication tokens, or `CustomerEntity` inside tasks just to preserve tracing. Business payloads belong in interfaces with dedicated permissions and lifetimes.

### 18.4. Span end and scope

Avoid leaving span contexts active after tasks finish, or ending spans prematurely before async work completes. A span can parent a task, yet **trace continuity does not equal a shared database transaction**.

## 19. Reactor, WebFlux, and reactive contexts

Spring WebFlux/Reactor uses a different execution model from thread-per-request. Threads multiplex many streams; custom **`ThreadLocal`/MDC** will not track subscribers reliably.

### 19.1. Approach

- Prefer **automatic instrumentation/context propagation** compatible with your Spring/Reactor/OpenTelemetry versions.
- When using Reactor Context manually, keep it from turning into a user profile bag.
- Never store **`Authorization` headers or raw tenant/customer identifiers** in context merely for easy downstream access.
- Always verify backend authorization from trusted sources, never trusting baggage/MDC.
- Test across **`subscribeOn`/`publishOn`, `retryWhen`, `flatMap`, `parallel`, timeouts, and cancellations**.
- Guarantee cleanup when reactive chains terminate or error so MDC never bleeds across subscribers.
- When bridging Reactor Context to `ThreadLocal`, audit scopes and clear/restore at exact boundaries.

### 19.2. Conceptual flow

~~~text
Incoming HTTP request
  -> Extract trace context
  -> Authenticate principal independently
  -> Reactive pipeline stores approved tracing context
  -> Child spans for service and DB operations
  -> Outbound injects approved trace headers
  -> Subscriber completes/cancels
  -> Context scope cleaned/restored
~~~

Never illustrate this with **`MDC.put("customerEmail", ...)`** in a reactive pipeline—that anti-pattern violates both privacy and thread isolation.

### 19.3. Testing reactive cross-request isolation

Run two concurrent requests for synthetic tenants A and B across shared schedulers, verifying logs/spans never mix **`trace_id`, safe tenant classifications, or business operations**. Never rely solely on sequential single-request tests.

## 20. Message brokers: Kafka, RabbitMQ, queues, and scheduled jobs

Context propagates via message headers. **Message producers** create a publish span, while **consumers** create receive/process spans; parent vs. link wiring depends on instrumentation and topology.

~~~mermaid
flowchart LR
    A[HTTP receive span] --> B[Producer send span]
    B --> C[(Broker message + metadata)]
    C --> D[Consumer process span]
    C --> E[Retry/DLQ workflow]
    D --> F[Notification API]
    E --> G[Replay worker]
~~~

### 20.1. Message headers are data, not permissions

Messages arriving from outside broker boundaries may carry **`traceparent`, baggage, or arbitrary headers**. Consumers must validate schemas/trust and never accept a **`tenant-id`** in baggage as query authority. Tenant comes from **authenticated producers/authorized event contexts and domain mappings**.

### 20.2. Producers and consumers operate at different times

Messages may be consumed hours later after users log out, tokens expire, or purposes change. **Trace context** may usefully stay linked, yet **authorization and retention must be re-evaluated** by workflow rather than extending caller authority from publish time.

### 20.3. Fan-in, fan-out, and span links

A batch consumer processing 100 messages with distinct trace IDs has no meaningful **single parent**. **Span links** typically represent multi-context relationships better than forcing everything into one trace tree. Never merge unrelated tenants into one broadly searchable trace just for dashboard convenience.

### 20.4. DLQs and replays retaining trace context

Broker replays can re-emit stale baggage or vendor-specific `tracestate`. Before reprocessing, validate **current schemas, deletion/retention decisions, and current permissions**. Never put raw Kafka payloads into trace events to debug retries.

## 21. Span attributes, events, and semantic conventions: Purpose-based allowlists

Instrumentation commonly follows **OpenTelemetry semantic conventions** or custom names. Attribute sets/versions evolve across SDKs/semconv; verify your deployed version instead of hardcoding permanent assumptions.

### 21.1. Field tiering example

| Group | May keep | Block or review |
| --- | --- | --- |
| HTTP | method, route template, status | full URL, raw query, headers/body |
| RPC | normalized method/service name | raw request protobuf, identity payloads |
| Messaging | system, operation, generic topic class | raw message body/user-linked keys |
| DB | operation type, DB system, sanitized collection | SQL bind values, full statements with literals |
| Error | sanitized error class/code | input-derived messages/raw exceptions |
| Service resource | service name, environment class | secrets, sensitive exact host paths |
| Business context | `data.classification`, `access.mode` (taxonomy) | raw phone/email/`orderRef`/`subjectRef` |
| AI/OCR | operation type, policy model class, latency | prompts/completions/document contents |
| Security decision | policy ID/version, approved allow/deny code | raw actor/subject/token, credentials |

### 21.2. Naming spans

A span named **`GET /users/real.email@example.com`** can be indexed and displayed on service maps. Use **`GET /users/{userRef}`**, **`db.query`**, **`notification.send`**, **`delivery.status.lookup`**. Never let user-controlled strings form span names.

### 21.3. Attribute truncation is not redaction

Capping length/cardinality controls cost and blast radius, yet truncated strings can still expose leading phone digits or tokens. **Omit/sanitize semantic fields first**, then apply length limits and sampling.

### 21.4. Span events

Events usefully mark retries, timeouts, or state transitions. Use **`reason_code=RECIPIENT_UNAUTHORIZED`**, not **`recipientAddress`, full payloads, or matched scanner excerpts**. When evidence is required, attach an **`evidenceRef`** pointing to a separate protected store.

## 22. URLs, SQL, HTTP headers, and exceptions: Common leak sources

| Source | Leak form | Replacement |
| --- | --- | --- |
| URL path | `/customers/actual-id/orders/real-ref` | Route template and safe operation |
| URL query | email, token, signed URL | Approved query key names only, or drop entirely |
| Authorization | Bearer, Basic credentials | Do not capture |
| Cookie | Session cookies, personalization | Do not capture |
| HTTP request body | Address, phone, documents | Operation/size class if truly needed |
| HTTP response body | Raw profiles, OCR text | Status, code, duration |
| SQL statements | Inline literals holding contacts | DB operation/collection and sanitized query shape |
| SQL parameter binds | PII, tokens, passwords | Do not collect |
| Exception messages | Entity `toString()` or raw payloads | Error type and controlled reason code |
| Exception stacks | File paths, source internals | ACL/retention and filtered attributes |
| Message keys/payloads | PII or subject IDs | Safe event type/topic/consumer state |
| AI prompts/completions | Entire profiles used in requests | Token count band, operation, error code |
| RPC metadata | Authentication/custom raw headers | Explicit allowlist |

### 22.1. Redaction at the source comes first

**Blocking capture** is generally safer than shipping raw data and redacting at collectors. Collector filtering provides a second layer, yet raw data may already have touched **process memory, SDK queues, agent debug logs, network buffers, sidecars, and crash dumps**.

### 22.2. When SQL instrumentation captures statements

Some tools strip SQL parameters yet still capture **literal values** when apps concatenate strings. Best practice is **parameterizing queries in business code** and configuring instrumentation by policy. Never claim query shapes are harmless if schema/table names disclose secrets.

### 12.3 -> 22.3. HTTP client redirects

If tracing is injected into an outbound request and the HTTP client redirects to another host, re-evaluate the new destination, baggage, and `tracestate`. **Never send internal tracing metadata or auth headers to unknown hosts** just because code follows redirects automatically.

## 23. Trace–log–metric correlation and data minimization

Three telemetry types serve distinct purposes:

- **Traces:** link workflows, timing, status, spans, and links.
- **Logs:** event or failure details at minimized data levels.
- **Metrics:** counts, latencies, error rates, and bounded-value labels.

Systems correlate via **`trace_id`/`span_id`** in logs or **exemplars** from metrics. That helps SREs, yet also enables **joining data** at scale.

### 23.1. Never put user IDs in metric labels

Metric labels like `customerEmail` or `orderRef` cause **high cardinality** and leak data across dashboards. Use **service, operation, route template, status class, deployment environment, and policy-defined categories**. Performance metrics do not need user identities.

### 23.2. Exemplars link back to traces

Metric exemplars carry trace IDs to jump to corresponding traces. Enforce **RBAC across the entire drill-down path**: users viewing metric dashboards must not automatically view every span holding customer metadata. A trace link never replaces authorization.

### 23.3. Audits and sampled telemetry

A security event requiring evidence may vanish from traces due to sampling. Build a **dedicated audit pipeline with scope and integrity**; spans may record an **`auditEventRef`** per policy rather than turning debug logs into the sole legal audit source.

## 24. Sampling: Reducing trace volume without altering data sensitivity

Sampling decides which spans/traces are kept:

| Type | General mechanism | Data protection note |
| --- | --- | --- |
| Head-based | Decided early | Can drop debug data; not redaction |
| Parent-based | Follows parent context | Untrusted inbound flags lack authority |
| Probability/rate | Keeps a ratio/rate | Not guaranteed to catch all incidents |
| Tail-based | Decided after observing spans briefly | Collector already received/buffered data before dropping |
| Rules-based | Prioritizes errors/latency/operations | PII inside errors still needs sanitization |
| Remote sampling | Vendor/controller supplies policy | Check trust/config and drift |

### 24.1. Sampling is not a primary privacy control

If a span contains a raw password, dropping sampling to 1% still leaves **1% of traces containing passwords**. Strip secrets at instrumentation rather than using sampling to justify raw capture.

### 24.2. Tail samplers process data before dropping

Tail-sampling collectors typically **buffer or hold spans to decide**; data traverses process memory/queues prior to dropping. Thus source-side or pre-tail-sampler policy filtering remains essential.

### 24.3. Sampling and investigations

On systems handling Restricted data, you may lower sampling while boosting **low-content operational error counters**; security audits maintain separate coverage. Never raise global sampling and turn on body/header capture to investigate one incident.

## 25. Span links, async traces, retries, and trace boundaries

**Span links** associate a span with another context without forcing parent–child hierarchy. Useful for:

- Batch processing multiple messages.
- Fan-in/fan-out workflows.
- Retries executing under new decisions.
- Work enqueued long after the original request.
- Consumers aggregating events from multiple producers.
- Crossing trust boundaries while preserving authorized event correlation.

### 25.1. Links are technical relationships, not permissions

A worker processing a tenant B event does not gain access to tenant A data just because a span link points to trace A. **Business authorization** must still check actors/workloads, resources, and purposes.

### 25.2. Do not abuse long-lived traces

Multi-day workflows can spawn separate traces linked via controlled **`jobRef`/`evidenceRef`**. Never reuse one fixed `traceId` across a customer's entire lifetime—it creates massive correlation graphs and breaks performance/retention models.

### 25.3. Retries do not imply one successful request

A client span recording **`requested=SEND`** does not prove downstream receipt; retries or timeouts can duplicate work. Traces help observe execution, yet delivery conclusions must rest on workflow **outbox/provider/consumer evidence**, not merely an `OK` status on one span.

## 26. Collectors, exporters, processors, and data-plane boundaries

Typical telemetry deployment:

~~~mermaid
flowchart TD
    A[Applications and SDKs] --> B[Local agent / collector]
    B --> C[Filter and transform processors]
    C --> D[Sampling / batching / queue]
    D --> E[Export to approved backend]
    E --> F[Trace search / dashboards]
    E --> G[Long-term telemetry storage]
    H[Privacy allowlist and policy] --> A
    H --> C
    H --> E
    I[RBAC/retention and audit] --> F
    I --> G
~~~

### 26.1. Layered controls

1. **Source instrumentation:** never capture out-of-purpose bodies/secrets/PII.
2. **SDK/span processors:** enforce attribute limits and strip unapproved fields.
3. **Local agents/collectors:** filter/transform, protect batches/queues, use TLS/mTLS per topology.
4. **Egress/exporters:** allow only authorized recipients/regions/datasets with field allowlists.
5. **Backends:** tenant isolation, RBAC, retention, search-index controls.
6. **Incidents/disposal:** scrub existing data/copies per policy with evidence.

### 26.2. Processor ordering

If sampling, routing, or exporters run **before PII-filtering processors**, raw data leaks onward. Design around actual pipeline ordering and test end-to-end. Never assume a collector redaction rule fixes data already written to **app local logs, sidecar disk queues, or provider intakes**.

### 26.3. Collector queues and failed exports

Retries/batching may use **in-memory/disk-backed queues**, holding raw spans if already ingested. These are governed copies requiring file permissions, encryption, key access, capacity bounds, TTLs/lifecycles, backup/restore controls, and cleanup on shutdown/decommission.

### 26.4. Telemetry routes also require classification

A collector might fan out one trace to vendor A, internal storage, and security analytics. Each recipient has distinct purposes/fields/retention; **never ship one raw-attribute-rich payload to everyone just for config simplicity**.

## 27. Trace backends, third-party providers, and access control

Observability platforms include dashboards, service maps, span search, raw event search, share links, API exports, workspace replication, and integrations. **Trace data is a separate dataset**, not automatically “internal-only” because SRE owns it.

### 27.1. Evaluating providers and recipients

| Question | Meaning |
| --- | --- |
| What data is sent? | Trace IDs, attrs, events, logs, URLs, resource metadata |
| What is the purpose? | Performance, incident response, service health, or security |
| Are any fields unnecessary? | Raw user IDs, full URLs, error messages with PII |
| Where is it stored/processed? | Regions/accounts/providers/subprocessors per policy |
| Who can search? | SREs, support, developers, vendor operators |
| Are exports/shares enabled? | API key scopes, public dashboard links, integrations |
| What is retention? | Traces, logs, search indexes, snapshots, queues |
| Can data be deleted/corrected? | Mechanisms, acknowledgments, and verification |
| How do backups/restores work? | Snapshots and whether old data can resurface |
| What is the incident procedure? | Blocking egress, credential rotation, and evidence |

### 27.2. Separate dashboard permissions from raw span permissions

Viewing a latency dashboard does not require reading every trace. Create **roles/views** by need: overview metrics can be broader than raw traces; raw event/debug views require approval or time-bounded access when holding sensitive metadata.

### 27.3. Never treat trace IDs in public links as credentials

Deep links carrying trace IDs are only **locators**; backends must enforce authorization over datasets/tenants/time windows. Never build **`GET /traces/{traceId}`** endpoints returning raw spans to anyone holding the ID.

### 27.4. API keys and exporter credentials

Exporter keys are secrets that typically permit writing data to vendors. Never log keys on export failures, attach them to trace attributes, or propagate them in baggage. Use secret managers and enforce endpoint scopes/permissions/rotation.

## 28. Browser RUM, mobile telemetry, and client-side tracing

Web/mobile SDKs run on the user's side and can observe **real URLs, referrers, form data, DOM contents, console outputs, network headers, device metadata, and crash snapshots**. Some tools also record session replays or screenshots.

### 28.1. Differences from backend tracing

- Client code runs in tamperable environments; **never trust it for permissions**.
- URLs may embed **emails, case refs, reset tokens**.
- Console logs may print state, error objects, or response bodies.
- Navigation/interaction names may contain user-entered text.
- Session replays/screenshots may capture raw form fields.
- SDKs auto-instrumenting XHR/fetch can record URLs/queries and headers.
- Baggage/`tracestate` arriving from clients at APIs are **untrusted data**.

### 28.2. Privacy-by-design for RUM

1. Instrument only events and network dimensions **needed for UX performance**.
2. Use route templates and **strip query/hash fragments** per policy.
3. Never collect text from input fields, `contenteditable`, chats, or documents.
4. Disable/restrict replays/screenshots lacking purpose/authorization and verified masking.
5. Configure allowlists/denylists **before the SDK transmits data**; test SDK updates.
6. Use ephemeral purpose-scoped session identifiers and limit cross-session linking.
7. Separate performance telemetry from analytics/marketing where scopes/purposes differ.
8. Audit recipients, retention, keys, and support access for RUM data.

### 28.3. Consent and obligations depend on context

When notices, user choices, or specific processing bases are required depends on applicable laws/policies. Never assert a single UI pattern satisfies all cases. The technical core is **avoiding collecting unnecessary raw fields**, with accountable policy owners and verification.

## 29. Retention, deletion, and telemetry copies

Trace context outlives the process. Post-export copies include **trace indexes, log indexes, metric exemplars, collector queues, cold archives, backups, support tickets, screenshots, and provider copies**.

| Target | What to review |
| --- | --- |
| SDK buffers | Memory settings and flush/cancel behavior |
| Collector queues | Disk persistence, TTL, ACL, encryption |
| Trace backends | Span field schemas, index lifecycles, and query rights |
| Log backends | Structured logs, indexes, cold storage |
| Metrics/exemplars | Trace links and person-linkable labels |
| Provider exports | Regions, subprocessors, retention, and deletion processes |
| Backups/snapshots | Whether expired records linger in archives |
| Incident cases | Separate scoped evidence holds |
| CI/test telemetry | Synthetic fixtures, staging trace data |
| Browser/mobile caches | SDK local storage, offline send queues |

### 29.1. Distinguishing deletion actions

- **Disable collection:** stop capturing new data.
- **Remove attributes:** stop recording/exporting specific fields.
- **Restrict access:** limit who can view existing datasets.
- **Delete traces/indexes:** purge data at targets supporting deletion.
- **Expire retained data:** enforce backend data lifecycles.
- **Delete external copies:** request/reconcile with providers per contract.
- **Rebuild search indexes:** drop disposed fields/traces from new indexes.
- **Backup lifecycle:** expire snapshots/enforce restore gates per policy.
- **Crypto-erasure:** only when key/data dependencies and holds are evaluated.

### 29.2. Trace ID is not a magic delete switch across all copies

Data for one request sits across traces, log entries, metric exemplars, and support tickets. **Deleting `traceId` in an APM does not erase log indexes, DLQs, provider backups, or shared screenshots.**

### 29.3. Do not invent universal retention windows

Retention periods depend on **service/data categories, purposes, risks, obligations, and verified policies**. Short-term performance traces have different lifecycles from security audits or incident evidence. Never apply one fixed day count to all telemetry.

### 29.4. Restores can re-expose old data

If trace/log storage restores from a pre-deletion snapshot, **reapply deletion/restriction decisions and index policies before enabling queries**. Restore rehearsals must verify trace backend RBAC and old leaked fields too.

## 30. When PII or secrets are discovered in trace context

This is a DLP incident for observability itself. A span holding raw phone numbers, tokens, or baggage injecting emails into outbound headers is a **scoped data collection/sharing incident**, not merely a formatting error.

### 30.1. Containment workflow

1. **Verify detector/finding and source:** headers, instrumentation, log statements, exceptions, or exporters.
2. **Stop collection and spread at the source:** fix baggage, header capture, span attributes, loggers, SDK configs.
3. If secrets leaked, assess **credential revocation/rotation** per authority and real dependencies.
4. Identify **trace span/log/provider destinations**, timeframes, asset categories, and authorized viewers.
5. Restrict query/export and share-link permissions during assessment.
6. Assess **subject/tenant/linkability** and onward sharing.
7. Follow proper deletion/retention/incident workflows; **never blindly erase data under hold**.
8. Remediate indexes, caches, collector queues, cold storage, and provider copies in scope.
9. For external transmissions, track **ACK -> APPLIED -> VERIFIED** separately with evidence.
10. Add regression tests blocking the same fields in spans/logs on retries/errors.
11. Close cases with explicit verification limits—never declare all copies deleted off one zero-hit query.

### 30.2. Avoid creating extra copies during investigation

An analyst pasting raw span JSON into a general ticket leaks data a second time. Prefer **safe `evidenceRef`, masked excerpts when needed, and rule/source/target metadata**; keep raw evidence strictly in a permissioned vault with separate retention.

### 30.3. Telemetry may miss events

Due to sampling, dropped spans, network failures, or ingestion errors, **not finding a trace does not prove a request never happened**, and **finding an attribute does not prove a user viewed the data**. Exposure conclusions require proper evidence.

## 31. Policy-as-code: Trace context and telemetry minimization

The pseudo YAML below illustrates policy intent only, **not a vendor configuration runnable verbatim**.

~~~yaml
policy_id: privacy_safe_trace_context
version: 5
taxonomy_ref: approved_data_classification_v2

purpose:
  - distributed_request_debugging
  - service_reliability_monitoring
  - approved_incident_investigation

propagation:
  inbound:
    validate_w3c_trace_context: true
    reject_oversized_headers: true
    traceparent_is_not_authentication: true
    untrusted_baggage_default: drop
    allowed_baggage_keys:
      - workload-class
      - traffic-zone
    baggage_value_format: restricted_enum
  outbound:
    trusted_internal:
      traceparent: allow
      tracestate: approved_entries_only
      baggage: approved_keys_only
    external_unapproved:
      baggage: drop
      tracestate: drop
      traceparent: risk_review_or_new_trace

collection:
  span_name: static_or_route_template
  allowed_span_attributes:
    - operation.kind
    - operation.outcome
    - data.access_mode
    - http.request.method
    - http.route
    - http.response.status_code
    - peer.service
  forbidden_attributes:
    - raw_customer_email
    - raw_phone
    - delivery_address
    - authorization_header
    - cookie
    - sql_bind_values
    - request_or_response_body
    - raw_ai_prompt_or_completion
    - bearer_signed_url
  error_recording: sanitized_code_and_type
  raw_baggage_to_span: forbidden
  resource_attributes: approved_allowlist

export:
  sanitize_before_external_export: true
  approved_recipient_and_region_required: true
  collector_queue_protection_required: true
  sampling_is_not_a_privacy_control: true
  cross_tenant_raw_trace_search: denied

governance:
  raw_pii_in_logs_and_trace_evidence: forbidden
  trace_ids_not_used_for_authorization: true
  retention_policy_ref: approved_telemetry_lifecycle
  audit_access_to_raw_traces: true
  record_per_target_deletion_outcomes: true
  on_unknown_classification: restrict_or_review
~~~

### 31.1. Policies must bind to enforcement points

- HTTP gateways / SDK propagators: header validation and baggage filtering.
- Instrumentation: span/attribute allowlists, URL/SQL/error capture settings.
- Loggers/MDC: structured fields, no raw DTOs, thread-scope cleanup.
- Broker producers/consumers: headers, retries/DLQs, and trusted identities.
- Collectors: field transforms/drops, routing/export/sampling order.
- Trace backends: RBAC, tenant isolation, retention, query audits.
- Incident/deletion workflows: per-copy evidence and restore reconciliation.

A merged YAML file does not prove every service enforces it. Measure **deployed policy versions, effective field presence, and negative tests** across real export paths.

### 31.2. Failure behavior must distinguish use cases

If the collector drops spans, business requests may still need to proceed; yet that never permits SDKs to **dump raw bodies into fallback files**. For mandatory business-risk audits, design a **dedicated secure audit failure path** rather than applying fail-open/fail-closed indiscriminately across all endpoints.

## 32. Minimal telemetry schemas and evidence ledgers

Illustrative contract for a sanitized span:

~~~json
{
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "service": "order-service",
  "operation": "delivery.status.lookup",
  "http": {
    "method": "GET",
    "route": "/api/orders/{orderRef}/status",
    "status_code": 200
  },
  "data": {
    "classification_band": "Confidential",
    "access_mode": "status_only"
  },
  "result_code": "SUCCESS",
  "duration_ms": 45,
  "policy_version": "trace-context-v5"
}
~~~

This is not a mandatory OTLP or SDK wire format; it illustrates data permitted internally under policy. It contains no full URL, `subjectRef`, phone number, SQL binds, request body, bearer token, or AI prompt.

### 32.1. Review event for telemetry privacy

~~~json
{
  "reviewRef": "TRACE-PRIVACY-DEMO-028",
  "sourceServiceRef": "ORDER-SERVICE",
  "dataCategory": "personal.contact",
  "findingCode": "RAW_CONTACT_IN_SPAN_ATTRIBUTE",
  "originType": "AUTO_INSTRUMENTATION",
  "traceScopeRef": "TRACE-SCOPE-DEMO",
  "policyRef": "privacy_safe_trace_context-v5",
  "actions": [
    {
      "target": "source-instrumentation",
      "action": "DISABLE_RAW_ATTRIBUTE",
      "state": "VERIFIED",
      "evidenceRef": "EVIDENCE-DEMO-A"
    },
    {
      "target": "external-trace-backend",
      "action": "DELETE_SCOPED_EXISTING_DATA",
      "state": "PENDING_PROVIDER_VERIFICATION",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Data and IDs are synthetic. Even `traceScopeRef` can link to individuals or cases; review ledgers require ACLs/retention and must keep raw findings out of general SIEMs.

### 32.2. Schema reviews on agent upgrades

An instrumentation update can add fields or rename keys per semantic conventions. CI should diff **observed attribute keys** against the allowlist, test synthetic values, and inspect exporter payloads. Never assume a new version stays compliant just because app code didn't change.

## 33. Trace context, privacy, and security test suite

| Scenario | Expected verification outcome |
| --- | --- |
| HTTP request with valid `traceparent` | Trace links per policy |
| Missing or invalid header | Fresh context/safe fallback; no crash or raw logging |
| Client chooses another tenant's trace ID | Cannot bypass auth or view others' traces |
| Oversized header | Bounded cleanly at threshold |
| Baggage holds email/phone | Stripped before propagation/export per rule |
| Baggage carries unknown key | Not propagated if outside allowlist |
| `tracestate` holds secret | Blocked/stripped, not logged |
| Client-set sampled flag | Cannot override telemetry/security policies |
| Gateway to partner | Internal baggage/secrets omitted |
| Redirect to another host | Re-evaluates headers/destination |
| HTTP route holds real `orderRef` | Telemetry records route template only |
| URL query holds signed token | Raw URL not emitted |
| `Authorization`/Cookie capture enabled | Negative test fails and rule blocks it |
| Spring manual span with entity `toString` | No raw payload emitted |
| Auto-instrumented HTTP/DB | Attribute keys/values comply |
| SQL bind contains email | Query parameters absent |
| Exception contains token | Sanitized reason code, no raw message |
| Thread pool reuses A then B | MDC/context never mixes |
| WebFlux `publishOn`/`flatMap` | Correlation matches each subscriber |
| `CompletableFuture` task | Context restored/cleaned properly |
| Kafka producer->consumer | Trace continuity; baggage never used for auth |
| Kafka DLQ replay | Header validation and current permissions enforced |
| Multi-message batch | Span links/correlation accurate; permissions isolated |
| Metric label receives user ID | High-cardinality identifiers blocked |
| Exemplar points to trace | Backend RBAC still enforced |
| Tail sampling drops trace | Raw sensitive fields already blocked at source |
| Wrong collector processor order | Test catches raw data prior to export |
| Collector disk queue | Permissions/encryption/TTL verified |
| SaaS exporter adds new resource attrs | Out-of-allowlist fields quarantined/reviewed |
| RUM navigation URL has email | URL normalized |
| RUM SDK captures form values | Raw inputs omitted |
| Publicly shared trace deep link | Does not bypass query authorization |
| Cross-tenant trace search | Never returns another tenant's data |
| Sampling drops span requiring audit | Separate audit pipeline meets policy |
| Secret accidentally exported | Containment playbook, rotation as needed |
| Trace deleted in backend A | Logs/backups B not auto-marked deleted |
| Old trace backup restored | Privacy/deletion controls reapplied |
| SDK upgrade changes semantic attrs | Schema regression catches it |
| Client sends all-zero/corrupt trace IDs | Propagator rejects/replaces properly |

### 33.1. Given–When–Then

~~~text
Given:
  - client sends baggage containing customerEmail and token
  - API Gateway is an untrusted ingress boundary
When:
  - request propagates to Order Service
Then:
  - non-allowlisted baggage is dropped
  - traceparent is handled per trust policy
  - service authenticates principal independently
  - exporter payload contains no email or token

Given:
  - two requests for tenants A and B run on one executor
  - middleware uses MDC and async tasks
When:
  - threads are reused
Then:
  - each log belongs to the exact request trace
  - A's MDC/attrs do not leak to B
  - tenant authorization does not rely on MDC

Given:
  - SQL query uses a bind parameter containing a phone number
  - auto instrumentation may emit db spans
When:
  - span is exported
Then:
  - only approved operation/query shapes appear
  - no SQL binds/raw phones appear
  - tests inspect the actual exporter payload

Given:
  - collector tail sampling drops a trace
  - service accidentally wrote Authorization into a span
When:
  - privacy tests evaluate the data flow
Then:
  - still flagged as raw capture before the sampler
  - fix instrumentation rather than lowering sampling

Given:
  - trace backend deleted a span
  - same request still has logs and snapshots
When:
  - data disposition verification is requested
Then:
  - do not mark overall VERIFIED while other targets remain pending
  - record owner, method, and residual risk separately
~~~

### 33.2. Fixtures and methods

Prefer **synthetic customers, fake tokens, test domains, and test tenants**. Run instrumented integration tests through gateways, HTTP clients, queues, collectors, mock exporters, and sandbox trace backends; inspect **actual wire output**, not just instrumentation configs. Never send real tokens in tests to prove detectors work.

## 34. Case study: Trace context in a delivery platform

An order-status platform operates:

~~~text
Mobile Client
  -> API Gateway
  -> Order Service
  -> Delivery Service
  -> Notification Service
  -> Kafka notification-events
  -> Notification Worker
  -> Third-party email/SMS provider

Telemetry:
  OpenTelemetry SDK/agent
  -> Collector
  -> Internal APM + External Observability SaaS
~~~

### 34.1. Current state

1. API accepts **`traceparent`/baggage** from mobile clients.
2. Custom middleware injects **`customerEmail`** into baggage.
3. Order Service names spans from raw URLs containing **`orderRef`**.
4. Delivery Service exceptions print whole domain entities with phones/addresses.
5. Notification producers copy baggage into Kafka headers; retries/DLQs retain payloads.
6. Notification Workers use thread pools without proper MDC cleanup, mixing traces.
7. An HTTP client follows redirects to a new provider and forwards baggage.
8. Collector tail sampling drops many spans, after buffering them to disk queues with raw fields.
9. APM grants wide trace-search access to many developers.
10. A metric exemplar links from a broadly visible dashboard to traces holding raw contacts.
11. External SaaS stores span attributes in unreviewed regions/retention windows.
12. A production snapshot was cloned to staging for debugging, carrying old logs/traces.
13. Security demands keeping raw contacts/secrets out of telemetry while preserving latency and error debugging.

### 34.2. Threat analysis by interception point

| Location | Issue | Solution |
| --- | --- | --- |
| Client->Gateway | Untrusted baggage | Validate, allowlist/drop, never use for auth |
| Gateway->Order | Client-chosen trace ID | Policy-driven continuity, not tenant ID |
| Order spans | Raw URL/`orderRef` | Route templates, safe operations |
| Delivery exceptions | Domain entity `toString()` | Sanitized error codes, safe stack policy |
| Kafka headers | Email in baggage | Never propagate PII; versioned metadata contracts |
| Async workers | MDC reuse | Proper context scoping and cleanup |
| Provider redirects | Internal tracing leaks | Re-evaluate outbound destinations/headers |
| Tail samplers | Raw data buffered before drop | Source minimization, processor ordering |
| APM RBAC | Developers read cross-tenant raw data | Tenant/workload scoping, restricted raw views |
| Metric exemplars | Broad drill-down links | Trace backend authorization |
| External SaaS | Recipient/region/retention drift | Egress policies, contracts, audits |
| Staging snapshots | Old sensitive traces | Synthetic data/controlled copies and lifecycles |

### 34.3. Target design

1. Gateway accepts `traceparent` per trust policy and drops all unapproved baggage.
2. Principal/tenant are verified by the **auth service**, never from trace headers.
3. Order Service records **`operation=delivery.status.lookup`** and the route template.
4. Attach only **`data.access_mode=status_only`**, response status, duration, and sanitized codes.
5. Delivery Service omits raw `CustomerEntity` and PII-bearing exception messages.
6. Event producers emit only fields recipients genuinely need; trace propagation stays separate from data contracts.
7. Workers restore context cleanly per task and never use MDC for permissions.
8. Outbound providers receive no out-of-contract internal baggage/`tracestate`.
9. SDK configs/collector allowlists strip attributes before external export.
10. Tail samplers still cut cost, yet are never treated as privacy filters.
11. Metric dashboards and trace searches enforce distinct RBAC; deep links cannot bypass auth.
12. Traces/logs/collector queues enforce policy-driven retention, disposal, and restore gates.
13. Alerts catching emails/tokens in telemetry trigger containment playbooks and `evidenceRef` handling.
14. Test cross-tenant isolation, async execution, redirects, Kafka replays, RUM URLs, exporter payloads, and backend access.

### 34.4. Before and after telemetry samples

**Before (avoid):**

~~~json
{
  "name": "GET /orders/ORDER-REAL-123/status?email=real@example.com",
  "attributes": {
    "customer.phone": "+84000000000",
    "auth.token": "REDACTED_DEMO_TOKEN_SHOULD_NOT_APPEAR",
    "exception.message": "Cannot ship to Person A at raw address"
  },
  "baggage": {
    "customerEmail": "real@example.com"
  }
}
~~~

These values are **synthetic examples** illustrating error patterns, not real personal data or live tokens.

**After (minimal policy-compliant):**

~~~json
{
  "name": "GET /api/orders/{orderRef}/status",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "attributes": {
    "operation.kind": "delivery_status_lookup",
    "data.access_mode": "status_only",
    "http.response.status_code": 200,
    "operation.outcome": "success"
  }
}
~~~

### 34.5. Acceptance criteria

- Traces still link cleanly across Gateway, Order, Delivery, and Workers.
- Baggage neither holds nor propagates emails, phone numbers, or auth secrets.
- No full URLs, SQL binds, or domain entities appear in spans or logs.
- Context restores/cleans cleanly across thread/reactive reuse.
- Trace IDs never bleed between concurrent tenants A and B.
- Kafka headers/retries/DLQs verified with retention/permissions.
- Redirects to new providers carry no internal baggage.
- Collector queues/exporter payloads hold zero prohibited raw fields.
- Dashboard RBAC prevents unrestricted trace viewing.
- Accidental captures follow per-target disposition with clear evidence.
- Staging/test data holds zero production PII outside valid exceptions.
- Trace presence is never conflated with security audit coverage.

### 34.6. Exercises

1. Why does a valid `traceparent` not prove the sender is authenticated?
2. Should a business `orderRef` be placed inside a trace ID?
3. How does baggage differ from span attributes?
4. Why can a collector sampling 1% still violate data minimization?
5. How do you prevent tenant A logs from inheriting tenant B context on thread reuse?
6. For Kafka batches, should you use parent–child or span links?
7. Why can storing raw URLs in span names cause leakage?
8. What can a RUM SDK collect even if the backend never logs request bodies?
9. What metadata must be assessed before exporting traces to an external SaaS?
10. When traces must link to business records, where should the mapping live?
11. Which checkpoint proves a trace was exported yet does not tell whether it was read?
12. When deleting a trace in APM, what other copies must still be checked?

## 35. Pre-production trace context review checklist

- **Scope:** Clear purposes and accountable owners defined for traces/logs/metrics.
- **IDs:** Trace IDs/span IDs serve correlation only, never actor/tenant auth.
- **W3C:** `traceparent`/`tracestate` parsed properly and validated at trust boundaries.
- **Baggage:** Key/value allowlist enforced; no raw phones/emails/tokens/cases.
- **Ingress:** Client headers never trusted as permissions or policy decisions.
- **Egress:** Partners/providers receive only minimal approved headers and metadata.
- **Routes:** Span names use route templates, never raw paths/queries.
- **Attributes:** Semantic/category allowlists and unknown-field handling configured.
- **Errors:** Raw exception messages/domain entities never captured automatically.
- **SQL:** Bind parameters and sensitive literal values omitted.
- **HTTP:** `Authorization`/Cookies/bodies and signed URLs omitted.
- **Messaging:** Kafka/RabbitMQ headers/retries/DLQs protected across lifecycles.
- **Async:** Executor, `CompletableFuture`, scheduled, and Reactor contexts isolated.
- **MDC:** Cleaned/restored accurately; free of customer profiles.
- **Sampling:** Used solely for volume reduction, never as sanitization.
- **Collectors:** Filter prior to external export; disk queues governed.
- **Resource attrs:** Host/region/account/service metadata reviewed.
- **RUM:** URLs, forms, replays/screenshots have tested privacy controls.
- **AI/OCR:** Prompts/completions/document text stay out of spans.
- **Metrics:** No high-cardinality identifiers; exemplars enforce RBAC.
- **Trace backend:** Tenant isolation and per-role query/export permissions.
- **Providers:** Recipients, regions, contracts, retention, and copy scopes clear.
- **Retention:** Traces/logs/exemplars/collectors/backups have lifecycles.
- **Deletion:** Deleting one trace not confused with deleting all copies.
- **Incidents:** Secret/PII leaks have containment workflows and safe evidence.
- **Test fixtures:** Synthetic only; no real tokens or records.
- **Regression:** Agent/SDK/semconv upgrades trigger attribute schema tests.
- **Evidence:** Per-target methods, outcomes, and verification limits recorded.
- **Audits:** Security audits designed independently, never relying on trace sampling.
- **Closure:** Unknown/partial targets never marked `VERIFIED`.

## 36. Summary

**Trace context** helps distributed services link spans, logs, and execution flows—yet **trace IDs, `tracestate`, baggage, and observability metadata are not identity, permissions, or data-processing purposes**. As telemetry crosses gateways, queues, collectors, and vendors, a single header or attribute value can spawn unintended copies.

The right implementation flow is: **define observability purposes -> design minimal trace/span contexts -> validate W3C headers and trust boundaries -> keep PII/secrets out of baggage, URLs, SQL, logs, and span attributes -> propagate context cleanly across HTTP/async/messaging -> enforce allowlists at sources and collectors -> protect exporters, trace backends, and RUM -> govern sampling, RBAC, retention, deletion, and restores -> test live wire payloads and per-target evidence**.

A system meets the bar when it **diagnoses cross-service latency and errors without emitting raw customer data into telemetry**, never mistakes trace IDs for business authority, isolates context cleanly across requests/tenants, and never claims telemetry deletion is complete while unverified copies or providers remain.
