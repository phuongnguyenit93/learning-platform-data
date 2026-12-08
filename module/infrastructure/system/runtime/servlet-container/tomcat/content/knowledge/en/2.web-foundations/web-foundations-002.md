# DNS, TCP, TLS, and HTTP in a Web Connection

When a user opens an address like `https://app.example.com/orders?id=42`, the browser must find the server serving the domain name, establish a communication path to the server, verify the remote peer, create a protected channel, and only then send the HTTP request. On the server side, if the application runs on Apache Tomcat, the request passes through the connector and the servlet container's processing chain before reaching the application's servlet or controller.

DNS, TCP, TLS, and HTTP solve four different problems:

| Component | Question it answers | Primary role |
|---|---|---|
| DNS | What address does `app.example.com` point to? | Resolves domain names into IP addresses and related records |
| TCP | Can the two endpoints exchange a reliable byte stream? | Establishes connections, delivers ordered data, and handles packet loss |
| TLS | How do we know we are connecting to the right server and protecting data in transit? | Authentication, encryption, and integrity protection |
| HTTP | What does the client want the server to do and how does the server reply? | Defines requests, responses, headers, body, and status codes |

These components are typically stacked in layers. DNS usually runs before connecting to the server; TCP creates the transport path; TLS protects that path; HTTP carries the application exchange inside TLS. This is the common model for HTTPS over HTTP/1.1 or HTTP/2. HTTP/3 is a different case: it runs over QUIC on top of UDP, and QUIC integrates TLS 1.3 and reliable transport functionality.

## 1. Tracing an HTTPS access

Suppose a user enters the following URL:

```text
https://app.example.com:443/orders?id=42
```

The browser parses the components:

- `https` is the scheme, indicating HTTP protected by TLS.
- `app.example.com` is the hostname to resolve.
- `443` is the destination port; this is the default port for HTTPS, so it is usually omitted from the URL.
- `/orders` is the resource path.
- `id=42` is the query string sending additional order identification data.

A fresh visit, with no existing connection to reuse, may proceed in the following sequence:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant D as DNS resolver
    participant S as Server or reverse proxy
    participant T as Tomcat
    participant A as Java Application

    B->>D: Query address for app.example.com
    D-->>B: Return IP address (A/AAAA)
    B->>S: TCP SYN to IP:443
    S-->>B: TCP SYN-ACK
    B->>S: TCP ACK
    Note over B,S: TCP connection established
    B->>S: TLS ClientHello (SNI, ALPN, key share)
    S-->>B: TLS ServerHello, certificate, and Finished
    B->>S: TLS Finished
    Note over B,S: Both sides have session keys and TLS channel
    B->>S: HTTP GET /orders?id=42
    S->>T: Forward request if proxy is present
    T->>A: Filter and servlet/controller processing
    A-->>T: Application result
    T-->>S: HTTP response if proxy is present
    S-->>B: HTTP response over TLS
```

The diagram illustrates a simplified flow. In practice, the browser may pull DNS results from cache, reuse an open TCP/TLS connection, connect to a CDN or load balancer, or use HTTP/3. If TLS terminates at a reverse proxy, Tomcat may receive internal HTTP or a second HTTPS connection. Therefore, a user opening a page does not necessarily trigger exactly one DNS query, one TCP connection, and one new TLS session.

## 2. DNS: finding the server's address

Humans remember `app.example.com` more easily than an IP address. Computers need an IP address to send packets to the destination. DNS (Domain Name System) provides the mechanism to resolve domain names into records such as IPv4, IPv6, or aliases.

### 2.1. Path of a DNS query

Typically, the operating system has a stub resolver that sends questions to a recursive resolver configured by the network, ISP, or user. The recursive resolver looks for an answer in its cache; if none is found, it may successively query the root DNS servers, TLD servers (such as `.com`), and the authoritative servers for `example.com`.

The authoritative server returns the authoritative record for that DNS zone. The resolver caches the answer according to its TTL and returns the result to the client. Actual queries may be shortened by caches in the browser, operating system, router, or recursive resolver.

```text
Browser / Operating System
          |
          v
    Stub resolver
          |
          v
  Recursive resolver ---- cache still valid? ---- Yes ----> Reply
          |
          +----> Root DNS
          |         |
          +----> TLD DNS (.com)
          |         |
          +----> Authoritative DNS (example.com)
                    |
                    v
             A / AAAA / CNAME record
                    |
                    v
             Return address to client
