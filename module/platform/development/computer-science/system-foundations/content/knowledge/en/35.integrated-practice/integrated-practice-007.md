# Tracing Web Access Through DNS, Connections, TLS, and HTTP

## Goal: Explaining Opening a Web Page from Start to Finish

When you type `https://www.example.com/catalog?id=42` into the address bar, the browser does not simply send an HTTP request to a server right away. It must parse the URL, determine the network destination, resolve the IP address, choose a route, establish a connection, authenticate the server, negotiate the application protocol, and only then exchange HTTP messages. Afterward, the browser also processes the response, loads subresources, and renders the UI.

This lab traces a web request in chronological order while showing the role of each layer:

- **Application:** URLs, caches, cookies, HTTP, JavaScript, and the rendering pipeline.
- **Name resolution:** DNS translates hostnames into IP addresses.
- **Transport:** TCP provides a reliable byte stream; QUIC provides UDP-based transport with integrated TLS for HTTP/3.
- **Security:** TLS authenticates endpoints and protects data in transit.
- **Network:** IP routing, gateways, Ethernet/Wi-Fi, ARP/NDP, and NAT deliver packets to the right network.
- **Operating system:** resolver, sockets, routing table, buffers, and processes coordinate to transmit and receive data.

The goal is not to memorize individual packets, but to ask the right questions at each layer when a web page loads slowly, fails to connect, has certificate errors, or returns unexpected content.

## The Big Picture

A typical HTTPS visit uses HTTP/1.1 or HTTP/2 over TCP and TLS; HTTP/3 uses QUIC over UDP, where TLS 1.3 is integrated into the QUIC handshake.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant O as OS / Stub Resolver
    participant D as Recursive DNS
    participant S as Web Server / CDN
    B->>B: Parse URL, check cache and policies
    B->>O: Request hostname resolution
    O->>D: DNS query (on cache miss)
    D-->>O: A / AAAA / CNAME and TTL
    O-->>B: IP address
    Note over B,S: Select route and establish transport
    alt HTTP/1.1 or HTTP/2
        B->>S: TCP SYN
        S-->>B: TCP SYN-ACK
        B->>S: TCP ACK
        B->>S: TLS ClientHello
        S-->>B: TLS handshake, certificate, and Finished
        B->>S: TLS Finished
    else HTTP/3
        B->>S: QUIC Initial containing TLS ClientHello
        S-->>B: QUIC Initial/Handshake and TLS response
        B->>S: QUIC Handshake complete
    end
    B->>S: HTTP request
    S-->>B: HTTP response
    B->>B: Parse HTML, fetch CSS/JS/images, and render
~~~

The diagram shows a common path; not every visit has to execute all steps. DNS may already be cached; TCP/TLS connections may be reused; a Service Worker or HTTP cache may return content without a network request; HTTP/3 may use an existing connection or 0-RTT under suitable conditions.

## Step 1 — Parsing the URL and Choosing the Content Source

Example URL:

~~~text
https://www.example.com/catalog?id=42
~~~

| Component | Value | Meaning |
|---|---|---|
| Scheme | `https` | Use HTTP protected by TLS |
| Hostname | `www.example.com` | Server name to resolve |
| Port | Default 443 | HTTPS service port |
| Path | `/catalog` | Requested resource |
| Query | `id=42` | Request parameters |

The browser first parses the URL syntax and normalizes necessary parts. Scheme and port determine the connection type; hostname is used in DNS and in TLS SNI; path and query appear in the request target according to the HTTP version.

### The browser may not need to go to the network

Before sending a request, the browser may check:

1. **HSTS:** if the hostname has an HTTP Strict Transport Security policy, the browser can automatically upgrade an HTTP URL to HTTPS.
2. **Service Worker:** if the page registered a Service Worker, its `fetch` handler can return a cached response or synthesize a response without hitting the server.
3. **HTTP cache:** unexpired responses per `Cache-Control`, `Expires`, or validator rules can be reused.
4. **Existing connections:** the browser can reuse an already open connection to the same origin or a shareable connection.
5. **DNS cache:** the hostname's address may already be stored in the browser or OS cache.

Therefore, seeing a page render does not mean a fresh DNS lookup, TCP handshake, or TLS handshake just occurred. To see where a request actually went, inspect the Network panel in Developer Tools and compare cache status, connection reuse, and timing.

### Origin and authority

An origin in the web model is typically defined by the triple of scheme, host, and port. Two URLs with the same hostname but different schemes or ports can be different origins. HTTP/1.1 conveys the target in the `Host` header; HTTP/2 and HTTP/3 use the `:authority` pseudo-header.

Do not confuse hostname with IP address. A hostname is a logical name used in URLs and service identity verification; an IP is an address used to route packets. One hostname can resolve to multiple IPs, and multiple hostnames can point to a single IP of a reverse proxy or CDN.

## Step 2 — DNS Finds the IP Address

DNS (Domain Name System) is a distributed system mapping domain names to resource records. For web access, browsers typically need IPv4 (`A`) or IPv6 (`AAAA`) address records for the hostname. DNS also has record types such as `CNAME`, `NS`, `SOA`, `MX`, `TXT`, and `HTTPS`/`SVCB` serving various purposes.

### Who performs the query?

Typical flow:

