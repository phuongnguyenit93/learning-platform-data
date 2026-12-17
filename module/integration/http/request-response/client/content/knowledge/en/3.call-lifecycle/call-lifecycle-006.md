# Protocol Negotiation, Support Limits, and Fallback Behavior

## 1. Objectives and Context

When an application calls an API over HTTPS, the `GET` or `POST` statement is only the visible business-layer surface. Before sending an HTTP request, the client may need to resolve DNS, open a connection, establish TLS, **negotiate the HTTP protocol version**, and check whether an existing connection can be reused. The actual version used to talk to the server does not necessarily match the version the developer chose as preferred.

In the **Call Lifecycle** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, this lesson explains how to design reliable HTTP clients when choosing among HTTP/1.1, HTTP/2, and—in supported environments—HTTP/3. It is part of complete service-integration design: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions.

After this lesson, you will be able to:

- Describe the sequence of connecting, TLS, ALPN, and sending a request when calling an HTTPS API.
- Distinguish the **configured preferred HTTP version**, the **negotiated version**, and the **versions actually supported by the library**.
- Explain when fallback from HTTP/2 to HTTP/1.1 can occur, and why TLS errors, network failures, or timeouts do not mean it is safe to resend a request.
- Identify how proxies, load balancers, and HTTP client connectors affect protocol versions.
- Inspect HTTP versions using JDK `HttpClient`, configure corresponding clients in Spring `RestClient`/`WebClient`, and build a test matrix for fallback branches.

> **Scope:** "Protocol" here primarily refers to the **wire HTTP version** (HTTP/1.1, HTTP/2, HTTP/3), not the business API version such as `/v1/orders`. TLS negotiation and HTTP version selection are related but distinct topics.

## 2. What Happens Before the Client Receives an HTTP Response?

For a request to `https://inventory.example.com/v1/stocks/SKU-42`, a typical lifecycle includes:

1. **Identify target:** parse URI into scheme `https`, host, port (default 443), path, and query; apply proxy policy if configured.
2. **Locate endpoint:** use DNS or cached results to obtain target addresses; consider reusing a valid existing connection before opening a new one.
3. **Establish transport:** for HTTP/1.1 and HTTP/2 over HTTPS, typically TCP; if a proxy is present, transport and tunneling mechanisms may differ.
4. **Establish TLS:** the client validates the server certificate and negotiates security parameters; for HTTP/2 over HTTPS, client and server may negotiate **ALPN** to agree on the application-layer protocol.
5. **HTTP exchange:** the client sends the request using the chosen protocol; the server returns status, headers, and body. HTTP/2 uses binary frames and multiplexing, whereas HTTP/1.1 uses a different message framing model.
6. **Read, decode, observe:** the client inspects status, decodes the body, records timing and error category; the connection may be reused for subsequent requests.

```mermaid
sequenceDiagram
    participant App as Application
    participant Client as HTTP client
    participant API as API Gateway
    App->>Client: GET inventory data
    Note over Client: URI, DNS, pool, proxy policy
    Client->>API: TCP + TLS ClientHello (ALPN: h2, http/1.1)
    API-->>Client: TLS completes (ALPN selects http/1.1)
    Note over Client,API: Both sides use HTTP/1.1 on this connection
    Client->>API: GET /v1/stocks/SKU-42 HTTP/1.1
    API-->>Client: HTTP/1.1 200 + JSON
    Client-->>App: Data / integration result
```

The diagram illustrates a case of **successful negotiation selecting HTTP/1.1** even though the client supports HTTP/2. In TLS 1.3, the ALPN selection is carried in the appropriate part of the handshake rather than strictly inside a plain `ServerHello` message; the diagram groups steps to show the processing flow.

If a usable connection already exists, many setup and negotiation steps may not repeat for every request. Conversely, when a client uses HTTP/3, transport and setup mechanisms differ because HTTP/3 runs on QUIC rather than TCP.

## 3. TLS and ALPN Negotiation

### 3.1. What Problem Does ALPN Solve?