```

Common record types:

| Record | Meaning | Illustrative example |
|---|---|---|
| `A` | Maps a hostname to an IPv4 address | `app.example.com -> 203.0.113.10` |
| `AAAA` | Maps a hostname to an IPv6 address | `app.example.com -> 2001:db8::10` |
| `CNAME` | Alias pointing to another hostname | `www.example.com -> app.example.com` |
| `MX` | Mail server receiving email for a domain | `example.com -> mail.example.com` |
| `NS` | Authoritative DNS server for a zone | `example.com -> ns1.example.net` |
| `TXT` | Text data, commonly used for verification and email policies | SPF, DKIM, or domain verification values |

Browsers typically care about `A` and `AAAA` when opening a connection. A hostname can have multiple addresses for load balancing, failover, or geographic routing. DNS does not decide which path HTTP will use, nor does it choose the application's TCP port; the port usually comes from the scheme and URL.

### 2.2. TTL and caching

TTL (Time To Live) specifies how long a DNS answer may be cached. A long TTL reduces query volume and resolution latency, but IP address changes can take time to propagate across caches. A short TTL makes changes take effect faster, at the cost of generating more DNS queries.

DNS caching also explains why two visits to the same page can behave differently: the first visit must resolve the domain name; subsequent visits may use a non-expired cached result in the browser or OS. Cache expiration does not mean the web server has stopped running; it simply means the client needs to query DNS again.

### 2.3. Which protocol does DNS use?

Traditional DNS typically uses UDP port 53 for standard queries. TCP port 53 is also used, for example when a response is truncated or during certain zone transfer operations. DNS over TLS (DoT) and DNS over HTTPS (DoH) protect DNS queries on the path to the resolver. DoH can use the standard HTTPS port, but the DNS payload remains a separate protocol carried inside HTTP.

DNS resolves a hostname to an address. It does not prove that the server is the legitimate server for the website; hostname and certificate verification take place in TLS.

## 3. TCP: creating a reliable data stream

Once it has an IP address, the browser must connect to the service's address and port, such as `203.0.113.10:443`. With HTTPS running over HTTP/1.1 or HTTP/2, TCP is typically the transport protocol underneath TLS.

### 3.1. Three-way handshake

TCP establishes a connection using a three-way handshake:

```text
Client                                  Server
  |                                       |
  | -------- SYN -----------------------> |
  | <------- SYN + ACK ----------------- |
  | -------- ACK -----------------------> |
  |                                       |
  |        TCP connection ready           |