1. The browser checks its own DNS cache.
2. On a miss, the program asks the OS resolver to resolve the hostname.
3. The machine's stub resolver sends a query to the configured recursive resolver—typically the local network's, ISP's, or a public DNS resolver.
4. The recursive resolver checks its cache. If it lacks valid unexpired data, it queries authoritative DNS servers down the domain hierarchy.
5. Results are returned, possibly including CNAMEs and A/AAAA addresses.
6. The browser or OS may cache the result according to its TTL.

The recursive resolver performs the resolution work on behalf of the client and returns the final result. It does not necessarily query root servers every time: unexpired caches avoid repeating steps.

### Recursive vs. iterative queries

A client typically sends a recursive query to the recursive resolver: the client wants the resolver to return the final answer or an error. During resolution, the resolver may perform iterative queries:

- Query a root server to learn the nameservers for the top-level domain, such as `.com`.
- Query a TLD server to learn the authoritative nameservers for `example.com`.
- Query an authoritative server to obtain records for `www.example.com`.

Root servers normally do not return the website's final IP address. They return a referral pointing to the next nameserver in the hierarchy. TLD servers likewise normally return a referral to the domain's authoritative servers.

~~~mermaid
flowchart TD
    C[Browser / Stub Resolver] -->|Recursive query| R[Recursive Resolver]
    R -->|Cache miss: iterative query| Root[Root DNS]
    Root -->|Referral to .com| TLD[TLD DNS]
    TLD -->|Referral to example.com| Auth[Authoritative DNS]
    Auth -->|A / AAAA / CNAME| R
    R -->|Cached answer| C
~~~

### Common record types

| Type | Data | Role |
|---|---|---|
| `A` | IPv4 address | Maps hostname to IPv4 |
| `AAAA` | IPv6 address | Maps hostname to IPv6 |
| `CNAME` | Another canonical name | Alias to another hostname |
| `NS` | Nameserver | Indicates authoritative DNS server for a zone |
| `SOA` | Zone metadata | Serial, timers, and zone administration info |
| `MX` | Mail exchanger | Indicates email receiving servers |
| `TXT` | Text data | SPF, domain verification, and other text records |
| `HTTPS` / `SVCB` | Service parameters | Can publish endpoint info and service connection parameters |

`CNAME` creates an alias chain that the resolver must follow until reaching appropriate records. DNS can return multiple A/AAAA addresses; the client or resolver selects and attempts addresses per its own policy. Never assume a hostname always has a single IP.

### TTL and caching

A record's TTL (Time To Live) indicates how long an answer can be cached under DNS rules. TTL is not the lifetime of a server or a connection. Once TTL expires, the resolver must re-resolve before reliably using an expired answer.

Caches can exist in multiple places: browser, OS resolver, recursive resolver, and intermediate devices. Consequently, after changing DNS records, different clients may observe different answers for some time. Negative caching can store negative responses like NXDOMAIN or NODATA per negative TTL, so a newly created domain might still fail to resolve on some resolvers.

### UDP, TCP, and encrypted DNS

Traditional DNS commonly uses UDP port 53 for routine queries. TCP port 53 is also used—for example, when responses are truncated, data is large, or during certain zone transfer operations. EDNS(0) extends parameter negotiation and UDP payload sizes; it does not turn DNS into a strictly reliable protocol.

Modern options:

- **DNS over TLS (DoT):** protects the DNS channel with TLS, typically on TCP port 853.
- **DNS over HTTPS (DoH):** carries DNS messages inside HTTPS.
- **DNSSEC:** provides data integrity and origin authentication for DNS data using digital signatures; DNSSEC does not encrypt queries and does not hide hostnames from network observers.

DNSSEC and DoH solve two different problems. DNSSEC verifies signed DNS data; DoH protects and encapsulates DNS queries inside an HTTPS channel to the resolver. Using DoH does not prove answers are DNSSEC-validated unless the resolver and client perform appropriate verification.

### Observing DNS in practice

On Linux, macOS, or environments with `dig`:

~~~bash
dig www.example.com A
dig www.example.com AAAA
dig www.example.com CNAME
dig +trace www.example.com
~~~

- Query A/AAAA to inspect returned addresses.
- Query CNAME to check whether the hostname has an alias.
- `+trace` observes the resolution chain from root to authoritative servers; it queries the chain directly and does not necessarily replicate the exact path used by your OS resolver.

On Windows, you can use:

~~~powershell
Resolve-DnsName www.example.com -Type A
Resolve-DnsName www.example.com -Type AAAA
ipconfig /displaydns
~~~

Results depend on DNS server, network location, timing, and caches. When comparing two machines, record the queried resolver and query time; two differing answers are not necessarily a bug, as CDN, geography, split-horizon DNS, or load balancing may intentionally return different endpoints.

## Step 3 — From IP Address to Network Path

After DNS, the client may have one or more IP addresses for the hostname. Having the destination IP does not mean the machine knows the server's MAC address, nor does it mean a connection is open. IP identifies addresses at the network layer; routers forward packets according to routing tables.

### Choosing a route and next hop

The OS consults its routing table to pick the appropriate interface, source address, and next hop. IP routing rules normally use longest-prefix match: the route with the most specific matching prefix for the destination address is preferred, alongside metrics and system routing policies.

If the server is outside the local network, the machine normally sends frames to the default gateway's MAC address, not the remote server's MAC. Routers forward the packet through subsequent hops until reaching the destination network.

- With IPv4, ARP is typically used to find the MAC corresponding to the next hop's IPv4 address on the LAN.
- With IPv6, Neighbor Discovery (NDP) uses ICMPv6 to discover neighbors and routers.
- ARP/NDP resolve link-layer addresses only on the local link; they do not discover MACs across the Internet.

