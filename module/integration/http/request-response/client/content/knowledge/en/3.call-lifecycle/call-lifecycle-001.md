# From URI to DNS, TCP Connection, TLS, and Sending the Request

## 1. What Steps Does an HTTP Request Go Through?

An HTTP client receives an application-level request description and then turns that description into network communication. To understand timeouts, connection errors, TLS certificates, or performance, you need to know which steps a request passes through and which steps the library handles.

For an HTTPS request going directly to a server, the general flow is:

~~~mermaid
flowchart TD
    A["Application creates request"] --> B["Parse and normalize URI"]
    B --> C{"Suitable connection in pool?"}
    C -- "Yes" --> H["Reuse connection"]
    C -- "No" --> D["Select proxy / route"]
    D --> E["DNS resolves hostname"]
    E --> F["Establish TCP to target address"]
    F --> G["TLS handshake and certificate verification"]
    G --> H
    H --> I["Build and send HTTP request"]
    I --> J["Server receives and processes request"]
    J --> K["Receive HTTP response"]
~~~

These steps form a straightforward model for a direct connection. In practice, a proxy may resolve the hostname on behalf of the client; a pooled connection can skip DNS, TCP handshake, and TLS handshake; HTTP/2 can carry multiple requests over the same TCP connection. Therefore, not every API call creates a new connection.

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, understanding this lifecycle helps us distinguish URI, DNS, TCP, TLS, and HTTP errors, while configuring timeouts, managing connections, and observing performance in the right places.

## 2. Starting from the URI: Identifying the Target and Resource

A URI (Uniform Resource Identifier) identifies the resource to which a request is directed. An HTTPS URI typically has the form:

~~~text
https://api.example.com:8443/v1/orders?state=paid&limit=20#results
\___/   \______________/ \__/\__________/ \___________________/ \_____/
scheme       host         port    path          query             fragment
~~~

| Component | Role | Example |
| --- | --- | --- |
| Scheme | Selects protocol and connection policy | `https` |
| Host | Hostname or IP address | `api.example.com` |
| Port | Target port; HTTPS defaults to 443, HTTP defaults to 80 | `8443` |
| Path | Resource path on the server | `/v1/orders` |
| Query | Parameters for the resource or operation | `state=paid&limit=20` |
| Fragment | Position within a client-side document | `results` |

### 2.1. URI Is Not Synonymous with Request Target

A fragment starting with `#` usually has meaning only on the client side. It is **not sent in the HTTP request target**. For the example above, the HTTP/1.1 request target is typically:

~~~http
GET /v1/orders?state=paid&limit=20 HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

The `#results` part does not appear. The server does not receive the fragment via a standard HTTP request.

With HTTP/1.1, a direct request typically uses origin-form (`/path?query`). When sending through some HTTP forward proxies, the client may use absolute-form containing the full URI. With HTTP/2, the corresponding information is represented using pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path`.

### 2.2. Choosing Scheme, Host, and Port Correctly

- `http` and `https` have different security policies. Do not send tokens or sensitive data over unencrypted HTTP.
- If no port is specified, the client uses the default port for the scheme unless the library or custom configuration specifies otherwise.
- The host can be a DNS name, IPv4, or IPv6. An IPv6 literal in a URI must be enclosed in square brackets, for example `https://[2001:db8::10]:8443/health`.
- Internationalized hostnames can be represented in DNS-compatible ASCII form (IDNA/Punycode) depending on the API and library.
- User-info such as `user:password@host` should not be used to embed credentials in URLs; URLs easily leak into logs, history, and error messages.

Paths and queries have their own encoding rules. Spaces, Unicode characters, and reserved characters must be encoded according to context. Do not encode an entire URI as a single string: doing so can turn structural delimiters (`/`, `?`, `&`, `=`) into data and change the meaning of the request. Also do not concatenate strings arbitrarily to build a query; use an appropriate URI builder or encoder API.

