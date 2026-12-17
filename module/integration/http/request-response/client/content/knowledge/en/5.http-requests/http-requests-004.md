# Authorization, User-Agent, Correlation IDs, and Custom Headers

> **Chapter:** HTTP Requests  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integration applications: from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios.  
> **Audience:** Java developers integrating APIs via JDK `HttpClient`, Spring `RestClient`, or `WebClient`.

## 1. How Do Headers Give a Request "Context"?

An HTTP request consists of a method, a target, **header fields**, and an optional body. Headers carry metadata about how to process the request: desired content type, identity for authentication, client details, cross-service tracing breadcrumbs, and custom parameters agreed upon by both parties.

Example of an inventory-sync application calling a product service:

```http
GET /v1/products/42 HTTP/1.1
Host: catalog.example.test
Accept: application/json
Authorization: Bearer <access-token>
User-Agent: inventory-sync/1.4
X-Correlation-ID: 9db18bac-a6d0-42f2-94c8-8bcdbfc1724e
X-Tenant-ID: tenant-42
```

Here:

- `Authorization` carries credentials for the **target destination** to check access rights.
- `User-Agent` self-describes the software initiating the request, aiding diagnostics and operational compatibility.
- `X-Correlation-ID` allows tying together logs across multiple components into one processing flow.
- `X-Tenant-ID` is an example of a **custom header**, meaningful only when the target API defines a contract for it.
- `Accept` is a standard header for the desired response type; `Host` is an HTTP/1.1 routing component, not an authentication credential.

In HTTP/1.1, `Name: value` lines are the familiar textual form. HTTP/2 and HTTP/3 transmit headers using binary framing and header compression; **field semantics must still be understood as HTTP**, and you should never build requests by concatenating CRLF lines into a raw string.

After this lesson, you will be able to select and send these headers within the right scope, distinguish authentication from observability identifiers, safely handle requests passing through gateways/proxies or retries, and test the actual headers the server receives.

## 2. Grouping: Standard Headers, Application Headers, and Hop-by-Hop Headers

| Group | Examples | Function | What to Watch Out For |
| --- | --- | --- | --- |
| Standard request headers | `Authorization`, `User-Agent`, `Accept`, `Content-Type`, `If-Match` | Standardized semantics | Understand the standard contract; do not repurpose a field for something else |
| Observability headers | `traceparent`, `tracestate`, `X-Correlation-ID`, `X-Request-ID` | Link traces/logs across services | Correlation IDs do not prove identity or grant permissions |
| Application-defined headers | `X-Tenant-ID`, `X-Client-Version`, `Idempotency-Key` when specified by the target API | Carry metadata agreed between caller and server | Must define format, trusted source, length limits, and forwarding policy |
| Connection/hop-by-hop headers | `Connection`, `TE` in specific contexts, `Proxy-Authorization` | Control connections or authenticate with a proxy | Never blindly forward every header through a gateway; HTTP/2 has its own rules |
| Related response headers | `WWW-Authenticate`, `Retry-After`, `Vary` | Server communicates challenges, retry delays, and cache variance keys | Read responses to decide the behavior of subsequent requests |

**Header names are semantically case-insensitive:** `authorization` and `Authorization` are the same field name. In HTTP/2, field names are represented in lowercase. Do not rely on casing to distinguish two headers; use the client's `HttpHeaders` or builder APIs.

**Header values have field-specific syntax rules.** Do not automatically combine repeated values with commas, because some headers do not permit such merging. For example, a normal request should have only one valid `Authorization` value. When custom metadata needs multiple values, the API must explicitly specify whether to use repeated headers, a delimited list, or a structured format.

## 3. Authorization: Credentials Used to Access Resources

### 3.1. Syntax and Role

`Authorization` is the standard request header for sending credentials to a target server, for example:

```http
Authorization: Bearer eyJ...example...signature
```

The general pattern is an **authentication scheme** name followed by credentials in that scheme's format. Common mechanisms:

| Mechanism | Example or Form | Considerations |
| --- | --- | --- |
| Bearer token | `Authorization: Bearer <token>` | Anyone possessing a valid token can use it within its scope; must protect transport and avoid logging |
| HTTP Basic | `Authorization: Basic <base64(username:password)>` | Base64 is **not encryption**; never use over unprotected HTTP |
| Signed/challenge request schemes | Per partner protocol | May require nonces, timestamps, signatures, canonical requests; do not extrapolate from Bearer |
| API key in a dedicated header | e.g., `X-API-Key: <key>` if required by API | Not standard `Authorization` unless designed that way by the API; still a secret to protect |
| mTLS | Client certificate during TLS handshake | Connection-level authentication; can complement HTTP-level credentials, not identical to `Authorization` |

