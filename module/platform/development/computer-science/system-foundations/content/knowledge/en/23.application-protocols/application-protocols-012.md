# Connecting Domain Names, DNS, TCP or QUIC, TLS, and HTTP in a Single Visit

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners connect how computers represent data, execute programs, manage memory, store files, and transmit information over networks to explain system performance and reliability. This lesson belongs to the **Application Protocols** chapter and traces a single HTTPS visit from the moment a browser receives a URL until the HTTP content is returned. Through this, learners see the roles of DNS, TCP or QUIC, TLS, and HTTP, as well as why one visit can involve multiple handshakes and lookups.

## 1. Looking at the entire journey

When entering `https://www.example.com/products?id=42` into a browser, the application must locate the destination server, establish a secure transport channel, send an HTTP request, and process the response. A typical flow can be summarized as follows:

```mermaid
flowchart TD
    A[User opens HTTPS URL] --> B[Parse scheme, hostname, port, path]
    B --> C{Reusable matching connection exists?}
    C -->|Yes| H[Send HTTP request over existing connection]
    C -->|No| D[DNS lookup or use cache]
    D --> E[Receive IP address and service info]
    E --> F{Select transport protocol}
    F -->|HTTP/1.1 or HTTP/2| G[TCP handshake then TLS handshake]
    F -->|HTTP/3| I[QUIC handshake using TLS 1.3]
    G --> J[Negotiate ALPN and verify certificate]
    I --> K[Negotiate ALPN and verify certificate]
    J --> L[Send HTTP request]
    K --> L
    H --> M[Server returns HTTP response]
    L --> M
    M --> N[Browser processes status, headers, and body]
```

This is a general model. Actual ordering can vary because browsers use caches, resolve DNS asynchronously, open parallel connections, route through proxies, or reuse existing connections. Not every press of Enter repeats every step from scratch.

## 2. Parsing the URL before connecting

A URL tells the browser which resource to reach and how to reach it. Example:

```text
https://www.example.com:443/products?id=42#details
```

| Component | Value | Role |
|---|---|---|
| Scheme | `https` | Selects HTTP access protected by TLS |
| Hostname | `www.example.com` | Server name to resolve or match against existing connections |
| Port | `443` | Destination port; default for HTTPS, so usually omitted |
| Path | `/products` | Resource path on the server |
| Query | `id=42` | Query parameters sent along with the HTTP request |
| Fragment | `details` | Client-side anchor; normally not sent in the HTTP request |

The browser normalizes the URL, identifies the origin, and checks related policies such as HSTS, cache, service workers, and proxy rules. An origin is typically defined by the tuple of scheme, hostname, and port. Two URLs sharing a hostname with different schemes or ports can belong to different origins.

With HTTPS, the browser must protect data using TLS. If a URL uses unencrypted HTTP, the TLS steps do not occur, though the browser still must resolve the target address and establish a transport connection.

## 3. DNS: turning domain names into routing information

Humans normally remember names like `www.example.com`, while IPs are addresses used to route packets to the destination machine. **DNS (Domain Name System)** provides a distributed system for looking up domain names and related records.

Browsers or operating systems check local caches first. If no valid answer exists, the app queries a configured DNS resolver. The resolver can answer from its cache or run recursive/iterative queries across DNS servers to find authoritative data.

A typical recursive resolution process includes:

1. The stub resolver on the device sends a query to the recursive resolver, usually configured by the network, ISP, or organization.
2. On a cache miss, the recursive resolver queries a root server to find the servers managing the top-level domain such as `.com`.
3. The resolver queries a TLD server to locate the authoritative DNS servers for `example.com`.
4. The resolver queries an authoritative name server to retrieve records for `www.example.com`.
5. The resolver returns the answer to the device and may cache it according to TTL.

In practice, intermediate steps are often already cached, so the resolver does not query from root every time. DNS can also be queried over UDP, TCP, DNS over TLS (DoT), or DNS over HTTPS (DoH), depending on configuration. DNS over UDP port 53 is common; TCP may be used for large responses, truncated replies, or protocol requirements.

### Common DNS record types

