# Limiting Size and Data Permitted to Propagate Across Services

Context propagation lets services stitch traces together and share a small amount of metadata while handling a request. However, any data injected into HTTP headers or message headers passes through multiple intermediaries and may be stored, logged, or forwarded to other systems. Therefore, applications must restrict both the **size** and the **types of data** allowed to propagate.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications use propagators to send Trace Context and Baggage over HTTP or messaging. This lesson explains how to define a propagation budget, select data via an allowlist, exclude sensitive or untrusted data, control Baggage, and validate limits across the entire inter-service path.

## 1. Why must propagation data be limited?

Propagation headers and message metadata travel alongside requests or messages. They are not an arbitrary channel for business data. Adding too many keys or oversized values can cause issues:

- Requests rejected by proxies, gateways, or servers because total header size exceeds limits.
- Messages exceeding size limits of producers, brokers, or consumers.
- Increased bandwidth, memory allocation, parsing overhead, and latency on every hop.
- Metadata truncated, stripped, or failing extraction at an intermediate service.
- Personal data, secrets, or internal details leaking to services that do not need to know them.
- Baggage getting recorded into access logs, debug logs, or other telemetry systems.

A request crossing multiple services may traverse load balancers, ingresses, API gateways, service meshes, proxies, and multiple applications. The effective limit is the strictest limit along the entire path, not merely the OpenTelemetry SDK's limit.

```mermaid
flowchart LR
    A[Service A] --> B[Ingress / Gateway]
    B --> C[Service B]
    C --> D[Service Mesh / Proxy]
    D --> E[Service C]
    E --> F[Backend]
    G[Propagation budget] -. applies to .-> A
    G -. applies to .-> B
    G -. applies to .-> C
    G -. applies to .-> D
    G -. applies to .-> E
```

## 2. Distinguishing Trace Context and Baggage

Two groups of data are often propagated together yet serve distinct purposes:

| Component | Purpose | Typical data | How to manage |
|---|---|---|---|
| `traceparent` | Connects traces and identifies parent span | Trace ID, parent span ID, trace flags | Let W3C Trace Context propagator generate and validate |
| `tracestate` | Carries state for vendors/tracing systems | List members in W3C format | Keep short; allow only required tracing state |
| `baggage` | Shares permitted cross-cutting metadata | Key-value pairs like `tenant.tier=standard` | Allowlist keys/values, cap count and size |

`traceparent` and `tracestate` belong to Trace Context; applications should not manually concatenate or edit trace IDs in business code. `Baggage` is more extensible, and the more flexible it is, the more tightly it must be controlled. Never dump the entire request context, environment variables, or business objects into Baggage.

Baggage can be injected by propagators to downstream services. A key added early in a chain can keep reappearing across many hops, so evaluate propagation scope before adding it.

## 3. Defining a propagation budget

A propagation budget is an internal limit an application enforces on data sent via carriers. No single number suits every environment: HTTP servers, reverse proxies, ingresses, gRPC runtimes, and message brokers enforce different limits, and settings sometimes change per deployment.

When designing a budget, account for:

1. **Per-field limit:** the value of a single header or message property must not exceed the receiver's limit.
2. **Total size:** total request headers usually matter more than the size of `baggage` alone.
3. **Key count:** many small keys still increase parsing cost and can hit field-count limits.
4. **Encoding:** encoded byte size can differ from visible character count; measure in the actual encoding, typically UTF-8 for text values.
5. **Hop count:** each proxy or service may add its own headers; leave headroom for platform metadata.
6. **Different transports:** HTTP and message brokers may have different budgets.

Set the application budget lower than the lowest verified infrastructure limit to preserve headroom. Never rely on one library's default limit as if it applied to every proxy or production environment.

### 3.1. HTTP headers

HTTP headers normally have limits at servers, reverse proxies, gateways, or load balancers. When exceeded, requests may be rejected; some servers return `431 Request Header Fields Too Large`, though exact responses depend on the request-handling component.