Bearer tokens are often issued via OAuth or an identity provider, yet **tokens are not necessarily JWTs**. Clients should not assume they can inspect or verify claims on every token. The server or gateway is responsible for verifying signatures or performing introspection, checking expiration, audience, scope, and authorization policies per contract.

**Baseline security practices for `Authorization`:**

1. Obtain tokens from a proper credential management mechanism: credential provider, secret manager, or token issuance flow; never hard-code in source.
2. Send tokens only to authorized endpoints/authorities over HTTPS with proper certificate and hostname verification.
3. Never write raw token values into logs, traces, metric labels, exceptions, URLs, or error messages.
4. Never share tokens across tenants/downstreams unless audience and permissions are verified to fit.
5. Never automatically forward tokens to another host after a redirect or from an inbound request to an untrusted upstream.

### 3.2. 401, 403, and 407 Answer Three Different Questions

```mermaid
sequenceDiagram
    participant App as Calling Application
    participant Client as HTTP client
    participant Gateway as Gateway / Origin
    App->>Client: Send request + Bearer token
    Client->>Gateway: Authorization: Bearer ...
    alt Credential missing, expired, or invalid
        Gateway-->>Client: HTTP 401 + WWW-Authenticate (when applicable)
    else Identified, but insufficient permissions per policy
        Gateway-->>Client: HTTP 403
    else Authorized
        Gateway-->>Client: HTTP 2xx
    end
    Client-->>App: Status / response or exception per client API
```

| Observation | Typical Meaning | Application Handling |
| --- | --- | --- |
| `401 Unauthorized` | Request lacks valid credentials matching the target resource's challenge | Inspect `WWW-Authenticate`, credential source, token expiry; may perform a bounded token refresh |
| `403 Forbidden` | Server understood the request but refuses to fulfill it per permissions/policy | Check scopes, roles, tenant, and policies; retrying unchanged is usually futile |
| `407 Proxy Authentication Required` | **Forward proxy** requires authentication before forwarding | Configure separate proxy credentials; do not put API bearer tokens in `Proxy-Authorization` |

`WWW-Authenticate` is a response header describing the resource's challenge. `Proxy-Authenticate` is used in proxy authentication contexts. Do not confuse `Authorization` (target) with `Proxy-Authorization` (proxy); a call going through a proxy may need two distinct credentials.

**`401` does not mean "retry forever."** If a token truly expired and the system supports refresh, the caller can obtain a fresh token and resend in a **bounded** fashion, while evaluating whether the request might already have been processed or is idempotent before replaying a body. If the token has the wrong audience or scope, repeated refreshes will not fix a configuration error.

### 3.3. Authorization Across Multiple Tiers

A call chain might look like:

```mermaid
flowchart LR
    A["Caller<br/>Bearer token A"] --> B["API Gateway<br/>verifies token A"]
    B --> C["Internal Service<br/>verifies context"]
    C --> D["Downstream API<br/>may need token B"]
```

The gateway may authenticate tokens at the edge. Backend services must still enforce authorization according to the system's trust boundaries. When a service calls another downstream service, **do not forward token A by default**; a dedicated token for downstream B or a proper token exchange/delegation mechanism per contract may be required.

An `X-Tenant-ID` header sent by a client is merely a self-declared claim. If a server uses it to select a tenant, it must cross-check against identity/permissions from a trusted source; never let callers swap the header to access another tenant's data.

## 4. User-Agent: Identifying Client Type for Operations

`User-Agent` communicates self-reported information about the software sending the request. Example value:

```http
User-Agent: inventory-sync/1.4
```

Many applications choose a short, stable **application-name/version** format. Environment identifiers or operational contact info may be included if organizational policy permits, but never add personal data or secrets.

### 4.1. Where Is User-Agent Useful?

- Analyzing API consumers by **software type/version** when investigating a deployment issue.
- Identifying whether an integration app has upgraded to a new version, especially when a partner API changes its contract.
- Helping operations teams distinguish automated internal service traffic from other common clients.
- Helping certain services apply documented compatibility rules for known clients.

### 4.2. User-Agent Is Not a Trusted Identity

Values chosen by a client can be spoofed, omitted, or altered by gateways. **Never use `User-Agent` for authentication, authorization, or trusting request origin.** APIs require auth, mTLS, gateway policies, and appropriate security controls.

Do not put the following in `User-Agent`:

- Access tokens, passwords, API keys, session IDs, or user IDs.
- Internal hostnames, employee emails, or personal machine details unless permitted for disclosure.
- Per-request varying data that causes high-cardinality metrics.

Configure `User-Agent` as a **fixed value per client/service version**, while `X-Correlation-ID` varies per request. Two different purposes belong in two different fields.

## 5. Correlation IDs: Tracking One Unit of Work Across Services

### 5.1. Why Is a Shared Identifier Needed?

Suppose the Order application calls the Inventory API and then the Shipping API. When a `504` error occurs, looking at a single component's logs makes it hard to tell where time was spent. A **Correlation ID** lets you locate log records belonging to the **same unit of work/processing flow**.

```mermaid
sequenceDiagram
    participant U as Caller
    participant O as Order Service
    participant I as Inventory Service
    participant S as Shipping Service
    U->>O: POST /orders + X-Correlation-ID: corr-123
    O->>I: GET /stock + X-Correlation-ID: corr-123
    I-->>O: 200
    O->>S: POST /shipments + X-Correlation-ID: corr-123
    S-->>O: 503
    O-->>U: Business error / appropriate response
    Note over U,S: Query logs across services by corr-123
```

In production, the identifier might be a UUID v4 or a string issued under an internal standard. `corr-123` in the diagram is just a readable example. If a business process has multiple sub-workflows, define the relationship among request ID, workflow ID, and correlation ID rather than overloading every concept into one field.

### 5.2. Distinct Scopes

| Concept | Typical Scope | Example | Purpose |
| --- | --- | --- | --- |
| **Request ID** | One HTTP request or one ingress handling | `X-Request-ID` | Locate the access log of a single request |
| **Correlation ID** | One business flow or group of related requests | `X-Correlation-ID` | Correlate logs across multiple services handling a task |
| **Trace ID** | One distributed trace | `trace-id` field inside `traceparent` | Link spans in a tracing system |
| **Span ID** | One specific operation within a trace | `parent-id`/span ID field | Represent parent–child relationships of operations |
| **Idempotency key** | One operation with side effects needing deduplication | `Idempotency-Key` per API contract | Help the server recognize retries of the same operation |

These are **distinct concepts**. A correlation ID used to search logs does not ensure a POST is processed only once; preventing duplicate transactions requires an **idempotency key and server-side implementation**. Likewise, a span ID should not substitute for a job identifier if spans change at every hop.

### 5.3. Should You Use `traceparent` Instead of `X-Correlation-ID`?

`traceparent` belongs to **W3C Trace Context**, serving cross-service trace propagation. Version `00` typically follows this format:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

This field is not an arbitrary UUID: it encodes version, trace ID, parent ID, and flags in a defined layout. `tracestate` carries vendor-specific tracing context with its own size/format rules. Normally, let **OpenTelemetry or framework instrumentation** generate and propagate trace context; avoid hand-rolling `traceparent` strings, as format mistakes easily break span linkage.

**A system can keep both:**

- `traceparent`/`tracestate`: span-linking data for distributed tracing systems.
- `X-Correlation-ID`: a simple operational identifier appearing in logs, support responses, or investigation tickets; must be standardized consistently across the system.

Not every request with a correlation ID has a collected distributed trace, since tracing can be sampled. Conversely, if trace IDs are already logged and easily searchable, a custom correlation header may not be needed. The choice depends on the organization's observability stack.

### 5.4. How to Generate, Accept, and Propagate Correlation IDs

A pragmatic policy:

1. **At a trusted ingress boundary**, if the request already carries a valid correlation ID from an authorized party, keep it; if missing or invalid, generate a new identifier.
2. Bound the **length, character set, and trust source** of the ID; never take an arbitrary Internet string and use it as a log key, file path, or metric label.
3. Store the ID in the **work execution context**, using it in logs, traces, and related outbound requests.
4. Propagate to trusted downstream services that agree on and support this header. If an external partner does not accept custom headers, still retain the ID in internal logs and traces.
5. When retrying the same **logical call**, you may preserve the shared correlation ID to link history while distinguishing each try via attempt number, dedicated span, or request-attempt ID.
6. Never use a correlation ID to prove access rights, determine a trusted tenant, or serve as an idempotency key unless the server has an explicit contract for it.

Note when using `WebClient`: reactive chains can switch threads during execution. **Do not rely on plain `ThreadLocal` to propagate IDs across asynchronous steps.** Use Reactor Context or framework/instrumentation context propagation, and explicitly test propagation across operators, schedulers, and callbacks.

## 6. Custom Headers: Meaningful Only When Defined by the API Contract