~~~mermaid
flowchart LR
    H[Client] -->|Ethernet / Wi-Fi frame| G[Default Gateway]
    G --> R1[Next Router]
    R1 --> R2[Internet Router]
    R2 --> S[Server / CDN]
~~~

Intermediate routers do not need to know the original client's MAC or the remote server's MAC. Each hop encapsulates the IP packet in a frame suited to the next link; source/destination IP addresses generally remain end-to-end unless NAT or proxies intervene, whereas MAC addresses change on every link.

NAT in home or enterprise networks can rewrite source IP/port as packets traverse a gateway. NAT is neither a replacement for routing nor a complete firewall; devices commonly combine NAT with state tracking and filtering policies.

### Observing routes and interfaces

On Linux:

~~~bash
ip route
IP="$(dig +short www.example.com A | head -n1)"
ip route get "$IP"
ip addr
ip neigh
~~~

`ip route get` shows the route the kernel selects for a specific address. Replace the example IP with an address actually returned by DNS when practicing. `ip neigh` shows the IPv4/IPv6 neighbor cache across interfaces; do not expect it to show the MAC address of a remote Internet server.

On Windows:

~~~powershell
route print
Get-NetRoute
Get-NetIPConfiguration
arp -a
~~~

`tracert` on Windows or `traceroute` on Unix-like systems can help observe hops responding to probes. Some routers block or rate-limit ICMP, so `*` entries are insufficient to conclude TCP/HTTPS packets cannot reach the destination.

## Step 4 — Establishing Transport: TCP or QUIC

Once an IP address and route are chosen, the browser opens a socket to the endpoint. For HTTPS over TCP, the default port is 443. If using HTTP/3, the client establishes QUIC over UDP; choosing HTTP/3 may rely on service info, Alt-Svc/cache, or browser policy.

### TCP three-way handshake

TCP provides a reliable, ordered, bidirectional byte stream. Before exchanging application data, both sides typically perform a three-way handshake:

1. Client sends SYN with its initial sequence number.
2. Server responds with SYN-ACK, acknowledging the client's SYN and advertising the server's sequence number.
3. Client sends ACK, acknowledging the server's SYN.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq=x
    S-->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Ack=y+1
    Note over C,S: TCP connection established
~~~

After the handshake, both sides transmit a byte stream. TCP segments data into segments, numbers sequences, acknowledges via ACKs, and retransmits upon detecting loss. TCP also includes:

- **Flow control:** the receive window (rwnd) lets the receiver advertise how much data it can accept, preventing buffer overflow.
- **Congestion control:** the congestion window (cwnd) limits in-flight data on the network to avoid overloading links.
- **Retransmission:** resends lost data based on timeouts or loss detection.
- **In-order delivery:** the application reads the byte stream in order; losing one segment can stall subsequent data until reassembled (head-of-line blocking within a single TCP stream).

TCP does not understand HTTP requests or URLs. It merely supplies a byte stream to upper layers. Establishing a TCP connection does not prove TLS will succeed or the server will return HTTP 200.

### TCP sockets, ports, and states

A TCP connection is identified by the tuple of IP addresses and ports at both ends, plus the protocol. Clients normally use an OS-assigned ephemeral port; servers listen on a service port like 443.

A socket is the OS interface provided to processes for sending and receiving data. Data traverses kernel socket buffers, the TCP/IP stack, drivers, and network interfaces. Individual `send()` or `recv()` calls do not correspond one-to-one with an HTTP message or a TCP segment; TCP is a byte stream and may split or coalesce data differently from application call boundaries.

TCP states such as LISTEN, SYN-SENT, ESTABLISHED, FIN-WAIT, and TIME-WAIT describe connection lifecycles. TIME-WAIT is a normal state during connection teardown, not automatically a leak or bug.

~~~bash
ss -tn
ss -tn state established
ss -lnt
~~~

`ss` on Linux inspects TCP sockets; depending on permissions and flags, it can also show the owning process. On Windows, `Get-NetTCPConnection` or `netstat -ano` can help inspect connections.

### HTTP/3 uses QUIC instead of TCP

HTTP/3 does not run over TCP. It runs over QUIC, a transport built atop UDP that provides the features needed for reliable connections itself: streams, loss recovery, flow control, congestion control, connection IDs, and encryption via integrated TLS 1.3.

| Feature | HTTP/1.1 or HTTP/2 | HTTP/3 |
|---|---|---|
| Transport | TCP | QUIC over UDP |
| Security | TLS underneath HTTP | TLS 1.3 integrated into QUIC |
| Application unit | HTTP message or HTTP/2 frame | HTTP/3 frame over QUIC stream |
| Multiple streams | HTTP/2 multiplexes streams over one TCP connection | QUIC has independent streams |
| Packet loss impact | TCP can stall delivery for all HTTP/2 streams on the same connection until lost bytes recover | Loss on one QUIC stream typically does not block delivering ready data on other streams |
| Network migration | TCP connection is tied to IP/port tuple; path changes usually require a new connection | Connection IDs let QUIC survive certain network address changes |

QUIC is still subject to congestion control and packet loss; it does not eliminate network latency. Independent streams avoid part of transport-layer head-of-line blocking, yet if the application has resource dependencies, page rendering may still have to wait.

UDP itself provides neither reliability, ordering, nor congestion control. QUIC builds those mechanisms on top of UDP. Do not conclude "UDP is faster than TCP" solely from protocol names; actual performance depends on RTT, loss, network path, implementation, and how applications use connections.