**ALPN (Application-Layer Protocol Negotiation)** is a TLS extension allowing both sides to select the application-layer protocol during the secure handshake. When a client supports HTTP/2 and HTTP/1.1 over TLS, it can offer protocol identifiers:

- `h2`: HTTP/2 over TLS;
- `http/1.1`: HTTP/1.1 over TLS.

The server examines the protocols proposed by the client alongside those permitted by its endpoint, then chooses a compatible protocol according to both sides' rules. **A "prefer HTTP/2" setting cannot force an HTTP/1.1-only server to return an HTTP/2 response.**

Example:

| Client Proposes | Server Can Serve | Illustrative Outcome |
| --- | --- | --- |
| `h2`, `http/1.1` | `h2`, `http/1.1` | Can choose `h2`, depending on preference order and actual config |
| `h2`, `http/1.1` | Only `http/1.1` | Can choose `http/1.1` if allowed by both sides |
| Only `h2` | Only `http/1.1` | No compatible protocol proposed; connection may fail |
| Only `http/1.1` | `h2`, `http/1.1` | `http/1.1` if accepted by the endpoint |

**Not every TLS connection includes ALPN.** Furthermore, exact handling when no common protocol exists depends on the TLS endpoint and library; do not assume every client has an automatic retry mechanism using HTTP/1.1.

### 3.2. TLS Version Is Not HTTP Version

A server can run **TLS 1.3 + HTTP/1.1** or **TLS 1.3 + HTTP/2**; these are two separate negotiation layers. SNI (Server Name Indication) helps the endpoint select the TLS configuration and certificate by hostname; ALPN helps select the application protocol. Invalid TLS certificates, hostname mismatches, or incompatible cipher suites are **security setup failures**, not signals to drop down to plaintext HTTP.

In production, keep certificate and hostname verification intact. **Never fall back from `https://` to `http://`, never disable TLS verification, and never weaken security policy just to make a request "succeed."**

### 3.3. HTTP/2 Is Not Only ALPN

Over HTTPS, HTTP/2 is commonly negotiated via ALPN `h2`. Over **unencrypted HTTP** connections, some systems support HTTP/2 cleartext (often called **h2c**) via mechanisms such as HTTP/1.1 Upgrade or prior knowledge. Support for this is **uneven** across clients, servers, and proxies; it is not enabled automatically merely by preferring HTTP/2. For public-network APIs, learning examples and default deployments should use HTTPS.

## 4. Practical Support Limits of HTTP/1.1, HTTP/2, and HTTP/3

| Criterion | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Typical transport | TCP; adds TLS for HTTPS | TCP; adds TLS and ALPN `h2` for HTTPS | QUIC over UDP with integrated TLS 1.3; ALPN `h3` |
| Wire representation | Text at the HTTP/1.1 message layer | Binary frames, multiplexing multiple streams on one connection | Frames and streams over QUIC |
| Multiple concurrent requests | Typically uses multiple connections; do not assume pipelining | Multiple streams on one connection, bounded by config/flow control | Multiple QUIC streams, reducing cross-stream transport blocking |
| Deployment dependencies | Widely supported | Requires both endpoint and client/connector support | Requires client/connector, server, UDP network, and compatible HTTP/3 discovery/selection |
| Observability/testing | Status, headers, timing, connections | Adds streams, SETTINGS, concurrency limits, protocol errors | Adds QUIC/UDP specifics, path characteristics, and migration behavior |

HTTP/2 does not mean every single request is faster than HTTP/1.1 in every scenario. Multiplexing helps when sending many concurrent requests, yet remains bounded by server resources and can still be affected by TCP packet loss. HTTP/3 uses QUIC and therefore has different recovery and multiplexing characteristics; actual benefits depend on the network, software, and usage pattern.

**Do not infer HTTP/3 support from a label like "modern HTTP client."** HTTP/3 requires an HTTP stack supporting QUIC/HTTP/3 and proper configuration. Discovering an HTTP/3 endpoint may rely on `Alt-Svc` or HTTPS/SVCB DNS records depending on implementation; automatic upgrade or fallback when UDP is blocked also varies by client. Always verify the **specific version** of the library and connector deployed to production.

