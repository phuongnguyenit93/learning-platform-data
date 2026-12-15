# Correlation ID Across Multiple Proxy Layers

## 1. The Problem: One Request, Many Observation Points

In modern network architectures, a single HTTP request can traverse a CDN, WAF, load balancer, reverse proxy, ingress controller, API gateway, and service mesh before reaching the application. Each component typically emits its own access log and may generate its own internal identifier for the request. When a user reports a 504 error, locating the log lines belonging to **the same execution flow** becomes difficult if every layer uses a different identifier.

A **Correlation ID** is an identifier used to link events, log records, and operations originating from the same request or a defined unit of work. For example, every layer logs:

~~~text
correlation_id=6f9c3a128ef24cfca6a92fdbe30571ab
~~~

Operations engineers can search for this ID across the edge proxy, ingress, gateway, and downstream services to see where the request stalled, which layer returned an error, which upstream slowed down, and whether retries occurred. This is a foundational technique in **network monitoring and telemetry**, supporting traffic analysis, anomaly detection, security incident investigation, and root-cause isolation across multiple defense layers.

After this lesson, learners should be able to distinguish correlation IDs from trace IDs, establish issuance and propagation policies across proxies, attach the ID to application logs, verify ID continuity end to end, and enforce trust boundaries properly.

## 2. Distinguishing Common Identifiers

| Identifier | Typical Scope | Preserved Across Hops? | Purpose |
| --- | --- | --- | --- |
| **Correlation ID / X-Request-ID** | One defined request or transaction | Yes, within chosen scope | Locate all related logs |
| **Trace ID** | One distributed trace | Yes, across spans in the trace | Connect spans and inspect path/latency |
| **Span ID** | One operation/span | No; each span gets its own ID | Distinguish individual steps inside a trace |
| **Proxy request ID** | One request as seen by a single proxy | Not guaranteed; proxies often generate fresh IDs | Search that proxy's local logs |
| **Business/Workflow ID** | Order, job, or long-running workflow | Can span multiple requests | Correlate business lifecycle events |
| **Connection ID / IP address** | Network connection or endpoint | Unstable across proxies | Network connectivity diagnostics, routing |

**X-Request-ID** is a widely used header name for carrying a correlation ID, though no universal standard forces every proxy to forward it automatically. By contrast, **traceparent** and **tracestate** belong to the W3C Trace Context specification for distributed tracing. A system can use both, provided each identifier's role is explicitly documented.

In particular, one client connection may carry many HTTP/2 streams, proxies open separate connections to upstreams, and NAT rewrites observed addresses. Consequently, IPs, ports, or TCP connections cannot substitute for a correlation ID.

## 3. Path of a Request Through Multiple Proxies

Suppose the system receives an order creation request:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant E as CDN / WAF / Edge
    participant I as Ingress proxy
    participant G as API Gateway
    participant A as Order Service
    participant B as Payment Service
    U->>E: POST /orders
    Note over E: Assign correlation ID C
    E->>I: X-Request-ID: C
    I->>G: X-Request-ID: C
    G->>A: X-Request-ID: C
    A->>B: X-Request-ID: C
    B-->>A: Payment result
    A-->>G: Order creation result
    G-->>I: HTTP 201
    I-->>E: HTTP 201
    E-->>U: HTTP 201, X-Request-ID: C
~~~

Conventions in this example:

1. **The trusted edge** generates a fresh ID C for requests arriving from the Internet. Headers sent by the client must not be trusted by default.
2. Ingress and gateway **preserve C** while forwarding, rather than overwriting it with their own local request IDs.
3. The application logs C and forwards C on downstream calls belonging to the same request.
4. Each hop still logs its own telemetry such as processing duration, upstream status, upstream address, route, and retry count.
5. The edge may return C to the client so support teams can look it up. If a request is blocked by the WAF before reaching ingress, only the layers that processed the request will contain logs.

Any proxy layer may still generate its own **local_request_id** to manage local request lifecycle. In that case, log both the local ID and the shared correlation ID; never silently replace the shared ID with the local ID.

## 4. Propagation Contract and Trust Boundaries

### 4.1. Standardizing a Canonical Header

For internal HTTP services, **X-Request-ID** can serve as the canonical header:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
X-Request-ID: 6f9c3a128ef24cfca6a92fdbe30571ab
~~~

HTTP header names are case-insensitive. When HTTP/2 or HTTP/3 lowercases header names, **x-request-id** and **X-Request-ID** retain identical meaning. However, proxy products may use proprietary header names, such as a CDN-generated request ID header. Configure explicit mapping at the boundary rather than assuming different names align automatically.

A minimal propagation contract should specify: where generation happens, the internal header name, format and maximum length, handling of malformed or duplicate headers, which proxies are trusted to supply incoming IDs, HTTP/gRPC forwarding rules, log field naming, and response header policy.