```

1. The client sends `SYN` to request opening a connection and exchange an initial sequence number.
2. The server replies with `SYN-ACK`, acknowledging the request and sending the server's sequence number.
3. The client sends `ACK` to confirm. Both sides can now begin transmitting data.

These three steps synchronize connection state and byte sequence numbers between both endpoints. This is not an HTTP exchange; at this point, TCP has only provided the transport channel.

### 3.2. What does TCP guarantee?

TCP provides a bidirectional, reliable, and ordered byte stream. Its main mechanisms include:

- **Sequencing and acknowledgment:** the receiver acknowledges received data so the sender knows which portions have arrived.
- **Retransmission:** lost or unacknowledged data can be re-sent.
- **Flow control:** adjusts the amount of data sent according to the receiver's capacity to accept it.
- **Congestion control:** adjusts sending rate based on network conditions to avoid overloading the network.
- **Segmentation and reassembly:** splits data into segments during transmission and reassembles them into a byte stream on the receiving side.

TCP has no awareness of HTTP request boundaries. If an application writes twice to a socket, the receiving side may read the data across multiple reads or merged into a single read. The HTTP layer must parse the syntax itself to identify requests, headers, and bodies.

### 3.3. Keeping connections open for reuse

Establishing TCP incurs latency. If the browser had to open a new connection for every image, CSS file, JavaScript file, and API call, handshake overhead would increase. HTTP/1.1 supports persistent connections (often called keep-alive), allowing multiple requests and responses to travel sequentially over the same TCP connection. HTTP/2 goes further by allowing multiple concurrent HTTP streams over a single TCP connection.

TCP/HTTP keep-alive is not the same as an application login session. A connection can be closed while the user remains logged in; conversely, an open connection can serve many requests across different operations.

## 4. TLS: authentication and data protection

TLS (Transport Layer Security) typically sits between HTTP and TCP in traditional HTTPS. TLS addresses three requirements:

1. **Confidentiality:** observers on the wire cannot read the encrypted HTTP content.
2. **Integrity:** unauthorized tampering with data can be detected.
3. **Authentication:** the client verifies the certificate to confirm it is connecting to the expected hostname; depending on the system, the server may also require a client certificate.

TLS does not replace DNS or TCP. DNS helps find the address, TCP provides the byte stream, and TLS creates a secure channel over that stream.

### 4.1. TLS 1.3 handshake at a high level

For a new TLS 1.3 connection, the typical sequence simplified is as follows:

1. **ClientHello:** the client sends supported TLS versions, cipher suites, key share, and extensions. `server_name` (SNI) typically indicates the hostname the client wants to access; `ALPN` indicates the application protocols the client supports, such as `h2` or `http/1.1`.
2. **ServerHello:** the server selects matching parameters and sends its key share. Both sides can now compute the secret used to derive session keys.
3. **Certificate and proof of key possession:** the server sends the certificate chain and a signature verification message within the handshake. The client checks the certificate chain, hostname, validity period, and trust conditions.
4. **Finished:** both sides verify the handshake messages. Once complete, application data is protected with the derived session keys.

TLS 1.3 typically completes a full handshake in one network round trip after TCP has connected. TLS 1.2 has a different sequence and number of round trips. When reconnecting, TLS session resumption can reduce handshake overhead; TLS 1.3 also defines 0-RTT for early data in certain cases. 0-RTT data carries replay risk, so it should only be used for suitable operations with replay protection.

### 4.2. How does the browser verify a certificate?

Server certificates are typically signed by a CA (Certificate Authority). The browser or operating system verifies the chain from the server certificate up to a trusted root CA. Verification also includes:

- The hostname in the URL must match a name in the certificate's Subject Alternative Name (SAN).
- The certificate must be valid at the current time.
- The signatures and CA chain must be valid, using acceptable algorithms.
- Any additional browser or enterprise policy checks, if applicable.

A certificate valid for `api.example.com` is not automatically valid for `admin.example.com`, unless the SAN includes that name or a matching wildcard. An expired certificate, hostname mismatch, or missing intermediate CA can all cause the browser to reject the connection.

### 4.3. SNI and ALPN

A single IP address can serve multiple HTTPS websites. SNI allows the client to send the desired hostname right in the `ClientHello` so the server can choose the matching TLS configuration and certificate. ALPN allows both sides to agree on the application protocol after TLS, such as HTTP/2 (`h2`) or HTTP/1.1.

SNI and ALPN are TLS extensions, not HTTP headers. They are exchanged before the HTTP request is sent. In some newer configurations with Encrypted ClientHello (ECH), sensitive ClientHello details such as the hostname can be better concealed; support depends on the client, DNS, and server.

### 4.4. Where does TLS terminate?

If Tomcat receives HTTPS directly, Tomcat's connector accepts the TCP connection and performs the TLS handshake. If the system places a reverse proxy or load balancer in front, TLS usually terminates at the proxy:

```text
Browser -- HTTPS/TLS --> Reverse proxy -- HTTP or HTTPS --> Tomcat
```

In this model, the proxy is responsible for the public certificate and encryption on the leg from client to proxy. If the leg from proxy to Tomcat uses HTTP, traffic on the internal network is not protected by TLS; network boundaries and security requirements must be evaluated. If internal HTTPS is used, the two legs have two independent TLS sessions.

## 5. HTTP: sending requests and receiving responses

Once TCP and TLS are ready, the browser sends the HTTP request. HTTP defines how resources, methods, metadata, content, and processing outcomes are described.

### 5.1. An illustrative HTTP/1.1 request

```http
GET /orders?id=42 HTTP/1.1
Host: app.example.com
Accept: application/json
Accept-Language: vi-VN,vi;q=0.9
Cookie: JSESSIONID=abc123
Authorization: Bearer <access-token>
```

A request consists of:

- **Method:** `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, and other methods describing the client's intent.
- **Request target:** path and query string identifying the resource or operation.
- **Headers:** metadata such as host, desired content type, cookies, authentication credentials, and caching directives.
- **Body:** data sent to the server, commonly found in `POST`, `PUT`, or `PATCH`; for example JSON or multipart form data.

