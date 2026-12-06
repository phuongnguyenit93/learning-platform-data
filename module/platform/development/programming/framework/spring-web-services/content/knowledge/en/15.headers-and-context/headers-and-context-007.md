# TransportContext and Accessing Transport Information When Needed

## Learning Objectives

Within the **Headers and Context** chapter of the **SPRING_WEB_SERVICES** module, this lesson clarifies how Spring Web Services (Spring-WS) exposes information from the **underlying transport** beneath a SOAP message, particularly in SOAP/HTTP applications running on a Servlet container.

After this lesson, you will be able to:

1. Distinguish **SOAP Envelope/Header**, **HTTP headers**, **MessageContext**, **TransportContext**, and **SecurityContext** by their proper responsibilities.
2. Use `TransportContextHolder.getTransportContext()`, `TransportContext.getConnection()`, and `HttpServletConnection` to access `HttpServletRequest` or `HttpServletResponse` when truly needed.
3. Safely read metadata such as peer address, HTTP method, request URI, and correlation headers while understanding the limits and true semantics of each value.
4. Avoid `NullPointerException`/`ClassCastException` when transport context is absent, when not running over HTTP Servlet, or inside unit tests.
5. Design an adapter/interceptor encapsulating transport metadata access rather than injecting `HttpServletRequest` into domain services or handling it directly inside every SOAP endpoint.
6. Understand thread-bound context mechanics, request lifecycles, async task impacts, and the risks of passing `TransportContext` across threads.
7. Distinguish client/gateway self-declared metadata from **authenticated identity**, never using `X-Forwarded-For` or `X-User-Id` as proof for authorization.
8. Write unit tests for transport-reading layers and integration tests for SOAP endpoints, HTTP gateways, TLS/mTLS, and WS-Security within each test's proper scope.

## 1. Why Does a SOAP Service Sometimes Still Need HTTP Information?

In **contract-first** SOAP design, operations and payloads are described in **WSDL/XSD**, and clients/servers exchange SOAP messages per contract. Spring-WS strives to keep business processing **transport-agnostic**: the same message semantics can be exchanged over HTTP or another transport if the stack and deployment support it.

In enterprise operations, however, you may need to:

- Read the **peer address** for incident investigation or security analysis, while understanding proxy behavior.
- Inspect **request URI, HTTP method**, or Servlet details to verify gateway configuration or observability.
- Read a **correlation ID** from a partner-sent HTTP header, validate its format, and link it to server traces.
- Add an **HTTP response header** such as `X-Request-ID` for client-side troubleshooting.
- Access **connection** or **transport** metadata for specialized integration adapters.
- Distinguish errors occurring at **HTTP/TLS transport** from business errors returned via **SOAP Fault**.

Spring-WS provides **`TransportContext`** for this purpose. Yet it is a **controlled escape hatch out of the SOAP abstraction**, not the default way to read business data or make authorization decisions.

### 1.1. Easily Confused Example

Suppose a client sends:

```http
POST /ws/orders HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
X-Correlation-ID: client-req-000042
X-Tenant-ID: tenant-a
```

and SOAP Body:

```xml
<ord:GetOrderRequest xmlns:ord="urn:example:orders:v1">
    <ord:orderId>ORD-000042</ord:orderId>
</ord:GetOrderRequest>
```

These values **do not carry the same semantics**:

- `SOAPAction` is SOAP/HTTP binding metadata that may serve as a routing hint.
- `X-Correlation-ID` is a client-supplied tracing label; by itself it **proves no identity**.
- `X-Tenant-ID` is client-declared, **insufficient to grant access** to tenant-a data.
- `GetOrderRequest` is an **XSD** business element usable for routing via `@PayloadRoot`.
- Authenticated identity must come from a **trusted security boundary** such as mTLS/WS-Security/verified tokens, followed by application-level authorization.

## 2. Four Common Context Types

| Component | Holds or Represents | Typical Access Path | Should Never Be Used As |
| --- | --- | --- | --- |
| **SOAP Header** | WS-Security, WS-Addressing, per-namespace SOAP metadata | `SoapMessage.getSoapHeader()`, SOAP-specific APIs, interceptors | HTTP headers or unverified proof of permissions |
| **`MessageContext`** | Request/response `WebServiceMessage` and per-exchange properties | Passed to `EndpointInterceptor` and dispatcher components | Default container for HTTP Servlet details or security principals |
| **`TransportContext`** | Active `WebServiceConnection` at the transport layer | `TransportContextHolder.getTransportContext()` → `getConnection()` | Default authn/authz source; business data |
| **Servlet request/response** | HTTP method, URI, peer address, headers, status, and response headers | Via `HttpServletConnection` in SOAP/HTTP servlet, or Servlet Filter | Replacement for reading SOAP Body and WS-Security checks |
| **Authenticated security context** | Verified principal/claims per security config | Trusted security context/provider in app architecture | Copied directly from self-declared headers |

**Relationship:** A `MessageContext` represents the SOAP exchange at the message level; `TransportContext` exposes the **underlying connection** when available. Both coexist in many calls yet are **not identical**.

### 2.1. Processing Layer Diagram

```mermaid
flowchart TD
    Client["SOAP client"] --> Proxy["HTTPS gateway / reverse proxy"]
    Proxy --> Servlet["Servlet container / MessageDispatcherServlet"]
    Servlet --> Conn["HttpServletConnection"]
    Conn --> TC["TransportContext"]
    Conn --> MSG["WebServiceMessage / MessageContext"]
    MSG --> Dispatcher["MessageDispatcher"]
    Dispatcher --> Mapping["EndpointMapping"]
    Mapping --> Interceptors["EndpointInterceptor: schema, security, tracing"]
    Interceptors --> Adapter["EndpointAdapter + JAXB"]
    Adapter --> Endpoint["@Endpoint / @PayloadRoot"]
    Endpoint --> Service["Application service / domain"]
    TC -. "Access only when truly needed" .-> Interceptors
    TC -. "Transport adapter, keep out of domain" .-> Endpoint
    Security["Verified security identity"] --> Service
```

Dashed arrows depict **optional context access**, not a requirement for every endpoint to use `TransportContext`. The primary business flow remains **SOAP payload → JAXB → application service**.

## 3. Core `TransportContext` APIs

### 3.1. `TransportContextHolder`

Spring-WS provides:

```java
org.springframework.ws.transport.context.TransportContextHolder
```

Key methods:

```java
TransportContext context =
        TransportContextHolder.getTransportContext();

TransportContextHolder.setTransportContext(context);
```

- `getTransportContext()` returns the context bound to the **current thread**, or `null` if none exists.
- `setTransportContext(...)` binds a context to the thread; passing `null` clears the binding in **tests/context-management frameworks**.
- During normal requests, **Spring-WS transport infrastructure** manages the context. Endpoint code should not bind arbitrary contexts just "for convenience".

**Lifecycle warning:** API documentation notes that the context is thread-bound and may be **inherited by child threads**. This does not mean you can retain or reuse the connection/`HttpServletRequest` in a background job. The message and request/response belong to the **request lifecycle** and may be finished or closed by the time a background thread uses them.

### 3.2. `TransportContext`

Interface:

```java
package org.springframework.ws.transport.context;

public interface TransportContext {
    WebServiceConnection getConnection();
}
```

This snippet abbreviates the interface signature. `TransportContext` itself does not have `getHeader("X-...")` or `getRemoteAddr()`. You obtain `WebServiceConnection` and handle it according to the **actual connection type**.

### 3.3. `WebServiceConnection`

`WebServiceConnection` is Spring-WS's transport abstraction with low-level methods such as:

```java
URI getUri() throws URISyntaxException;
void send(WebServiceMessage message) throws IOException;
WebServiceMessage receive(WebServiceMessageFactory factory)
        throws IOException;
boolean hasError() throws IOException;
String getErrorMessage() throws IOException;
void close() throws IOException;
```

These signatures are listed strictly for API recognition; **never call `send/receive/close` manually** inside an endpoint managed by `MessageDispatcher`. Doing so can corrupt the SOAP response lifecycle or streams used by the framework.

A connection may be:

- **`HttpServletConnection`**: server-side Spring-WS running on the Servlet API.
- **`HttpExchangeConnection`**: HTTP server in a non-Servlet environment.
- **HTTP client connections** such as `HttpUrlConnection` or `HttpComponents5Connection` when calling external services.
- **JMS connections** when exchanging messages over JMS.
- Other implementations depending on transport config, Spring-WS version, and dependencies.

Therefore, `WebServiceConnection` is **not always an `HttpServletConnection`**.

### 3.4. `HttpServletConnection`

When the active transport is Spring-WS SOAP/HTTP servlet, the class:

```java
org.springframework.ws.transport.http.HttpServletConnection
```

provides key APIs:

```java
HttpServletRequest getHttpServletRequest();
HttpServletResponse getHttpServletResponse();

Iterator<String> getRequestHeaderNames() throws IOException;
Iterator<String> getRequestHeaders(String name) throws IOException;

void addResponseHeader(String name, String value)
        throws IOException;
```

With **Spring-WS 4.x**, `HttpServletRequest` and `HttpServletResponse` are **`jakarta.servlet.http.*`** types. Legacy code using `javax.servlet.http.*` is not directly compatible.

**Never instantiate `HttpServletConnection` with `new` inside endpoints:** its constructor is not a public API for applications to build real transports. The framework creates the proper connection; in unit tests, **mock the interface/class** instead of constructing a real connection.

## 4. Safe, Type-Checked Access to HTTP Requests

### 4.1. Minimal Example in an Endpoint or Interceptor

Type-safe access with Java 17+:

```java
import jakarta.servlet.http.HttpServletRequest;

import org.springframework.ws.transport.WebServiceConnection;
import org.springframework.ws.transport.context.TransportContext;
import org.springframework.ws.transport.context.TransportContextHolder;
import org.springframework.ws.transport.http.HttpServletConnection;

TransportContext context =
        TransportContextHolder.getTransportContext();

if (context != null) {
    WebServiceConnection connection = context.getConnection();

    if (connection instanceof HttpServletConnection servletConnection) {
        HttpServletRequest request =
                servletConnection.getHttpServletRequest();

        String peerAddress = request.getRemoteAddr();
        String httpMethod = request.getMethod();
        String requestPath = request.getRequestURI();
        String correlationHeader =
                request.getHeader("X-Correlation-ID");

        // Use as metadata/observability after validation.
        // DO NOT treat correlationHeader or peerAddress as identity.
    }
}
```

This snippet assumes execution **within a request scope** managed by Spring-WS. In unit tests calling methods directly, `TransportContextHolder.getTransportContext()` can return `null`. If invoked over JMS transport, the type check fails and no `HttpServletRequest` exists.

### 4.2. Why Avoid Unchecked Casts?

**Unsafe:**

```java
HttpServletConnection connection =
        (HttpServletConnection)
        TransportContextHolder.getTransportContext().getConnection();
```

There are at least two failure modes:

1. `getTransportContext()` can return `null` → `NullPointerException`.
2. The connection can be JMS or another HTTP client type → `ClassCastException`.

**Safer:** check `null`, check `instanceof`, and **define a clear strategy when transport is unavailable**: omit optional metadata, or fail loudly on misconfiguration if the application strictly requires Servlet execution.

### 4.3. What Does `getRemoteAddr()` Mean?

`HttpServletRequest.getRemoteAddr()` typically returns the **network address of the peer directly connected to the servlet container**. If requests traverse a reverse proxy or gateway, this value can be the **proxy's address**, not the end user's IP.

Never infer:

```text
getRemoteAddr() == end user's IP
getRemoteAddr() == authenticated identity
getRemoteAddr() == authorized tenant
```

All of those conclusions are **unwarranted**. IP addresses may aid observability or a properly engineered network control layer, yet **cannot replace authentication/authorization for SOAP operations and data**.

## 5. Extracting Metadata via a Small, Testable Adapter

To avoid calling `TransportContextHolder` directly in every `@Endpoint`, create a dedicated abstraction.

### 5.1. Immutable DTO Holding a Snapshot

**`HttpRequestSnapshot.java`**

```java
package com.example.orders.soap.transport;

import java.util.Optional;

public record HttpRequestSnapshot(
        String peerAddress,
        String method,
        String requestPath,
        Optional<String> clientCorrelationId) {
}
```

`Optional<String>` expresses that the client header may be absent or malformed. `peerAddress`, `method`, and `requestPath` are purely metadata; do not retain `HttpServletRequest`, streams, or connections.

### 5.2. Interface for Callers

**`RequestTransportReader.java`**

```java
package com.example.orders.soap.transport;

import java.util.Optional;

public interface RequestTransportReader {
    Optional<HttpRequestSnapshot> readCurrentHttpRequest();
}
```

Benefit: endpoints or interceptors depend on a **boundary interface**, not directly on `TransportContextHolder`. Unit tests can supply a fake reader.

### 5.3. Implementation Reading from Spring-WS Transport

**`SpringWsRequestTransportReader.java`**

```java
package com.example.orders.soap.transport;

import java.util.Optional;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Component;
import org.springframework.ws.transport.WebServiceConnection;
import org.springframework.ws.transport.context.TransportContext;
import org.springframework.ws.transport.context.TransportContextHolder;
import org.springframework.ws.transport.http.HttpServletConnection;

@Component
public final class SpringWsRequestTransportReader
        implements RequestTransportReader {

    @Override
    public Optional<HttpRequestSnapshot> readCurrentHttpRequest() {
        TransportContext context =
                TransportContextHolder.getTransportContext();

        if (context == null) {
            return Optional.empty();
        }

        WebServiceConnection connection = context.getConnection();

        if (!(connection instanceof HttpServletConnection servlet)) {
            return Optional.empty();
        }

        HttpServletRequest request = servlet.getHttpServletRequest();
        if (request == null) {
            return Optional.empty();
        }

        return Optional.of(new HttpRequestSnapshot(
                request.getRemoteAddr(),
                request.getMethod(),
                request.getRequestURI(),
                sanitizeCorrelationId(
                        request.getHeader("X-Correlation-ID"))));
    }

    private static Optional<String> sanitizeCorrelationId(String raw) {
        if (raw == null || !raw.matches("[A-Za-z0-9._-]{1,64}")) {
            return Optional.empty();
        }
        return Optional.of(raw);
    }
}
```