| Record type | Information provided | Role in web access |
|---|---|---|
| `A` | IPv4 address | Supplies the hostname's IPv4 address |
| `AAAA` | IPv6 address | Supplies the hostname's IPv6 address |
| `CNAME` | Alias pointing to another name | Resolver continues looking up the alias target |
| `NS` | Authoritative name servers for a zone | Helps locate where DNS data is managed |
| `HTTPS` / `SVCB` | Service endpoint info and connection parameter hints | Can advertise service options or protocols like HTTP/3 |
| `TXT` | Arbitrary text data | Often used for verification, policies, and config; does not directly supply web IPs |

Browsers may query both `A` and `AAAA` records to find IPv4 and IPv6 addresses. If the hostname is a `CNAME`, the resolver follows the alias to obtain addresses. When multiple addresses exist, clients can attempt addresses using dedicated strategies; the Happy Eyeballs algorithm avoids waiting too long when one address family or network path performs poorly.

**TTL (Time To Live)** specifies how long a record may be cached under DNS rules. Low TTLs make address changes visible sooner at the cost of more queries; high TTLs lower DNS load while keeping older entries around longer. DNS TTL is not the lifetime of a TCP or TLS connection.

DNSSEC authenticates the integrity and origin of DNS data via digital signatures; it does not encrypt query contents. DoT and DoH encrypt the channel between client and resolver, yet channel encryption alone does not replace DNSSEC data authentication.

## 4. Selecting addresses and transport protocols

Once one or more IP addresses are obtained, the browser picks how to connect. For HTTP/1.1 and HTTP/2, the application protocol normally runs over TCP. HTTP/3 runs over QUIC, which uses UDP for transport and integrates security based on TLS 1.3.

Selection can rely on information known from previous visits, `HTTPS`/`SVCB` records, the `Alt-Svc` header, browser policies, and server capabilities. If HTTP/3 is not advertised or UDP/QUIC paths fail, the client can use HTTP/2 or HTTP/1.1 over TCP depending on negotiation and fallback rules.

| HTTP protocol | Common transport protocol | Security mechanism |
|---|---|---|
| HTTP/1.1 | TCP | TLS when using HTTPS |
| HTTP/2 | TCP | TLS in most modern web deployments |
| HTTP/3 | QUIC over UDP | TLS 1.3 integrated into the QUIC handshake |

Both TCP and QUIC provide reliable stream-oriented delivery, though with different architectures. TCP offers a single ordered byte stream; TLS adds a security layer atop TCP. QUIC manages independent streams, congestion control, and security inside one transport protocol over UDP.

## 5. TCP: handshaking before sending application data

When using TCP, both sides establish a connection via the three-way handshake:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN (seq = x)
    S-->>C: SYN-ACK (seq = y, ack = x+1)
    C->>S: ACK (ack = y+1)
    Note over C,S: TCP connection established
```

These three steps synchronize initial sequence numbers and confirm bidirectional reachability. Only after TCP connects does the client perform the TLS handshake for HTTPS over TCP.

TCP provides:

- Reliable, ordered byte-stream delivery.
- Packet loss detection and necessary retransmission.
- Flow control so senders do not overflow receiver buffers.
- Congestion control to adapt sending rates to network conditions.

TCP does not understand HTTP message boundaries. Calling `send()` once in the application does not guarantee a matching single `recv()` on the receiver. HTTP or TLS must delimit messages within the byte stream.

## 6. QUIC: modern transport for HTTP/3

QUIC was designed to address certain limitations of running HTTP over TCP. QUIC runs over UDP while providing reliability, congestion control, encryption, connection IDs, and multi-stream management itself.

Unlike TCP, QUIC needs no separate TCP handshake prior to security setup. QUIC uses TLS 1.3 to authenticate and establish keys; TLS messages are carried inside the QUIC handshake. Therefore, never describe HTTP/3 as a TCP session with TLS layered on top.

Key features:

- **Multiple independent streams:** packet loss in one stream does not necessarily block delivering ready data in other streams. However, streams still share connection resources and QUIC congestion control.
- **Built-in security:** QUIC mandates transport encryption and uses TLS 1.3 in its handshake.
- **Connection IDs:** connection identifiers can preserve connections when a client's IP address or port changes, subject to endpoint policy and capability.
- **Faster setup:** QUIC can finish its handshake in fewer round trips than separate TCP + TLS handshakes.
- **0-RTT on resumption:** clients can send early data when possessing valid prior session state. 0-RTT data carries replay risks, so servers and applications must restrict which operations are allowed under 0-RTT.

UDP itself provides no delivery, ordering, or retransmission guarantees. Those features are implemented by QUIC above UDP. If a network blocks or degrades UDP, clients may fall back to TCP with HTTP/2 or HTTP/1.1.

## 7. TLS: authenticating the server and encrypting data

TLS (Transport Layer Security) protects data between client and server against eavesdropping or tampering in transit while authenticating server identity via digital certificates. For HTTPS over TCP, TLS sits atop TCP. For HTTP/3, TLS 1.3 is integrated into the QUIC handshake.

In a typical TLS 1.3 handshake, the general steps are:

1. Client sends `ClientHello`, listing supported versions, cipher suites, key exchange parameters, plus extensions like SNI (Server Name Indication) and ALPN.
2. Server selects matching parameters, sends `ServerHello` and required handshake messages, including its certificate and proof of private key possession as configured.
3. Client verifies the certificate chain, validity dates, signatures, hostname match, and trust policies; both sides complete key exchange and verify the handshake.
4. Both sides use session keys to encrypt and authenticate transmitted data.

Simplified diagram for HTTPS over TCP:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    Note over C,S: TCP connected
    C->>S: TLS ClientHello (SNI, ALPN, key share)
    S-->>C: ServerHello, EncryptedExtensions, Certificate, CertificateVerify, Finished
    C->>S: Client Finished
    Note over C,S: TLS channel ready
    C->>S: Encrypted HTTP request
    S-->>C: Encrypted HTTP response
```

