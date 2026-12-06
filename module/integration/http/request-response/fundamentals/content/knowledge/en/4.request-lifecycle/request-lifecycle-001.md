# From URL to DNS Resolution and Connection Endpoint Selection

When a user enters a URL or an application calls an API, the client cannot send an HTTP request using only the domain name in the URL. The client must determine **which resource is being requested**, **which host it needs to contact**, and **over which port and transport protocol**, before it can create or reuse a connection to exchange HTTP messages.

This lesson covers the beginning of the **request lifecycle**: **URL → determine logical target → name resolution (when needed) → select address/connection endpoint → establish or reuse a connection**. This is the foundation for properly understanding how clients and servers communicate over HTTP, as well as distinguishing between DNS errors, connection errors, TLS errors, and HTTP errors.

## 1. A URL specifies a resource and an origin, not necessarily a specific server

Consider a hypothetical URL:

```text
https://api.example.com:8443/v1/orders?limit=10#results
\____/   \_____________/ \__/ \________/ \______/ \_____/
scheme       hostname     port    path      query   fragment
```

| Component | Value | Meaning at the initial step |
| --- | --- | --- |
| Scheme | `https` | Specifies the access method, defaulting to requiring a secure connection for HTTPS. |
| Hostname | `api.example.com` | Logical target name; may require a DNS lookup to find network addresses. |
| Port | `8443` | Service port the client will target, unless a valid service selection mechanism decides otherwise. |
| Path | `/v1/orders` | Resource path on the HTTP service side; does **not** participate in DNS queries. |
| Query | `limit=10` | Query parameter of the resource; does **not** participate in DNS queries. |
| Fragment | `results` | Client-side portion, **not sent in the HTTP request**. |

When no port is specified, the client uses the default port for the scheme: **80 for `http`**, **443 for `https`**. If `:8443` is explicitly specified, this port is significant even though the hostname does not change. Changing `https` to `http` changes the security requirement even when port `443` is still written: the port number **does not automatically enable TLS**.

An **origin** is typically defined by the tuple **scheme + host + port** (with the default port normalized). For example, `https://api.example.com` and `https://api.example.com:8443` belong to two different origins, even though they resolve the same hostname. The origin helps the client determine security policies and connection reuse eligibility; it is not an IP address.

A few cases to distinguish:

- Relative URLs such as `/v1/orders` must be resolved against a base URL before the host/scheme is known.
- URLs with a direct IP, such as `https://192.0.2.10:8443/` or `https://[2001:db8::10]/`, already have a target address and therefore **do not require DNS resolution for that host**. Square brackets `[ ]` are required to enclose an IPv6 literal in a URL.
- Internationalized hostnames may be normalized to DNS ASCII form (IDNA) during lookup. The Unicode display name and the name used in DNS may differ.
- A syntactically valid URL does not guarantee connectivity: the host may not exist, the network may be unreachable, or the server may not be listening on the specified port.

> **Distinction:** DNS handles hostnames; TCP/QUIC handles connections to network addresses and ports; HTTP handles requests with methods, paths, headers, bodies, and responses. These three layers are related, but they have different failure modes.

## 2. What does the client do before querying DNS?

Not every HTTP request results in a DNS lookup or opening a new socket. Browsers, HTTP clients, or networking libraries typically check:

1. **Has the URL been normalized and validated?** The client parses the scheme, hostname, port, path, and query, and checks URL policies.
2. **Is there a proxy or special network configuration?** A proxy can act as the direct connection endpoint and be the party that resolves the origin name on behalf of the client.
3. **Is there an open connection eligible for reuse?** A connection pool may serve the request without repeating DNS/connection setup steps.
4. **If a new connection is needed, is there an existing valid resolution result?** Cache/`hosts` or the configured resolver may provide addresses without issuing a DNS query to the Internet.

The diagram below illustrates the typical case when a client connects directly to the origin; the proxy branch is explained separately in Section 6.