## Step 5 — TLS Authenticates the Server and Protects the Channel

After the TCP handshake, for HTTPS over TCP, the browser starts the TLS handshake. With HTTP/3, TLS messages are carried inside the QUIC handshake; there is no prior TCP handshake.

TLS (Transport Layer Security) provides three key properties:

- **Confidentiality:** encrypts data so intermediaries cannot read content.
- **Integrity:** detects data tampering in transit.
- **Authentication:** in standard HTTPS web browsing, the client verifies server identity via certificates and a trust chain.

TLS does not authenticate end users to a website by itself. Logins, tokens, cookies, and authorization are application-layer mechanisms.

### Typical TLS 1.3 handshake

A full TLS 1.3 handshake generally proceeds as follows:

1. Client sends ClientHello, including supported versions, cipher suites, key share, SNI (hostname), and ALPN (desired application protocol).
2. Server responds with ServerHello, selecting parameters and a key share. Both sides can now derive handshake traffic keys.
3. Server sends messages protected by handshake keys, typically EncryptedExtensions, Certificate, CertificateVerify, and Finished.
4. Client validates the certificate chain and signature, verifies hostname, and verifies Finished.
5. Client sends Finished; both sides can begin exchanging encrypted application data.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello (SNI, ALPN, key_share)
    S-->>C: ServerHello (selected key_share)
    Note over C,S: Both sides derive handshake traffic keys
    S-->>C: EncryptedExtensions
    S-->>C: Certificate + CertificateVerify
    S-->>C: Finished
    Note over C: Verify chain, hostname, and signature
    C->>S: Finished
    Note over C,S: Application data protected by TLS
~~~

This is the common flow when the server authenticates with a certificate. TLS 1.3 also supports session resumption with PSKs; when using PSK, some certificate messages may not appear. 0-RTT early data can reduce latency on resumption but carries replay risks, so it is suited only for operations designed to be replay-safe.

### What do SNI and ALPN do?

- **SNI (Server Name Indication):** informs the server which hostname the client wants to access inside ClientHello, allowing one IP to serve multiple websites and select the matching certificate. In standard TLS setups, SNI is observable on the wire; ECH (Encrypted ClientHello), where supported and deployed, can protect parts of ClientHello.
- **ALPN (Application-Layer Protocol Negotiation):** lets both sides negotiate which application protocol runs over TLS, such as `h2` for HTTP/2 or `http/1.1` for HTTP/1.1. For HTTP/3, ALPN is `h3` within QUIC/TLS.

ALPN is not an HTTP request. It selects the application protocol before HTTP messages are sent.

### Certificate verification

The browser does not merely check whether a certificate exists. It must verify a certificate chain leading to a trusted trust anchor, validity period, hostname in Subject Alternative Name (SAN), signatures, key usage, and related constraints. Revocation checking and specific policies can differ across browsers, operating systems, and environments.

Common errors:

- **Hostname mismatch:** the certificate's SAN does not contain the accessed hostname.
- **Expired / not yet valid:** the certificate is outside its validity window or the system clock is wrong.
- **Unknown issuer:** missing intermediate certificate or chain does not lead to a trusted CA.
- **Untrusted root:** the root CA is not in the trust store used by the client.
- **Clock skew:** incorrect device time causes validity checks to fail.

A valid certificate proves the endpoint controls the private key matching the certified identity under trust policy; it does not prove website content is safe, honest, or malware-free.

### Observing TLS

~~~bash
openssl s_client -connect www.example.com:443 -servername www.example.com -alpn h2 -showcerts
~~~

This command opens a TLS connection over TCP, sends SNI and offers ALPN `h2`, and displays the certificate chain sent by the server. It is a diagnostic tool; results must be interpreted according to the trust store and verification options used. The command does not emulate every browser validation policy.

You can see the negotiated TLS version and cipher suite in the output. If connection fails, distinguish TCP errors (port unreachable), TLS errors (handshake/certificate), and HTTP errors (server already returned a status code).

### TLS termination at CDNs or reverse proxies

In real deployments, TLS often terminates at a CDN, load balancer, or reverse proxy rather than the final application process. The browser authenticates the TLS endpoint it connects to; the proxy may open a second TLS connection to the backend or use another internal channel.

Therefore, "the browser uses HTTPS" does not automatically prove every hop inside infrastructure is encrypted end-to-end to the final service. Architecture must explicitly define trust boundaries, proxy-to-backend TLS, internal authentication, and data access permissions after TLS termination.

## Step 6 — HTTP Exchanges Requests and Responses

Once transport is ready and the TLS handshake succeeds (for HTTPS), the browser sends an HTTP request. HTTP is a request/response application protocol; it does not decide IP routing or how TCP transmits segments.

### What makes up an HTTP request?

In HTTP/1.1, a request is text-based:

~~~http
GET /catalog?id=42 HTTP/1.1
Host: www.example.com
Accept: text/html
Accept-Language: vi,en;q=0.8
User-Agent: ExampleBrowser/1.0
Cookie: session=...
~~~

This example only illustrates structure; real browsers may send many more headers and may omit cookies if cookie policy forbids them.

Components:

- **Method:** desired action, such as GET, HEAD, POST, PUT, PATCH, DELETE.
- **Request target:** path and query in typical origin-form.
- **Headers:** metadata such as Host, Accept, Content-Type, Cookie, Authorization, and cache directives.
- **Body:** uploaded data, common with POST or PUT; GET is not designed to rely on a request body.