APIs sometimes require metadata that lacks a standard header. Examples:

```http
X-Tenant-ID: tenant-42
X-Client-Version: 1.4.0
Idempotency-Key: a24d8a27-0ccd-4f24-a50a-2b8058d9fe62
```

`X-...` names are common in older APIs or internal contracts, yet **you should not blindly prefix every new field with `X-`**; that prefix convention is no longer a recommended practice when designing standardized fields. More important than the name is that both sides agree on **meaning, format, source of truth, length, repeatability, security, retry behavior, and forwarding policy**.

### 6.1. When to Use a Header vs Elsewhere

| Data Category | Typical Appropriate Location | Reason |
| --- | --- | --- |
| API credentials | `Authorization` or header specified by the API | Follows auth schemes and corresponding protections |
| Desired response type | `Accept` | HTTP already defines a standard field |
| Request body format | `Content-Type` | Applies to the body, not query parameters |
| Client version/capabilities | `User-Agent` or agreed API field | Supports compatibility and observability |
| Correlation/tracing | `traceparent` or agreed correlation header | Metadata spanning hops |
| Resource identifier | URI path | Identifies the resource in REST/HTTP contracts |
| Filter, search, pagination params | Query or body per contract | Operation parameters |
| Large or structured business data | JSON/form/multipart body | Headers are not meant to carry business payloads |
| Optimistic concurrency | `If-Match` with ETag if supported by API | Avoid inventing custom headers for standard HTTP mechanisms |
| Idempotent handling per contract | `Idempotency-Key` if supported by server | Server must store and compare requests sharing the key |

Some APIs put versioning in the path, query, `Accept`, or a dedicated header; there is no single universal placement. Respect the contract you are integrating with and design consistently across endpoints.

### 6.2. Technical Rules for Custom Headers

- **Valid names:** use valid HTTP field-name characters; practically, stick to ASCII letters, digits, and hyphens. Avoid ambiguous names, whitespace, colons inside names, or leading `:` reserved for HTTP/2 pseudo-headers.
- **Valid values:** never allow CR/LF or invalid control characters into headers. HTTP clients generally block them, yet input must still be validated at entry boundaries.
- **Size:** gateways/proxies/servers may enforce limits on total header size or individual fields; sending huge JSON blobs, oversized JWTs, or long ID lists can trigger `400`, `431 Request Header Fields Too Large`, or gateway errors.
- **Multiplicity:** if a field allows one value, set it once; if multiple values are supported, define exact joining rules, ordering, and parsing. Header names are case-insensitive.
- **Never trust by default:** clients can send forged `X-Tenant-ID` or `X-Role` headers; the server must verify details against trusted credentials/identity. Never treat an "internal" header as security proof unless ingress strips or controls untrusted values.
- **Forwarding:** gateways must have allow/deny or regeneration policies for headers. Never blindly forward all inbound headers to every outbound API.
- **Caching and request signing:** if responses vary by a custom header, evaluate `Vary` and caching behavior. If an API uses HTTP signatures, follow the exact protocol's canonicalization without arbitrarily altering casing, order, or values.

**Headers are not a place to hide secrets.** Even over HTTPS, proxies/gateways performing TLS termination can read headers as part of their role; access logs and traces may record headers if filtering is misconfigured. Apply explicit redaction policies for sensitive data.

### 6.3. Watch Out for Headers That "Look Like Metadata but Belong to the Connection"

In HTTP/1.1, `Connection` and the fields it lists apply to the **current hop**, and must not be forwarded automatically to the next hop. HTTP/2 prohibits most HTTP/1.1 connection-specific headers. Thus:

```text
Application A -> Proxy B -> Server C
               hop 1       hop 2
```

The two hops can have separate connection pools, HTTP versions, and TLS sessions. A system may **propagate** `X-Correlation-ID` per contract, but must never use the same mechanism to forward `Connection` or `Proxy-Authorization` arbitrarily.

## 7. JDK `HttpClient` Practice: Setting Per-Request Headers Properly

Java 11+ example using JDK `HttpClient`. The endpoint and data in this example are hypothetical; the code merely illustrates how to construct the call without requiring a live request.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;

public final class CatalogApi {
    private static final String CORRELATION_HEADER = "X-Correlation-ID";