### 2.3. Absolute URI, Relative URI, and Base URI

A client often receives a base URI such as `https://api.example.com/v1/` and then constructs the URI for each endpoint. The resolution rules for `/` matter:

| Base URI | Relative URI | Result |
| --- | --- | --- |
| `https://api.example.com/v1/` | `orders` | `https://api.example.com/v1/orders` |
| `https://api.example.com/v1/` | `/orders` | `https://api.example.com/orders` |
| `https://api.example.com/v1` | `orders` | `https://api.example.com/orders` |

A leading `/` can replace the base URI's path. Therefore, standardize on whether base URIs have a trailing slash and verify the resulting URI in tests.

Example with the JDK:

~~~java
import java.net.URI;

URI base = URI.create("https://api.example.com/v1/");
URI endpoint = base.resolve("orders?state=paid");

System.out.println(endpoint);
// https://api.example.com/v1/orders?state=paid
~~~

Use `URI` to parse and resolve URIs instead of manual string concatenation. When accepting a URI from configuration or external data, validate the allowed scheme, host, port, and path. If the host can be controlled by a user, add policies preventing the application from calling internal addresses or disallowed endpoints; checking the initial string alone is not enough to protect the network path.

## 3. From Hostname to IP Address: DNS

TCP requires an IP address to open a connection. When a URI contains a hostname such as `api.example.com`, the client or proxy must resolve that name into one or more IP addresses.

A DNS query may lead to the following records:

- `A`: maps a hostname to an IPv4 address.
- `AAAA`: maps a hostname to an IPv6 address.
- `CNAME`: an alias pointing to another hostname, requiring further resolution.

A DNS resolver may query the operating system cache, a corporate network resolver, or a recursive DNS resolver. Results have a TTL (Time To Live), so they may be cached for a period of time. A hostname can return multiple addresses; which IP is chosen also depends on order, reachability, client policy, and the network environment.

### 3.1. Where Does DNS Happen?

| Connection Mode | Who Usually Resolves the Server Hostname? |
| --- | --- |
| Direct connection | The client or the operating system's resolver |
| HTTP through a forward proxy | Depends on the proxy and request form; the proxy may resolve the target hostname |
| HTTPS through an HTTP proxy using `CONNECT` | The client connects to the proxy; the proxy usually resolves the host in the `CONNECT` command |
| Networks with service discovery / internal DNS | Environment-configured resolvers may return private IPs or load balancer addresses |

This point is important when diagnosing issues: the client machine being able to resolve a hostname does not mean the proxy can resolve it, and vice versa. With a proxy, you need to check both the connection path to the proxy and the proxy's reachability to the target.

### 3.2. Multiple Addresses and IPv4/IPv6

DNS can return both IPv4 and IPv6 addresses. Some clients use a staggered parallel connection strategy (often called Happy Eyeballs) to avoid waiting too long when one address family does not work. You should not assume every Java library, operating system, or runtime version uses the same strategy.

DNS results can also change over time or by network location. Load balancers/CDNs may return different addresses to different resolvers. When investigating an error, recording the hostname, the connected address (if observable), the resolver, and the timestamp is much more useful than simply noting "API unreachable."

### 3.3. Distinguishing DNS Errors from Connection Errors

- **DNS failure:** no suitable address found, for example due to a wrong hostname or an unresponsive resolver. Java may represent this via `UnknownHostException` or a wrapping I/O error.
- **DNS succeeds but TCP fails:** an IP is obtained, but a connection cannot be established to `IP:port`; this may be because the server is not listening, or due to a firewall, route, or proxy.
- **DNS returns stale IP:** DNS cache or configuration has not updated yet; some addresses may still be active while others have been decommissioned.

You can run a quick check with `nslookup api.example.com` on Windows or `dig api.example.com` on systems with the `dig` tool. These commands check DNS from the shell environment; they do not prove the application is using the same resolver, proxy, or connection pool.

## 4. Establishing a TCP Connection