### 4.1. "Server Supports HTTP/2" Also Depends on the Path

In multi-component architectures, each hop can use a different version:

```mermaid
flowchart LR
    C["Application / HTTP client"] -->|"HTTPS: HTTP/2"| G["API Gateway / Proxy"]
    G -->|"Internal HTTP/1.1"| S["Business service"]
```

The client may observe `HTTP/2` on its connection to the gateway while the target service only receives HTTP/1.1. Conversely, the backend may use HTTP/2 while the client-facing connection is HTTP/1.1. **The version reported by the client reflects only the hop the client communicates with directly**, not the entire path to every backend.

A proxy may terminate TLS, initiate a new TLS session, rewrite headers, or apply its own connection policy. With an HTTP `CONNECT` tunnel, end-to-end TLS preservation behaves differently. A proxy configuration can also prevent the client from using its desired HTTP version. Identify **which hop is negotiating** before attributing an issue to the application server.

## 5. What Fallback Is—and What It Is Not

**Protocol fallback** is the behavior of using another compatible protocol when the preferred protocol cannot be used under permitted conditions. A classic case is when the client wants HTTP/2 but the endpoint only supports HTTP/1.1: both sides agree on HTTP/1.1 via ALPN before sending the request.

Three easily confused situations:

| Situation | Nature | Can Fallback Happen Automatically? |
| --- | --- | --- |
| **Pre-request protocol negotiation** | Selecting `http/1.1` when `h2` is not offered by the endpoint | Possible, if client/server support it and config permits |
| **Connection/security setup failure** | TLS error, invalid certificate, proxy refusal, unreachable host | Not guaranteed; treat as connection/security failure, never bypass verification |
| **Request sent but response failed/lost** | Timeout, stream reset, connection drop during read/write | Cannot be treated as "safely try another protocol"; must consider business state and idempotency |

Also distinguish:

- **Protocol fallback:** choosing HTTP/1.1 instead of HTTP/2 on an appropriate connection.
- **Request retry:** resending an HTTP request after a failure; carries duplicate side-effect risk.
- **Business fallback:** switching to a backup data source or cached value; governed by business design.
- **Redirect:** receiving a response redirecting to another URI; not synonymous with protocol downgrade/fallback.

These mechanisms may appear in the same workflow, yet they **do not substitute for one another**.

### 5.1. Pre-Request Negotiation Fallback

Suppose the client is allowed to use `h2` and `http/1.1`:

1. The client opens a TLS connection and offers both protocols.
2. The endpoint only permits `http/1.1`.
3. Both sides agree on `http/1.1`.
4. The client sends the request **once** using HTTP/1.1.
5. The application receives the response normally (if any); logs/metrics can record the actual version.

This is a relatively safe fallback because no business operation was sent under the earlier protocol. Still, final behavior depends on the library, configuration, proxies, and endpoint.

### 5.2. Why Is "Retrying Over HTTP/1.1" After an HTTP/2 Failure Dangerous?

Suppose the client sends `POST /payments` over HTTP/2. The server processes it successfully, yet the response is lost due to a stream reset or broken connection. The client cannot deduce that the server did not record the transaction. Automatically resending the exact same `POST` over HTTP/1.1 can create **two transactions**.

Therefore, when a failure occurs **after the request may have reached the server**, changing the HTTP version does not make a retry safe. Resend only when the API contract or an idempotency mechanism permits (such as server-supported `Idempotency-Key`), or query transaction status first. Even normally idempotent `GET` requests require retry caps, overall timeouts, backoff, and protection against flooding an already failing server.

### 5.3. Security Errors and Mandatory Protocol Requirements