Methods carry important semantics. GET and HEAD are defined as safe; GET, HEAD, PUT, and DELETE are defined as idempotent under HTTP semantics, though out-of-contract side effects can still occur in buggy implementations. POST is not idempotent by default. This affects how clients retry after disconnects: do not automatically resend a transaction-creating operation without an idempotency key or proper protection.

### Responses and status codes

An HTTP/1.1 response looks like:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: max-age=60
Content-Length: 1250

<!doctype html>
<html lang="vi">
...
</html>
~~~

Status codes are commonly grouped into classes:

| Group | Meaning | Examples |
|---|---|---|
| 1xx | Informational / continuing | 100 Continue |
| 2xx | Success | 200 OK, 201 Created, 204 No Content |
| 3xx | Redirection or cache usage | 301, 302, 304 Not Modified |
| 4xx | Request or authorization issue | 400, 401, 403, 404, 429 |
| 5xx | Server or gateway failure | 500, 502, 503, 504 |

Do not assume every 3xx status is an error or every 4xx means the server is broken. For instance, 401 typically requests authentication; 403 means the server refuses the request; 404 means resource not found as exposed by the server; 429 can signal rate limiting. 502 and 504 typically involve a gateway/proxy failing to receive a valid or timely response from upstream.

### HTTP/1.1, HTTP/2, and HTTP/3

| Feature | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Transport | TCP | TCP | QUIC over UDP |
| Representation | Text-based messages | Binary framing | Binary framing |
| Multiplexing | Typically sequential requests per connection; browsers open multiple connections | Multiple concurrent streams on one TCP connection | Multiple streams on a QUIC connection |
| Header compression | No built-in protocol-wide header compression | HPACK | QPACK |
| Transport head-of-line | TCP stream | All HTTP/2 streams share impact of lost bytes on the TCP connection | Independent streams reduce cross-stream impact of packet loss |
| TLS | Often uses HTTPS | On the web, typically TLS with ALPN `h2` | TLS 1.3 is part of QUIC; ALPN `h3` |

HTTP/2 does not open one TCP connection per request; it multiplexes many streams onto a single connection. However, because streams share the same TCP byte stream, a lost segment can stall subsequent data while TCP recovers the missing bytes. QUIC uses independent transport streams, avoiding this cross-stream head-of-line blocking, though packet loss still slows the stream carrying the lost data.

HTTP/2 and HTTP/3 do not change the core semantics of HTTP methods, status codes, headers, or bodies. They change how messages are framed and transported.

### Cookies, caching, and authentication at the HTTP layer

Several headers strongly shape browser behavior:

- `Cookie` sends cookies matching domain/path and `Secure`/`SameSite` policies.
- `Set-Cookie` instructs the browser to store a cookie; `HttpOnly` prevents JavaScript from reading it via `document.cookie`.
- `Authorization` carries credentials per a supported authentication scheme.
- `Cache-Control` specifies whether and how long a response may be cached.
- `ETag` is a validator; clients can send `If-None-Match` to ask whether the resource changed.
- `Last-Modified` and `If-Modified-Since` support time-based revalidation.
- `Content-Type` describes media type; `Content-Encoding` describes content compression like `gzip` or `br`.
- `Location` typically specifies the target URL in redirect responses.

Cache revalidation example:

~~~http
GET /app.css HTTP/1.1
Host: www.example.com
If-None-Match: "asset-v17"
~~~

If content has not changed and the validator still matches, the server can return `304 Not Modified` without a new representation body. The browser uses its cached copy. 304 is a valid caching response, not an error.

### CORS and Same-Origin Policy

Browsers enforce the Same-Origin Policy to restrict how scripts on one page read resources from another origin. Cross-Origin Resource Sharing (CORS) is a mechanism where servers use response headers to permit certain cross-origin accesses.

CORS is a browser-enforced policy, not a network handshake step and not a user authentication mechanism. A request can reach the server and the server can return 200, yet JavaScript will still be blocked from reading the response if CORS headers fail policy checks. Therefore, a CORS error in the console does not mean DNS, TCP, or TLS failed.

## Step 7 — Proxies, CDNs, Load Balancers, and Backends

In modern architectures, the IP address returned by DNS is often an edge node, CDN, or load balancer rather than the machine running the final application.

### Intermediate components

- **Forward proxy:** acts on behalf of clients to access external resources; common in corporate networks.
- **Reverse proxy:** accepts requests on behalf of backends; can terminate TLS, route by hostname/path, compress, cache, or enforce policies.
- **CDN (Content Delivery Network):** serves content from edges closer to clients, reducing RTT and origin load.
- **Load balancer:** picks an upstream backend based on health, distribution algorithms, or session affinity.
- **WAF:** inspects requests against web application protection rules.

A request can traverse multiple layers: Browser -> DNS/CDN edge -> WAF -> reverse proxy -> load balancer -> application service. Each layer can produce its own logs, timeouts, and error codes.

### Headers through proxies

Proxies may add `Forwarded` or `X-Forwarded-For` to pass original client address info; `X-Forwarded-Proto` typically indicates the scheme the client used. Backends must trust these headers only when requests arrive from configured trusted proxies. Accepting client-supplied forwarding headers allows IP/scheme spoofing and leads to audit or security policy bugs.

### CDN caches and browser caches