With HTTP/2, data is not sent as text lines like in the HTTP/1.1 example. HTTP/2 uses frames and streams; pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` represent the corresponding information.

### 5.2. Responses and status codes

The server returns a response containing a status code, headers, and optionally a body:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"id":42,"status":"PAID"}
```

Status code groups:

| Group | Meaning | Examples |
|---|---|---|
| `1xx` | Informational while processing | `100 Continue` |
| `2xx` | Request succeeded | `200 OK`, `201 Created`, `204 No Content` |
| `3xx` | Redirection or cache usage | `301 Moved Permanently`, `302 Found`, `304 Not Modified` |
| `4xx` | Issue with the request or client permissions | `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found` |
| `5xx` | Error when the server or an upstream component processes the request | `500 Internal Server Error`, `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout` |

HTTP does not retain application state between requests by default. Cookies, tokens, or sessions help applications associate multiple requests with the same user. For example, Tomcat can create an `HttpSession` and send its identifier in the `JSESSIONID` cookie. The browser sends the cookie back on subsequent requests so the application can look up the corresponding session.

### 5.3. HTTP/1.1, HTTP/2, and HTTP/3

| Version | Typical transport protocol | Key characteristics |
|---|---|---|
| HTTP/1.1 | TCP; HTTPS typically adds TLS | Text-based request/response; keep-alive; one connection does not process multiple responses concurrently via HTTP/2-style multiplexing |
| HTTP/2 | TCP + TLS in common browser deployments | Binary frames, multiplexes multiple streams on one connection, HPACK header compression |
| HTTP/3 | QUIC over UDP, integrated TLS 1.3 | Multiplexes streams at the QUIC layer, reducing head-of-line blocking impact across streams when packets are lost at the transport layer |

HTTP/2 multiplexes multiple streams, yet still shares a single TCP stream. When a TCP segment is lost, TCP must restore byte ordering before passing subsequent data upward; this can stall other streams on the same connection. HTTP/3 uses QUIC with more independent streams at the transport layer, so data loss on one stream is less likely to block other streams. Because HTTP/3 runs over QUIC/UDP, you should not describe every HTTPS connection as necessarily having a TCP handshake.

## 6. How does a request enter Apache Tomcat?

Apache Tomcat is a servlet container. It accepts connections according to its connector configuration, converts HTTP bytes into request/response objects, and dispatches the request to a deployed web application. Tomcat is not responsible for DNS resolution for the browser; DNS usually takes place on the client or resolver side. Tomcat is also not necessarily the TLS termination point if the system has a reverse proxy.

### 6.1. Connector and path inside the container

When Tomcat receives HTTP/1.1 directly, a connector listens on a TCP port, such as `8080`. With HTTPS, the connector is configured for TLS, such as port `8443`. After receiving and parsing the request, Tomcat hands processing to Catalina. At a high level, the path includes:

1. **Connector:** accepts connections, handles the protocol, and converts data into internal request/response objects. With direct HTTPS, the connector also performs TLS.
2. **Engine:** entry point of the Catalina processing engine.
3. **Host:** selects the virtual host based on hostname or default configuration.
4. **Context:** selects the corresponding web application, typically associated with a context path.
5. **Pipeline and Valve:** executes container-level processing as configured.
6. **Filter chain:** runs the application's servlet filters, such as authentication, logging, or CORS.
7. **Servlet/controller:** processes the request, invokes services, and accesses business components.

Exact class names and detailed ordering can vary depending on configuration or integrated frameworks, but this model helps identify where to inspect once a request has reached Tomcat.

### 6.2. Direct HTTPS configuration on Tomcat