When sizing an HTTP budget:

- Check total header limits and per-header limits across all ingresses/proxies/servers.
- Include `traceparent`, `tracestate`, `baggage`, authorization, cookies, and other application headers.
- Do not use cookies or propagation headers to store payloads.
- Test both requests passing through gateways and internal service-to-service requests.

### 3.2. gRPC metadata

gRPC carries metadata alongside RPCs. Metadata limits depend on implementation, the HTTP/2 stack, and server/client settings. Large Baggage can break RPCs even while HTTP REST paths still succeed. Check metadata limits of the gRPC runtime and proxies along the path.

### 3.3. Message headers

For Kafka or other brokers, propagation metadata increases message/record size. Check limits on the producer, broker, topic, and consumer. A message with a small payload can still exceed limits when many headers or extra metadata are attached.

Do not stuff business payloads into Baggage to bypass message schema constraints. Data needed for processing belongs in the message body or a versioned, validated schema with clear access controls.

## 4. Propagate only allowlisted data

An allowlist defines which keys may leave a service. The default should be to propagate no custom metadata; add only keys with a clear purpose and an explicit owner.

An allowlist might specify:

| Considered key | Valid values | Reason for propagation |
|---|---|---|
| `tenant.tier` | `free`, `standard`, `premium` | Analyze behavior by service tier |
| `request.class` | `interactive`, `batch` | Distinguish workload classes |
| `deployment.ring` | `canary`, `stable` | Investigate differences across deployment rings |

Examples of data not to propagate:

- Access tokens, refresh tokens, API keys, passwords, session cookies, or private keys.
- Emails, phone numbers, addresses, government ID numbers, or personally identifiable information.
- Request/response bodies, query strings containing literals, or message payloads.
- Payment details, customer records, or health data.
- User IDs, order IDs, or session IDs unless downstream has a clear requirement and policy allows it.
- Internal hostnames, file paths, configuration data, or operational details that need not be shared.

Never use Baggage for authentication, authorization, security routing, or trusted tenant identification. Data extracted from external requests could be set by the caller; receiving services must verify identity and permissions through dedicated mechanisms.

## 5. Limiting keys, values, and total size

An allowlist only controls key names; values still need validation. A valid key can carry an overly long value or invalid characters.

Define internal limits for:

- Number of retained Baggage members.
- Maximum length of each key and value.
- Total encoded bytes of Baggage.
- Number and size of propagation headers.
- Number of custom fields allowed across a hop.

W3C Baggage and transport protocols have their own rules, yet practical limits also depend on SDKs, frameworks, proxies, and brokers. Verify your exact versions and infrastructure; never assume data accepted by the SDK will pass every hop.

For categorical values, prefer enums or finite value sets. For instance, `request.class=interactive` is easier to control than a free-form string describing a request. If a value exceeds limits, typically drop the key or replace it with a defined categorical value; never silently truncate strings arbitrarily, as that can produce semantically wrong values.

## 6. Building outbound Baggage selectively in Java

Do not take the entire current Baggage and forward it verbatim to every downstream service. At the outbound request boundary, build a new Baggage containing only permitted keys.

```java
private static final Set<String> ALLOWED_TIERS =
    Set.of("free", "standard", "premium");

private Baggage buildOutboundBaggage(
    String tenantTier,
    String requestClass
) {
    BaggageBuilder builder = Baggage.builder();

    if (tenantTier != null && ALLOWED_TIERS.contains(tenantTier)) {
        builder.put("tenant.tier", tenantTier);
    }

    if (requestClass != null && Set.of("interactive", "batch").contains(requestClass)) {
        builder.put("request.class", requestClass);
    }

    return builder.build();
}
```

When injecting, attach the filtered Baggage to a dedicated Context for the outbound carrier:

```java
Baggage outboundBaggage = buildOutboundBaggage(tenantTier, requestClass);
Context outboundContext = Context.current().with(outboundBaggage);

propagator.inject(outboundContext, requestHeaders, HTTP_SETTER);
```

