# Externally Received Context and Trust Boundaries

Java/Spring Boot applications commonly receive trace context and baggage from another service, API gateway, partner, browser, or message broker. OpenTelemetry uses these context fields to link spans across multiple components. However, externally arriving data is input controlled by the sender. A syntactically valid trace ID, parent span ID, sampled flag, or baggage does not prove the sender is trusted.

When a request crosses a trust boundary, the application must decide whether to continue the external trace or start a new trace, which baggage to accept, and whether to forward that context to the next service. This decision affects trace correlation capability, sampling cost, privacy, and data isolation across tenants. User authentication, authorization, and tenant determination must be performed by the application's security mechanisms; trace context serves observability only.

This article explains W3C Trace Context and Baggage, how context is received over HTTP and messaging, ingress policies, remote parents and sampled flags, baggage filtering, propagating context across Java/Spring Boot and the Collector, protecting sensitive data, and how to test spoofed or invalid context scenarios.

## What Does External Context Include?

OpenTelemetry typically propagates context via HTTP headers or message metadata. With W3C propagation, common fields are:

| Field | Content | Role |
|---|---|---|
| `traceparent` | Trace ID, Parent Span ID, and trace flags | Tells the receiving service the trace and remote parent span |
| `tracestate` | Vendor-specific state entries | Carries supplementary info per tracing system conventions |
| `baggage` | Application key/value pairs | Passes selected business or classification metadata across multiple services |

For example, an HTTP request may carry:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
baggage: request.class=priority,tenant.tier=gold
~~~

`traceparent` per W3C Trace Context consists of version, Trace ID, Parent ID, and flags. In the example, flags `01` have the sampled bit enabled. `tracestate` is opaque data per vendor conventions; ordinary applications should not manually parse or edit parts of it without understanding its semantics. `baggage` is key/value data that can be forwarded across multiple services.

These fields may arrive from:

- An API gateway or reverse proxy.
- An internal service or a partner service.
- Client SDKs, web apps, or mobile apps.
- Headers/metadata of Kafka, RabbitMQ, or other message brokers.
- A job, webhook, or batch worker initiating a request.

Not every source has the same trust level. Context from an internal service authenticated via mTLS can be handled differently from context arriving on a public endpoint.

## Trace Context Is Not Security Context

Trace ID and Span ID are identifiers used to link observability data. They do not prove user identity, service identity, tenant, or access permissions. Any client capable of sending an HTTP request can set `traceparent` however it likes.

Do not use the following fields as a basis for granting permissions:

- Trace ID or Span ID.
- `tracestate` or vendor-specific values.
- Baggage such as `tenant.id`, `user.role`, `account.id`.
- The `sampled` flag in `traceparent`.
- Span attributes supplied by upstream.

For example, if an API receives baggage `tenant.id=tenant-a` and uses that value to pick tenant A's database or backend, a client can alter the baggage to another tenant. The application must authenticate credentials/sessions, look up the tenant from a trusted source, and only then attach the verified tenant identity to the internal context.

Distinguish two types of context:

| Context | Source of Truth | Used For |
|---|---|---|
| Security identity | Authentication, mTLS, verified token, session, or workload identity | Determining who is calling and what they are allowed to do |
| Trace context | Propagator reading from headers/metadata | Linking spans across services |
| Trusted request attributes | Created by application/gateway after verification | Classifying requests, routing telemetry, or aiding queries |
| External baggage | Provided by sender | Used only after validation and restriction |

A request with valid trace context may still be unauthenticated. Conversely, an authenticated request may lack trace context; the application can start a new trace.

## Defining Trust Boundaries

Before enabling propagation, classify each ingestion point:

| Sender Source | Typical Trust Level | Policy to Consider |
|---|---|---|
| Internal service via mTLS and service identity | More trustworthy after workload verification | Continue trace if policy allows; filter baggage by allowlist |
| Organization-managed API gateway | Depends on gateway auth and configuration | Verify gateway, normalize headers, and strip client-set headers |
| External partner | Limited trust | Restrict baggage/tracestate; apply separate sampling and trace-continuation policies |
| Internet/public client | Untrusted | Treat context as untrusted input; limit size and decide whether to continue parent |
| Message broker | Depends on producer, topic, and ACLs | Authenticate producer/consumer; validate metadata and context when consuming |