If an API mandates **HTTP/2 only**, silently switching to HTTP/1.1 can violate the contract and must be treated as a configuration/compatibility error. If a certificate is invalid, do not change the scheme, disable TLS checks, or accept a less secure connection as a "fallback." If the server returns `426 Upgrade Required` or `505 HTTP Version Not Supported`, read the specific requirement and inspect client capabilities; these status codes do not mean any arbitrary library can automatically upgrade or downgrade versions.

## 6. Observing the Actual Version with JDK `HttpClient`

JDK `java.net.http.HttpClient` (Java 11+) allows configuring a **preferred** HTTP version, such as `HttpClient.Version.HTTP_2` or `HTTP_1_1`. Distinguish the preferred configuration from the actual response version.

Java 11+ example:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ProtocolProbe {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2) // Preferred version
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/health"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("HTTP version: " + response.version());
        System.out.println("Response body: " + response.body());
    }
}
```

`api.example.com` is an **illustrative address**, not a guaranteed reachable test endpoint. When used against a real API with a valid certificate, `response.version()` reports the version **actually used to receive the response**. If `HTTP_2` is preferred and you observe `HTTP_1_1`, that can be completely valid: the library selected the version supported on the current path.

**Keep in mind:**

- `HttpClient.newBuilder().version(HTTP_2)` is a **preference**, not a guarantee that every request forces HTTP/2.
- `response.version()` is better evidence of which protocol the request actually used. If the request fails before receiving a response, there is no `HttpResponse` from which to read the version.
- Supported protocols depend on the JDK version. In Java 11/17/21 examples, the illustrated options are HTTP/1.1 and HTTP/2; do not assume HTTP/3 support in the JDK or any specific implementation without checking the documentation for your running version.
- Reuse `HttpClient` instead of creating a new one per request, because existing connections can be reused without running ALPN again.
- The version observed by the client can be affected by proxies, TLS endpoints, redirect policies, and connection reuse.

If an API **mandates** HTTP/2, simply setting `HTTP_2` in the builder is not enough to prove compliance. Check the response version, define a policy when HTTP/2 cannot be used, and write tests that fail when the actual protocol does not match.

## 7. Spring `RestClient`: Version Depends on the Request Factory

`RestClient` is the synchronous API in the Spring ecosystem. It manages request construction, status mapping, and body conversion; **the actual HTTP transport depends on `ClientHttpRequestFactory`**. Therefore, you should not say "RestClient always uses HTTP/1.1" or "RestClient enables HTTP/2 automatically" without looking at the request factory.

Example where Spring Framework uses `RestClient` with `JdkClientHttpRequestFactory`:

```java
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkClient = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();

RestClient inventoryApi = RestClient.builder()
        .requestFactory(new JdkClientHttpRequestFactory(jdkClient))
        .baseUrl("https://api.example.com")
        .build();

String json = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(String.class);
```

The key point is that **`JdkClientHttpRequestFactory` uses a configured JDK `HttpClient`**. The fluent `RestClient.get().uri(...)` call itself does not specify ALPN; negotiation happens in the transport and endpoint. `RestClient` does not expose `response.version()` directly on its high-level return types like the JDK example. When measuring the actual version is required, observe it at the transport, proxy, or appropriate telemetry source rather than inferring from the `RestClient` type.

Depending on the environment, Spring also offers other request factories such as those based on Apache HttpComponents. HTTP/2, TLS, proxy, connection, and timeout behaviors **can vary by factory/configured version**. To keep protocol behavior consistent across environments, configure and test the request factory explicitly.

## 8. Spring `WebClient`: Protocol Depends on the Client Connector

`WebClient` provides a reactive API, yet HTTP/2/HTTP/3 support or TLS/ALPN usage still depends on **`ClientHttpConnector`** and the underlying HTTP stack. In many Spring WebFlux applications, Reactor Netty is a common choice; it should not be understood as "every WebClient always negotiates every HTTP version."

Example configuring Reactor Netty to allow HTTP/2 alongside HTTP/1.1 over HTTPS:

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;

HttpClient nettyClient = HttpClient.create()
        .protocol(HttpProtocol.H2, HttpProtocol.HTTP11)
        .secure();

WebClient inventoryApi = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .baseUrl("https://api.example.com")
        .build();

Mono<String> result = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(String.class);
```