This example places only two keys with finite value sets into outbound Baggage. The request's current Context is unchanged because `Context` and `Baggage` are immutable structures. Ensure HTTP client instrumentation does not simultaneously inject a different Baggage onto the same request; if automatic integration owns injection, configure filtering in that integration or design a single injection point.

### 6.1. Validating values before adding

If an allowlist includes free-text values, check for null, byte length, control characters, and format before adding to Baggage. Example helper capping UTF-8 bytes:

```java
private static boolean isAllowedText(String value, int maxUtf8Bytes) {
    if (value == null || value.isBlank()) {
        return false;
    }
    if (value.chars().anyMatch(Character::isISOControl)) {
        return false;
    }
    return value.getBytes(StandardCharsets.UTF_8).length <= maxUtf8Bytes;
}
```

For categorical data, checking membership in an enum/set is usually better than merely checking length. Do not log dropped values if those values themselves might be sensitive; record only metrics or aggregate counts of dropped fields by reason.

## 7. Treating inbound Baggage as untrusted data

Callers can send a `baggage` header with unknown keys, oversized values, or inappropriate data. Receiving services must not automatically forward all those keys downstream.

Safe handling flow at the receiving boundary:

1. Use standard propagators to extract Trace Context and Baggage; never parse header strings manually.
2. Identify which keys the current service actually needs to use.
3. Validate values against the allowlist and business rules.
4. When calling downstream, build a new outbound Baggage per the target service's policy.
5. Never trust Baggage as authentication data or verified input.

There is no need to retain every received key simply because it appeared in Context. Forwarding must be an intentional decision at each trust boundary. A service might accept a key for internal analysis while forbidding forwarding that key to an external provider.

## 8. Distinguishing propagation data from business data

Baggage serves small cross-cutting metadata that can travel across multiple services. Data required to complete business logic should travel in request models, message payloads, or explicitly typed APIs.

| Need | Suitable mechanism |
|---|---|
| Stitch traces across services | W3C Trace Context propagator |
| Share small cross-cutting metadata | Allowlisted Baggage |
| Pass business data required for processing | Request body, RPC parameters, or message payload |
| Verify user/application identity | Authentication token or dedicated identity mechanism |
| Check access permissions | Authorization policy in receiving service |
| Pass large data or complex structures | API/message schema or appropriate data store |

Do not turn a business object into dozens of Baggage keys. That inflates header size, couples services together, and risks leaking metadata to hops that do not need the data.

## 9. Keep Trace Context compact and standardized as well

`traceparent` is the core field for stitching traces; applications should let standard propagators generate and extract it. `tracestate` is for vendor-specific tracing state and has format/count limits per W3C Trace Context. Never add debug info or business data to `tracestate`.

Avoid creating duplicate copies of `traceparent`, `tracestate`, or `baggage` on the same carrier. For HTTP, setters should replace propagator-managed headers rather than appending duplicates. For message headers that permit duplicate keys, define a clear remove/replace policy before injecting.

Do not arbitrarily strip Trace Context just to save a few bytes; doing so breaks traces. If size must be reduced, examine Baggage and custom metadata first while keeping required standard propagation intact.

## 10. Controlling data per trust boundary

Not every service is permitted to receive the same set of metadata. Define trust boundaries among:

- Internal services within the same administrative domain.
- Services in different security domains or tenants.
- Gateways, proxies, or intermediate platforms.
- SaaS providers or third-party APIs.
- Message brokers shared across multiple application teams.

Before sending metadata across a boundary, determine who can read the carrier, whether the carrier gets logged or stored, how far the data can propagate onward, and how long it persists. If a key is unnecessary for the destination service, do not send it.

For third-party APIs, by default propagate only Trace Context if both parties have a propagation agreement, and do not propagate internal Baggage. Use a separate propagator or outbound instrumentation per destination to drop Baggage. Exact configuration depends on your client integration and SDK version.

## 11. Handling carriers exceeding limits