The following example illustrates an HTTPS connector. Keystore path, certificate type, and password must be adjusted to the actual environment:

```xml
<Connector
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    port="8443"
    SSLEnabled="true"
    scheme="https"
    secure="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/server.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="CHANGE_ME"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Meaning of notable attributes:

- `port`: TCP port the connector listens on.
- `protocol`: connector implementation; NIO is a common choice.
- `SSLEnabled`: enables TLS processing for the connector.
- `scheme` and `secure`: ensure the request accurately reflects that the client used HTTPS.
- `SSLHostConfig`: groups TLS configuration for a host.
- `Certificate`: specifies the certificate and private key stored in the keystore.
- `protocols`: restricts allowed TLS versions according to deployment policy.

This is an illustrative configuration and should be verified against the Tomcat version in use and its corresponding documentation. Do not commit real keystore passwords to Git or shared configuration files; provide secrets using your deployment environment's secret management mechanism. Private keys must be protected with strict access permissions.

### 6.3. Tomcat behind a reverse proxy

In production, a proxy or load balancer typically sits in front of Tomcat to handle public certificates, load balancing, connection limits, compression, or routing:

```text
Internet
   |
   | HTTPS :443
   v
Reverse proxy / Load balancer
   |
   | HTTP :8080 or HTTPS :8443 on internal network
   v
Tomcat Connector
   |
   v
Web application
```

The proxy can pass original request details through headers such as `Forwarded` or `X-Forwarded-Proto` and `X-Forwarded-For`. The application and Tomcat should trust these headers only when the request comes from a configured trusted proxy. Accepting headers sent directly by external clients allows IP addresses or schemes to be spoofed. Proper proxy-awareness configuration also helps the application generate HTTPS redirects and log client addresses accurately.

## 7. Observing and testing each layer

When a website is unreachable, identify the first layer that fails. Do not start by editing a servlet if the request has not resolved DNS or established a TCP connection.

### 7.1. Checking DNS

```bash
dig app.example.com A
dig app.example.com AAAA
nslookup app.example.com
```

Check the returned answer, TTL, and which resolver is being used. If results differ across networks, check caches, split-horizon DNS, VPN settings, or corporate DNS.

### 7.2. Checking TCP and TLS

```bash
# Check whether a TCP connection can be made to the port
nc -vz app.example.com 443

# Inspect the TLS handshake, certificate, and ALPN
openssl s_client -connect app.example.com:443 \
  -servername app.example.com \
  -alpn h2
```

`nc` only checks the ability to open a TCP connection to the port. `openssl s_client` lets you inspect the server certificate, verification result, and protocol selected via ALPN. When running in production environments, note that connecting by IP without sending SNI may cause the server to return the default certificate of a different virtual host.

### 7.3. Checking HTTP

```bash
# Inspect request/response details using HTTP/1.1
curl -v --http1.1 https://app.example.com/orders?id=42

# Request HTTP/2 if supported by curl and the server
curl -v --http2 https://app.example.com/orders?id=42