Explanation:

- **`Optional.empty()`** means no HTTP Servlet request exists in the current context; never fabricate a dummy `HttpServletRequest`.
- `instanceof` avoids assuming the transport type.
- Never call `request.getInputStream()` to re-read the SOAP Envelope; the framework owns that stream.
- The correlation ID restricts characters and length to mitigate log injection or log flooding. Even when syntactically valid, it remains **client-sent data**.
- Never store the entire `HttpServletRequest` in the record or cache; the snapshot holds selected values without keeping connections alive beyond the request.

**Conditions:** this example uses Java 17+ and the Jakarta Servlet API compatible with Spring-WS 4.x; on older stacks, verify the corresponding API/namespace. Place the classes into **three Java files** matching each section heading.

### 5.4. When to Return Optional vs Fail Fast?

| Requirement | Reasonable Behavior |
| --- | --- |
| Collecting optional peer IP for debugging | Return `Optional.empty()` if context lacks HTTP. |
| Running endpoint unit tests without Servlet | Fake reader returns sample metadata or `Optional.empty()`. |
| Service strictly requires SOAP/HTTP Servlet | Enforce at config/transport boundary; fail clearly if misconfigured. |
| Authentication policy requires mTLS cert | **Never** treat `Optional.empty()` as "low-privilege anonymous caller"; security layer must fail closed per policy. |
| Task running over JMS | Never force HTTP connection type; use a transport-specific adapter or omit HTTP metadata. |

An important rule: **optional metadata may be absent**, but **mandatory security proof must never "default to valid" when absent**.

## 6. Where Should Transport Metadata Be Used to Keep Endpoints Clean?

In contract-first Spring-WS, endpoints should focus on JAXB requests/responses and use cases.

Example `OrderEndpoint`:

```java
@Endpoint
public class OrderEndpoint {

    private static final String NS = "urn:example:orders:v1";

    private final OrderLookupService service;
    private final OrderSoapMapper mapper;

    public OrderEndpoint(
            OrderLookupService service,
            OrderSoapMapper mapper) {
        this.service = service;
        this.mapper = mapper;
    }

    @PayloadRoot(namespace = NS, localPart = "GetOrderRequest")
    @ResponsePayload
    public GetOrderResponse getOrder(
            @RequestPayload GetOrderRequest request) {
        return mapper.toResponse(
                service.findById(request.getOrderId()));
    }
}
```

This endpoint skeleton assumes JAXB classes and services exist. **`TransportContext` is unnecessary** when an operation only needs business data and security-layer identity.

When request tracing is needed, you can:

1. Use an **`EndpointInterceptor`** to handle shared correlation/observability across operations.
2. Use **`RequestTransportReader`** inside a transport-aware adapter component.
3. Pass a **filtered** metadata DTO into audit/tracing components if required; never pass raw servlet requests into the domain.
4. Use organization-approved observability/security solutions instead of reinventing them per endpoint.

### 6.1. When May an Endpoint Read Transport Data?

Occasionally an operation needs specific communication metadata, such as a partner requiring the request correlation ID in audit logs. The endpoint can then invoke a designed **application-facing abstraction**, such as `RequestTraceProvider.currentTrace()`.

However, avoid:

- Making `HttpServletRequest` a direct dependency of domain services.
- Reading `X-Tenant-ID` and granting permissions because "the header came from `TransportContext`".
- Depending on `TransportContextHolder` inside entities, repositories, or scheduled jobs.
- Storing `WebServiceConnection` as a field on a singleton `@Endpoint`.
- Forcing every use case to know about HTTP even when the SOAP contract also runs over JMS.

Keeping transport-specific code **at the application edge** makes unit testing and Spring-WS upgrades far easier.

## 7. `MessageContext` Is Not `TransportContext`

Seeing "Context" in both names leads some developers to think they hold the same metadata. That is incorrect.

### 7.1. `MessageContext`

Spring-WS `MessageContext` holds:

```java
WebServiceMessage getRequest();
WebServiceMessage getResponse();
boolean hasResponse();

Object getProperty(String name);
void setProperty(String name, Object value);
```

This API summary highlights its purpose. With `MessageContext`, interceptors work with SOAP request/response messages and pass properties across steps of a single invocation.

### 7.2. `TransportContext`

`TransportContext` provides:

```java
WebServiceConnection getConnection();
```

It binds to the transport connection and **does not directly expose JAXB payloads or SOAP Headers**.

### 7.3. Proper Usage Examples

```text
Need: verify SOAP Header wsse:Security
    → SOAP message + WSS4J security interceptor.

Need: validate SOAP Body request against XSD
    → Payload validation interceptor.

Need: know which peer IP sent the request
    → TransportContext + HttpServletConnection,
      treating IP strictly as metadata, not identity.

Need: share trace ID across interceptors in the same request
    → MessageContext property or compatible tracing context.

Need: determine tenant permissions
    → Authenticated principal + authorization service,
      not raw HTTP headers.
```

## 8. Distinguishing SOAP Headers and HTTP Headers

A SOAP/HTTP request has **at least two header layers**.

### 8.1. HTTP Headers Are Part of Transport

```http
POST /ws/orders HTTP/1.1
Host: api.example.com
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
X-Correlation-ID: partner-request-42
```

These are **HTTP** metadata. `X-Correlation-ID` can be read with `HttpServletRequest.getHeader(...)` during servlet processing.

### 8.2. SOAP Headers Live Inside the XML Envelope

```xml
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsa="http://www.w3.org/2005/08/addressing"
    xmlns:ord="urn:example:orders:v1">
    <soap:Header>
        <wsa:Action soap:mustUnderstand="1">
            urn:example:orders:v1/GetOrder
        </wsa:Action>
    </soap:Header>
    <soap:Body>
        <ord:GetOrderRequest>
            <ord:orderId>ORD-000042</ord:orderId>
        </ord:GetOrderRequest>
    </soap:Body>
</soap:Envelope>
```

`wsa:Action` is a WS-Addressing **SOAP Header**. It is not the HTTP `SOAPAction` header, even when both express the same action.

**`soap:mustUnderstand="1"` does not make Action signed or authenticated.** A receiving node must process targeted headers per SOAP rules; verifying signatures/tokens remains the security stack's job.

### 8.3. Choosing APIs by Data Layer

| What You Want to Access | API to Consider |
| --- | --- |
| SOAP payload | `@RequestPayload`, JAXB, `MessageContext.getRequest()`. |
| SOAP Header block | `SoapMessage.getSoapHeader()`, SOAP header APIs, `@SoapHeader` if supported by method, interceptors. |
| HTTP request header | `HttpServletRequest.getHeader(...)` via `HttpServletConnection`, or Servlet Filter. |
| HTTP response header | `HttpServletConnection.addResponseHeader(...)` or `HttpServletResponse` before commit. |
| Authenticated principal | Verified security context/provider per organization standards. |
| Request/response metadata passed internally between interceptors | `MessageContext.setProperty/getProperty`. |