    // Reuse the HTTP client; do not create a new one per request.
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String fetchProduct(long productId, String accessToken,
                               String correlationId)
            throws IOException, InterruptedException {

        if (productId <= 0) {
            throw new IllegalArgumentException("Invalid product ID");
        }
        // Accept only correlation IDs matching this example's convention.
        String cid = correlationId != null
                && correlationId.matches("[A-Za-z0-9._-]{1,64}")
                ? correlationId
                : UUID.randomUUID().toString();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://catalog.example.test/v1/products/" + productId))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .setHeader("User-Agent", "inventory-sync/1.4")
                .setHeader("Authorization", "Bearer " + accessToken)
                .setHeader(CORRELATION_HEADER, cid)
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 200) {
            return response.body();
        }
        if (response.statusCode() == 401) {
            throw new IOException(
                    "Catalog authentication failed (correlation=" + cid + ")");
        }
        throw new IOException(
                "Catalog HTTP " + response.statusCode()
                + " (correlation=" + cid + ")");
    }
}
```

Explaining the boundaries:

- **The application** is responsible for supplying a valid token, deciding whether to retry, and mapping errors to business logic. Never log `accessToken`.
- **`HttpRequest.Builder.header(...)`** appends a value; **`setHeader(...)`** replaces values of the same name already in the builder. Pick one consistently per field contract.
- **`HttpClient`** can reuse connections; `connectTimeout` bounds new connections, and `HttpRequest.timeout` applies to the request per JDK behavior. Neither replaces an overall workflow deadline across multiple calls and retries.
- **`HttpClient.send()`** normally returns an `HttpResponse` for HTTP 401/403/429/5xx; it does not throw exceptions by default solely on error statuses. Transport errors, timeouts, and thread interruptions are handled via exception branches.
- **Redirects are disabled** to prevent accidentally forwarding requests with credentials to another target; if redirects are needed, define an allowlist, credential scope, and test host-switching scenarios.
- Checking the correlation ID is an example to reduce log injection risk, yet **valid format does not make an externally supplied ID trustworthy**. At ingress, enforce a policy to reissue or tag its origin.

In production, `accessToken` should come from a credential provider/token manager with expiration and refresh management. Never embed tokens in exceptions, or use a token as a correlation ID.

## 8. Spring `RestClient`: Separating Default and Per-Request Headers

In a Spring Framework 6.1+ application with `RestClient`, **application-fixed** headers like `User-Agent` can be configured when building the client. Credentials and correlation IDs must be resolved **per request or appropriate context**, especially when calling on behalf of multiple tenants/users.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;

public final class SpringCatalogApi {
    private final RestClient rest = RestClient.builder()
            .baseUrl("https://catalog.example.test")
            .defaultHeader(HttpHeaders.USER_AGENT, "inventory-sync/1.4")
            .defaultHeader(HttpHeaders.ACCEPT, "application/json")
            .build();

    public String fetchProduct(long productId, String accessToken,
                               String correlationId) {
        return rest.get()
                .uri("/v1/products/{id}", productId)
                .headers(headers -> {
                    headers.setBearerAuth(accessToken);
                    headers.set("X-Correlation-ID", correlationId);
                })
                .retrieve()
                .body(String.class);
    }
}
```

**Key points to note:**

- `headers.setBearerAuth(accessToken)` constructs `Authorization: Bearer ...`. Do not pass a string that already starts with `Bearer ` into this method.
- `defaultHeader` is for values that stay constant across requests. **Never set a single user's token or correlation ID** as a default header on a shared client.
- `retrieve()` applies Spring's default error status handling; many HTTP 4xx/5xx responses raise exceptions instead of returning a `String` as in the JDK example. Test `401`, `403`, `429`, and `503` mapping per application policy.
- The underlying request factory determines proxy, TLS, connection pool, and timeout behavior. Configure transport explicitly in deployment; fluent APIs do not guarantee built-in retries, tracing, or proper timeouts.

The example shows how to set headers; in production, validate `correlationId` at ingress, apply timeouts, and handle errors before dispatching. When attaching headers automatically, you can use an interceptor, provided it respects credential scope and only propagates allowed metadata to authorized downstreams.

## 9. Spring `WebClient`: Headers in a Reactive Chain