Caches can exist in the browser, reverse proxy, CDN, and application. A response cached at the edge might never touch the origin on subsequent visits. Cache keys are usually based on the URL and can be affected by headers listed in `Vary`, cookies, or custom rules.

Misconfigured caching can leak personal data or serve one user's content to another. Personalized content needs explicit `Cache-Control` policies and cache keys; never assume every response is safe for public caching.

## Step 8 — Browser Processes the Response and Renders the Page

Upon receiving an HTML response, the browser can stream-parse the data and start fetching referenced subresources:

1. The parser builds the DOM from HTML.
2. The browser discovers CSS, JavaScript, images, fonts, and other resources.
3. CSS is parsed into the CSSOM; JavaScript can execute and modify the DOM/CSSOM.
4. The browser computes styles, layout, paint, and compositing to draw content on screen.
5. Subresource requests may require separate DNS, connections, and TLS if targeting different origins; connection pools and HTTP/2/HTTP/3 can reuse connections.

Not all resources block rendering equally. Regular scripts, `async`/`defer` scripts, stylesheets, fonts, and preloads follow different loading rules. A page can return HTML 200 very quickly yet render slowly due to heavy JavaScript, render-blocking CSS, slow secondary APIs, or large images.

### Distinguishing browser cache types

| Cache location | Data stored | How to observe |
|---|---|---|
| DNS cache | Hostnames and DNS records | DNS timing, resolver tools |
| HTTP memory/disk cache | Responses per cache policy | DevTools Network, Size/Transferred |
| Service Worker Cache Storage | Application-managed responses | Application panel, Service Worker |
| Connection pool | Reusable TCP/TLS or QUIC connections | DevTools timing, connection reuse |
| CDN/reverse proxy cache | Responses held at edge or proxy | Cache status headers if provided, server/CDN logs |

Clearing the HTTP cache does not necessarily clear the DNS cache or Service Worker storage. Conversely, flushing DNS does not purge responses stored in the HTTP cache. When debugging, clarify which cache layer you are checking.

## A Practical Trace: From URL to Response

Suppose we want to inspect `https://www.example.com/catalog?id=42`. This uses an example hostname for illustration; substitute a domain you are authorized to test in your real environment.

### 1. Record DNS

~~~bash
dig +noall +answer www.example.com A
dig +noall +answer www.example.com AAAA
~~~

Record any CNAME, A/AAAA addresses, and TTL. If no answer returns, identify the resolver and query a specific recursive resolver. Do not jump to concluding a website is down just because one resolver returns NXDOMAIN or times out.

### 2. Determine the route to a resolved IP

~~~bash
IP="$(dig +short www.example.com A | head -n1)"
ip route get "$IP"
~~~

This fetches one IPv4 address currently returned by DNS and asks the kernel which route it chooses for that address. If DNS returns only IPv6, use the AAAA address and IPv6 routing tools. Inspect the interface, source address, and gateway selected by the kernel.

### 3. Observe connection and HTTP negotiation

~~~bash
curl -v --http1.1 "https://www.example.com/catalog?id=42"
curl -v --http2 "https://www.example.com/catalog?id=42"
~~~

`curl -v` prints detailed info about DNS, connecting, TLS, and HTTP. `--http2` requests HTTP/2 if curl was built with support and the server negotiates it; otherwise verify curl capabilities before drawing conclusions about the server.

If curl supports HTTP/3:

~~~bash
curl -v --http3-only "https://www.example.com/catalog?id=42"
~~~

Not every curl build supports HTTP/3; networks or servers may also disable QUIC. HTTP/3 does not use TCP, so seeing no TCP SYN to port 443 does not mean there is no connection if the client uses QUIC/UDP.

### 4. Isolate DNS from the connection phase

In Bash, you can resolve an IPv4 address first and force curl to use it while keeping the hostname for `Host`/SNI:

~~~bash
IP="$(dig +short www.example.com A | head -n1)"
curl -v --resolve "www.example.com:443:$IP" \
  "https://www.example.com/catalog?id=42"
~~~

`--resolve` is useful for testing a specific IP without changing the URL hostname. It helps compare edge IPs, though remember IPs can change by DNS, region, and time. If you force an IP that does not serve that hostname, the server may return a different certificate or content.

### 5. Measure timing checkpoints with curl

~~~bash
curl -sS -o /dev/null -w \
'http=%{http_version}
remote_ip=%{remote_ip}
dns=%{time_namelookup}
connect=%{time_connect}
tls=%{time_appconnect}
first_byte=%{time_starttransfer}
total=%{time_total}
' "https://www.example.com/catalog?id=42"
~~~

These checkpoints are cumulative times from when curl started. `time_connect` generally reflects time until transport connection establishment; `time_appconnect` reflects completion of the secure application handshake such as TLS when used; `time_starttransfer` is when the first response byte arrives. Differences between checkpoints help point to which layer to inspect, though they are not pure RTT measurements and depend on connection reuse, proxies, DNS cache, protocol, and curl build.

### 6. Verify certificate and ALPN

~~~bash
openssl s_client -connect www.example.com:443 \
  -servername www.example.com -alpn h2 -showcerts \
  -verify 5 -verify_hostname www.example.com -verify_return_error
~~~

Verify hostname, chain, validity period, and selected ALPN. If the server selects only `http/1.1` or returns no ALPN, that does not necessarily fail HTTPS; the client can use HTTP/1.1.

### 7. Packet capture

~~~bash
sudo tcpdump -ni any '(port 53 or tcp port 443 or udp port 443 or tcp port 853)'
~~~