When Baggage or total headers exceed the budget, have a clear policy rather than letting requests fail unexpectedly.

Common options:

1. Drop keys not in the allowlist.
2. Drop keys with overly long or malformed values.
3. Prioritize essential metadata and drop optional metadata in a defined order.
4. Preserve standard Trace Context and drop custom Baggage before dropping fields required for tracing.
5. Record dropped counts via aggregate metrics/logs without logging sensitive values.
6. For necessary but large message data, move it into the payload/schema or an appropriate store.

Never arbitrarily truncate `traceparent`, `tracestate`, or a Baggage value mid-byte sequence. Truncation can produce malformed data. When size must be cut, drop entire optional key/value entries or rebuild a filtered Baggage and re-inject.

## 12. Testing size and permitted data

Testing should cover both unit cases and real end-to-end paths:

1. Verify the allowlist produces only declared keys.
2. Verify null, empty, oversized, control-character, and out-of-enum values are rejected.
3. Measure size in encoded UTF-8 bytes, not just character count.
4. Check total header size together with other application headers.
5. Send through actual ingresses/gateways/proxies to verify nothing is rejected or stripped.
6. Check Kafka/gRPC metadata against producer, broker, consumer, or runtime limits.
7. Verify downstream receives only keys permitted across that trust boundary.
8. Verify trace IDs still link when optional Baggage is dropped.
9. Inspect logs, access logs, and telemetry backends to ensure no secrets or PII appear.

| Symptom | Possible cause | Resolution |
|---|---|---|
| HTTP request rejected when Baggage is present | Total headers exceed ingress/proxy/server limit | Measure total headers, trim Baggage, and check every hop |
| gRPC metadata exceeds limit | Baggage or other metadata too large | Reduce key/byte count and check runtime limits |
| Kafka record exceeds size | Message headers inflate record size | Trim metadata and check producer/broker/topic limits |
| Downstream receives unnecessary internal keys | Forwarding all inbound Baggage verbatim | Build new outbound Baggage using an allowlist |
| Baggage holds untrusted data | Blindly trusting caller headers | Validate against allowlist; never use for authorization |
| Trace breaks when filtering data | Accidentally deleted `traceparent` or failed to re-inject | Keep Trace Context propagator; filter only optional metadata |
| Logs leak data | Carrier or Baggage logged verbatim | Redact/disable logging for sensitive headers and audit access logs |

## 13. Implementation workflow in Java/Spring Boot

When designing context propagation for a service:

1. List destination services and trust boundaries the request/message will cross.
2. Keep W3C Trace Context using the standard propagator; decide whether Baggage is truly needed.
3. Define key/value allowlists per destination or destination group.
4. Set limits on key count, value length, and total bytes based on infrastructure budgets.
5. Validate and normalize values before building outbound Baggage.
6. Construct fresh outbound Baggage; never forward caller-supplied data verbatim.
7. Exclude secrets, PII, payloads, or authentication data from propagation.
8. Test total size across real ingresses, proxies, services, gRPC, or brokers.
9. Track dropped fields and limit-exceeded errors using aggregate telemetry.
10. Confirm traces stay continuous even when optional Baggage is stripped.

## 14. Key takeaways

- Propagation carries metadata across multiple hops; the effective limit is the strictest limit along the path.
- Trace Context and Baggage serve different purposes; keep Trace Context standard and restrict Baggage.
- Set a propagation budget for key count, individual value size, and total encoded bytes.
- Propagate only keys/values on the allowlist that the destination service actually needs.
- Never propagate tokens, passwords, session secrets, PII, payloads, or large business data in Baggage.
- Treat inbound Baggage as untrusted data; never use it for authentication or authorization.
- Build fresh outbound Baggage per trust boundary rather than forwarding verbatim.
- When exceeding budget, drop entire optional key/value entries; never truncate standard propagation strings.
- Test against real ingresses, proxies, gRPC, and brokers; confirm traces still link when Baggage is filtered.