`WebClient` supports request construction via a reactive API. Metadata principles stay the same: a fixed `User-Agent` can live on the builder, while tokens and correlation IDs vary per request.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveCatalogApi {
    private final WebClient web = WebClient.builder()
            .baseUrl("https://catalog.example.test")
            .defaultHeader(HttpHeaders.USER_AGENT, "inventory-sync/1.4")
            .build();

    public Mono<String> fetchProduct(long id, String accessToken,
                                     String correlationId) {
        return web.get()
                .uri("/v1/products/{id}", id)
                .headers(headers -> {
                    headers.setBearerAuth(accessToken);
                    headers.set("X-Correlation-ID", correlationId);
                    headers.set(HttpHeaders.ACCEPT, "application/json");
                })
                .retrieve()
                .bodyToMono(String.class);
    }
}
```

Here `Mono` describes a result emitted upon subscription; **never call `block()` arbitrarily on a reactive event loop**. If the correlation ID is pulled automatically from Reactor Context or tracing context, context retrieval must align with **subscription time**. Passing parameters explicitly clarifies scope; when adding automatic filters, test context propagation across callbacks, retries, and schedulers.

`WebClient.retrieve()` also maps error statuses per Spring WebFlux conventions. If you need to inspect status/headers before classifying an error, consider `exchangeToMono` per your application contract. Using reactive APIs by itself does not make credentials safer, nor does it automatically generate valid correlation IDs or safe retries.

### Responsibility Comparison Across the Three APIs

| Concern | JDK `HttpClient` | `RestClient` | `WebClient` |
| --- | --- | --- | --- |
| Setting headers | `header` / `setHeader` | `header` / `headers`; `defaultHeader` | `header` / `headers`; `defaultHeader` |
| Bearer token | Build `Authorization: Bearer ...` per contract | Convenient `HttpHeaders.setBearerAuth` | Convenient `HttpHeaders.setBearerAuth` |
| Fixed User-Agent | Configured on each `HttpRequest` or wrapper | Can use `defaultHeader` | Can use `defaultHeader` |
| Dynamic Correlation ID | Per-request builder | Per-request headers/appropriate interceptor | Per-request headers/filter with context propagation |
| Default 4xx/5xx | `send` returns status for app to handle | `retrieve` typically throws an exception | `retrieve` typically emits an error signal |
| Timeouts, pooling, proxy | Per JDK implementation and client config | Per request factory/transport | Per connector/transport |
| Return style | Synchronous `send` or `CompletableFuture` | Synchronous | Reactive `Mono`/`Flux` |

**Do not mistake illustrative examples for complete implementations:** each approach still requires error contracts, authentication/token refresh, timeouts/deadlines, safe retries, logging/tracing, and tests against real transport.

## 10. Security and Operational Risks Often Overlooked

### 10.1. Sensitive Header Leakage via Logs or Redirects

Never log all request headers and only scrub passwords in the body. APM systems, HTTP interceptors, reverse proxies, or gateways can record `Authorization`, `Proxy-Authorization`, `Cookie`, `X-API-Key`, and custom secret headers.

**Recommended logging policy:**

- Log selectively: method, route template (without PII), downstream name, status, latency, sanitized correlation/trace ID, and attempt count.
- Redact or mask credential values, session cookies, and sensitive custom headers at **every logging layer**.
- Never put tokens, full JWTs, email addresses, or user identifiers into metric tags; avoid cardinality explosions and data leaks.
- When following redirects, especially **cross-origin**, verify which headers the HTTP client sends to the new host and whether redirects should be disallowed.
- When sending requests through a proxy, identify which proxies can see headers after TLS termination and where redaction applies.

### 10.2. Header Injection and Untrusted Sources

Never let user-entered values or unvalidated inbound headers flow directly into outbound headers. A value containing CR/LF can cause request construction errors or injection risks in poorly written parsers. Modern HTTP libraries check syntax, yet **validation and length limits** are still needed at business boundaries.

For example, a sender passes self-declared headers:

```http
X-Tenant-ID: admin
X-Correlation-ID: fake-root
X-Role: superuser
```

These headers **have no authority to prove anything on their own**. Gateways/servers must regenerate authenticated claims or cross-check against trusted identities. When environments use `Forwarded` or `X-Forwarded-For` to identify client IPs, trust them only according to an allowlist of trusted proxies and ingress normalization policies.

### 10.3. Retries, Token Replacement, and Correlation IDs

| Case | Header Recommendation |
| --- | --- |
| Retry GET on `503` | Keep the logical operation's correlation ID; assign separate attempt/span metadata to distinguish tries; respect total deadline |
| Expired token causes `401` | After a valid refresh, a **bounded** new request with fresh credentials may be issued; never retry infinitely |
| POST creating a transaction loses response | Do not resend by default; use `Idempotency-Key` if supported by API and query status when needed |
| Gateway returns `429` | Inspect `Retry-After` if present; apply backoff/jitter and cap total attempts |
| Redirect to another domain | Never blindly forward `Authorization`/custom secrets; enforce an allowlist policy and test it |
| Service receives inbound request and calls external API | Do not copy all inbound headers; select the right credentials and metadata for the downstream |

**A correlation ID does not replace an idempotency key.** If the server does not persist state by `Idempotency-Key`, adding that header on the client does not make POST safe to retry.

### 10.4. Headers Do Not Guarantee Security Across the Entire Network Path

HTTPS secures TLS connections per segment. If TLS terminates at a gateway and a new connection opens to upstream, the gateway can inspect headers as part of its role. Define trust boundaries, certificate verification, and authentication mechanisms for each hop. Just because a header arrives intact does not mean the caller knows exactly which server received it, especially behind reverse proxies, load balancers, or service meshes.

## 11. Handling HTTP Errors: Observable Without Leaking Secrets

Suppose a request returns `401` from a gateway, `403` from an origin, or `504` because the gateway timed out waiting on upstream. Correlation headers help locate related records, yet status codes **do not always prove** which tier produced the error. Cross-check access logs, traces, and per-hop metadata.

| Symptom | Possible Source | Investigation Steps |
| --- | --- | --- |
| `401` after deployment | Missing/expired token, wrong audience, gateway policy change | Check challenge headers, identity config, expiry; log error codes, never tokens |
| `403` for only one tenant | Different permissions/tenant scope | Compare permissions from the authenticated source, not just client-sent `X-Tenant-ID` |
| `407` in a corporate network | Outbound proxy requires credentials | Check proxy config and `Proxy-Authenticate` |
| `429` spike for one client version | Rate limit or overly aggressive client retries | Group requests by **sanitized** `User-Agent`, downstream, status, and retry count |
| `431` or `400` when adding tracing/custom metadata | Oversized headers, syntax error, too many values | Measure total header size, cap fields, remove redundant metadata |
| Logs fail to link between two services | ID missing, overwritten, or context not propagated | Verify the actual correlation ID and `traceparent` at every hop |
| Client times out while origin still processes | Slow hop or lost response | Correlate request/attempt/span; never assume the operation did not execute |
| Fails only on HTTP/2 | Header contains fields invalid in HTTP/2 or transport difference | Inspect pseudo-headers, connection-specific fields, proxy and client settings |

**For effective operations**, logs should include at least: timestamp, downstream name, normalized route, method, status or exception type, latency, validated correlation/trace ID, and attempt number. Metrics should use bounded cardinality sets; avoid making every correlation ID a metric label since values grow without bound.

## 12. Multi-Layer Header Testing Strategy

A test that merely asserts `builder.header(...)` was called is insufficient. Run tests against a **local HTTP server** to observe the actual headers after passing through URI builders, interceptors/filters, and transport.

### 12.1. Core Test Matrix

| Scenario | Verification Expectation |
| --- | --- |
| Valid access token | Test server receives **exactly one** `Authorization: Bearer ...` at the intended endpoint |
| Missing credential | Does not emit `Bearer null` or an empty token; fails with a clear configuration/auth error |
| `401` with `WWW-Authenticate` | Error handler classifies properly; if refreshing tokens, retries are bounded |
| `403` | Does not pointlessly retry unchanged; preserves ID for investigation |
| `407` from test proxy | Origin credentials are never copied into `Proxy-Authorization` |
| Default User-Agent | All expected requests carry the same name/version without PII |
| Valid ingress Correlation ID | Preserved/propagated per policy, appearing in logs and downstream calls |
| Missing, oversized, or CR/LF ID | Regenerated or rejected per rules, preventing injection/log corruption |
| Two parallel requests for two tenants | Tokens, correlation IDs, and tenant headers never bleed between requests |
| Multiple retries | Keeps logical ID, distinguishes attempts, respects deadline |
| Redirect to host outside allowlist | Never leaks Bearer tokens or custom secrets |
| Spoofed `X-Tenant-ID` | Server does not rely on self-declared headers to bypass permissions |
| Differently cased header name | Reads the field correctly under case-insensitive semantics |
| Server enforces header size limit | Client handles `431` or connection failure cleanly |
| Proxy/gateway and HTTP/2 | Forwards only allowed headers; does not send invalid connection-specific headers |
| Logging/tracing | Credential values never appear in logs, metrics, or span attributes |

To avoid flaky tests, use a mock HTTP server or controllable proxy rather than depending on the public Internet. Adapter unit tests verify error mapping; integration tests must verify headers **on the wire** over real transport. When testing TLS/proxies, use dedicated test certificates and credentials, and never disable TLS verification in production.

### 12.2. Example Header Test Using Java `HttpServer`

The following test uses `jdk.httpserver` to inspect the actual request received at a local server. The token `demo-only` is dummy test data; never use real credentials.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class RequestHeadersTest {
    @Test
    void sendsAuthUserAgentAndCorrelation() throws Exception {
        var seenAuth = new AtomicReference<String>();
        var seenAgent = new AtomicReference<String>();
        var seenCorrelation = new AtomicReference<String>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/probe", exchange -> {
            var headers = exchange.getRequestHeaders();
            seenAuth.set(headers.getFirst("Authorization"));
            seenAgent.set(headers.getFirst("User-Agent"));
            seenCorrelation.set(headers.getFirst("X-Correlation-ID"));
            exchange.sendResponseHeaders(204, -1);
            exchange.close();
        });

        server.start();
        try {
            URI uri = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/probe");
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .header("Authorization", "Bearer demo-only")
                    .header("User-Agent", "test-client/1.0")
                    .header("X-Correlation-ID", "test-corr-001")
                    .GET()
                    .build();

            HttpResponse<Void> response = HttpClient.newHttpClient()
                    .send(request, HttpResponse.BodyHandlers.discarding());

            assertEquals(204, response.statusCode());
            assertEquals("Bearer demo-only", seenAuth.get());
            assertEquals("test-client/1.0", seenAgent.get());
            assertEquals("test-corr-001", seenCorrelation.get());
        } finally {
            server.stop(0);
        }
    }
}
```