This is a simplified view; exact message counts and order depend on TLS version, resumption, and cipher choices. Full TLS 1.3 over TCP usually takes one round trip after TCP connects; the TCP handshake consumed one round trip beforehand. With QUIC, transport and security setup are combined, skipping a separate TCP handshake.

### What do digital certificates verify?

A server certificate binds a public key to one or more domain names. Clients check that the certificate chains to a trusted CA, has not expired, matches the requested hostname, and satisfies verification rules. If the hostname mismatches, the certificate is expired, or the chain is untrusted, browsers warn or reject the connection.

TLS encrypts HTTP content, yet does not erase all network metadata. Destination IP addresses, packet sizes, and timing remain observable. Certain handshake metadata may be protected depending on version and extensions; traditional SNI can expose hostnames, whereas ECH (Encrypted ClientHello) is a newer mechanism protecting additional `ClientHello` fields where supported.

## 8. ALPN: negotiating the application protocol

One server can support multiple HTTP versions on the same HTTPS port. **ALPN (Application-Layer Protocol Negotiation)** lets the client propose supported application protocols during the security handshake so both peers agree on how to talk afterward.

Common ALPN identifiers:

| ALPN | Application protocol |
|---|---|
| `http/1.1` | HTTP/1.1 |
| `h2` | HTTP/2 |
| `h3` | HTTP/3, negotiated inside QUIC |

For HTTPS over TCP, ALPN is negotiated during the TLS handshake. For HTTP/3, ALPN `h3` is negotiated inside the TLS 1.3 handshake integrated into QUIC. Client and server must pick a protocol matching the active transport; `h3` does not run over an ordinary TCP connection.

ALPN is neither DNS nor port selection. It is the mechanism aligning both endpoints on the application protocol while setting up the secure channel. DNS `HTTPS`/`SVCB` and `Alt-Svc` provide hints about service capabilities, whereas ALPN confirms the chosen protocol for the connection.

## 9. HTTP: sending requests and receiving responses

Once the secure channel is ready and the HTTP version is agreed upon, the client sends its request to the server. In HTTP/1.1, a simple request looks like:

```http
GET /products?id=42 HTTP/1.1
Host: www.example.com
Accept: text/html
User-Agent: ExampleBrowser/1.0
```

The server may reply:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: max-age=60

<!doctype html>
<html>
  <body>Product page</body>