A trust boundary is not solely a network boundary. An internal gateway might still forward headers sent verbatim by an external client. Identify which component actually authenticates the caller and which merely forwards bytes.

## Receiving W3C Trace Context in Java/Spring Boot

OpenTelemetry Java uses `TextMapPropagator` to extract context from a carrier such as HTTP request headers and inject context into outbound requests. The W3C Trace Context propagator handles `traceparent`/`tracestate`; the W3C Baggage propagator handles `baggage`.

With the Java Agent or Spring Boot instrumentation automatically instrumenting HTTP servers/clients, extraction and injection are usually already handled. Do not add a manual filter just to extract the same headers again; duplicate instrumentation can create improperly nested spans or alter parents unintentionally. Verify which agent/starter owns HTTP instrumentation.

The Java Agent can configure propagators via `OTEL_PROPAGATORS`. For example, enabling only W3C Trace Context:

~~~bash
OTEL_PROPAGATORS=tracecontext
~~~

If policy permits baggage, both can be enabled:

~~~bash
OTEL_PROPAGATORS=tracecontext,baggage
~~~

When the `baggage` propagator is omitted, baggage is not automatically extracted/injected by that composite propagator. Check the list of supported propagators in the running Java Agent/SDK version; this configuration does not replace baggage filtering if the application still reads or forwards headers manually.

When manually managing an uninstrumented transport or integration, a propagator can be used in the following pattern:

~~~java
TextMapGetter<HttpServletRequest> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(HttpServletRequest request) {
        return Collections.list(request.getHeaderNames());
    }

    @Override
    public String get(HttpServletRequest request, String key) {
        return request.getHeader(key);
    }
};

Context extracted = openTelemetry.getPropagators()
    .getTextMapPropagator()
    .extract(Context.root(), request, getter);
~~~

This snippet illustrates the extract step, not a complete servlet filter. After extracting, the application must apply its own trust/baggage policy before using the context for the request. If using the Java Agent, prefer built-in instrumentation mechanisms and avoid extracting a second time.

To inject into an outbound request, run the propagator on the selected context:

~~~java
openTelemetry.getPropagators()
    .getTextMapPropagator()
    .inject(safeContext, outboundRequest, setter);
~~~

In this example, `safeContext` is the context selected and sanitized per policy before calling the outbound service. Do not automatically copy all headers from the inbound request to the outbound request. Inject only permitted propagation fields; do not forward `Authorization`, cookies, session tokens, or other internal headers unless the application protocol explicitly specifies and controls them.

## Policy: Continue Trace or Start a New Trace

When receiving a valid remote parent, the application can continue the trace to link the current span with upstream. This is useful when internal services follow the same tracing policy and can authenticate senders.

At public ingress or partner boundaries, decide whether a remote parent is trusted to be linked directly. There are two architectural options:

1. **Continue the external trace:** use the remote span context as the parent after validating syntax and sender. Preserves cross-service linking, but requires controlling the impact of trace flags, `tracestate`, and `baggage`.
2. **Start a new trace at the boundary:** create a new root span per internal policy; if correlation with the external trace is needed, add a link to the validly parsed remote `SpanContext`. Do not carry external baggage unless filtered.

Conceptual example of starting a new root span and keeping a reference via a link:

~~~java
SpanContext remote = Span.fromContext(extracted).getSpanContext();

SpanBuilder builder = tracer.spanBuilder("public-api.request")
    .setSpanKind(SpanKind.SERVER)
    .setNoParent();

if (remote.isValid()) {
    builder.addLink(remote);
}

Span serverSpan = builder.startSpan();
try (Scope scope = Context.root().with(serverSpan).makeCurrent()) {
    handleRequest();
} finally {
    serverSpan.end();
}
~~~

This is an illustrative pattern for an ingress that intentionally separates traces. Apply filtered baggage to the internal context if business logic requires allowed values. `setNoParent()` prevents the remote span from becoming the parent; `addLink()` stores the reference relationship without merging the external trace into the new parent-child tree.