In this example:

- `HttpProtocol.H2` allows HTTP/2 over TLS when supported by the endpoint and runtime.
- `HttpProtocol.HTTP11` provides a compatible HTTP/1.1 option in this configuration.
- `secure()` enables TLS on the Netty client for the HTTPS example.
- `Mono<String>` represents an asynchronous/reactive result; **it does not by itself tell you the negotiated HTTP version**.

Check the API/configuration of the **exact Reactor Netty version in use** and ALPN/TLS constraints. If only `H2` is configured and you hit an HTTP/1.1-only endpoint, do not assume the client automatically adds HTTP/1.1 to the fallback list. If using a different connector, the configuration above does not apply verbatim.

Do not call `block()` on an event loop just to check the HTTP version or work around a connection issue: this disrupts the reactive execution model without solving negotiation.

## 9. Real-World Scenarios to Diagnose

### 9.1. API Advertises HTTP/2, Yet Application Receives HTTP/1.1

Check in order:

1. Is the URI `https://` with the right endpoint and port; did a request redirect to another address?
2. Did the client **offer `h2`**, and do the current library/connector support it?
3. Is HTTP/2 enabled on the TLS endpoint at the gateway/load balancer, or only on the backend behind it?
4. Did a proxy or intermediary change the communication hop?
5. Is the application actually **observing the response version** or ALPN logs, or only looking at the "prefer HTTP/2" setting?

If the server only accepts HTTP/1.1, an HTTP/1.1 response is not necessarily an error. However, if the architecture mandates HTTP/2, that mismatch must be detected automatically.

### 9.2. After Enabling HTTP/2, Certain Network Paths Fail

Possible causes include ALPN incompatibility, a proxy disallowing the protocol, stream limits, TLS config, connection blocking policies, or transport errors. Allowing HTTP/1.1 as an **intentional** option can improve compatibility where appropriate; however, monitor fallback rates and latency. If an error occurs after sending the request, retry decisions must still rely on idempotency.

### 9.3. HTTP/3 Works on One Network, Fails on Another

HTTP/3 relies on QUIC/UDP, so TCP-only network paths, firewalls, or proxies can prevent HTTP/3 connections from establishing. An HTTP stack **with support** may try HTTP/2 or HTTP/1.1 over TCP per its policy; clients without support or proper configuration do not guarantee this behavior. Check HTTP/3 endpoint discovery, TLS 1.3, fallback policies, and actual negotiated versions.

### 9.4. POST Times Out After Transmitting the Body

This is an **unknown business outcome state**, not merely a protocol issue. The server may have persisted the data and the response was lost. Do not force a retry over HTTP/1.1 or HTTP/2 before checking the idempotency contract, deduplication keys, or a status-query endpoint.

## 10. Designing Tests for Negotiation and Fallback

You need a **test server or proxy with controllable protocol configuration**, rather than calling a random public website and concluding the client supports HTTP/2/HTTP/3. The goal is verifying **actual version**, how many times the server received the request, and error outcomes in each scenario.

| Scenario | Test Configuration | Expected Verification |
| --- | --- | --- |
| HTTP/2 negotiation | Client allows `h2` + `http/1.1`; HTTPS server allows `h2` | Connection and response use HTTP/2 when both sides genuinely choose `h2` |
| HTTP/1.1 fallback | Client allows both; server allows only HTTP/1.1 | HTTP/1.1 is received if stack/policy allows; request executes only once |
| No common protocol | Client accepts only `h2`; server only `http/1.1` | Negotiation or connection error is reported clearly; never falsely claim HTTP/2 worked |
| Invalid TLS certificate | Endpoint uses an invalid cert/hostname | Client rejects it; never skip validation or switch to plaintext |
| Proxy changes protocol | Client ↔ proxy uses HTTP/2; proxy ↔ backend uses HTTP/1.1 | Distinguish version per hop; do not confuse client hop with backend hop |
| HTTP/2 stream reset after POST | Server receives body then closes stream before response | Never auto-replay non-idempotent operation without duplicate protection |
| HTTP/3 on UDP-blocked network | HTTP/3-capable client/server; UDP path blocked | Verify timeout, configured fallback behavior, final version, and send count |
| Connection reuse | Send multiple GETs on the same client | Verify reuse/pooling; do not assume ALPN runs again on every request |