Never use DOM/XPath to look for an HTTP header; HTTP headers **do not exist in the XML Envelope**. Conversely, never look for `wsse:Security` using `request.getHeader("wsse:Security")`.

## 9. Generating a Server-Side Correlation ID and Returning an HTTP Response Header

A sound use of transport context is **request tracing**. To keep client-provided IDs distinct from server IDs, **generate an internal ID**.

### 9.1. Request-ID Interceptor

**`RequestIdInterceptor.java`**

```java
package com.example.orders.soap.transport;

import java.util.UUID;

import org.springframework.ws.context.MessageContext;
import org.springframework.ws.server.endpoint.interceptor.EndpointInterceptorAdapter;
import org.springframework.ws.transport.context.TransportContext;
import org.springframework.ws.transport.context.TransportContextHolder;
import org.springframework.ws.transport.http.HttpServletConnection;

public final class RequestIdInterceptor
        extends EndpointInterceptorAdapter {

    public static final String PROPERTY_NAME =
            "com.example.orders.serverRequestId";

    @Override
    public boolean handleRequest(
            MessageContext messageContext,
            Object endpoint) throws Exception {

        String requestId = UUID.randomUUID().toString();
        messageContext.setProperty(PROPERTY_NAME, requestId);

        TransportContext context =
                TransportContextHolder.getTransportContext();

        if (context != null
                && context.getConnection()
                    instanceof HttpServletConnection servlet) {
            servlet.addResponseHeader("X-Request-ID", requestId);
        }

        return true;
    }
}
```

Here:

1. `UUID.randomUUID()` generates an **internal trace label**, not a login token or replay-protection mechanism.
2. `MessageContext.setProperty(...)` passes the ID to components in the **same message processing cycle** if needed.
3. `HttpServletConnection.addResponseHeader(...)` attaches HTTP metadata so partners can reference it when reporting errors.
4. When no HTTP servlet transport exists, the code **does not throw `ClassCastException`** and still produces the internal request ID.
5. An `EndpointInterceptor`'s `handleRequest` runs after mapping finds an endpoint; **it does not cover errors** occurring before mapping/parsing or at a gateway.

If the organization requires a request ID even on **errors before a SOAP endpoint runs** or across all HTTP requests, place a **Servlet Filter** or gateway policy earlier in the stack. Do not assume a Spring-WS interceptor covers all cases.

### 9.2. Registering the Interceptor

```java
package com.example.orders.soap.transport;

import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;

@Configuration
@EnableWs
public class SoapTransportConfiguration implements WsConfigurer {

    @Override
    public void addInterceptors(
            List<EndpointInterceptor> interceptors) {
        interceptors.add(new RequestIdInterceptor());
    }
}
```

In real applications, ensure the SOAP servlet, endpoint mappings, JAXB, and other security/validation interceptors are properly configured. `RequestIdInterceptor` handles tracing only and **performs no authentication**.

**HTTP response note:** HTTP headers can only be added **before the response is committed**. Never arbitrarily alter `Content-Length`, `Content-Type`, or status codes from endpoints; the SOAP message factory/transport largely manages them. Test real headers with an HTTP client, because `MockWebServiceClient` does not emit real HTTP responses.

### 9.3. If Retaining Client Correlation IDs

Record two separate labels:

```text
clientCorrelationId  = syntax-validated X-Correlation-ID value
serverRequestId      = server-generated UUID
```

Never use the client's value as a unique audit-trail key if clients are able to repeat or forge it. Never log all headers verbatim since they can contain `Authorization`, cookies, tokens, or personal data.

## 10. Reverse Proxies, Forwarded Headers, and Client Addresses

This is the most error-prone area when reading transport metadata.

### 10.1. Real-World Topology

```text
SOAP client (198.51.100.17)
    |
    | HTTPS
    v
Gateway (10.0.0.10)
    |
    | Internal HTTP/TLS
    v
Spring-WS backend (10.0.0.20)
```

In this example, `request.getRemoteAddr()` on the backend may return `10.0.0.10` — the gateway peer — rather than `198.51.100.17`.

The gateway may add:

```http
X-Forwarded-For: 198.51.100.17
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
```

Yet these headers are **untrusted if the backend accepts direct connections from client networks** or if the gateway fails to strip/overwrite caller-supplied values.

### 10.2. Conditions for Safe Forwarded Metadata Handling

1. The backend is reachable only from trusted proxies/gateways or verifies trusted sources.
2. The gateway **strips/overwrites** forwarded headers that clients might spoof, with explicit multi-hop rules.
3. The gateway–backend contract defines trusted hops, header lengths, hop count, and normalization rules.
4. The gateway→backend link is secured when sensitive data/identities flow over it.
5. If forwarded-header support is enabled in the framework/container, confirm **which component processes it** and whether it mutates `getRemoteAddr()`/`getScheme()`/`isSecure()`.
6. Never use a lone forwarded header as proof of an authenticated caller.

**Key point:** Enabling `Forwarded`/`X-Forwarded-*` handling in the Servlet container or Spring Boot **without restricting trusted proxies** can make spoofable data appear as the real client address.

### 10.3. Distinguishing IP from Identity

| Value | Can Indicate | Does Not Prove |
| --- | --- | --- |
| `getRemoteAddr()` | Peer IP observed by the Servlet request. | User identity, valid certificate, tenant permissions. |
| `X-Forwarded-For` | Address chain reported by proxies. | Original client IP if the chain is untrusted. |
| `X-Forwarded-Client-Cert` | Certificate details forwarded by a proxy. | Client certificate verified by backend without an explicit trust boundary. |
| `request.getUserPrincipal()` | Principal supplied by Servlet security layer if configured. | Automatic authn across all SOAP endpoints; resource authorization. |
| `wsse:Security` | SOAP header carrying security structures. | Verified signature/token merely from header presence. |

Authorization requires dedicated authentication/authorization mechanisms. **`TransportContext` is not a security context.**

## 11. TLS/mTLS and Certificates: Which Metadata Makes Sense to Read?

TLS and mTLS operate at the **transport channel**. When the servlet container terminates TLS directly:

- `HttpServletRequest.isSecure()` can indicate the request arrived over a secure connection from the container's perspective.
- `HttpServletRequest.getScheme()` or port can help diagnose routing configuration.
- Client certificate metadata may be exposed by the container via Servlet/TLS attributes per config.

However, when TLS is **terminated at a gateway**, the backend may not see the original TLS session or client certificate. Certain metadata is forwarded only via a specifically designed internal protocol.

**Never conclude** "`request.isSecure() == true` means the caller is authenticated." TLS authenticates the server and protects the channel; mTLS authenticates the client peer when properly configured; **business permissions** still require separate verification.

### 11.1. Never Use TransportContext to Manually Verify XML Signatures

WS-Security can sign SOAP Body/Headers at the **message level**. Verifying signatures, certificate trust, canonicalization, timestamps, nonces, and signed parts belongs to a maintained **security interceptor/stack** (e.g., Spring-WS with WSS4J) following an agreed security profile.

Trying to read `X-Cert` via `HttpServletRequest.getHeader()` and treating it as a verified certificate is a critical flaw. A self-declared header is merely **raw data** unless a trusted channel/proxy/verifier guarantees its origin and semantics.