### 4.2. Assigning at the First Trusted Entry Point

A straightforward policy for public traffic is **generating a new correlation ID at the organization-managed edge** and overwriting any X-Request-ID arriving from the Internet. This prevents clients from reusing the same ID across requests to confuse tracing. IDs can use UUID v4 or 16 bytes of strong randomness; values should be concise, free of personal data, and have negligible collision probability.

If business requirements call for preserving a partner-supplied reconciliation ID, store it in a separate field such as **external_correlation_id**, and enforce an allowlist of trusted sources before allowing any external value as the internal shared ID. **Format validation only reduces malformed-input risk; it does not prove a header came from a trusted source.**

At every boundary:

- Accept only a single valid value, enforcing length and character-set limits; handle duplicate or oversized headers per gateway policy.
- Overwrite untrusted incoming values before crossing into the internal domain; never log unvalidated header values verbatim.
- Never use a correlation ID as a login token, proof of request ownership, or authorization to read logs.
- Never embed emails, phone numbers, access tokens, IP addresses, or secrets inside an ID.

### 4.3. Propagating Across Proxy Layers

Along the inbound path, each reverse proxy extracts the **canonical correlation ID** from its trusted upstream, writes it to its access log, and forwards the exact value to the next hop. On the response path, returning the ID to clients should be controlled at the gateway/edge per policy; clients are not guaranteed to receive response headers if the connection aborts early.

Inspect the actual behavior of CDNs, WAFs, proxies, ingresses, and meshes because intermediate layers may strip non-allowlisted headers, rename them, overwrite request IDs, or drop headers during retries. Headers such as **X-Forwarded-For**, **Forwarded**, and **X-Real-IP** serve a different role: describing connection origin/proxy chains, not identifying an individual request.

## 5. Configuring NGINX in Two Different Roles

The example below illustrates an edge NGINX responsible for issuing new IDs. The **$request_id** variable is generated by NGINX for each request at that specific instance; therefore, use it directly for generation only at the edge:

~~~nginx
http {
    log_format edge_json escape=json
        '{"time":"$time_iso8601",'
        '"correlation_id":"$request_id",'
        '"uri":"$request_uri",'
        '"status":$status,'
        '"upstream":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"request_time":$request_time}';

    upstream trusted_ingress {
        server ingress.internal:8080;
    }

    server {
        listen 8080;
        access_log /var/log/nginx/edge-access.log edge_json;

        location / {
            # Overwrite any client-supplied X-Request-ID.
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header Host $host;
            proxy_pass http://trusted_ingress;

            # Avoid duplicate response headers from upstream.
            proxy_hide_header X-Request-ID;
            add_header X-Request-ID $request_id always;
        }
    }
}
~~~

On an **internal proxy receiving traffic only from the trusted edge**, preserve the incoming header instead of regenerating it. If the header is missing—for example due to a misconfigured forwarding hop—the proxy generates a fallback ID and metrics/alerts should highlight the broken propagation path:

~~~nginx
http {
    map $http_x_request_id $correlation_id {
        default $http_x_request_id;
        ""      $request_id;
    }

    log_format ingress_json escape=json
        '{"time":"$time_iso8601",'
        '"correlation_id":"$correlation_id",'
        '"status":$status,'
        '"upstream":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"request_time":$request_time}';

    server {
        listen 8080;
        access_log /var/log/nginx/ingress-access.log ingress_json;

        location / {
            proxy_set_header X-Request-ID $correlation_id;
            proxy_pass http://api_gateway;
        }
    }
}
~~~

**Applicability constraints:** the internal snippet assumes network-level restrictions guarantee traffic reaches ingress only from the edge where headers were already normalized. The map block handles only empty values; it does not sanitize arbitrary input if a source can bypass the edge. With multiple ingresses or entry points, verify trust boundaries and validate values before logging/forwarding. These snippets also illustrate HTTP proxying only; production deployments must add TLS, timeouts, health checks, and infrastructure-appropriate settings.

Never use each NGINX instance's own **$request_id** as the shared correlation ID across all access logs: every hop would log a different ID even for the exact same request.

## 6. Integrating Correlation IDs into Java Applications

In a Spring Boot service running behind a trusted proxy, a servlet filter can read the header, validate its format, store it in **SLF4J MDC** for logging, and clear it after request completion:

~~~java
import java.io.IOException;
import java.util.UUID;
import java.util.regex.Pattern;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class CorrelationIdFilter extends OncePerRequestFilter {
    private static final String HEADER = "X-Request-ID";
    private static final String MDC_KEY = "correlationId";
    private static final Pattern VALID_ID =
            Pattern.compile("[A-Za-z0-9_-]{16,64}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String inbound = request.getHeader(HEADER);
        String correlationId =
                inbound != null && VALID_ID.matcher(inbound).matches()
                        ? inbound
                        : UUID.randomUUID().toString();

        request.setAttribute(MDC_KEY, correlationId);
        response.setHeader(HEADER, correlationId);
        MDC.put(MDC_KEY, correlationId);
        try {
            filterChain.doFilter(request, response);
        } finally {
            // Prevent leaking MDC into another request reusing the worker thread.
            MDC.remove(MDC_KEY);
        }
    }
}
~~~

This filter checks syntax and supplies a fallback; **trust the incoming header only if connections to the application genuinely pass through a proxy that authenticated and normalized it**. If the application is reachable directly from the Internet, change policy to always generate a fresh ID or authenticate trusted callers. Duplicate headers should be handled at the gateway rather than relying on servlet-container behavior returning the first header.

When the application calls downstream services via Spring **RestClient**, an interceptor can propagate the ID held in MDC:

~~~java
import org.slf4j.MDC;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class HttpClientConfig {
    @Bean
    RestClient restClient(RestClient.Builder builder) {
        return builder.requestInterceptor((request, body, execution) -> {
            String correlationId = MDC.get("correlationId");
            if (correlationId != null) {
                request.getHeaders().set("X-Request-ID", correlationId);
            }
            return execution.execute(request, body);
        }).build();
    }
}
~~~

Log formatting must emit this MDC key as a structured field. For example, Logback patterns can use **%X{correlationId}**; for JSON logging, emit an independent **correlation_id** field so log search tools filter accurately. **MDC does not automatically propagate across thread pools, async callbacks, or message queues**: those contexts require explicit context propagation and cleanup. In WebFlux/reactive stacks, use Reactor Context and native tracing integration rather than assuming one thread per request.

## 7. Combining with W3C Trace Context and OpenTelemetry

Distributed tracing reveals where time is spent across a request. Under W3C Trace Context, a request may carry:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Here, the 32-hex-character segment is the **trace ID**, the 16-hex-character segment is the **parent span ID**, and the final two characters represent **trace flags**. Hops in the same trace normally preserve the trace ID while generating new span IDs for their own spans; parent span IDs in forwarded headers reflect parent–child relationships. **tracestate** can carry vendor-specific tracing state per specification.

Key distinctions:

- Correlation IDs typically remain unchanged across proxies per logging contracts, even without distributed tracing deployed.
- Trace IDs link spans across operations; spans and sampling are orchestrated by tracing SDKs.
- Never manually rewrite **traceparent** via ad-hoc string manipulation. Use OpenTelemetry SDKs, instrumentation, and W3C-compliant propagators.
- **correlation_id** and **trace_id** may hold different values; logging **both** enables pivoting seamlessly from access logs to traces.
- Trace context arriving from public clients is also subject to trust and size policies. Never pass personal data or secrets via **baggage**.

Example structured logs from three layers handling the same request:

~~~json
{"service":"edge","correlation_id":"6f9c3a128ef24cfca6a92fdbe30571ab","http_status":504,"upstream":"ingress:8080","duration_ms":30002}
{"service":"gateway","correlation_id":"6f9c3a128ef24cfca6a92fdbe30571ab","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","route":"POST /orders","http_status":504,"duration_ms":30000}
{"service":"order-service","correlation_id":"6f9c3a128ef24cfca6a92fdbe30571ab","trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","operation":"charge-payment","duration_ms":29940,"error":"upstream_timeout"}
~~~

From these logs, an initial hypothesis is that the request traversed the edge and gateway to order-service, then waited too long for payment processing. Pinpointing the deeper root cause still requires logs or spans from payment-service and checking timeout settings; sharing an ID alone does not prove which component caused the failure.

## 8. Scenarios That Break or Muddle Correlation

| Scenario | Symptom When Searching Logs | Handling |
| --- | --- | --- |
| Proxy generates fresh ID | Every layer logs a different identifier | Preserve canonical header; log local ID separately |
| WAF/CDN blocks early | No logs in application | Inspect edge access/security logs by timestamp and edge ID |
| Proxy strips header | ID vanishes after one hop | Inspect allowlists, header forwarding, mappings, ingress configs |
| Retries or failover | Same ID appears multiple times at one layer | Log **attempt**, upstream, status, timestamp, and per-attempt span |
| HTTP/2 multiplexing | Multiple requests share one connection | Correlate by request/stream context, not connection |
| CDN cache hit | Edge logs present, origin has none | Inspect **cache_status** to distinguish cache hits from broken propagation |
| Service invocation via queue | Worker receives no HTTP headers | Pass correlation ID inside message attributes/metadata |
| Callback triggers new request | Original request ID no longer fits scope | Generate new request ID; link via trace/workflow/causation ID |
| Client disconnects early | Client gets no response header; NGINX may log 499 | Search edge logs by time, route, and assigned ID |
| Thread pool loses MDC | App logs omit correlation_id | Propagate context across executors/reactive contexts and clean up |