# Bypass DNS to test a specific IP while keeping hostname/SNI
curl -v --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/orders?id=42
```

`curl -v` displays resolution, connection, TLS, and HTTP headers in enough detail to isolate many issues. `--resolve` is useful when testing a specific IP while keeping the hostname in the URL, ensuring SNI and certificate hostname verification continue to use `app.example.com`.

### 7.4. Correlating with Tomcat logs

If DNS, TCP, TLS, and HTTP all succeed but the application returns an error, inspect the access log, Tomcat logs, and application logs matching the timestamp, request path, or correlation ID. The access log confirms whether the request reached Tomcat and records the status, processing time, and bytes returned. Application logs help pinpoint errors in filters, servlets/controllers, services, or external dependencies.

When deep TLS or JVM investigation is required, diagnostic logging can be enabled briefly following the instructions for your running version. These logs can be very large and contain sensitive data; restrict their duration, access permissions, and logged contents.

## 8. Distinguishing common errors

| Symptom | Layer to check first | Example causes |
|---|---|---|
| `NXDOMAIN` | DNS | Domain does not exist or querying the wrong zone |
| `SERVFAIL` | DNS | Resolver could not obtain a valid answer from the authoritative server |
| `Connection timed out` | TCP / network | Firewall blocking, routing error, unresponsive server, or filtered port |
| `Connection refused` | TCP / service | Destination host is reachable, but no process is listening on that port or firewall actively rejects |
| Expired certificate or hostname mismatch | TLS | Stale certificate, wrong SAN, incorrect SNI/virtual host configuration |
| `protocol_version` or cipher error | TLS | Both sides lack a common version or cipher suite under configured policy |
| Repeated `301` / `302` | HTTP / proxy | Redirect loop between HTTP and HTTPS or misconfigured forwarded scheme |
| `401` / `403` | HTTP / application security | Missing authentication credentials or insufficient permissions |
| `404` | HTTP / application routing | Wrong context path, route, or nonexistent resource |
| `500` | Application / Tomcat | Exception in filter, servlet, controller, or business layer |
| `502` / `503` / `504` | Proxy / upstream | Tomcat unavailable, overloaded, or proxy did not receive a timely response |

An error code can originate from multiple components. For instance, `502` is usually reported by a proxy as an upstream error, yet the root cause might be a Tomcat connector not listening, an internal connection refused, or an unresponsive application. Use proxy and Tomcat logs with matching timestamps to find the breaking point.

## 9. Impact on latency and performance

Page load time is the sum of several stages: DNS resolution, connection establishment, TLS handshake, HTTP processing time on the server, and response transfer time. A page referencing multiple external hostnames can trigger additional resolutions and connections.

Common ways to reduce overhead include:

- **Appropriate DNS caching:** reduces repeated lookups while setting TTLs aligned with IP rotation strategies.
- **Connection reuse:** keep-alive and connection pooling avoid repeating TCP/TLS handshakes for each request.
- **TLS session resumption:** reduces handshake cost when clients reconnect, if permitted by configuration and security policy.
- **HTTP/2 or HTTP/3:** multiplexes multiple requests over fewer connections; verify actual support across client, proxy, and server.
- **Appropriate proxy/CDN placement:** brings connection endpoints closer to users, caches static content, and offloads Tomcat.
- **Per-layer timing observation:** distinguish DNS time, connect time, TLS time, time to first byte, and full response transfer time.

Increasing Tomcat's thread count will not fix DNS failures, TLS handshake issues, or network congestion. Conversely, raising timeouts across all layers can keep failing connections holding resources longer. Identify the slow layer and inspect the corresponding metrics before changing configuration.

## 10. Sequential diagnostic procedure

When an HTTPS URL does not work, you can follow this check sequence:

1. **Verify the URL:** are hostname, scheme, port, and path correct?
2. **Verify DNS:** does the hostname return the expected IP address? Are there discrepancies between resolvers or networks?
3. **Verify TCP:** can the client open a connection to the target IP and port?
4. **Verify TLS:** does the server return the right certificate for the hostname? Are the TLS version and ALPN negotiated successfully?
5. **Verify HTTP:** is the request sent, and what are the status code and response headers?
6. **Verify entry into Tomcat:** does the request appear in the access log? Are the connector, context path, and filter chain working?
7. **Verify the application:** are the servlet/controller, services, database, and dependent services succeeding?

This order isolates problems along protocol boundaries. If `curl` cannot complete the TLS handshake, editing a controller usually will not solve the issue. If Tomcat's access log already records the request with status `500`, DNS and network connectivity have most likely succeeded; focus on container and application logs.

## 11. Key takeaways

- DNS locates the address for a hostname; results may be cached and may contain multiple IPs.
- TCP establishes a reliable byte stream for HTTP/1.1 and HTTP/2; a TCP handshake is not an HTTP handshake.
- TLS authenticates the server and protects data; certificates must match the hostname and trust chain.
- HTTP defines requests/responses. HTTP/1.1 and HTTP/2 typically run over TCP; HTTP/3 runs over QUIC/UDP and integrates TLS 1.3.
- Tomcat receives requests through a connector and passes them into the servlet container pipeline. TLS may terminate at Tomcat or at a reverse proxy.
- When troubleshooting, check DNS, TCP, TLS, HTTP, the Tomcat connector, and application code in order to locate the failing layer.