### 11.2. What Must Be Protected May Not Reside in Transport

In a client→gateway→backend flow, single-hop TLS does not automatically protect the message **end-to-end across the gateway**. If the contract requires end-to-end integrity/authenticity between client and backend, evaluate message-level WS-Security signatures per policy.

SOAP Headers such as `wsa:Action`, `wsa:To`, and `wsse:Security` must be processed according to their own semantics. `TransportContext` only exposes the connection; it **does not turn any SOAP/HTTP header into trusted evidence**.

## 12. Thread Context: When Is TransportContext No Longer Safe to Use?

`TransportContextHolder` binds context to a thread, and its API documentation mentions **inheritance by child threads**. This easily causes misunderstandings when using `@Async`, `CompletableFuture`, or thread pools.

### 12.1. Correct Model

```text
HTTP/SOAP request begins
  ├─ Spring-WS binds transport context for current processing
  ├─ Endpoint/interceptor may read transport metadata
  ├─ Copy NEEDED data into an immutable snapshot
  ├─ Pass snapshot to async task (only if truly needed)
  └─ HTTP/SOAP request ends; connection/servlet lifecycle terminates
```

### 12.2. Risky Model

```java
// Anti-pattern: never pass objects tied to the HTTP lifecycle.
TransportContext context =
        TransportContextHolder.getTransportContext();

executor.submit(() -> {
    // By now the HTTP request may be closed / response committed.
    WebServiceConnection connection = context.getConnection();
    // Using connection or HttpServletRequest here is hazardous.
});
```

This snippet can immediately throw `NullPointerException` if context is absent, or cause lifecycle/concurrency bugs after the request finishes. A thread pool also **reuses worker threads**; never rely on context always propagating or cleaning itself up properly across arbitrary pools.

**Solution:** copy only needed data:

```java
Optional<HttpRequestSnapshot> snapshot =
        transportReader.readCurrentHttpRequest();

executor.submit(() -> {
    snapshot.ifPresent(meta -> {
        // Use only metadata detached from Servlet/connection.
        // Never treat peerAddress/correlation ID as identity.
        recordAsyncTrace(meta);
    });
});
```

This is an illustrative snippet; `transportReader`, `executor`, and `recordAsyncTrace` are application-defined. Never use IP/correlation ID snapshots as a **substitute for authentication context**. If an async task requires permissions, pass a **controlled identity/authorization assertion** per security architecture and re-verify permissions at necessary boundaries.

### 12.3. Do Not Manually Set Context in Production Logic

`TransportContextHolder.setTransportContext(...)` is a low-level API used by infrastructure and helpful in unit tests. Creating contexts yourself and retaining them in thread pools, static fields, or singleton beans can leak state across requests.

In production applications, let the framework manage the lifecycle or use an adapter-produced **request metadata abstraction**. Above all, never use this context as a global variable to share caller identities.

## 13. What About Non-HTTP Servlet Applications?

Spring-WS supports multiple transport abstractions. If a server runs over JMS or a non-Servlet HTTP server, `TransportContext` may still exist, yet the underlying connection **is not `HttpServletConnection`**.

### 13.1. HTTP-Specific Code Must Have Clear Boundaries

```java
TransportContext context =
        TransportContextHolder.getTransportContext();

if (context == null) {
    // No context in current scope.
} else if (context.getConnection()
        instanceof HttpServletConnection servlet) {
    // Safe to obtain HttpServletRequest/HttpServletResponse.
} else {
    // Non-Servlet transport: avoid assuming HTTP headers.
}
```

If a system must supply a unified metadata abstraction for both SOAP/HTTP and SOAP/JMS, define an interface such as:

```java
public interface InvocationMetadataProvider {
    InvocationMetadata current();
}
```

and implement **one adapter per transport**; `InvocationMetadata` carries only genuinely shared concepts (e.g., server-generated trace IDs), while HTTP/JMS-specific details stay inside their respective adapters.

### 13.2. Can You Use `connection.getUri()`?

`WebServiceConnection.getUri()` returns the connection's URI per its implementation. It does not guarantee that it equals the **public URL** called by an external Internet client, especially behind reverse proxies or over non-HTTP transports.

Never use this URI as the sole source of truth to:

- Generate `soap:address` in WSDL without accounting for gateways.
- Grant permissions based on a client-influenced hostname.
- Determine tenant solely from an untrusted Host header.
- Construct redirect URLs without a canonical URL policy.

For published WSDLs, verify `MessageDispatcherServlet`, address-transformation settings, and proxy headers for your exact stack version.

## 14. On the SOAP Client Side: TransportContext Is Not `HttpServletRequest`

A Spring-WS application can act both as a **SOAP server** and call another SOAP service using `WebServiceTemplate`.

On the client side, the connection may be `HttpUrlConnection`, `HttpComponents5Connection`, or a sender-specific implementation. It is **not** a server-side servlet `HttpServletConnection`.

### 14.1. Choosing Tools by Task

| Client-Side Need | Solution to Consider |
| --- | --- |
| Send XML/JAXB payload | `WebServiceTemplate` with marshaller/unmarshaller or matching callback. |
| Set SOAP 1.1 SOAPAction | `SoapMessage.setSoapAction(...)` inside `WebServiceMessageCallback` for SOAP messages. |
| Add business SOAP Header | SOAP APIs/callback or `ClientInterceptor`. |
| Set custom HTTP transport headers | Configure `WebServiceMessageSender`/concrete HTTP client and version-appropriate request interceptors. |
| Configure TLS/mTLS, connection pooling, timeouts | HTTP client/message sender and policy-managed trust/key material. |
| Read HTTP response headers | HTTP sender/connection API or HTTP-layer interceptor; never Servlet request. |

Callback example setting only SOAP-level SOAPAction:

```java
import org.springframework.ws.WebServiceMessage;
import org.springframework.ws.client.core.WebServiceMessageCallback;
import org.springframework.ws.soap.SoapMessage;

WebServiceMessageCallback setAction = message -> {
    if (message instanceof SoapMessage soapMessage) {
        soapMessage.setSoapAction(
                "urn:example:orders:v1/GetOrder");
    }
};
```

`WebServiceMessageCallback` operates on the **SOAP message**; it does not expose `HttpServletRequest`. When a custom HTTP header such as `X-Correlation-ID` is needed, configure the active HTTP sender rather than casting to a servlet connection or abusing a SOAP Header to substitute for HTTP.

**Note:** transport access restrictions, connection creation timing, and connection types vary by `WebServiceTemplate`/message sender. Never assume `TransportContextHolder` always holds a context inside every callback/client interceptor.

## 15. Accessing the HTTP Response: When Is It Allowed?

`HttpServletConnection` exposes `getHttpServletResponse()` and `addResponseHeader(...)`. When returning pure HTTP metadata is required, do it **early before the response is committed**, and avoid interfering with the framework-managed SOAP stream.

### 15.1. Safely Adding a Correlation Header

```java
TransportContext context =
        TransportContextHolder.getTransportContext();

if (context != null
        && context.getConnection()
            instanceof HttpServletConnection servlet) {
    servlet.addResponseHeader(
            "X-Request-ID",
            serverGeneratedRequestId);
}
```