This filter captures traditional DNS, HTTPS over TCP, and QUIC over UDP. Appropriate privileges are required to capture. Packet captures show timestamps, addresses, ports, TCP flags, retransmissions, and some metadata; HTTP payloads inside TLS are unreadable without properly configured decryption mechanisms. Avoid capturing or sharing sensitive traffic without authorization.

### 8. Using Developer Tools

Open DevTools -> Network, enable "Preserve log" when tracking redirects, and reload the page. Inspect:

- Request URL, method, status, and response headers.
- Timing: Queueing/Stalled, DNS, Initial connection, SSL, Request sent, Waiting/TTFB, and Content download (labels vary by browser).
- Protocol column to see `h2`, `h3`, or `http/1.1`.
- Remote address, cache status, Initiator, and subresource waterfall.
- Whether the request was handled by a Service Worker, served from cache, redirected, or blocked by policy.

DevTools gives the browser's perspective; packet capture gives the network's perspective; reverse proxy/backend logs give the server's perspective. Correlating timestamps and request IDs across sources narrows down the cause more accurately.

## Reading Timings: Where Is the Request Waiting?

For a fresh HTTPS visit over TCP, a simple latency model can be written as:

\[
T_{\text{first byte}} \approx
T_{\text{DNS}} + T_{\text{TCP}} + T_{\text{TLS}} +
T_{\text{network RTT}} + T_{\text{server}}
\]

In a model without caches and without connection reuse:

- DNS may require multiple exchanges with resolvers on cache miss.
- TCP handshake typically takes roughly one RTT between client and server.
- Full TLS 1.3 handshake over TCP typically adds roughly one RTT after the TCP handshake.
- After sending the HTTP request, the client waits for the request to reach the server, server processing, and the first byte to return.
- Subresources, redirects, and connections to other origins add extra trips.

In the formula, network RTT is the time for the request to reach the endpoint and the first response byte to return; \(T_{\text{server}}\) represents queueing and processing on the server/upstream. Actual measurement boundaries depend on proxy placement and observation tools.

This is a guiding model, not an exact predictive formula. DNS can run in parallel with some work; TCP/TLS can be reused; HTTP/3 integrates the TLS handshake inside QUIC with no separate TCP handshake; 0-RTT applies only to session resumption and carries replay risks.

**TTFB (Time To First Byte)** is the interval from when the client starts a request to receiving the first byte of the response as defined by the measurement tool. TTFB is not pure server processing time: it can include DNS, connection setup, TLS, round-trip network time, proxies, and queueing depending on context. To separate factors, read individual timing milestones instead of looking only at total time.

### Reasoning from timing examples

| Observation | Hypothesis to check |
|---|---|
| High DNS time, normal connect/TLS once IP is known | Slow resolver, cache miss, DNS timeout/retry, or path to resolver |
| Fast DNS, high connect | Routing, RTT, packet loss, firewall, server accept queue, or distant endpoint |
| Fast connect, high TLS | TLS handshake, certificate chain, endpoint CPU, proxy, or packet loss |
| Fast TLS, high first byte | Queueing, slow backend processing, CDN cache miss, database, or upstream |
| Fast first byte, high total | Large response body, low bandwidth, packet loss, subresources, or slow client rendering |
| Slow first run, fast subsequent runs | DNS/HTTP cache, TCP/TLS connection reuse, warm CDN cache, or session resumption |

Hypotheses are not conclusions. For example, high TTFB could stem from the backend or from proxy queueing or network latency; corroborate server logs with client timings.

### Combined example: fast DNS yet high TTFB

Suppose a fresh measurement without connection reuse yields these illustrative numbers:

| curl milestone | Cumulative time |
|---|---:|
| `time_namelookup` | 0.012 s |
| `time_connect` | 0.048 s |
| `time_appconnect` | 0.118 s |
| `time_starttransfer` | 0.468 s |
| `time_total` | 0.628 s |

The values in the table are synthetic numbers for reasoning practice, not measurements of a real website. Deltas between milestones suggest roughly 12 ms for DNS, 36 ms more for TCP, 70 ms more for TLS, 350 ms from TLS completion to first byte, and 160 ms to receive the remaining response.

In this example, DNS is not the prime suspect because resolution time is small. The wait after TLS before the first byte stands out more; check CDN/reverse proxy logs, upstream wait times, queues, and application processing. If the body is large or download speed is low, the phase from first byte to total also warrants separate investigation. You cannot conclude the backend is slow from curl alone; request IDs and server timestamps are needed to pinpoint where time was spent.

## Layer-by-Layer Fault Diagnosis Table