</html>
```

In HTTP/1.1, the start line carries method, request target, and version; headers describe content, caching, authentication, or processing options. Responses carry status code, headers, and optionally a body. In HTTP/2 and HTTP/3, messages are encoded as frames across streams rather than raw textual lines on the wire.

Common status codes:

| Code | General meaning | Example |
|---|---|---|
| `200 OK` | Request succeeded | Returns page or data |
| `301` / `308` | Permanent redirect | Resource URL permanently moved |
| `302` / `307` | Temporary redirect | Client directed temporarily to another URL |
| `304 Not Modified` | Resource unchanged per cache conditions | Client may reuse cached copy |
| `400 Bad Request` | Invalid request | Malformed syntax or invalid payload |
| `401 Unauthorized` | Authentication needed | Missing or invalid credentials |
| `403 Forbidden` | Server refuses access | User lacks permission |
| `404 Not Found` | Resource not found | Path does not exist |
| `429 Too Many Requests` | Client sent too many requests | Must slow down or wait per policy |
| `500 Internal Server Error` | Server-side processing error | Server app hit an unexpected failure |
| `503 Service Unavailable` | Service temporarily unavailable | Overloaded or under maintenance |

HTTP does not retain application state across requests by default. Servers do not automatically know two consecutive requests belong to the same user session unless the app uses cookies, tokens, or another state mechanism.

## 10. How do HTTP/1.1, HTTP/2, and HTTP/3 differ?

All HTTP versions retain the application-layer request/response model while differing in encoding and multiplexing.

| Feature | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Common transport | TCP | TCP | QUIC over UDP |
| Wire representation | Text and body | Binary frames | Binary frames over QUIC streams |
| Multiplexing | Can open multiple connections; pipelining rarely used widely | Multiple streams on one TCP connection | Multiple independent streams on one QUIC connection |
| Header compression | No built-in header compression like HTTP/2 | HPACK | QPACK |
| Packet loss impact | TCP retransmissions stall the byte stream | TCP loss can block data for other streams | Loss in one stream does not necessarily stall other streams |

HTTP/1.1 supports persistent connections so multiple requests can reuse one connection. Closing connections after every request forces repeated TCP and TLS setup overhead. Browsers typically open several parallel connections to fetch multiple assets.

HTTP/2 puts multiple logical streams inside one TCP connection. Frames from multiple requests and responses interleave on the same socket, reducing socket counts. However, TCP still enforces one ordered byte stream; when a TCP segment drops, subsequent bytes on that connection wait for retransmission. This is transport-layer head-of-line blocking.

HTTP/3 uses QUIC streams to reduce cross-stream stalls caused by packet loss at the transport layer. Still, streams share bandwidth and connection congestion control; packet loss still slows affected streams and overall throughput.

Never assume HTTP/3 is always faster on every network. Performance depends on latency, packet loss, UDP quality, servers, clients, payloads, caching, and implementations. QUIC can improve handshake times and multiplexing under suitable conditions, yet always measure on real workloads.

## 11. Persistent connections, reuse, and redirects

After establishing TCP/TLS or QUIC, browsers usually keep connections open for reuse on subsequent requests to the same origin—or under certain conditions, coalesced origins. Reuse avoids repeating DNS, TCP, and TLS handshakes, cutting latency and server work.

When a server returns redirects such as `301`, `302`, `307`, or `308`, the browser reads the `Location` header and processes the target URL. If the hostname or origin changes, a new DNS lookup and connection may be needed. If the redirect stays on the same origin with an eligible open connection, the browser can reuse it.

HTML pages also reference CSS, JavaScript, images, fonts, and APIs. Each resource triggers additional HTTP requests. If resources reside on different hostnames, the browser may perform DNS lookups and connect to those origins too. Thus, opening one page can produce dozens of requests and multiple connections even though the user entered a single URL.

DNS caching and connection reuse are separate mechanisms. DNS caching retains domain resolution answers for their TTL; connection reuse preserves an established transport channel. A hostname may already have a cached IP while the browser still needs to open a new connection if none exists. Conversely, when an eligible connection is already open, the browser can send requests without repeating DNS resolution.

## 12. Reading page load timing stage by stage

When investigating a slow page load, break down stages instead of looking only at total duration. In browser Developer Tools, the Network tab commonly displays phases like:

- **Queueing / Stalled:** waiting for resources, connection pool limits, proxies, or internal browser scheduling.
- **DNS Lookup:** time spent resolving the domain name, if a new lookup was needed.
- **Initial connection:** time to establish the transport connection such as TCP or QUIC.
- **SSL/TLS:** security handshake duration when shown as a distinct phase.
- **Request sent:** time spent transmitting the request to the server.
- **Waiting for server response (TTFB):** time from sending the request to receiving the first response byte; includes outbound network transit, server processing, and return transit.
- **Content download:** time spent downloading the remainder of the response body.

Displayed phases vary by browser, protocol, and whether a connection was reused. On reused connections, DNS, TCP, and TLS may not appear as new phases for that request. For HTTP/3, QUIC handshakes may be presented differently from TLS over TCP.

Rough diagnostic guide:

| Symptom | Area to investigate |
|---|---|
| Long DNS Lookup | Resolver, DNS cache, network config, latency to DNS servers |
| Long Initial connection | RTT, packet loss, firewall, proxy, TCP/QUIC handshake |
| Long TLS or certificate errors | Certificates, CA chain, system clock, TLS config, middleboxes |
| High TTFB | App processing, DB queries, queues, cache misses, or network |
| Long Content download | Response size, compression, bandwidth, packet loss, or client speed |
| Many Stalled requests | Socket/stream limits, resource prioritization, or client-side contention |

TTFB does not measure server processing time alone. It also includes network round-trip delays and intermediary processing. Pinpointing root causes requires correlating browser timings with server logs, traces, and metrics.

## 13. Hands-on observation at each layer

Command-line tools help inspect DNS, connections, and TLS. The examples below use `www.example.com`; substitute a domain you are authorized to test in your lab environment.

### DNS lookup

```bash
# Look up IPv4
dig A www.example.com