This example assumes `serverGeneratedRequestId` has been generated and validated, execution is inside a request handler/interceptor, and any `IOException` is handled.

### 15.2. Things You Should Not Modify Manually

- `Content-Type`: SOAP 1.1 may use `text/xml`; SOAP 1.2 typically uses `application/soap+xml`. Changing it arbitrarily can break client parsing.
- `Content-Length`: managed by framework/container per actual bytes and streaming; manual calculation errors corrupt transmission.
- `Transfer-Encoding` or connection headers: leave to the HTTP stack.
- HTTP status of SOAP Faults: understand SOAP version and binding rules; never force `200 OK` on unhandled errors just to pass a gateway.
- Response body output stream: never write arbitrary bytes alongside Spring-WS's SOAP message serializer.
- Security headers such as HSTS/CSP: enforce consistently in filters/gateways rather than ad-hoc per endpoint.

**Principle:** when you must govern the entire HTTP lifecycle (including errors before SOAP parsing), a **Servlet Filter or gateway** is usually a more appropriate policy point than an endpoint/interceptor.

## 16. Security: Transport Metadata Must Be Classified by Trust Level

A key technique is **classifying data sources**:

| Source | Example | Default Trust Level |
| --- | --- | --- |
| SOAP Body from client | `tenantId`, `userId`, `documentId` | **Untrusted input**; XSD validation does not turn it into identity. |
| HTTP header from client | `X-User-Id`, `X-Role`, `X-Correlation-ID` | **Untrusted input**; use only after purpose-specific validation. |
| Forwarded headers | `X-Forwarded-For`, `Forwarded` | Trusted only behind a configured **trusted proxy boundary**. |
| SOAP WS-Security Header | `wsse:Security` and tokens/signatures | Trusted **only after** the security stack verifies profile, signed parts, and certificate trust. |
| Servlet principal | `getUserPrincipal()` | Meaningful only when Servlet/Spring Security authn is configured and complete. |
| mTLS peer identity | Client certificate verified by TLS stack | Establishes peer authn for the TLS hop; still must map to permissions. |
| Server-generated correlation ID | Server-issued `X-Request-ID` | Suitable for tracing; **not** a security credential or proof of freshness. |

### 16.1. Example of a Broken Authorization Attack

**Flawed design:**

```java
String tenantId = request.getHeader("X-Tenant-ID");

Order order = repository.findByTenantIdAndId(
        tenantId,
        payload.getOrderId());

// Fails to check whether caller is authorized for tenantId!
return mapper.toResponse(order);
```

Any client can change that header if the endpoint accepts it. The vulnerability is **Broken Object Level Authorization** / cross-tenant access, not a bug in `TransportContextHolder`.

**Sound design in principle:**

```text
HTTP/SOAP request
    → appropriate XSD/WS-Security/TLS authentication
    → verified principal
    → requested tenant/resource from payload
    → application authorization check
    → tenant-scoped repository query
    → safe response or SOAP Fault
```

**Condition:** these elements do not have an identical fixed order in every architecture; what must never change is **no business side effects or data exposure before required security checks succeed**.

### 16.2. Avoid Over-Logging Transport Details

IP addresses, Host headers, URI paths, or headers may constitute **personal data, customer data, or infrastructure details**. You should:

- Log only fields genuinely needed for troubleshooting.
- Sanitize characters and cap lengths for correlation IDs, User-Agent, and forwarded strings before logging.
- Never log `Authorization`, cookies/session tokens, WS-Security tokens, or full SOAP bodies by default.
- Apply retention, masking, and log access controls.
- Maintain a server-generated trace ID so you do not rely solely on client-supplied strings.
- Avoid using IP addresses as user identifiers or anti-replay proof.

## 17. Unit Testing Transport Readers with Mockito and Spring Test

To test `SpringWsRequestTransportReader` independently of an HTTP socket, **temporarily bind a fake `TransportContext`** to the test thread. Because `HttpServletConnection` has a protected constructor, mock it with Mockito and supply Servlet data via `MockHttpServletRequest`.

### 17.1. Testing Reading Valid Metadata

```java
package com.example.orders.soap.transport;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.ws.transport.context.DefaultTransportContext;
import org.springframework.ws.transport.context.TransportContext;
import org.springframework.ws.transport.context.TransportContextHolder;
import org.springframework.ws.transport.http.HttpServletConnection;

class SpringWsRequestTransportReaderTest {

    private final SpringWsRequestTransportReader reader =
            new SpringWsRequestTransportReader();

    @Test
    void readsServletMetadataWithinTransportContext() {
        MockHttpServletRequest servletRequest =
                new MockHttpServletRequest("POST", "/ws/orders");
        servletRequest.setRemoteAddr("198.51.100.17");
        servletRequest.addHeader("X-Correlation-ID", "client-42");

        HttpServletConnection connection =
                mock(HttpServletConnection.class);
        when(connection.getHttpServletRequest())
                .thenReturn(servletRequest);

        TransportContext previous =
                TransportContextHolder.getTransportContext();

        try {
            TransportContextHolder.setTransportContext(
                    new DefaultTransportContext(connection));

            HttpRequestSnapshot snapshot = reader
                    .readCurrentHttpRequest()
                    .orElseThrow();

            assertEquals("198.51.100.17", snapshot.peerAddress());
            assertEquals("POST", snapshot.method());
            assertEquals("/ws/orders", snapshot.requestPath());
            assertEquals(
                    "client-42",
                    snapshot.clientCorrelationId().orElseThrow());
        } finally {
            TransportContextHolder.setTransportContext(previous);
        }
    }
}
```

This test requires JUnit Jupiter, Mockito, Spring Test (`MockHttpServletRequest`), and the classes created in section 5.

**Why is `finally` critical?** `TransportContextHolder` is thread-bound. Failing to restore the context after a test can cause subsequent tests on the same thread to read stale mock transports, leading to flaky tests or state leaks.

### 17.2. Testing Absent Context

```java
@Test
void returnsEmptyOutsideTransportScope() {
    TransportContext previous =
            TransportContextHolder.getTransportContext();

    try {
        TransportContextHolder.setTransportContext(null);

        assertTrue(reader.readCurrentHttpRequest().isEmpty());
    } finally {
        TransportContextHolder.setTransportContext(previous);
    }
}
```

This method belongs inside the test class above, not as a standalone file.

### 17.3. Testing Non-Servlet Transport

Mock a generic `WebServiceConnection`, bind it in `DefaultTransportContext`, and verify the reader returns `Optional.empty()`:

```java
WebServiceConnection nonServlet =
        mock(WebServiceConnection.class);

TransportContext previous =
        TransportContextHolder.getTransportContext();

try {
    TransportContextHolder.setTransportContext(
            new DefaultTransportContext(nonServlet));

    assertTrue(reader.readCurrentHttpRequest().isEmpty());
} finally {
    TransportContextHolder.setTransportContext(previous);
}
```

This snippet requires importing `org.springframework.ws.transport.WebServiceConnection` and the same JUnit/Mockito static imports as the previous test. Its goal is to prove **code never casts unconditionally to Servlet**.

### 17.4. Testing Malformed Correlation IDs