```mermaid
flowchart TD
    A["Receive URL and parse scheme, host, port"] --> B{"Suitable connection available for reuse?"}
    B -- "Yes" --> Z["Send HTTP request over existing connection"]
    B -- "No" --> C{"Is host already an IP literal?"}
    C -- "Yes" --> E["Take IP address from URL"]
    C -- "No" --> D["Resolve hostname via config/cache/DNS"]
    D --> E
    E --> F["Build candidate address list and choose connection path"]
    F --> G{"Available transport/protocol?"}
    G -- "TCP" --> H["TCP handshake; TLS if using HTTPS"]
    G -- "QUIC" --> I["Establish QUIC + TLS for HTTP/3"]
    H --> Z
    I --> Z
```

This diagram is an educational model, not a mandatory sequence for every client. Browsers may handle DNS in parallel, race IPv4/IPv6 nearly simultaneously, preconnect, or use known `Alt-Svc`/`HTTPS` record results.

## 3. DNS resolution: from hostname to a set of candidate addresses

**DNS (Domain Name System)** is a distributed name resolution system. For the hostname `api.example.com`, the client's common goal is to obtain suitable IP addresses to attempt connections. DNS does not send HTTP requests itself, nor does it check whether the application returns `200 OK`.

### 3.1. Role of the resolver and cache

Typical flow when resolution is needed:

1. The client queries the configured resolver (via the operating system, library, browser, or the application's own DNS service). Depending on the environment, `hosts`/local cache may be consulted first.
2. If no suitable answer is present, the **recursive resolver** checks its own cache. When necessary, it performs DNS queries to locate domain data, potentially traversing the root, TLD, and **authoritative nameserver**.
3. The resolver returns a result or error. The client receives **one or more** addresses, or another DNS response that must be handled.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant L as Local resolver/cache
    participant R as Recursive resolver
    participant A as Authoritative DNS
    C->>L: Need address for api.example.com
    alt Valid cached result available
        L-->>C: Candidate addresses
    else Further query needed
        L->>R: Look up name and record type
        alt Resolver has cache hit
            R-->>L: Cached result
        else Resolver needs to fetch data
            R->>A: Necessary DNS queries
            A-->>R: Records or error response
            R-->>L: DNS response
        end
        L-->>C: Resolution result
    end
```

The client **does not necessarily query root/TLD servers itself**; most of that work is handled by the recursive resolver, and caching can skip many steps. Resolution may use traditional DNS, DNS over TLS, or DNS over HTTPS depending on configuration; that is the transport for DNS queries, **not the protocol of the HTTP request to the API**.

### 3.2. Relevant DNS records

| Type | What does it provide? | Application in target selection |
| --- | --- | --- |
| `A` | An IPv4 address. | Candidate for attempting an IPv4 connection. |
| `AAAA` | An IPv6 address. | Candidate for attempting an IPv6 connection. |
| `CNAME` | Alias to another DNS name. | Resolver follows the chain of names to retrieve target data; the name in the URL remains the logical service name. |
| `HTTPS`/`SVCB` | Service binding information, such as endpoint hints or supported protocols. | Some modern clients can use it to optimize how they connect; support depends on the client. |

An **illustrative** example, not actual DNS results for `api.example.com`:

```text
api.example.com.     CNAME edge.example.net.
edge.example.net.    A     192.0.2.20
edge.example.net.    AAAA  2001:db8::20
```

The ranges `192.0.2.0/24` and `2001:db8::/32` are reserved for documentation; **do not use them as real service IPs to test connectivity**. A hostname may have multiple A/AAAA records, may have only one address family, or may have no usable answer.

**CNAME does not change the URL:** for `https://api.example.com/`, the name requested by the user remains `api.example.com` even if DNS leads to `edge.example.net`. This matters when validating the TLS certificate and when sending `Host` or `:authority`.

### 3.3. TTL and error result types

DNS records typically carry a **TTL (Time To Live)**, indicating how long the data may be cached according to DNS rules and resolver policy. TTL does not guarantee that clients will switch IPs immediately when DNS configuration changes: applications may have their own caches, resolvers may enforce cache policies, and existing open connections may continue running.

Some results to distinguish:

- **`NXDOMAIN`:** the queried DNS name does not exist according to the DNS response.
- **`NOERROR` without matching A/AAAA:** the name may exist without having records of the requested type; not synonymous with `NXDOMAIN`.
- **`SERVFAIL`:** the resolver could not complete processing the query; one cannot conclude the hostname does not exist.
- **DNS timeout:** no response was received within the wait period; may be due to the network, resolver, or access policy.
- **Negative caching:** certain not-found responses are also cached, so fixing a DNS record may not take effect immediately everywhere.

DNS returning an address **does not mean** that address is reachable, the port is open, the certificate is valid, or the HTTP application is healthy.

## 4. From an IP set to an actual connection endpoint

Suppose the client has a list containing IPv4 and IPv6 addresses. The next action is not simply “pick the first IP”.

### 4.1. Candidate address selection

The client and operating system may consider IPv6/IPv4 support, network state, address ordering, connection history, and address policies. A common mechanism is **Happy Eyeballs**: attempting connections across address families in a coordinated way to avoid waiting too long when either an IPv6 or IPv4 path is not working. Details and timing depend on the implementation.

Illustrative example:

```text
URL: https://api.example.com:8443/orders
DNS response:
  IPv6: 2001:db8::20
  IPv4: 192.0.2.20

Client selects or attempts:
  TCP  [2001:db8::20]:8443   → if this path fails/is slow
  TCP  192.0.2.20:8443       → may continue attempting
```

This only models HTTPS running over TCP; the actual order, attempt count, and outcome are not fixed. When HTTP/3 is used, the client connects via **QUIC over UDP**, not TCP.

### 4.2. What components make up a connection endpoint?

At the transport layer, a connection attempt targets an **IP address + port + transport protocol**; the operating system simultaneously selects the source IP/port and an appropriate network path. For the illustrative URL:

| Decision | Value |
| --- | --- |
| Logical HTTP target | `https://api.example.com:8443` |
| Actual target IP | A reachable address from the candidate set |
| Target port | `8443`, unless a valid endpoint steering mechanism is used |
| Transport | TCP for HTTPS via HTTP/1.1 or HTTP/2; UDP/QUIC for HTTP/3 |
| Security | TLS for HTTPS (over TCP or integrated into QUIC) |

After choosing an IP, the operating system uses its routing table to find a path to the destination. **DNS does not decide network routing**, and the same IP can be routed by the network to different physical locations (for example, anycast). A server-side load balancer can also forward traffic to different backends. Therefore, **hostname ≠ a fixed IP ≠ a fixed physical machine**.

Multiple DNS addresses may be used for load distribution, high availability, or CDN support. Clients should not assume the order of A/AAAA records represents priority, nor hardcode an IP obtained from a single lookup.

## 5. Network connection and selecting HTTP/1.1, HTTP/2, HTTP/3

After resolution and endpoint selection, the actual steps depend on the protocols supported by client and server:

| Scenario | Connection before HTTP request | Key points to remember |
| --- | --- | --- |
| HTTP/1.1 over plain `http://` | TCP handshake. | There is no TLS simply because TCP is used. |
| HTTPS using HTTP/1.1 or HTTP/2 | TCP handshake → TLS handshake. | Via **ALPN** in TLS, both sides can agree on HTTP/2 or HTTP/1.1. |
| HTTPS using HTTP/3 | Establish **QUIC over UDP**, with integrated TLS 1.3. | The client typically needs to learn HTTP/3 capability from configuration, an `HTTPS` record, or a learned `Alt-Svc`. |

One cannot deduce “`https` is always HTTP/2” or “`443` is always TCP”. The HTTP version is negotiated or chosen according to both parties' capabilities and configuration. In HTTPS over TCP, the client typically sends **SNI** in the TLS handshake to indicate the desired server name; the client also verifies that the certificate matches the name in the URL. With HTTP/2 and HTTP/3, the authority name is also represented in the `:authority` pseudo-header; with HTTP/1.1, it is the `Host` header.

**An IP for network connectivity and a name for service identification are two different things.** For example, a client can connect to `192.0.2.20:8443` while still using the hostname `api.example.com` for certificate validation and application-level virtual host routing. Arbitrarily replacing the hostname in TLS/HTTP with an IP often causes certificate errors or selects the wrong service.

Only when the connection is ready does the client send the HTTP request according to the chosen protocol. The server processes it and returns an HTTP response; statuses such as `200`, `301`, or `404` belong to the phase **after** DNS resolution and connection establishment. Redirecting to a different origin can trigger a new target-selection sequence.

## 6. Exceptions that change the lifecycle

### 6.1. Proxy: who actually resolves the target hostname?

With an explicitly configured **HTTP proxy**, the client usually connects to the **proxy** first. To reach an HTTPS origin, the client can send `CONNECT api.example.com:8443` to the proxy, establish a tunnel, and perform TLS to the origin through the tunnel. In that case, **the proxy may be the party that resolves `api.example.com` and chooses the origin IP**; the client only needs to resolve the proxy's address (if the proxy is specified by hostname).

Depending on the proxy type, configuration, and SOCKS usage, the origin hostname may be resolved on the client or on the proxy. When inspecting DNS logs on the client machine, **not seeing a query for the origin name does not mean the HTTP request is not running**.

### 6.2. Cache, pool, and existing connections

- **DNS cache** avoids re-querying records; it is not an HTTP response cache.
- **Connection pooling/keep-alive** avoids reopening a socket for every request.
- **HTTP/2 and HTTP/3 multiplexing** allow multiple requests to share a single connection; not every request has its own IP lookup or handshake.
- Some clients can **reuse a connection across multiple origins** when strict conditions regarding certificates, routing, and policy are met; do not assume different hostnames always mean a new socket.
- When DNS changes an address, **open connections do not immediately switch endpoints**; the application may continue using the old connection until it closes or a new connection is needed.

### 6.3. Private names in internal networks

`localhost`, internal machine names, `hosts` entries, split-horizon DNS, and VPNs can produce results different from public DNS. The same hostname may receive a different IP on a corporate network versus an external network. When debugging, always determine **which resolver, network, and proxy the client is using**.

## 7. Tracing a request from the start until before sending HTTP

Suppose the application invokes:

```http
GET https://api.example.com:8443/v1/orders?limit=10
```

The line above is used to **express the URL + method at the application level**, not an actual HTTP/1.1 request-line. In HTTP/1.1, the request-target is typically the path/query, e.g., `GET /v1/orders?limit=10 HTTP/1.1`, accompanied by `Host: api.example.com:8443` when sent directly to the origin.

Typical journey if no reusable connection exists yet:

1. **Parse URL:** record `https`, host `api.example.com`, port `8443`, path `/v1/orders`, and query `limit=10`.
2. **Check network configuration:** determine whether to connect via a proxy or directly, and whether any alternative policies/endpoints are supported by the client.
3. **Find address:** if connecting directly and the host is not already an IP, query the resolver for A/AAAA (possibly via CNAME/cache); if this fails, the HTTP request has not reached the server.
4. **Select connection path:** obtain one or more candidate IPs and attempt to connect to the appropriate port; the OS routes the packets.
5. **Establish protocol:** use TCP and TLS for HTTPS over HTTP/1.1 or HTTP/2, or QUIC/TLS for HTTP/3; negotiate the protocol and validate the hostname.
6. **Send request:** preserve the URL's authority at the HTTP layer and send the path/query according to the respective HTTP version.
7. **Receive response:** only then are there an HTTP status, headers, and body for the client to process.

If the API returns `404`, the URL path or resource may not exist, but it shows that **an HTTP response was already received**. If DNS returns `NXDOMAIN`, the client does not yet have a suitable destination to send the request to the API. The two situations occur at different layers.

## 8. Hands-on: checking DNS and connectivity

Use `example.com` for the illustrative commands; this domain is reserved for documentation examples. DNS addresses, IP order, HTTP version, and log contents may vary by network and time.

**On Windows PowerShell:**

```powershell
Resolve-DnsName example.com -Type A
Resolve-DnsName example.com -Type AAAA
Test-NetConnection example.com -Port 443
curl.exe -v https://example.com/
```

**On Linux/macOS** (when `dig` and `curl` are installed):

```bash
dig +short A example.com
dig +short AAAA example.com
curl -v https://example.com/
```

Read the results in order:

- `A`/`AAAA` results are **address candidates**, not guaranteed to be the exact address the client will use.
- A successful TCP check to port 443 only confirms **TCP connection establishment capability** at that moment; it does not prove TLS or HTTP will succeed.
- In `curl -v`, look for lines indicating address attempts, connecting, TLS/ALPN, and the HTTP response. Log syntax varies across `curl` versions.
- When running behind a proxy, connection traces may show the proxy address instead of the origin IP.
- Do not rely solely on DNS results to conclude the backend API is healthy.

Common troubleshooting reference table:

| Symptom | What to check | What not to jump to concluding |
| --- | --- | --- |
| Cannot resolve hostname | Typo in host, `hosts`, resolver, connectivity to DNS, VPN, and internal DNS. | The HTTP server definitely received the request. |
| `NXDOMAIN` | Whether the name exists in the DNS zone being used. | All names on public and internal networks do not exist. |
| Have IP but connection times out | Network route, firewall, reachability, port, and endpoint status. | DNS is the sole cause. |
| `Connection refused` | Whether a service is listening on IP:port, firewall rejection, port configuration. | This is an HTTP `4xx`/`5xx`. |
| TLS/certificate error | URL hostname, SNI, certificate, trust chain, and system clock. | Simply switching to another IP will fix it. |
| Received HTTP `301`/`404`/`503` | Redirect, path, route, application, and upstream. | DNS has not resolved yet. |

### Self-check exercises

**Scenario 1:** The URL is `https://shop.example.org:9443/cart?qty=2#items`. Identify the hostname to resolve, the connection port, which data does not go through DNS, and which part does not appear in the HTTP request.

<details>
<summary>Answer</summary>

The hostname is `shop.example.org`; the port is `9443`. DNS only cares about the hostname and the record type to query, not `/cart` or `qty=2`. The fragment `items` is not sent in the HTTP request; the path and query will be sent at the HTTP layer.

</details>

**Scenario 2:** DNS returns one A record and one AAAA record. The client machine has no working IPv6 route, while IPv4 works fine. Why can the request still succeed?

<details>
<summary>Answer</summary>

The client can try the IPv4 address afterward or in coordinated parallel with IPv6, such as with a Happy Eyeballs strategy. Receiving AAAA does not force the client to succeed on IPv6 before attempting IPv4.

</details>

**Scenario 3:** An administrator updates an A record to a new IP, yet one client still contacts the old IP. Give two plausible reasons.

<details>
<summary>Answer</summary>

The client/resolver may still have a cached DNS entry (according to TTL and cache policy), or the application may be reusing an existing connection to the old IP. There could also be a `hosts` configuration, VPN/split-horizon DNS, or a proxy altering resolution results.

</details>

## 9. Key takeaways

1. **A URL specifies a logical target and resource**; scheme, host, and port determine the origin, while path/query are not used for DNS lookups.
2. **DNS returns resolution data, not a guarantee of connection success**. One hostname can lead to multiple addresses; caching, CNAMEs, IPv4/IPv6, and resolvers all affect the outcome.
3. **The client chooses the connection endpoint based on network and protocol capabilities**; DNS does not determine the entire network path or the actual backend machine.
4. **HTTPS also requires TLS and hostname validation**. An IP address used for network connectivity does not replace the URL's host identity.
5. **A request does not always trigger a new DNS lookup or handshake** because existing connections, caches, and proxies may already handle part of that work.

When analyzing a client–server communication error, trace **URL → name resolution → IP/port/transport → TLS (if any) → HTTP request/response**. Pinpointing which segment failed helps debug the true root cause rather than blaming everything on “the network” or “the server”.