| Symptom | Potentially involved layer | Evidence to gather |
|---|---|---|
| NXDOMAIN | DNS | Queried name, resolver, CNAME chain, authoritative answer |
| SERVFAIL | DNS | DNSSEC validation, authoritative server, resolver or zone error |
| DNS timeout | DNS / path to resolver | UDP/TCP 53, DoT/DoH, routes, and firewall |
| DNS returns different IPs across networks | DNS / CDN | TTL, resolver, split-horizon, location, and time |
| No route or wrong gateway | IP / routing | Route table, interface, source address, gateway |
| Neighbor resolution failure | Link layer | ARP/NDP, VLAN, Wi-Fi, gateway, and neighbor cache |
| TCP timeout | Network / firewall / server | Whether SYN leaves, whether SYN-ACK returns, route, ACL, listener |
| Connection refused | TCP endpoint | Whether RST arrives, whether port has a listener, firewall reject |
| TLS handshake failure | TLS / endpoint | TLS version, ciphers, SNI, ALPN, certificate, and clock |
| Certificate hostname/issuer/expiry error | PKI / TLS | SAN, chain, trust store, system time |
| HTTP 401/403/404/429 | HTTP / application | Request headers, cookies/tokens, permissions, routes, and rate limits |
| HTTP 500/502/503/504 | Application / proxy / upstream | Correlation ID, gateway logs, upstream health, and timeouts |
| HTTP 200 yet JavaScript reports CORS | Browser policy / HTTP | Origin, OPTIONS preflight, `Access-Control-Allow-*` |
| HTML downloaded yet blank page | Browser runtime / frontend | Console, JS exceptions, CSP, assets, and secondary APIs |
| Page slow only on first load | Cache / connection | DNS cache, TLS resumption, connection reuse, CDN cache |
| HTTP/2 slow under packet loss | TCP / HTTP/2 | TCP retransmissions, RTT, packet loss, and connection multiplexing |

### Distinguishing timeout vs. refused

- **Timeout:** the client receives no required response within the wait window. SYN might be dropped, routing broken, server unresponsive, or response lost.
- **Connection refused:** the client receives an explicit refusal, usually a TCP RST or equivalent error from endpoint/firewall. This generally indicates the path delivered a response back, yet the port is not accepting connections or policy actively rejected it.

You cannot determine the exact cause from a generic browser error message alone. Check socket state, packet captures, and endpoint logs.

## Commonly Confused Integrated Scenarios

### DNS succeeds yet the website still will not open

DNS only returns domain records. Afterward, routing can be broken, the gateway unreachable, the port firewalled, TCP incomplete, TLS verification failing, or the server lacking a listener. DNS success confirms only one leg of the journey.

### Ping fails yet HTTPS still works

Ping normally uses ICMP Echo. A firewall or server may block ICMP while still allowing TCP/443 or UDP/443. Hence ping is not a complete test for HTTPS. Conversely, successful ping does not prove port 443 is open.

### TCP succeeds yet HTTPS fails

A TCP handshake only confirms transport connectivity to the endpoint. TLS can still fail due to SNI, TLS version, ciphers, certificate chain, hostname, system clock, or proxy interference.

### TLS succeeds yet HTTP returns 403

The channel is protected and the server endpoint authenticated, yet the application or WAF rejects the request. Check identity, cookies, tokens, permissions, IP policies, CSRF, and WAF rules; there is no reason to start by changing DNS.

### Server returns 200 yet the browser renders nothing

The response may be an HTML shell requiring JavaScript; scripts may error out, CSP may block execution, secondary APIs may fail CORS, static assets may fail to load, or DOM/CSS bugs may break rendering. A 200 status on the document does not prove all child requests succeeded.

### IPv6 has a DNS record yet connections hang

A hostname can return both A and AAAA records. Clients may race IPv6 and IPv4 via Happy Eyeballs to avoid stalling long when one path fails. If IPv6 routing or firewalls are broken, test each address family individually and compare with IPv4; do not conclude the AAAA DNS record is wrong simply because one network lacks IPv6 connectivity.

## Checklist for Tracing Web Access

When investigating an issue, follow this order and record timestamps:

1. **URL:** are scheme, hostname, port, path, redirects, and origin correct?
2. **Browser/cache:** are Service Workers, HTTP cache, HSTS, or connection reuse involved?
3. **DNS:** which resolver was used, what did A/AAAA/CNAME return, what is the TTL, and are DNSSEC/DoH/DoT active?
4. **Routing:** which interface, source IP, and gateway did the kernel select? Is the next hop resolved via ARP/NDP?
5. **Transport:** TCP handshake or QUIC? Are there port, timeout, retransmission, flow control, or congestion issues?
6. **TLS:** are SNI, ALPN, version, certificate chain, SAN, validity, and trust store valid?
7. **HTTP:** what are the method, request headers, cookies/auth, status, redirects, cache, and response headers?
8. **Proxy/backend:** where does TLS terminate? CDN cache hit or miss? Which upstream handled it? Is there a request ID to correlate logs?
9. **Browser rendering:** did HTML, CSS, JavaScript, fonts, images, and secondary APIs load and execute cleanly?
10. **Comparison:** test the same hostname from another network, another IP, or another HTTP protocol; change one factor at a time to isolate the cause.

A good investigation report records the sanitized URL, timestamp, test network/location, resolver, destination IP, protocol, status code, timing milestones, and request/correlation IDs. Never place cookies, Authorization headers, session tokens, or personal data into shared logs.

## Conclusion: Cross-Layer Thinking

Opening a web page is the coordinated result of many components, not a single operation. DNS locates the endpoint by name; routing and the link layer carry packets to the next hop; TCP or QUIC establishes transport; TLS authenticates and protects the channel; HTTP exchanges requests and responses; proxies/CDNs can route and cache; and finally the browser parses and renders content.

When a failure occurs, identify **the last step that succeeded** and **the first piece of evidence showing the next step failed**. DNS answering followed by a TCP timeout is a very different story from TCP connecting followed by a bad certificate; TLS succeeding followed by HTTP 403 differs from HTTP 200 followed by JavaScript errors. Tracing layer by layer cuts down guesswork, gathers the right logs, and pinpoints the responsible component.

This is the integrated practice capability of COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS: connecting OS mechanisms, networking, security, and application protocols to explain observed behavior in a real system.