Test these values:

```text
null                         → Optional.empty()
client-42                    → accepted
x.y_z-01                     → accepted
string containing CR/LF      → Optional.empty()
string over 64 characters    → Optional.empty()
string containing spaces     → Optional.empty()
```

This test does not prove caller authentication. It verifies only **input validation for observability**.

## 18. Testing the SOAP Pipeline vs Testing Real Transport Are Different

### 18.1. `MockWebServiceClient`

`MockWebServiceClient` tests `MessageDispatcher`/endpoint mappings, JAXB serialization, interceptors, SOAP responses, and SOAP Faults within an `ApplicationContext`.

What **it does not necessarily provide** is a production-like HTTP Servlet connection. Consequently, unit tests invoking code that reads `TransportContextHolder` may observe `null` or a context without `HttpServletConnection`.

Never modify tests to force a servlet onto every SOAP request just to make tests pass. Keep SOAP logic HTTP-independent and test the transport reader **separately** as in section 17.

### 18.2. Real HTTP Testing

An integration test against a Spring Boot server running on a real port can send:

```http
POST /ws/orders HTTP/1.1
Host: localhost:8080
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/GetOrder"
X-Correlation-ID: client-42
```

with a valid SOAP Envelope, and confirm:

- The Body routes to the expected `@Endpoint`.
- The SOAP response or Fault conforms to XSD/WSDL and SOAP version.
- The `X-Request-ID` header is returned by the server if the interceptor/filter is configured.
- Peer/method/path metadata is logged per policy without leaking tokens.
- Requests with invalid SOAPAction, HTTP Content-Type, SOAP version, or body size are handled per agreement.
- Behind a reverse proxy, IP/scheme/host are interpreted correctly and spoofed forwarded headers are ignored.
- When mTLS/WS-Security is enabled, requests missing/failing security credentials are rejected.

**Do not use `MockWebServiceClient` to test mTLS or HTTP proxy headers.** It exercises the SOAP pipeline without real HTTP sockets.

### 18.3. Boundary Test Table

| Test | Input/Condition | Expectation |
| --- | --- | --- |
| Normal HTTP Servlet | `HttpServletConnection` with method/path/remoteAddr | Reader returns snapshot. |
| Absent context | `TransportContextHolder` returns `null` | Reader returns empty, no NPE. |
| JMS/other transport | Connection is not `HttpServletConnection` | Reader returns empty, no ClassCastException. |
| Valid correlation header | `X-Correlation-ID: client-42` | Retained as optional metadata. |
| Malicious correlation header | CRLF/oversized | Not used verbatim; dropped per policy. |
| Request from gateway | `getRemoteAddr()` is gateway IP | Not labeled original client IP without trusted proxy. |
| Forwarded header spoofing | Direct caller sets `X-Forwarded-For` | Not used as authn/authz proof. |
| Identity header spoofing | `X-Tenant-ID: admin` | No privileges granted based on header. |
| Interceptor adds response header | Server-generated `X-Request-ID` | Observable over HTTP before response commit. |
| Unparseable XML | Fails before endpoint/interceptor runs | Proper transport/stack error; never assume interceptor ran. |
| WS-Security SOAP Header missing signature | Body XML still schema-valid | Security layer rejects per policy; endpoint business logic skipped. |
| Background work after request finishes | Worker receives snapshot, not Servlet request | No access to live connection or stale thread-bound context. |
| SOAP client via `WebServiceTemplate` | Client connection is not server Servlet | Uses appropriate sender/callback; no cast to `HttpServletConnection`. |

## 19. Common Design Mistakes

### 19.1. Casting Directly to HTTP Servlet

```java
(HttpServletConnection) ctx.getConnection()
```

Safe only when you are **certain** of connection type and non-null context; always type-check. A multi-transport SOAP module breaks when reusing unchecked casts.

### 19.2. Passing `HttpServletRequest` into Domain Services

This couples business rules to HTTP, complicates testing with fakes, blocks reuse on SOAP/JMS, and leaks transport boundaries.

**Replace with:** passing business data and authenticated principals via explicit types; transport metadata goes only to observability/audit components when needed.

### 19.3. Using HTTP Headers to Spoof Identity

`X-User-Id`, `X-Role`, `X-Tenant-ID`, and forwarded client certificates can all be forged by callers unless the system enforces a strict trust boundary.

**Replace with:** securing gateway/backend links, verifying identity per security profile, and authorizing operations/tenants/resources in application services.

### 19.4. Passing `TransportContext` to a Thread Pool

Request-bound connections do not live forever; async workers must not hold or close them. Thread contexts may be inherited by child threads without guaranteeing lifecycle safety.

**Replace with:** immutable metadata snapshots and properly scoped tasks.

### 19.5. Re-Reading Request Body from Servlet Stream

The SOAP stack may have already consumed/parsed the input stream. Calling `request.getInputStream()` from an endpoint to log or inspect XML easily breaks the pipeline, wastes memory, and leaks sensitive data.

**Replace with:** dedicated SOAP APIs/interceptors and policy-governed logging; if raw bytes must genuinely be captured, do so at a bounded, controlled gateway/filter.

### 19.6. Overwriting HTTP Status Instead of Returning Contract SOAP Faults

HTTP errors and SOAP Faults belong to two different layers. If a domain exception requires a WSDL-defined SOAP Fault detail, configure `EndpointExceptionResolver`/SOAP Fault mappers. Never call `response.setStatus(200)` or manually write raw XML from an endpoint.

### 19.7. "Context Existed in Unit Tests, So Production Always Has It"

False. Tests calling `setTransportContext` manually can mask bugs. Production traffic over another connection type or context behaves differently. Code still needs null/type guards.

### 19.8. "Adding a Correlation ID Prevents Replay Attacks"

No. A correlation ID merely links traces. WS-Security replay protection requires verified timestamps, authenticated nonces/message identifiers, deduplication state, and proper idempotency rules.

## 20. Hands-On Exercises and Answers

### Exercise 1. Choosing the Right API

A SOAP endpoint needs to read `customerId` from the Body and HTTP header `X-Correlation-ID`. Which API should be used for each?

**Answer:** `customerId` is read from the SOAP payload via JAXB/`@RequestPayload` per XSD; `X-Correlation-ID` is read from HTTP transport via `HttpServletRequest.getHeader(...)` when the connection is `HttpServletConnection`, ideally wrapped in a transport adapter. Never search for an HTTP header with XPath on the SOAP Body.

### Exercise 2. Absent Context

`TransportContextHolder.getTransportContext()` returns `null` in an endpoint unit test. Should you fix production code by manually instantiating `HttpServletConnection`?

**Answer:** No. That is expected when running tests without a transport. Wrap context access with `null` checks returning `Optional.empty()` or inject a fake reader; if HTTP integration testing is needed, start a real HTTP test environment.

### Exercise 3. Wrong Connection Type

An application receives SOAP over JMS. Why can `(HttpServletConnection) context.getConnection()` fail?

**Answer:** `WebServiceConnection` is a multi-transport abstraction; a JMS connection is not a Servlet. Use `instanceof` or transport-specific adapters instead of assuming HTTP Servlet.