Once the target IP address and port are known, the client needs a transport connection. For HTTP/1.1 and HTTP/2 running over TLS/TCP, this step is typically the TCP three-way handshake.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as Server
    C->>S: SYN
    S-->>C: SYN + ACK
    C->>S: ACK
    Note over C,S: TCP connection established
~~~

The three steps—SYN, SYN-ACK, and ACK—synchronize state between both ends. After the handshake, TCP provides a reliable, ordered byte stream; it does not preserve HTTP message boundaries. The HTTP client and server must interpret bytes into requests/responses according to the protocol version.

### 4.1. What TCP Guarantees and Does Not Guarantee

TCP handles retransmitting lost segments, ordering data properly, and flow/congestion control. However:

- A successful TCP handshake only indicates that a connection to the other endpoint has been established.
- It does not prove TLS authentication succeeded.
- It does not prove the HTTP request was sent or processed by the server.
- It does not guarantee the server application completed the business operation.
- The connection can be reset or time out after the client has sent part or all of the request.

When a connection drops after sending a data-creating request, the client may not know whether the server committed it or not. This is the source of uncertain outcome states and the reason application-level idempotency/reconciliation is needed.

### 4.2. Ports and the Connection Pool

The client typically opens a connection from an ephemeral source port to the server port. A good HTTP client can reuse an established connection instead of creating a new TCP connection for every request.

- With HTTP/1.1, persistent connections allow sending multiple requests sequentially over the same connection when framing and connection state permit.
- With HTTP/2, multiple streams can run concurrently over the same TCP connection; one slow request does not necessarily monopolize the entire connection, although TCP packet loss can still affect streams because TCP delivers data in order.
- When the server or proxy closes a connection, the client must detect this and create a new connection when needed.
- A pool has its own limits and idle/lifetime policies; improper configuration can cause connection exhaustion, excessive handshakes, or attempts to use a connection already closed by the peer.

You should not create a new `HttpClient` for every request if the application can reuse a client. With JDK `HttpClient`, creating one properly configured instance and reusing it helps the library manage connections and resources more efficiently.

## 5. TLS: Securing the HTTPS Connection

For a direct HTTPS connection, after the TCP handshake, both sides perform a TLS handshake before exchanging HTTP application data. TLS provides encryption, integrity protection, and server authentication via certificates.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello (supported TLS, ciphers, SNI, ALPN)
    S-->>C: ServerHello and security parameters
    S-->>C: Certificate and authentication proof
    Note over C: Client verifies certificate chain and hostname
    C->>S: Complete handshake / key confirmation
    S-->>C: Complete handshake
    Note over C,S: TLS channel established; HTTP can be sent
~~~

This diagram is simplified to highlight the main components; the actual messages differ between TLS 1.2 and TLS 1.3.

### 5.1. SNI, Certificates, and Hostname Verification

A single IP address can serve multiple domains. The client sends **SNI (Server Name Indication)** during TLS so the server can select the certificate/configuration matching the hostname. Then the client must verify:

1. The certificate has a trust chain leading to a CA in an accepted trust store.
2. The certificate is within its validity period.
3. The hostname in the URI matches an identity issued to the certificate (usually in Subject Alternative Name).
4. Any other verification conditions required by the runtime's TLS policy.

If you call `https://api.example.com` but the certificate is only valid for `other.example.com`, TLS must fail even though TCP can connect to the IP. Similarly, a missing internal CA in the trust store can cause a Java client to report an untrusted certificate error.

Do not work around errors by disabling hostname verification or trusting all certificates. Instead, install the proper CA, fix the certificate chain/hostname, or configure a trust store appropriate for the environment.

### 5.2. ALPN and HTTP Version

**ALPN (Application-Layer Protocol Negotiation)** allows the client and server to agree on the application protocol running over TLS, such as `h2` for HTTP/2 or `http/1.1`. Even when a client prefers HTTP/2, the server and runtime can still negotiate HTTP/1.1 if HTTP/2 is unavailable.