This illustrative test uses **JUnit Jupiter** and the `jdk.httpserver` module (if your build environment requires module declarations). It does not yet test TLS/proxies, log redaction, redirect controls, or context propagation; those scenarios require additional tests at the corresponding integration layers.

### 12.3. Practice Exercise: Cross-Tenant Header Leakage Bug

A Spring application has a service shared between two tenants. A developer writes:

```java
RestClient shared = RestClient.builder()
        .baseUrl("https://partner.example.test")
        .defaultHeader("Authorization", "Bearer " + tokenForTenantA)
        .defaultHeader("X-Correlation-ID", currentRequestId)
        .build();
```

Then the service uses `shared` for both tenant A and tenant B.

**Questions:**

1. What problems can those two default values cause when tenant B uses the client?
2. Which headers should be **fixed** on the builder, and which should be **per-request**?
3. If calling the API through a corporate gateway returns `407`, should `Authorization` be replaced with proxy credentials?
4. When a request gets `503` and retries twice, which correlation ID should be preserved and which attempt metadata should be recorded?
5. Write three tests: preventing cross-tenant token leaks, preventing header leaks on cross-host redirects, and ensuring logs mask tokens.

**Solution hints:** `User-Agent` can be a default header for the same application version; tokens and correlation IDs must come from **each request's proper context**. `Proxy-Authorization` is the forward proxy's own credential. Keep a shared correlation ID for the logical operation and tag attempts for investigation. If replacing a token on `401`, enforce a bounded refresh policy and guarantee credentials are not sent to unintended hosts.