**Retries:** keep the original logical request's ID for end-to-end tracing; add attempt number and per-attempt ID/span when distinguishing upstream calls. Never rely on correlation ID as a unique primary key for individual log rows.

**Asynchronous workflows:** when an HTTP request enqueues a message, write the correlation ID into message metadata and copy it into consumer logs. If a job runs for hours spawning multiple follow-on requests, also adopt a durable **workflow_id** and **causation_id** pointing to the triggering message rather than stretching one request ID past its meaningful scope.

**External domains:** when calling third-party APIs, never assume they preserve X-Request-ID. Log mappings between your internal ID and vendor response IDs while respecting data-sharing boundaries.

## 9. Incident Investigation Workflow Using Correlation ID

Suppose a client receives a 504 with **X-Request-ID** equal to **6f9c3a128ef24cfca6a92fdbe30571ab**:

1. **Search at the edge:** filter by correlation_id, time window, host, and route. Read HTTP status, upstream address, request time, upstream response time, WAF action, and cache status (if present).
2. **Search at ingress/gateway:** check whether the same ID appears, which service route was chosen, whether retries/failovers occurred, and each upstream's outcome.
3. **Search at the application:** use correlation_id alongside trace_id to locate slow or failing operations; open distributed traces to inspect span hierarchy.
4. **Reconcile timeline:** use timestamps with explicit timezones accounting for node clock skew; determine event ordering, which hop timed out, and the last recorded log.
5. **Isolate dropped IDs:** if the edge has the ID but ingress lacks it, check config between those two layers first; if the gateway has it but the service lacks it, inspect client interceptors/mesh and downstream hops.

For JSON logs, a conceptual query looks like:

~~~text
correlation_id = "6f9c3a128ef24cfca6a92fdbe30571ab"
  AND timestamp BETWEEN <start_time> AND <end_time>
ORDER BY timestamp ASC
~~~

Actual query syntax depends on the log store. Include **service**, **environment**, **route**, **upstream**, **status**, **duration_ms**, **trace_id**, and **attempt** in analysis. A correlation ID links evidence together; root-cause conclusions must still incorporate network signals, error logs, metrics, and traces.

## 10. End-to-End Propagation Testing

After deployment, send a request carrying a deliberately spoofed header to a test endpoint:

~~~bash
curl -i https://api.example.com/health \
  -H 'X-Request-ID: client-controlled-id'
~~~

Under an edge-issuing policy, the response should return a new X-Request-ID created by the edge. Search logs for that returned ID and verify that every traversed tier recorded **the exact same value**. Repeat across HTTP/2 (if supported), 4xx/5xx error paths, backend timeouts, retries, WAF blocks, cache hits, and multi-service call chains; requests stopped at the edge should naturally leave no downstream logs.

Deployment acceptance checklist:

- Internet requests receive IDs at the proper trust boundary; invalid, oversized, or duplicate inbound headers follow policy.
- Canonical ID appears consistently across logs and downstream calls of the same flow; local proxy IDs remain separate when needed.
- Access logs record route, upstream, response status, duration, and retry/attempt to isolate causes.
- Java services log correlation_id, forward it across HTTP/gRPC/message metadata, and clean up context.
- Linkage to trace_id exists if using OpenTelemetry; proxies and apps never manually corrupt traceparent.
- Error and blocked-request tests clearly reveal the final layer that handled the request.

## 11. Security and Telemetry Operations Requirements

Correlation IDs must be sufficiently random to avoid collisions and may be exposed to clients for troubleshooting support, yet **they are not secrets or authentication credentials**. Never grant access to log contents or order data solely based on presenting an ID. If users submit an ID to a support portal, verify data-access authorization independently.

Sanitize values before logging to prevent log forging via newlines or control characters; cap maximum length to prevent resource abuse. In multi-tenant systems, write the post-authentication tenant identifier into a **separate access-controlled field**, never concatenated into the correlation ID.

Never attach **correlation_id** or **trace_id** as labels on Prometheus time series, as cardinality grows roughly per request causing **high cardinality**. Keep these identifiers in structured logs and traces; metrics should use bounded-cardinality labels such as service, normalized route, and status class. Tune retention, log indexing, sampling, and query RBAC according to operational investigative needs.

A sound design builds a dependable thread from the edge through every proxy to the application while preserving per-hop detail on how requests were routed and processed. Edge issuance policies, clear propagation contracts, consistent structured logging, and standards-compliant trace context turn network monitoring from ad-hoc file grepping into verifiable event-chain investigation.