### Exercise 4. IP Behind a Gateway

In a client→gateway→backend system, `getRemoteAddr()` on the backend returns the gateway IP. A developer wants to use `X-Forwarded-For` as user identity. Is this valid?

**Answer:** No. `getRemoteAddr()` normally reflects the direct peer; forwarded headers can be spoofed unless handled through a trusted proxy. Even a verified original client IP never substitutes for authentication/authorization.

### Exercise 5. SOAP Headers vs HTTP Headers

Where do `wsse:Security` and `SOAPAction` live? Does `mustUnderstand` verify signatures?

**Answer:** `wsse:Security` is a SOAP Header inside the Envelope; SOAP 1.1's `SOAPAction` is an HTTP header. `mustUnderstand` only governs SOAP header processing obligations; it does not verify signatures or tokens.

### Exercise 6. Context and Threads

An `@Endpoint` passes `HttpServletRequest` into a `CompletableFuture` to log after 10 seconds. What can go wrong?

**Answer:** The request/response may have already completed; connection objects become invalid or thread-unsafe. Snapshot minimal metadata before enqueuing and never pass live requests/contexts to background tasks.

### Exercise 7. Writing Unit Tests

How can you test `readCurrentHttpRequest()` in `SpringWsRequestTransportReader` without starting an HTTP server?

**Answer:** Mock `HttpServletConnection`, use `MockHttpServletRequest`, bind `DefaultTransportContext` into `TransportContextHolder` within a `try/finally` block, and restore the previous context afterward. Add cases for absent context and non-servlet connections.

### Exercise 8. Response Headers

You want to return `X-Request-ID` to the SOAP client for log lookup. Where should you set it and what are the caveats?

**Answer:** Set it in `EndpointInterceptor.handleRequest` via `HttpServletConnection.addResponseHeader(...)` before response commit, or in a Servlet Filter/gateway if pre-dispatch errors must also be covered. Generate or control the ID server-side and verify over real HTTP.

### Exercise 9. Certificates and Authorization

A proxy injects `X-Forwarded-Client-Cert` into backend HTTP requests. May the backend assume that string is a valid certificate and grant access to all tenants?

**Answer:** No. Ensure the proxy is a trusted source, prevent header spoofing/bypass, verify the identity propagated across the proper boundary, and then authorize per operation/tenant/resource. Certificate trust and authorization are two distinct checks.

### Exercise 10. Checking After Adding a Transport

An application previously used HTTP Servlet and now adds a JMS receiver while business services remain unchanged. Which module should change the most?

**Answer:** Transport adapters/observability should absorb differences between HTTP and JMS. SOAP endpoints/domains continue using the same payloads/use cases when the contract aligns. Any HTTP casts inside the domain must be extracted so the JMS path does not break.

## 21. Pre-Production Checklist for Using `TransportContext`

- [ ] Clear justification exists to access transport; XSD/JAXB/SOAP APIs remain primary for SOAP data.
- [ ] `TransportContextHolder.getTransportContext()` is checked for `null`.
- [ ] Connection is checked with `instanceof` before using `HttpServletConnection`.
- [ ] `jakarta.servlet.http.*` is used consistently with Spring-WS 4.x, or target branch APIs are verified.
- [ ] Never call `send/receive/close` on connections managed by the dispatcher.
- [ ] Never re-read the SOAP input stream directly from Servlet requests inside endpoints.
- [ ] Never retain `TransportContext`/`WebServiceConnection`/`HttpServletRequest` in singletons or async tasks.
- [ ] Metadata is snapshotted, sanitized, and length/character-bounded before logging or forwarding.
- [ ] `getRemoteAddr()` is understood as the container's peer, never assumed to be the original client IP.
- [ ] Forwarded headers are trusted only after configuring trusted proxies and anti-spoofing/bypass rules.
- [ ] Permissions are never granted based on unverified HTTP Headers, correlation IDs, or IP addresses.
- [ ] SOAP Headers and HTTP Headers are handled via layer-appropriate APIs.
- [ ] TLS/mTLS, WS-Security, certificate trust, and authorization are configured and tested independently.
- [ ] HTTP response headers are added before commit; SOAP transport status/body are not mutated arbitrarily.
- [ ] Transport-access code stays inside adapters/interceptors without leaking into the domain.
- [ ] Unit tests cover HTTP, absent context, non-HTTP transport, invalid headers, and `TransportContextHolder` cleanup.
- [ ] Real HTTP/proxy/mTLS integration tests exist when required by the environment.
- [ ] WSDL/XSD and SOAP Faults remain contract-compliant after adding transport metadata.

## 22. Official References

Consult documentation matching your project's Spring-WS/Spring Boot version:

1. [Spring Web Services Reference — TransportContext](https://docs.spring.io/spring-ws/docs/4.1.0/reference/pdf/index.pdf) — distinguishing message context from transport context and example reading `HttpServletRequest`.
2. [Spring-WS API — TransportContextHolder](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/context/TransportContextHolder.html) — thread-bound context, `getTransportContext`, and `setTransportContext`.
3. [Spring-WS API — TransportContext](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/context/TransportContext.html) — `getConnection()`.
4. [Spring-WS API — WebServiceConnection](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/WebServiceConnection.html) — connection abstraction, `getUri()`, and lifecycle.
5. [Spring-WS API — HttpServletConnection](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/HttpServletConnection.html) — Servlet request/response and request/response headers.
6. [Spring-WS API — MessageContext](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/context/MessageContext.html) — SOAP request/response and context properties.
7. [Spring-WS API — EndpointInterceptor](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/EndpointInterceptor.html) — `handleRequest`, `handleResponse`, `handleFault`, and `afterCompletion`.
8. [Spring-WS API — EndpointInterceptorAdapter](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/server/endpoint/interceptor/EndpointInterceptorAdapter.html) — base class with default methods.
9. [Spring Security Reference](https://docs.spring.io/spring-security/reference/) — principal authentication and authorization in Spring applications.
10. [Spring Boot Reference — Web Services](https://docs.spring.io/spring-boot/reference/io/webservices.html) — SOAP endpoint configuration and WSDL publication per current Boot branch.

**Version scope:** Java API names in this lesson were verified against **Spring-WS 4.1.4**. If using Spring-WS 5.x, a non-Servlet HTTP transport, or a Spring Boot version with changed auto-configuration, verify documentation for your exact version before adopting code templates.

## Summary

**`TransportContext` lets you inspect the underlying transport beneath SOAP through `WebServiceConnection`.** For Servlet-based SOAP/HTTP, you can obtain `HttpServletRequest`/`HttpServletResponse` via `HttpServletConnection` to read metadata or add response headers when truly needed. However, the context may be absent or backed by a different connection type; all code must guard against lifecycle boundaries, `null`, and transport types.

For **contract-first** Spring Web Services, favor **SOAP payload/JAXB** for business data, **SOAP Header APIs/WS-Security** for message headers and message security, **TransportContext** for transport metadata, and **authenticated security context + application authorization** for access decisions. Confine transport access to adapters/interceptors, test both absent-context and real HTTP/gateway paths, and never mistake correlation IDs, forwarded headers, IPs, or SOAPAction for authentication evidence.