Additionally measure:

- **Negotiated HTTP version** at client or gateway: HTTP/1.1, HTTP/2, HTTP/3.
- **Connect and TLS handshake time** separated from server processing time when telemetry permits.
- **Fallback rate**, TLS/protocol error count, timeouts, and stream/connection resets.
- **Actual requests received by the server** to spot unintended retries or replays, especially for write operations.
- **Load impact** when changing multiplexing levels, stream limits, connection pools, and timeouts.

Do not put URIs with tokens, `Authorization` headers, or sensitive bodies in logs. When recording protocol version metrics, use bounded-cardinality values rather than attaching full URLs as labels.

## 11. Implementation Decision Matrix

| Integration Requirement | Configuration/Design to Consider | What to Verify |
| --- | --- | --- |
| Standard HTTPS API, server supports both HTTP/1.1 and HTTP/2 | Allow `h2` and `http/1.1` in a compatible transport | Which version actual responses use; whether fallback occurs |
| Contract mandates HTTP/2 | Accept only compliant protocol, check version/telemetry | Fails clearly when endpoint offers only HTTP/1.1 |
| Standalone Java | JDK `HttpClient` with preferred version and `response.version()` | Actual JDK and path behavior |
| Spring MVC with `RestClient` | Select a request factory supporting the needed version | The actually instantiated factory, not just the fluent API |
| Spring WebFlux with `WebClient` | Select connector and allowed protocols; preserve reactive flow | Netty/connector runtime and ALPN config |
| Wanting to use HTTP/3 | Verify stack supports QUIC/HTTP3 and endpoint policy | UDP, discovery, TLS, fallback over TCP |
| Payment API prone to dropped responses | Use contract idempotency key / status lookup | No duplicates created when switching transports or retrying |

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Setting preferred HTTP/2 forces the server to return HTTP/2." | Preferred is only an intent; actual protocol is decided by capability and negotiation. |
| "Whenever HTTP/2 fails, every client automatically falls back to HTTP/1.1." | Fallback depends on allowed protocols, TLS endpoint, and implementation. |
| "TLS 1.3 always means HTTP/2 or HTTP/3." | TLS version and HTTP version are independent choices; HTTP/1.1 can still use TLS 1.3. |
| "Spring WebClient always uses HTTP/2." | Protocol depends on connector, config, and server; reactive does not imply HTTP/2. |
| "RestClient only supports HTTP/1.1." | RestClient uses a request factory; HTTP/2 support depends on the configured transport. |
| "A timeout is a signal to switch protocols and safely resend." | The server may have processed the request; retries must rely on idempotency/contract. |
| "If the backend uses HTTP/2, the client definitely uses HTTP/2." | Gateways/proxies can use different versions on each hop. |
| "A TLS certificate error can fall back to HTTP." | Never downgrade security to mask errors; connections must fail securely. |

## 13. Summary

Protocol negotiation is **a step in the connection lifecycle** before a normal HTTP request is exchanged. For HTTPS over TCP, TLS and ALPN select `h2` or `http/1.1` when client, endpoint, and policy all allow it; HTTP/3 has its own transport model and support requirements. The configured preferred version may differ from the actual version, especially behind proxies, gateways, or connectors.

**Fallback has clear boundaries:** choosing HTTP/1.1 right at the negotiation step can be valid compatibility behavior; resending a request after a connection/response error is a separate decision constrained by timeouts, retries, and idempotency. A reliable HTTP client must observe the real protocol, surface TLS/protocol errors clearly, test incompatible paths, and never trade security or business correctness for "making the call succeed."