# Look up IPv6
dig AAAA www.example.com

# Look up HTTPS record if resolver and server support it
dig HTTPS www.example.com
```

Observe the answer section, any CNAMEs, TTL, and query time. If results vary across runs, check caching, TTL, resolver location, DNS load balancing, and split-horizon configuration.

### Testing TCP

```bash
# Basic network reachability and latency check
ping www.example.com

# Test whether HTTPS port accepts TCP connections using netcat if installed
nc -vz www.example.com 443
```

`ping` uses ICMP and does not prove TCP port 443 works; firewalls may block ICMP while HTTPS works fine. `nc` tests establishing a TCP connection to the port, without verifying TLS or HTTP.

### Inspecting TLS and certificates

```bash
openssl s_client -connect www.example.com:443 \
  -servername www.example.com -alpn h2
```

`-servername` sends SNI so the server picks the right certificate configuration; `-alpn h2` proposes HTTP/2. You can inspect the certificate chain, TLS protocol details, and ALPN negotiation result. Output depends on OpenSSL version, server setup, and network path.

### Observing HTTP

```bash
# Show headers and connection info in verbose mode
curl -v https://www.example.com/

# Print DNS, TCP, TLS, TTFB, and total timings
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://www.example.com/

# Request HTTP/2 if curl is built with support
curl --http2 -I https://www.example.com/

# Request HTTP/3 if curl is built with QUIC/HTTP3 support
curl --http3 -I https://www.example.com/
```

`curl` can reuse connections within a single invocation across multiple eligible requests. Timing variables report cumulative timestamps from start; for instance, `time_appconnect` typically marks TLS handshake completion over TCP, whereas for HTTP/3 exact semantics depend on the curl build and version. Not every curl build includes `--http3`.

## 14. Why can a visit fail?

Access failures can occur at any layer. Pinpointing the right layer guides troubleshooting:

| Symptom | Likely layer | Example cause |
|---|---|---|
| `NXDOMAIN` | DNS | Domain does not exist per DNS data returned by resolver |
| `SERVFAIL` | DNS | Resolver failed to complete lookup or validation failed |
| Resolution timeout | DNS/network | Resolver unresponsive, network blocked, or packet loss |
| Connection refused | TCP/target | No service listening on port or target actively rejected connection |
| Connection timeout | Network/TCP/QUIC | Packets filtered, broken route, or unresponsive host |
| Certificate name mismatch | TLS | Certificate SAN/CN does not match URL hostname |
| Certificate expired / untrusted | TLS | Expired cert, untrusted CA chain, or skewed system clock |
| ALPN negotiation failure | TLS/QUIC | Peers failed to agree on a common application protocol |
| HTTP `404` | HTTP/application | Server received request but resource path does not exist |
| HTTP `429` or `503` | HTTP/application | Rate limit triggered, overload, or temporary maintenance |

Browser error screens sometimes show only generic messages. Inspect Network panel details, resolver logs, TLS logs, or HTTP status codes to see which layer the request reached.

## 15. End-to-end scenario: opening an HTTPS page for the first time

Suppose a user visits `https://shop.example.net/items/7` for the first time with no reusable open connections:

1. Browser parses URL: scheme `https`, hostname `shop.example.net`, default port `443`, path `/items/7`.
2. Browser checks DNS cache. Without a valid cached answer, the resolver retrieves records and returns IPv4/IPv6 addresses and any service hints.
3. Client selects a destination IP and available protocol. If HTTP/3 is viable, it may initiate QUIC over UDP; for HTTP/2 or HTTP/1.1, it opens TCP.
4. Over TCP, client and server complete the three-way handshake, followed by a TLS 1.3 handshake authenticating the server, deriving keys, and negotiating ALPN such as `h2` or `http/1.1`.
5. Over QUIC, transport and TLS 1.3 handshakes are combined; ALPN may select `h3` without a separate TCP handshake.
6. Client sends the HTTP request containing method, path, authority/host, and headers, encrypted inside the HTTPS channel.
7. Server or backend systems handle the request—possibly hitting caches or a DBMS—and return status, headers, and body.
8. Browser receives the response, applies cache policies, and renders HTML. It then fetches referenced CSS, JavaScript, images, or APIs over existing connections or new ones.

On subsequent visits, the browser can leverage DNS caches, connection reuse, or TLS/QUIC session resumption. Load times drop because prior steps do not all repeat.

## 16. Common misconceptions

- **Thinking DNS must always query root servers:** recursive resolvers typically answer from cache; earlier queries may have populated the path.
- **Thinking DNS returns a single IP address:** hostnames can have multiple A/AAAA records, CNAMEs, or service records.
- **Thinking DNSSEC encrypts queries:** DNSSEC authenticates data; DoT/DoH encrypt the channel to the resolver.
- **Thinking HTTPS always uses TCP:** HTTP/3 runs on QUIC over UDP; HTTP/1.1 and HTTP/2 commonly run over TCP.
- **Thinking QUIC is just raw UDP:** UDP is only the datagram substrate; QUIC adds reliable delivery, streams, congestion control, and security.
- **Thinking TLS always happens after TCP:** with HTTP/3, TLS 1.3 handshaking is built directly into QUIC with no preceding TCP handshake.
- **Thinking a valid certificate proves page content is safe:** certificates verify server domain identity and establish encryption; they do not prove the app or content has no vulnerabilities.
- **Thinking HTTP/2 eliminates all head-of-line blocking:** HTTP/2 multiplexes streams over a single TCP byte stream; TCP packet loss still stalls subsequent bytes.
- **Thinking HTTP/3 is immune to packet loss:** QUIC isolates stalls across streams, yet the affected stream still awaits retransmission and all streams share congestion control.
- **Thinking every request opens a fresh connection:** browsers reuse eligible connections to cut overhead.
- **Thinking URL fragments are sent to the server:** everything after `#` stays client-side in browsers and is omitted from HTTP request targets.

## 17. Self-check

**Scenario 1:** A browser already has the IP address of `api.example.com` in its DNS cache, yet establishing an HTTPS connection still takes noticeable time. Why?

**Hint:** DNS cache only skips name resolution. The client still has to open TCP or QUIC and finish the TLS/QUIC handshake if no reusable connection exists.

**Scenario 2:** A page uses HTTP/2 over TCP with multiple active requests. One TCP segment is lost. Why can data for other streams slow down too?

**Hint:** TCP provides a single ordered byte stream. Bytes arriving after the lost segment are held back until retransmission succeeds, regardless of logical HTTP/2 streams.

**Scenario 3:** A server supports HTTP/3, yet some clients still connect over HTTP/2. What could explain this?

**Hint:** Clients might not yet know the endpoint supports HTTP/3, DNS/`Alt-Svc` hints may be absent, the network may block UDP, or the client lacks QUIC support and falls back to TCP.

**Scenario 4:** A TLS certificate has a valid CA chain, yet the browser reports a hostname mismatch. Should the connection be considered properly authenticated?

**Hint:** No. Clients must also verify that the certificate matches the URL's hostname. A valid CA chain alone does not replace hostname verification.

By tracing name resolution, transport selection, security handshakes, HTTP negotiation, and response handling, learners can diagnose web latency and access failures layer by layer. This provides the foundation for analyzing application networking, transport security, and distributed service performance.