## 13. Pre-Production Header Checklist

- [ ] `Authorization` uses the right scheme, audience/scope, and credential source; tokens are never hard-coded or logged.
- [ ] Distinguished `Authorization`, `Proxy-Authorization`, `WWW-Authenticate`, and `Proxy-Authenticate`.
- [ ] `User-Agent` describes software/version concisely, contains no secrets, and is never used as an auth mechanism.
- [ ] Correlation IDs have consistent policies for generation, acceptance, length/character validation, propagation, logging, and retries.
- [ ] Uses `traceparent`/`tracestate` per W3C Trace Context when tracing is enabled; never fabricates trace context or equates trace IDs with idempotency keys.
- [ ] Every custom header has a defined contract for name, format, multiplicity, trusted source, limits, lifecycle, and forwarding.
- [ ] Never copies all inbound headers to outbound APIs; verifies tenant/role from a trusted identity source.
- [ ] Never sends credentials to unauthorized hosts via redirects; TLS and proxy settings are configured and tested.
- [ ] Retries and token refreshes are bounded, respect deadlines, and align with request idempotency.
- [ ] Handles 401/403/407/429/431/5xx and network errors; separates HTTP error responses from timeouts/connection failures.
- [ ] Sensitive headers are masked from logs, metrics, traces, and exceptions at both client and gateway.
- [ ] Includes integration tests over real HTTP transport, concurrency tests, and proxy/gateway tests when required by architecture.

**Key takeaway:** `Authorization` proves permission to use a resource under an accepted authentication scheme; `User-Agent` is self-reported software info; **correlation IDs** link activities and logs without granting permissions; **custom headers** carry only the semantics agreed upon and protected by both sides. Designing a reliable HTTP client requires controlling **which headers are created, for whom, from which trusted source, for how long, and across which hops**.