Not every public endpoint needs to start a new trace. The decision depends on the threat model, ability to authenticate upstream, distributed correlation requirements, and sampling policy. Document the policy explicitly for each ingress instead of letting behavior depend arbitrarily on the client.

## The Sampled Flag Is Not a Security Decision

Trace flags in `traceparent` can indicate that upstream marked the trace as sampled. With a `ParentBased` sampler, the remote parent's decision can influence whether spans in the current service are sampled. Consequently, an external caller might try sending the sampled flag to increase the volume of recorded traces, raising costs or pressuring the pipeline.

Principles:

- Do not treat the sampled flag as permission to record data or bypass rate limits.
- Check the actual sampler in the Java SDK/Agent; a `ParentBased` sampler behaves differently from a root sampler.
- For untrusted upstreams, consider an ingress policy that does not blindly depend on the sampled flag.
- If starting a new trace at a trust boundary, apply internal sampling policy to the new root span.
- Monitor sampling rate, export volume, and anomalies by caller/tenant.

Sampling is a cost and observability decision, not authorization. Even if a trace is unsampled, the request must still go through the application's authentication, authorization, and audit logging.

## Baggage Requires an Allowlist and Limits

Baggage is designed to carry key/value pairs across multiple services. Because it is propagated, a value added at ingress can cross multiple hops and reach telemetry backends. Baggage is not a place to store secrets or user profiles.

Do not put the following data into baggage:

- Access tokens, refresh tokens, API keys, or session cookies.
- Passwords, credentials, private keys, or secrets.
- Emails, phone numbers, addresses, or personal data without an appropriate purpose and processing basis.
- Request contents, full query strings, or payment data.
- Authorization info such as `isAdmin=true` for downstream services to trust.

Allow only keys genuinely needed across multiple services. For each key, define the creation source, data type, maximum length, lifetime, and permitted recipients.

Example application-level allowlist:

~~~java
Baggage safeBaggage = Baggage.builder()
    .put("request.class", validatedRequestClass)
    .put("tenant.tier", tierFromTrustedTenantRegistry)
    .build();

Context safeContext = safeBaggage.storeInContext(internalContext);
~~~

This example puts only two verified and normalized values into baggage. Do not take `tenant.tier` directly from inbound headers or baggage; retrieve it from a trusted registry or identity layer.

If the application needs to keep inbound trace context without forwarding baggage, create a new internal context containing only the chosen span and allowlisted baggage. Do not assume that once extracted, all baggage should be retained.

### Limiting Size and Cardinality

A caller may send oversized baggage, many keys, or long values to increase CPU, memory, and header sizes on every hop. You must:

- Limit total header size at the gateway/server.
- Limit the number of keys and value lengths accepted by the application.
- Reject or drop keys outside the allowlist.
- Normalize characters and encoding.
- Avoid putting per-request changing values into metric labels if it causes high cardinality.
- Monitor dropped baggage and requests rejected due to invalid headers.

Do not retain baggage just because the propagator can parse it. Propagation is a technical capability; accepting and forwarding it is a data policy decision.

## Handling `tracestate` at Trust Boundaries

`tracestate` can contain vendor-specific information and be forwarded across tracing systems. At external boundaries:

- Do not use `tracestate` to authenticate callers, tenants, or permissions.
- Do not interpret vendor keys outside the application's control.
- Consider stripping or keeping only permitted portions when crossing out of a trust domain.
- Limit total header size per HTTP server/proxy policy.
- Avoid logging raw headers into application logs.

If the system needs to retain `tracestate` to correlate traces with a vendor backend, explicitly define the vendor and what data may cross the boundary. `tracestate` can expose topology or internal info if forwarded uncontrolled.

## Propagation Across Message Brokers

With Kafka, RabbitMQ, or other brokers, trace context is typically injected into message headers/metadata upon publishing and extracted upon consumption. Messages can sit in queues for hours or days, be replayed, or move through dead-letter queues. Thus, external context can outlive an HTTP request.

Principles:

- Authenticate producers using broker ACLs and workload identity.
- Read only specified propagation headers; do not trust arbitrary headers.
- Validate size and values of trace context/baggage.
- Do not store tokens or PII in baggage because messages can be retained long-term and replayed.
- When moving messages to another trust domain, re-apply propagation policy.
- For batch consumers, create appropriate span relationships; do not merge contexts of multiple messages into one parent if they come from different sources.
- On retry or dead-letter, keep necessary correlation but avoid propagating baggage that is no longer appropriate.

Message trace context helps link producers and consumers. It does not replace message authentication, signature verification, topic ACLs, or business processing authorization.

## Protecting the Boundary at the OpenTelemetry Collector

The Collector can be a central ingress point for telemetry from multiple services. Receivers must be protected like an API:

- Use TLS or mTLS when data crosses networks that are not fully trusted.
- Configure an authentication extension/receiver auth compatible with the Collector version and deployment.
- Use network policies/firewalls to restrict which workloads can send OTLP.
- Separate receivers or Collector pools by trust domain when strong isolation is needed.
- Limit request size, connections, rate, and resource usage.
- Do not allow public clients to send telemetry directly to the production Collector without a gateway/auth policy.

Collector processors can filter or delete attributes before export. For example, the `transform` processor with OTTL can delete a sensitive key in span attributes:

~~~yaml
processors:
  transform/redact:
    trace_statements:
      - context: span
        statements:
          - delete_key(attributes, "http.request.header.authorization")
~~~

This is an illustrative example; actual keys and component syntax must match the Collector version. Redaction at the Collector is a supplemental defense layer. It is best not to collect secrets at instrumentation in the first place, because data has already crossed the network and resided in receivers/buffers before the processor deletes it.

Do not use routing by `tenant.id` or baggage to replace authentication. If the Collector routes telemetry by tenant, the tenant attribute must be generated from a trusted source or verified at a gateway before reaching the Collector. Backend credentials and access permissions must be protected separately.

## Request Context and Resource Attributes

Resource describes the telemetry producer, whereas request context describes a specific operation. In a JVM serving multiple tenants, do not attach the current tenant to Resource because Resource is shared across many spans/logs/metrics of the process.

| Information | Typical Appropriate Location | Notes |
|---|---|---|
| `service.name` | Resource | Stable service name |
| `service.instance.id` | Resource | Instance identifier |
| `deployment.environment.name` | Resource | Deployment environment |
| Authenticated tenant for request | Span/log attributes | Attached after authentication and per data policy |
| Validated request class | Span/log attributes or baggage allowlist | Not used as access permissions |
| User ID | Record only with valid need and reduced identifiability | Prefer pseudonymous identifiers; avoid direct PII |

If a workload serves only a single tenant and is dedicatedly isolated, tenant identity may be a Resource attribute after deployment identity is verified. Ensure the pod/process cannot handle requests from another tenant.

## Logs and Sensitive Data

Trace context is commonly logged to support correlation. However, do not log all inbound headers or baggage. Headers like `Authorization`, `Cookie`, `Set-Cookie`, `X-Api-Key`, and identifying data can contain sensitive information.

When logging:

- Log only the Trace ID and Span ID needed for correlation.
- Do not log raw `baggage` or `tracestate`.
- Redact authorization/cookie/tokens before logging.
- Do not log full bodies or query strings if they contain personal data/secrets.
- Control log backend access permissions and retention.
- Inspect exception messages that may contain request values or credentials.

Logs and traces are often stored in different systems. Security policies must apply consistently in both places, including access rights, retention, exports, and data deletion on request.

## Testing External Context

Create a test matrix for each ingress:

| Scenario | Input | Expected Result |
|---|---|---|
| Valid context from authenticated internal service | Standard `traceparent`/`tracestate` | Continue trace per trust policy |
| Public request without context | No trace headers | Start new trace per internal sampler |
| Malformed `traceparent` | Invalid Trace ID/Span ID | Propagator ignores invalid context; request follows normal authentication |
| Sampled flag enabled by untrusted client | Trace flags requesting sampled | Do not let caller decide quota/authorization; apply ingress sampling policy |
| Baggage containing token | `authorization=...` | Stripped; not logged or forwarded |
| Baggage with key outside allowlist | Client-sent `tenant.id=...` | Not used as security identity; kept only if policy allows |
| Oversized baggage/header | Many keys or long values | Rejected or dropped per server/gateway limits |
| Unauthorized vendor `tracestate` | Vendor entry not in policy | Stripped or not forwarded across trust boundary |
| Replayed message | Old context in message header | Authenticate message and apply current consumer policy |
| Spoofed tenant header | Client sends another tenant | Identity layer determines real tenant; route by verified value |

Testing steps:

1. Send a request without context and confirm a server span is created.
2. Send a valid `traceparent` from a trusted upstream and confirm parent/trace ID per policy.
3. Send a valid `traceparent` from a public client and verify defined continue/new-root behavior.
4. Toggle the sampled flag on/off and measure sampling/export volume.
5. Send valid, non-allowlisted, secret-bearing, and oversized baggage.
6. Inspect outbound headers to ensure only permitted context is present.
7. Verify logs/traces store no tokens, cookies, or prohibited PII.
8. Verify Collector receiver auth, processor redaction, and backend tenant isolation.
9. Test message replay/DLQ if the system uses messaging.

Do not check only whether spans appear. Verify trace parent/links, whether baggage is retained or stripped per policy, sampling rates, and the absence of sensitive data in the backend.

## Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Public request attached to unintended trace | Ingress continues untrusted remote parent | Check trust policy and parent/link behavior |
| Unusually high trace sampling | Remote sampled flag honored by `ParentBased` sampler | Check sampler and source of `traceparent` |
| Wrong tenant routing | Using `tenant.id` from unverified baggage/header | Derive tenant from identity layer and overwrite external value |
| Baggage appears in unrelated backend | Propagator automatically forwards baggage across multiple hops | Check allowlist and outbound injection |
| Oversized headers or slow requests | Baggage/tracestate unbounded | Check proxy/server limits and key/value limits |
| Trace broken at gateway | Gateway does not forward `traceparent` or creates new root per policy | Check propagator and trust boundary decision |
| Trace has spoofed parent span | Caller crafted `traceparent` and it was continued unchecked | Classify ingress, consider new-root/link |
| Secrets appear in logs | Logging all headers or exceptions containing request data | Redact at source and check log pipeline |
| Context duplicated or spans nested wrongly | Both Java Agent and manual filter extract/instrument | Choose one owner for HTTP instrumentation |
| Collector receives telemetry from unknown source | Receiver lacks auth or network policy | Enable TLS/auth and restrict ingress |

## Design Checklist

- Classify senders by trust domain before enabling propagation.
- Authenticate callers via authentication/mTLS; never use trace context as identity.
- Define when to continue a remote parent and when to create a new root span.
- Use links if referencing an external trace without adopting it as a parent.
- Check the effect of the remote sampled flag on the actual sampler.
- Allowlist baggage keys, limit key count, and limit value lengths.
- Never put secrets, tokens, PII, or permissions into `baggage`/`tracestate`.
- Attach tenant identity only after authentication; do not trust client-supplied headers/baggage.
- Do not attach per-request tenant to Resource in a multi-tenant JVM.
- Do not duplicate extract/inject manually when the Java Agent already instruments HTTP.
- Control propagation across messaging, retries, and dead-letter queues.
- Protect Collector receivers with TLS/mTLS, auth, and network policies.
- Redact sensitive data before export; avoid collecting secrets at the start.
- Test valid, spoofed, missing, oversized context, and abnormal sampled flags.
- Verify final data in traces, logs, and backends per tenant.

Externally received context helps connect traces across gateways, services, and message brokers, but every header must be evaluated against trust boundaries. Trace context serves correlation, baggage should carry only minimal permitted data, while identity and access rights must come from application authentication. By defining remote parent policies, controlling sampled flags, filtering baggage, and protecting Collector ingress, a Java/Spring Boot system can preserve cross-service observability without turning propagation into a vector for spoofed or sensitive data.