Therefore, "HTTP/2 enabled" may mean the client prefers HTTP/2, not that every connection is guaranteed to use HTTP/2. Observe the actual protocol version of the response or connection logs.

### 5.3. Mutual TLS (mTLS)

Normally the server proves its identity to the client using a certificate. With mutual TLS, the server also requires the client to present a certificate to authenticate the calling application. The client must have the corresponding private key and a certificate chain trusted by the server. mTLS is a connection-level authentication layer; it does not replace API-level authorization and does not prove business-level success.

### 5.4. HTTPS Through a Proxy

When using an HTTP proxy for an HTTPS target, the client typically:

1. Opens a TCP connection to the proxy.
2. Sends `CONNECT api.example.com:443`.
3. The proxy establishes a TCP tunnel to the target and responds with success.
4. The client performs the TLS handshake through the tunnel with the target server.

The proxy may require its own authentication. If the proxy intercepts TLS and decrypts traffic per corporate policy, the trust/certificate model is different and the client may need to trust an organization-managed CA. You need to understand clearly whether the proxy tunnels or terminates TLS to diagnose issues accurately.

## 6. Building and Sending the HTTP Request

Once a suitable transport channel is available, the client encodes the request according to the negotiated HTTP version.

### 6.1. HTTP/1.1 Request

A simple HTTP/1.1 request looks like:

~~~http
POST /v1/orders?validate=true HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
Content-Length: 28

{"sku":"A-17","quantity":2}
~~~

Key parts:

- **Method:** `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, etc., indicating the intended operation.
- **Request target:** the path and query in an origin-form direct request.
- **Host:** identifies the server authority in HTTP/1.1; for non-default ports, the authority usually includes the port.
- **Headers:** metadata about content, authentication, caching, tracing, and what the client accepts.
- **Body:** payload sent if used by the method/endpoint contract.

### 6.2. Body Framing

The server needs to know where the request body ends. HTTP/1.1 typically uses `Content-Length` to specify the byte count or `Transfer-Encoding: chunked` to transmit the body in chunks when the length is not known in advance. These two framing mechanisms have their own rules; do not set both arbitrarily. HTTP/2 uses DATA frames and its own protocol framing mechanism, rather than HTTP/1.1 chunked transfer coding.

For JSON, `Content-Type: application/json` describes the media type being sent. `Accept: application/json` describes the response type the client expects. These two headers serve different roles.

### 6.3. Requests over HTTP/2

HTTP/2 does not send a text request line and text headers like HTTP/1.1. It uses binary frames and pseudo-headers:

~~~text
:method    POST
:scheme    https
:authority api.example.com
:path      /v1/orders?validate=true
content-type: application/json
accept: application/json
~~~

Streams are multiplexed over a single connection. This reduces the number of connections and allows multiple concurrent requests. However, flow control, stream limits, stream resets, and TCP issues still affect behavior. You cannot conclude that "HTTP/2 multiplexing" means timeouts no longer happen or congestion is impossible.

### 6.4. Sensitive Headers and Redirects

`Authorization`, cookies, and internal headers can contain sensitive information. When automatically following redirects, check whether the client forwards credentials to a different origin and what the library's policy is. Do not put tokens in query strings because URLs frequently appear in logs, proxies, and monitoring systems.

## 7. Example with JDK HttpClient

JDK `HttpClient` manages DNS, TCP, TLS, connection pooling, and HTTP framing details beneath the API. The application declares the URI, method, headers, body, and timeout; the library performs the communication.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class OrderApiExample {
    // Create a single client to reuse throughout the application lifecycle.
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NORMAL)
            .version(HttpClient.Version.HTTP_2)
            .build();

    public static void main(String[] args) throws Exception {
        URI uri = URI.create(
                "https://api.example.com/v1/orders?state=paid");

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + loadAccessToken())
                .GET()
                .build();

        try {
            HttpResponse<String> response = CLIENT.send(
                    request,
                    HttpResponse.BodyHandlers.ofString());

            System.out.println("HTTP status: " + response.statusCode());
            System.out.println("HTTP version: " + response.version());
            System.out.println("Response body: " + response.body());

            // 404/500 are still HTTP responses; handle them according to the API contract.
            if (response.statusCode() >= 200
                    && response.statusCode() < 300) {
                // Perform additional schema and business outcome validation here.
            } else {
                // Map status/error body to an appropriate application error.
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Request was interrupted", e);
        }
    }

    private static String loadAccessToken() {
        // Retrieve token from the application's secret/configuration provider.
        return System.getenv("API_ACCESS_TOKEN");
    }
}
~~~

Key points to understand:

- `connectTimeout` bounds the time to establish a new connection. If the client reuses an existing connection, the request does not need to repeat the entire TCP/TLS handshake.
- `HttpRequest.timeout` sets a deadline for the request according to the JDK API; it is distinct from the timeout for establishing a connection.
- `version(HTTP_2)` expresses the preferred version. Check `response.version()` to see the actual negotiated version.
- `send(...)` can throw `IOException` on I/O errors and `InterruptedException` when the thread is interrupted. Status `404` or `500` does not automatically become an `IOException`; they are returned inside `HttpResponse`.
- `BodyHandlers.ofString()` collects the body into a string. For large or streaming responses, consider a different body handler and control body size/consumption.
- `HttpClient` is a reusable object designed for multiple requests. Avoid creating a new client on every call.

In the example, `loadAccessToken()` only illustrates a token source; a real application must handle missing/expired tokens and must never log tokens.

## 8. Timeouts and Errors by Stage

A generic error such as "request failed" does not tell you where the failure occurred. Classifying by stage helps locate the root cause and decide whether to retry.

| Stage | Common Symptoms | Possible Causes |
| --- | --- | --- |
| Parse URI | `IllegalArgumentException` or URI creation error | Malformed URI, missing scheme/host, invalid characters |
| DNS | `UnknownHostException` or resolver error | Wrong hostname, DNS unavailable, resolver misconfiguration |
| TCP connect | `ConnectException`, connect timeout | Closed port, server not listening, firewall, route, proxy |
| TLS handshake | `SSLHandshakeException`, certificate error | Untrusted CA, hostname mismatch, expired certificate, TLS config |
| Send/read data | `IOException`, connection reset | Peer closed socket, proxy/network reset, I/O error |
| Wait for response | `HttpTimeoutException` or equivalent timeout | Slow server processing, slow network, deadline too short |
| HTTP response | `HttpResponse` received with 4xx/5xx status | Server/API rejected the request or encountered an HTTP-layer error |
| Parse body | JSON/schema error or body stream failure | Response violates contract, corrupted/incomplete body |

`HttpTimeoutException` by itself does not indicate that the server did not process the request. If a timeout occurs after the request has already been sent, the server may have executed side effects. For operations such as creating an order, transferring funds, or submitting a command, use an idempotency key or a status-lookup API before resending.

Time limits must be separated:

- **Connect timeout:** maximum time to wait for establishing a new connection.
- **Request/response timeout:** time limit for the request per the client API.
- **Business deadline:** total time the caller allows for the entire flow, which may span multiple requests and retries.
- **Proxy/load balancer/server timeouts:** independent limits at other hops along the path.

If every layer has its own timeout and retry without a shared deadline, the actual wait time can exceed expectations. Propagate a deadline or time budget across all integration layers.

## 9. Observing the Request Lifecycle

A log entry showing only `status=500` is not enough to know how long DNS, connect, or TLS took. For an integrated HTTP client, track the following signals:

| Observability Group | Useful Data |
| --- | --- |
| Target | Normalized scheme, hostname, port, endpoint; avoid queries containing sensitive data |
| DNS | Resolution duration, resolved/selected address if observable in the runtime |
| Connection | New vs. reused connection, connect time, proxy, number of connections/streams |
| TLS | TLS version, cipher suite, certificate verification result, ALPN |
| HTTP request | Method, HTTP version, body size, send timestamp |
| HTTP response | Status, loggable headers, time to response headers, and time to read body |
| Correlation | Trace ID, request ID, operation ID, attempt |

For JDK `HttpClient`, the high-level API does not expose every DNS/TCP/TLS milestone per request out of the box. You can combine HTTP client logs, Java Flight Recorder (JFR), OS/proxy metrics, and network observability tools. Do not assume total latency equals server processing time: it can also include DNS, connect, TLS, queueing, body transmission, and response reading.

Protect sensitive data in telemetry: do not log access tokens, cookies, private keys, payment data, or bodies containing personal information. For URLs, normalize endpoints and strip/mask query parameters that could contain secrets.

## 10. Testing Each Stage of the Lifecycle

A test that only mocks a `200 OK` response does not verify DNS, TCP, or TLS. Choose test tools and environments according to the stage you need to verify.

| Scenario | How to Reproduce in Test | What to Verify |
| --- | --- | --- |
| Invalid URI or wrong resolution | Unit test with valid URIs, missing host, leading/trailing slashes in paths, queries needing encoding | Client constructs the right scheme/host/path/query |
| Unresolvable DNS | Non-existent test hostname or mock resolver | Classifies as DNS error; does not misreport as an HTTP status |
| TCP refused | Connect to a test port with no listener | Classifies as connect failure |
| TCP timeout | Test environment with controlled firewall/packet drop | Timeout handling and connection diagnostics |
| Untrusted certificate | HTTPS test server using a CA not in the trust store | TLS fails properly; do not disable verification to make tests pass |
| Hostname mismatch | Certificate does not contain the request hostname | Client rejects the certificate |
| mTLS missing client certificate | Test server requires a client certificate | Verify TLS authentication failure |
| Redirect | Mock server returns 301/302/307/308 | Method/body/headers follow redirect policy |
| HTTP/2 | Test server supports HTTP/2 and ALPN | Verify actual negotiated protocol, not just preference config |
| Slow response/slow body | Mock server delays headers or body | Timeout, cancellation, and resource release |
| Server closes socket | Test server closes connection during send | I/O error handling and uncertain outcome handling |

WireMock or MockWebServer are useful for testing HTTP-layer status, headers, bodies, redirects, and latency. To test real DNS, TLS, proxies, and TCP, you need integration tests in a controlled network environment. An in-process mock HTTP handler cannot prove the application verifies certificates as it would over real TLS.

## 11. HTTP Client Implementation Checklist

Before moving an adapter to production, review the following questions:

1. Does the URI have the correct scheme, hostname, port, path, and query? Are fragments or credentials accidentally sent in the URL?
2. Are the base URI and endpoint resolution consistent regarding `/`?
3. Does the client connect directly or through a proxy? Who resolves the target hostname?
4. Is the connection pool reused? Are there connection limits, idle timeouts, and handling for peer-closed connections?
5. Does TLS verify the certificate chain and hostname? Are the trust store and mTLS configured properly?
6. Does the actual ALPN/protocol match requirements? Is HTTP/1.1 fallback monitored?
7. Do the method, request target, headers, content type, and body framing conform to the contract?
8. Do connect timeout, request timeout, and end-to-end deadline work together sensibly?
9. Does telemetry distinguish DNS, connect, TLS, HTTP status, and body-read errors?
10. If the connection drops after sending a request, does the application handle the uncertain state and avoid duplicate side effects?

An HTTP request does not "jump straight" from a URI to a server. It is parsed, routed, name-resolved, connected, secured with TLS (for HTTPS), encoded as HTTP, and only then sent. Understanding each step helps pinpoint where errors occur, configure clients intentionally, and avoid wrong conclusions when a request times out or a connection drops.
