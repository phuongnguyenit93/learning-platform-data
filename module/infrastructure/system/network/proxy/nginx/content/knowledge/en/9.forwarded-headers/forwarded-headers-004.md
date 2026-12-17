# Distinguishing X-Forwarded-For, X-Real-IP, X-Forwarded-Proto, and Forwarded

## 1. Problem: The Backend No Longer Sees the Client Directly

When an application runs behind Nginx, the TCP connection to the backend is typically opened by **Nginx**, not the browser. Therefore, if the backend merely reads the socket's peer address, it sees Nginx's IP. Similarly, Nginx might receive HTTP from a load balancer that terminated HTTPS, even though the browser originally used HTTPS.

**Forwarded headers** carry information about preceding hops across an HTTP request:

- `X-Forwarded-For`: addresses associated with the client and the proxies traversed.
- `X-Real-IP`: a single IP address representing the client by system convention.
- `X-Forwarded-Proto`: the scheme the client used on an earlier hop, usually `http` or `https`.
- `Forwarded`: header standardized by **RFC 7239**, carrying `for`, `by`, `proto`, and `host` parameters.

**No header proves client identity by itself.** They are HTTP data that can be spoofed if received from untrusted sources. To use them for rate limiting, access control, HTTPS redirects, logging, or security decisions, you must clearly define **which proxies are trusted**, **which proxies have authority to overwrite**, and **which fields the application reads**.

This lesson belongs to the **Headers and Original IP** chapter of the **NETWORK_PROXY_NGINX** module, in the context of Nginx operating as a web server/reverse proxy with virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, rate limiting, logging, and backend troubleshooting.

### Objectives

After this lesson, learners can:

1. Read the meaning and syntax of all four headers accurately.
2. Trace the client → proxy → Nginx → backend path and identify the peer IP at each hop.
3. Distinguish `$remote_addr`, `$realip_remote_addr`, `$http_x_forwarded_for`, and `$proxy_add_x_forwarded_for`.
4. Design safe `set_real_ip_from`, `real_ip_header`, and `real_ip_recursive` configurations.
5. Handle scenarios where TLS terminates at a load balancer while Nginx receives HTTP.
6. Verify information reaching the backend and detect spoofing/IP mix-ups in logs, rate limits, or redirects.

## 2. Request Path and Source of IP Addresses

Example of a system with two proxies in front of the application:

```mermaid
flowchart LR
    C["Client<br/>198.51.100.24"]
    CDN["CDN / edge proxy<br/>203.0.113.9"]
    LB["Load balancer<br/>10.0.0.10"]
    N["Nginx reverse proxy<br/>10.0.0.20"]
    A["Application backend<br/>10.0.0.30"]
    C -->|"HTTPS"| CDN
    CDN -->|"HTTP or HTTPS"| LB
    LB -->|"HTTP"| N
    N -->|"HTTP"| A
```

These IPs are illustrative addresses; `198.51.100.0/24` and `203.0.113.0/24` are documentation ranges, while `10.0.0.0/8` illustrates a private network.

Each component sees the **IP address of its direct peer** on the TCP connection:

| Observation point | Socket peer can be | Directly knows client IP? |
| --- | --- | --- |
| CDN | `198.51.100.24` | Yes, if the CDN accepts direct connections |
| Load balancer | `203.0.113.9` | No; needs metadata from the CDN to know the client |
| Nginx | `10.0.0.10` | No; sees only the load balancer |
| Backend | `10.0.0.20` | No; sees only Nginx |

Metadata passed via headers can supplement information, but **the actual TCP socket peer address** and **the address claimed in an HTTP header** are two distinct kinds of evidence.

For example, if the load balancer is Nginx's direct peer, prior to applying Real IP, Nginx's `$remote_addr` is normally `10.0.0.10`. An `X-Forwarded-For: 198.51.100.24` does not automatically change `$remote_addr` to `198.51.100.24`; you must configure the Real IP module and validate the source sending the header.

## 3. Comparison Table of the Four Headers

| Header | Typical content | Purpose | Points of caution |
| --- | --- | --- | --- |
| `X-Forwarded-For` | `198.51.100.24, 203.0.113.9` | Represents the IP chain across traversed proxies | No cryptographic signature; the start of the list may be client-injected |
| `X-Real-IP` | `198.51.100.24` | Passes one representative client IP | Does not record proxy history; meaning depends on deployment convention |
| `X-Forwarded-Proto` | `https` | Reports the original scheme so the backend generates accurate URLs/redirects | Error-prone across multiple TLS termination layers; clients can forge it |
| `Forwarded` | `for=198.51.100.24;proto=https;host=app.example.test` | RFC 7239 standard syntax for proxy metadata | Has specific syntax, especially for IPv6; trust must still be established |

The three `X-`-prefixed headers are widespread in practice but do not form an identity-verification standard. `Forwarded` standardizes how metadata is **represented** across proxies; standardization **does not equal trustworthiness**.

### Do not equate “original IP” with “user”

An IP can represent a corporate NAT, ISP, or group of devices. IPv6 addresses can rotate. CDNs may hide client TCP addresses from downstream components. Thus IPs are useful for logs and certain rate-limiting policies, but do not replace authentication, sessions, and authorization.

## 4. `X-Forwarded-For`: A List of Addresses Across Multiple Hops

In the common model, a proxy appends the IP of the peer from which it just received the request to the **right** side of the `X-Forwarded-For` list:

```http
X-Forwarded-For: 198.51.100.24, 203.0.113.9
```

How to read a **properly managed** chain:

- The first element may be the initial client IP.
- Subsequent elements represent proxy hops that have been added.
- The last IP is the address most recently added by an intermediate proxy; the last proxy sending the request need not appear in the list, since the backend knows its IP from the socket.

**This is a data-formatting convention, not a verification algorithm.** You cannot assume the leftmost address is always the real client. For instance, a client sends a header before reaching the proxy:

```http
X-Forwarded-For: 192.0.2.99
```

If the proxy merely appends the real client IP `198.51.100.24`, the downstream header becomes:

```http
X-Forwarded-For: 192.0.2.99, 198.51.100.24
```

`192.0.2.99` was self-declared by the client, whereas `198.51.100.24` is the peer the proxy observed. A backend that “takes the first IP of `X-Forwarded-For`” will **mistakenly accept the forged IP**.

### Practical trust rules

To determine a client address for logging/rate limiting:

1. Know whether your **direct peer** is a trusted proxy.
2. Know whether that proxy **overwrites or appends to** headers received from the Internet.
3. If there are multiple trusted proxies, walk the list against the trusted-hop list.
4. Never accept a client-claimed value as identity merely because it sits at the head of the list.

Whenever possible, at the **first Internet edge**, **strip or overwrite** incoming client-supplied forwarding headers and generate fresh metadata from the real connection. This is usually the cleanest way to avoid retaining untrusted prefixes.

## 5. `X-Real-IP`: One Address Instead of a Chain

`X-Real-IP` normally contains exactly **one IP**:

```http
X-Real-IP: 198.51.100.24
```

A reverse proxy might assign:

```nginx
proxy_set_header X-Real-IP $remote_addr;
```

The intent is to tell the backend: “the client address Nginx currently recognizes is `$remote_addr`.” Unlike `X-Forwarded-For`, this header **does not express a full multi-hop path**.

However:

- `X-Real-IP` has no universal client-selection algorithm across all products.
- Nginx does not trust client-sent `X-Real-IP` by default; the Real IP module must be configured to update `$remote_addr`.
- If `$remote_addr` is still the load balancer IP, setting `X-Real-IP $remote_addr` sends the **load balancer** IP to the backend.
- If Real IP is properly configured and `$remote_addr` is replaced with the verified client IP, that same line sends the effective client IP.

Hence `X-Real-IP` is useful as a **simple contract between Nginx and the backend**, though it does not solve trust on its own.

## 6. `X-Forwarded-Proto`: External Scheme and TLS Termination

`X-Forwarded-Proto` typically carries a single value:

```http
X-Forwarded-Proto: https
```

It tells the backend that a proxy hop observed the `https` scheme on the client side. The backend can rely on it to construct absolute URLs, redirects, OAuth callbacks, or HTTPS-dependent logic **if the header source is trusted**.

### Case A — Nginx terminates HTTPS directly

```mermaid
flowchart LR
    C["Browser"] -->|"HTTPS"| N["Nginx TLS endpoint"]
    N -->|"HTTP"| B["Backend"]
```

On Nginx:

```nginx
proxy_set_header X-Forwarded-Proto $scheme;
```

If the client actually connects to Nginx over HTTPS, `$scheme` is `https`. Nginx observes this hop itself, so it can produce the scheme metadata for the backend.

### Case B — Load balancer terminates HTTPS before Nginx

```mermaid
flowchart LR
    C["Browser"] -->|"HTTPS"| LB["Trusted load balancer<br/>TLS termination"]
    LB -->|"HTTP"| N["Nginx"]
    N -->|"HTTP"| B["Backend"]
```

In this case, on Nginx, `$scheme` is normally **`http`** because the direct connection from the load balancer to Nginx is HTTP. If Nginx sends:

```nginx
proxy_set_header X-Forwarded-Proto $scheme;
```

the backend sees `http`, **not the original HTTPS**. Consequences can include HTTP ↔ HTTPS redirect loops, incorrectly generated absolute URLs, wrong-scheme OAuth callbacks, or unexpected cookie behavior.

If the trusted load balancer **overwrites the header based on the observed client connection**, Nginx can forward that value:

```nginx
# Only use when ingress is restricted to trusted proxies
# and the proxy overwrites + validates the header value.
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
```

**Do not apply this line to a public Nginx reachable directly by arbitrary clients.** A client could send `X-Forwarded-Proto: https` over a plain HTTP connection. You must control the ingress layer and accept only valid values (typically `http`/`https`) from proxies you trust.

### `X-Forwarded-Proto` vs. `X-Forwarded-Port`

Some systems also use `X-Forwarded-Port` or `X-Forwarded-Host` to reconstruct original URLs. Those are separate headers and must not be inferred from `X-Forwarded-Proto`. For instance, HTTPS does not necessarily use port 443 externally. When the backend generates absolute URLs, hostname, port, and scheme configurations must align.

## 7. `Forwarded` per RFC 7239: Combining Metadata with Standard Syntax

`Forwarded` is the header specified in **RFC 7239** to provide a more consistent representation for proxy traversal information.

Example with one element:

```http
Forwarded: for=198.51.100.24;proto=https;host=app.example.test
```

Four parameters are defined:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `for` | Node that connected to the proxy recording this element | `for=198.51.100.24` |
| `by` | Interface on which the proxy received the request | `by=203.0.113.9` |
| `proto` | Observed protocol scheme | `proto=https` |
| `host` | Request Host received by the proxy | `host=app.example.test` |

Every element need not include all four parameters. Parameter pairs within **one element** are separated by `;`. Multiple elements contributed by multiple proxies are separated by **commas**.

```http
Forwarded: for=198.51.100.24;proto=https;host=app.example.test,
           for=203.0.113.9;proto=http
```

This example shows two elements formatted across lines; in actual HTTP, the header can be represented on a single line or across multiple header fields per HTTP rules.

### IPv6 must be handled differently from IPv4

Under RFC 7239 syntax, `:` and `[`/`]` are invalid inside a bare `token`. IPv6 addresses require **quoted-string** formatting, for example:

```http
Forwarded: for="[2001:db8:cafe::17]";proto=https
Forwarded: for="[2001:db8:cafe::17]:4711";proto=https
```

The `for` value may also represent obfuscated/unknown nodes, such as `for=_hidden` or `for=unknown` per RFC conventions. Do not hand-roll a parser with naive `split(":")` or `split(",")`, as that breaks on IPv6, quoted strings, escaping, and multi-hop lists.

**Important Nginx limitation:** the `ngx_http_realip_module` accepts header names containing IP values in module-supported formats (usually `X-Forwarded-For` or `X-Real-IP`), or uses `proxy_protocol`. It **does not automatically decode `for=...;proto=...` parameters from RFC 7239** to replace `$remote_addr`. Do not set `real_ip_header Forwarded;` expecting the module to parse the entire standard header.

Nginx also **does not automatically generate a complete RFC-compliant `Forwarded` header** for every `proxy_pass`. If an application requires RFC 7239, you must explicitly design which layer builds the header, how values are extracted and normalized, IPv6 quoting/escaping, and cross-proxy trust. A dedicated gateway/module compliant with the RFC can be used in heterogeneous infrastructures.

## 8. Easily Confused Nginx Variables

Nginx provides variables to inspect the direct connection, incoming headers, and post-Real-IP values.

| Variable | Meaning | Data source |
| --- | --- | --- |
| `$remote_addr` | Client address Nginx currently uses for the request | Defaults to TCP peer; can be updated by the Real IP module |
| `$realip_remote_addr` | Original peer address **before Real IP replacement** | Populated when the Real IP module performs replacement |
| `$http_x_forwarded_for` | Content of the received `X-Forwarded-For` header | Raw header; may come from client or proxy |
| `$http_x_real_ip` | Content of the received `X-Real-IP` header | Raw header; not trusted by default |
| `$http_x_forwarded_proto` | Content of the received `X-Forwarded-Proto` header | Raw header; can be forged |
| `$http_forwarded` | Content of the received `Forwarded` header | Raw RFC 7239 header, unverified |
| `$proxy_add_x_forwarded_for` | Received `X-Forwarded-For`, with `$remote_addr` appended; or just `$remote_addr` if absent | Variable built by proxy module from current header and Nginx's active address |
| `$scheme` | Scheme of the client → **Nginx** connection | Typically `http` or `https` at Nginx |
| `$host` | Hostname Nginx determined for the request | From request/Host or server name per Nginx rules |

### What happens with `$proxy_add_x_forwarded_for`?

If a request entering Nginx carries:

```http
X-Forwarded-For: 198.51.100.24, 203.0.113.9
```

and `$remote_addr = 10.0.0.10`, the variable `$proxy_add_x_forwarded_for` evaluates to:

```text
198.51.100.24, 203.0.113.9, 10.0.0.10
```

This is a **string-concatenation** operation, not “parsing and verifying the original IP.”

If Real IP has already changed `$remote_addr` to `198.51.100.24`, the variable can become:

```text
198.51.100.24, 203.0.113.9, 198.51.100.24
```

The client address repeats because the variable appends **the current `$remote_addr`**, not necessarily the initial TCP peer IP. That is why you must understand your Real IP configuration before using `$proxy_add_x_forwarded_for` as an audit trail.

**Remember two distinctions:** `$http_x_forwarded_for` is incoming HTTP data, whereas `$remote_addr` is the address **Nginx currently recognizes**. Both may differ from the original peer IP when deployed behind multiple proxies.

## 9. Real IP Module: Conditionally Turning Headers into the Effective Client IP

The `ngx_http_realip_module` allows Nginx to replace the client address with a value from a header **only when the direct peer belongs to a trusted source**.

Core directives:

| Directive | Meaning |
| --- | --- |
| `set_real_ip_from` | Lists IPs/CIDRs of proxies Nginx trusts to provide the client address |
| `real_ip_header` | Selects the header containing the address to extract, e.g. `X-Forwarded-For` |
| `real_ip_recursive` | Controls how the address list is traversed when multiple trusted hops exist |

Example where Nginx accepts traffic **only from a load balancer at `10.0.0.10`**, and the load balancer always **overwrites** `X-Forwarded-For` with the client IP it directly verified:

```nginx
# Placed in http, server, or location per documentation.
set_real_ip_from 10.0.0.10;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

Suppose a real request arrives from IP `198.51.100.24` via the LB:

- Nginx accepts TCP from `10.0.0.10`.
- Nginx sees `X-Forwarded-For: 198.51.100.24` created by the LB.
- Because the peer IP matches `set_real_ip_from`, Real IP updates `$remote_addr` to `198.51.100.24`.
- `$realip_remote_addr` distinguishes the initial peer address, here `10.0.0.10`.
- The backend receives `X-Real-IP` and `X-Forwarded-For` populated by Nginx with the effective address.

**Mandatory condition** for this example: Nginx's port must not be open to any network source other than the permitted LB, and the LB must strip/overwrite client-injected values. If outsiders can reach Nginx directly from an address within the trusted range, or if the LB accepts unchecked forged headers, the design no longer guarantees its intent.

The Real IP module may need to be enabled in your running Nginx build. You can inspect build options using:

```bash
nginx -V
```

and check for `ngx_http_realip_module` support, such as the `--with-http_realip_module` build flag where applicable.

### Why avoid `set_real_ip_from 0.0.0.0/0`?

The following configuration is **high risk** if Nginx can receive Internet requests:

```nginx
# Do not use as a public production configuration!
set_real_ip_from 0.0.0.0/0;
real_ip_header X-Forwarded-For;
```

It tells Nginx to trust **every IP** as a proxy authorized to supply the client address. Direct clients can send forged `X-Forwarded-For` headers to alter `$remote_addr`, compromising logs, rate limiting, IP allowlists, and IP-dependent authorization.

Declare **only the exact IPs/CIDRs of proxies you operate or have an explicit trust relationship with**, and enforce network controls so Nginx's ingress cannot be bypassed.

## 10. `real_ip_recursive on` vs. `off` in a Multi-Proxy Chain

Suppose:

```text
Client: 198.51.100.24
   -> Trusted CDN: 203.0.113.9
   -> Trusted LB: 10.0.0.10
   -> Nginx
```

Nginx receives from peer `10.0.0.10` with header:

```http
X-Forwarded-For: 198.51.100.24, 203.0.113.9
```

Trust both proxies:

```nginx
set_real_ip_from 10.0.0.10;
set_real_ip_from 203.0.113.9;

real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

With `real_ip_recursive on`, if the initial peer belongs to the trusted group, Nginx walks backward from the end of the list, skipping addresses **listed as trusted proxies**, and selects the **nearest untrusted** address as the effective client. In this example, the result is `198.51.100.24`.

With `real_ip_recursive off` (the directive's default), Nginx replaces the trusted peer address with **the last address** in the header, so here `$remote_addr` becomes `203.0.113.9` (the CDN IP), not the client IP.

| Scenario | `real_ip_recursive off` | `real_ip_recursive on` |
| --- | --- | --- |
| One trusted LB, header has only client IP | Usually yields client IP | Usually yields client IP |
| Trusted CDN + LB, header contains client IP and CDN | May pick the CDN IP at the end of the list | Can pick the nearest untrusted client IP |
| Direct peer is **not** in `set_real_ip_from` | Header is not used to replace address | Header is not used to replace address |
| Trusted proxy builds header incorrectly/unsanitized | Risk of error | Still at risk of error; recursion does not replace ingress sanitization |

**You cannot automatically infer that every public IP is “untrusted” and every private IP is “trusted”.** Trust here is an operator-controlled list, not an inherent security property of an IP address.

## 11. Creating Safe Headers at Nginx: Overwrite or Append?

There are two common patterns; **choose based on your trust boundary**.

### Pattern A — Nginx is the direct public edge, recreating metadata

If browsers connect directly to Nginx and Nginx determines IPs from the TCP peer, you can **overwrite** headers on the upstream hop:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Prevent the backend from receiving raw client-injected Forwarded.
        proxy_set_header Forwarded "";
    }
}
```

With this setup, if a client sends:

```http
X-Forwarded-For: 192.0.2.99
X-Forwarded-Proto: https
Forwarded: for=192.0.2.99;proto=https
```

Nginx still builds `X-Forwarded-For` from `$remote_addr` and `X-Forwarded-Proto` from `$scheme`. The `Forwarded` header received from the client is omitted from the backend request thanks to `proxy_set_header` having an empty value. If you also need to drop raw `X-Forwarded-Host`/`X-Forwarded-Port` headers, explicitly overwrite or clear them per your backend contract.

**Note:** this pattern is for **direct client → Nginx**. If Nginx sits behind an LB without Real IP enabled, `$remote_addr` is the LB's IP; to retain the verified client IP, incorporate LB trust into your design as in Section 9.

### Pattern B — Appending to preserve hop history

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;

    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

The `$proxy_add_x_forwarded_for` pattern is common when Nginx is **one proxy in a multi-proxy chain**. It keeps the IP list the request arrived with and appends the address Nginx recognizes. However, it **does not strip existing untrusted values**, and can duplicate addresses after Real IP.

Use this chain for security decisions only if **the entire trust-boundary parsing algorithm** is well-defined and the backend handles it properly. When the application needs only **one trusted client IP**, prefer sending a single field normalized by Nginx via a clear contract—such as `X-Real-IP` or `X-Forwarded-For` overwritten with `$remote_addr`—and configure the backend to trust those fields only from Nginx.

### Which pattern fits?

| Requirement | Recommended approach |
| --- | --- |
| Only need to pass the verified client IP to the app | Overwrite with `$remote_addr` after establishing trust |
| Want to retain the full hop list for investigations | Retain list from trusted proxies, with preservation policy and tagging for unverified data |
| Nginx is public edge, client sends forged XFF | Do not keep forged headers in data the backend trusts |
| Nginx sits behind a CDN/LB that already overwrote XFF | Configure Real IP properly, then format output per backend contract |
| Application depends on both `Forwarded` and `X-Forwarded-*` | Normalize at a single layer to avoid two conflicting metadata sets |

## 12. HTTPS Terminated at the LB: Consistent IP and Scheme Design

Suppose:

```text
Client -- HTTPS --> Trusted LB (10.0.0.10)
                       |
                       | HTTP
                       | X-Forwarded-For: 198.51.100.24
                       | X-Forwarded-Proto: https
                       v
                     Nginx -- HTTP --> Application
```

The LB is responsible for:

1. Accepting only valid connections from clients or trusted preceding layers.
2. **Overwriting** `X-Forwarded-For` with the verified IP source.
3. **Overwriting** `X-Forwarded-Proto` with the scheme it observed, using valid values such as `http`/`https`.
4. Not forwarding client-claimed `Forwarded` or `X-Real-IP` headers as trusted sources.
5. Ensuring Nginx can only receive requests from the LB via appropriate network policy.

On Nginx:

```nginx
# Placed in http context, trusting only the LB.
set_real_ip_from 10.0.0.10;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;

        # Post-realip: this is the effective client IP.
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Overwritten by the trusted LB, not client-sent.
        proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;

        # Avoid sending two potentially conflicting metadata sources.
        proxy_set_header Forwarded "";
    }
}
```

At the backend, `req.socket.remoteAddress` (or equivalent) is still Nginx's IP, while `X-Real-IP`/`X-Forwarded-For` carry the effective client IP per the trust configuration. The backend sees `X-Forwarded-Proto: https` even though the Nginx → backend TCP connection is HTTP.

**The most important part of this pattern is the infrastructure condition, not just a single `proxy_set_header` line.** If there is a direct access path to Nginx's port from the Internet, a client can send `X-Forwarded-Proto: https` itself and the backend will receive a forged value. Enforce network ACLs/security groups/firewalls, separate ingress listeners, or classify trusted peers if you must serve both direct and LB-routed traffic.

For applications issuing Secure cookies, canonical HTTPS redirects, or OAuth callbacks, additionally test scheme and host handling at the backend. Do not see Nginx return HTTP `200` and conclude the forwarding configuration is correct.

## 13. `Forwarded` and `X-Forwarded-*`: Should Both Be Sent?

A system might require both because different backends/frameworks support different formats. However, having Nginx forward **both raw header sets verbatim** from the client can cause discrepancies:

```http
X-Forwarded-For: 198.51.100.24
X-Forwarded-Proto: https
Forwarded: for=192.0.2.99;proto=http
```

Framework A prioritizes `Forwarded` and sees IP `192.0.2.99` and scheme `http`; Framework B prioritizes `X-Forwarded-*` and sees IP `198.51.100.24` and scheme `https`. The same request could trigger different redirects, block different IPs, or log contradictory entries.

**Design principle:** establish **a single source of truth at ingress**. If both header formats are needed, generate them from the same verified metadata set using a component that understands and constructs valid syntax for both.

In an **IPv4-only lab**, a simple `Forwarded` syntax example could be:

```nginx
# Illustrates RFC 7239 formatting when $remote_addr is a trusted IPv4 address:
proxy_set_header Forwarded "for=$remote_addr;proto=$scheme";
```

**Do not copy this snippet as a complete multi-protocol `Forwarded` generator**: IPv6 addresses require quoted strings and square brackets per RFC; multiple proxies require handling element lists, escaping, host, actual scheme from TLS offload, and header size limits. Simple variable string concatenation does not guarantee syntax and provenance in all cases.

If backends have no clear need for both, standardize on one internal format and drop the other header. Favoring simplicity reduces the chance of conflicting IP/scheme sources.

## 14. Lab Practice: Observing Which Headers the Backend Receives

Assume the lab machine has Nginx at `127.0.0.1:8080` and Node.js; echo backend runs at `127.0.0.1:3000`. Run echo only in a test environment because the endpoint reflects address/header info; **never leave it publicly exposed in production**.

### Step 1 — Create the echo backend

Create `echo-headers.js` in your own lab directory:

```javascript
const http = require("node:http");

http.createServer((req, res) => {
  const result = {
    directPeer: req.socket.remoteAddress,
    url: req.url,
    host: req.headers.host ?? null,
    forwardedFor: req.headers["x-forwarded-for"] ?? null,
    realIp: req.headers["x-real-ip"] ?? null,
    forwardedProto: req.headers["x-forwarded-proto"] ?? null,
    forwarded: req.headers.forwarded ?? null
  };

  res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(result, null, 2));
}).listen(3000, "127.0.0.1", () => {
  console.log("Echo backend listening on 127.0.0.1:3000");
});
```

```bash
node echo-headers.js
```

The backend returns the TCP peer along with the headers **Nginx actually forwarded**. Do not rely on `req.socket.remoteAddress` to identify the original client IP when a reverse proxy sits in front.

### Step 2 — Configure Nginx to generate normalized headers

In a `server` file included in the `http` context:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    location /inspect {
        proxy_pass http://127.0.0.1:3000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Forwarded "";
    }
}
```

`location /inspect` and the backend path are strictly for the lab. In real deployments, restrict inspection endpoints to administrators and avoid returning sensitive metadata to clients.

Validate the configuration:

```bash
sudo nginx -t
sudo nginx -T
```

If valid, reload per your environment (e.g. Linux using systemd):

```bash
sudo systemctl reload nginx
```

### Step 3 — Test spoofing headers from the client

```bash
curl -sS -H 'Host: app.example.test' \
  -H 'X-Forwarded-For: 192.0.2.99' \
  -H 'X-Real-IP: 192.0.2.99' \
  -H 'X-Forwarded-Proto: https' \
  -H 'Forwarded: for=192.0.2.99;proto=https' \
  http://127.0.0.1:8080/inspect
```

Because the request arrives at Nginx over **HTTP on loopback**, and the lab config trusts no client headers, the backend typically receives output equivalent to:

```json
{
  "directPeer": "127.0.0.1",
  "url": "/inspect",
  "host": "app.example.test",
  "forwardedFor": "127.0.0.1",
  "realIp": "127.0.0.1",
  "forwardedProto": "http",
  "forwarded": null
}
```

Point to observe: the `192.0.2.99` and `https` spoofed by the client **are not treated by Nginx as the source of truth on output**.

### Step 4 — Compare appending behavior

Temporarily replace in `location`:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

Validate and reload, then resend the spoofed request above. The backend may receive:

```text
X-Forwarded-For: 192.0.2.99, 127.0.0.1
```

This **does not mean Nginx trusts the forged address**; it merely **keeps the inbound string and appends the address Nginx recognizes**. However, if the backend selects the first element as the client IP, it can be tricked. Revert to the overwrite approach from Step 2 after the experiment.

## 15. Logging: Seeing Both Effective IP and Initial Hop

To diagnose Real IP issues, log transparently **effective address**, **initial peer**, and **inbound headers**.

```nginx
# Placed in http context:
log_format client_trace
    'effective_ip=$remote_addr peer_ip=$realip_remote_addr '
    'xff="$http_x_forwarded_for" xreal="$http_x_real_ip" '
    'xfp="$http_x_forwarded_proto" forwarded="$http_forwarded" '
    'scheme=$scheme host=$host '
    '"$request" status=$status upstream=$upstream_addr';
```

In `server`:

```nginx
access_log /var/log/nginx/client-trace.log client_trace;
```

Example log when Real IP is working:

```text
effective_ip=198.51.100.24 peer_ip=10.0.0.10 xff="198.51.100.24" xreal="-" xfp="https" forwarded="-" scheme=http host=app.example.test "GET /api/users HTTP/1.1" status=200 upstream=127.0.0.1:3000
```

Interpretation:

- `effective_ip`: the IP Nginx considers the client, usable for `limit_req_zone $binary_remote_addr`.
- `peer_ip`: the original IP of the connection to Nginx before Real IP replacement, e.g. the LB.
- `xff`: string from the incoming header, **not verified on its own**.
- `xfp=https` yet `scheme=http`: a common signal when HTTPS terminates at an upstream LB.
- `upstream`: the backend address that received the request, not the client.

**Be cautious of sensitive data and log volume:** raw headers can contain malicious input, oversized values, or internal network details. Debug logs should have bounded retention, access controls, masking policies, and should not be left enabled by default for all production traffic.

When the Real IP module has not replaced the address, `$realip_remote_addr` may be empty or not carry the post-replacement peer meaning shown in the example; do not treat a missing value in a single log line as an error.

## 16. Who Should Backend Applications Trust Headers From?

Even when Nginx generates accurate headers, the backend must still restrict **which paths are allowed to connect directly**.

If the backend accepts requests from both Nginx and the Internet, a client can call the backend directly and send:

```http
X-Real-IP: 127.0.0.1
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
```

If backend middleware always trusts those headers, anyone can spoof IP/scheme information. Therefore:

- Block direct Internet access to backend ports using firewalls, security groups, network policies, or network namespaces.
- Configure the framework's **trusted proxies/trust proxy** setting to the **exact Nginx IP/subnet** or controlled proxy chain; do not arbitrarily enable “trust all”.
- Define clear header precedence so different frameworks do not read conflicting values.
- For sensitive access control, rely on real authentication/authorization rather than IP headers as sole proof.
- For OAuth redirects, password reset links, Secure cookies, and canonical URLs, verify how the framework builds scheme/host from trusted headers.

An easy rule to remember: **headers can carry context, but only topology and trust boundaries give that context security meaning**.

## 17. Common Configuration Errors and Symptoms

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Nginx logs show only the load balancer IP | Real IP not configured, peer not in `set_real_ip_from` | `$remote_addr`, `$realip_remote_addr`, LB IP ranges |
| Backend receives Nginx's IP in `X-Real-IP` | Nginx generated header before effective client IP was resolved or Real IP misconfigured | Header from LB, `set_real_ip_from`, config placement |
| Backend trusts forged leftmost IP in XFF | Client injected header, proxy only appended, framework picked first element | Controlled spoof test, trust proxy config |
| After enabling Real IP, XFF has duplicate client IP | `$proxy_add_x_forwarded_for` appended `$remote_addr` already replaced by Real IP | Compare `$http_x_forwarded_for`, `$remote_addr`, and original peer |
| `real_ip_recursive off` returns CDN IP | Last address in XFF is CDN, not client IP | Enable recursive properly, declare all trusted proxies |
| Client IP changes based on forged header | `set_real_ip_from` too broad or ingress bypassed | Review trusted ranges, firewall, actual traffic path |
| Backend generates `http://...` URLs despite client using HTTPS | TLS offloaded at LB but Nginx sends `$scheme=http` | Check trusted `X-Forwarded-Proto` and middleware |
| HTTP ↔ HTTPS redirect loop | CDN/LB/backend disagree on scheme | `curl -I` per hop, trusted headers, redirect rules |
| `Forwarded` and XFF conflict | Multiple proxies generate/forward inconsistent data | Pick single source of truth, normalize at ingress |
| IPv6 in `Forwarded` misparsed | Parser splits on `:` or fails to handle quoted-string | Follow RFC 7239, test quoted IPv6 |
| Rate limit groups everyone under one IP | `$binary_remote_addr` is still LB IP | Check Real IP before computing limit key |
| Users spoof IP to evade rate limit | Trusting XFF directly from Internet or overly broad trusted proxies | Close bypass path, overwrite headers at edge |

### Do not conflate three distinct bugs

1. **Wrong logged IP**: Nginx has not extracted the client IP correctly.
2. **Wrong backend IP**: Nginx extracted the IP but emitted the wrong header, or the backend reads the wrong header.
3. **Wrong scheme/redirect**: Nginx resolved the IP but does not know the original HTTPS scheme because TLS termination happened at another proxy.

Each category requires checking a different boundary; tweaking `real_ip_header` will not solve every error.

## 18. Advanced Cases

### Multi-layer CDNs or dynamic IPs

CDNs may change their serving IP ranges over time. Include in `set_real_ip_from` only ranges published by the provider and update them via a controlled process. Never widen it to the entire Internet merely to avoid maintaining the list.

If the chain is CDN → WAF → LB → Nginx, know whether each hop **appends or overwrites** metadata and which hops are authenticated. When one hop lacks integrity guarantees, you cannot assume elements preceding it are trustworthy.

### PROXY protocol is not `X-Forwarded-For`

Some load balancers pass client addresses via the **PROXY protocol** at the start of the TCP connection rather than via HTTP headers. If used, the Nginx listener must declare `listen ... proxy_protocol`, and Real IP can accept `real_ip_header proxy_protocol` per the module.

```nginx
# Example for use only when the LB actually sends PROXY protocol:
server {
    listen 8080 proxy_protocol;
    # ...
}
```

If a normal HTTP client connects directly to a listener requiring PROXY protocol, connection parsing will fail. Isolate this listener from untrusted sources; do not confuse PROXY protocol with RFC 7239's `Forwarded` header.

### WebSocket, gRPC, caching, and IP limits

WebSocket handshakes and gRPC requests still traverse proxy layers, so resolving IP and scheme remains important for authentication, logging, and limit policies. However, forwarding headers **do not replace** `Upgrade`/`Connection` configs for traditional WebSockets or `grpc_pass` for gRPC.

When using `limit_req_zone $binary_remote_addr` or `limit_conn_zone $binary_remote_addr`, the effective address updated by the Real IP module determines the rate-limit key. If Real IP is misconfigured, limits can lump all clients behind an LB into one bucket or be bypassed via spoofed IPs.

When `proxy_cache` is enabled, do not use IP forwarding as a substitute for authentication. If responses contain private user data, ensure proper cache keys and cache/bypass rules so user A's content is never served to user B.

## 19. Self-Check Exercises

**Exercise 1 — Distinguishing concepts.** How do `X-Forwarded-For` and `X-Real-IP` differ?

*Suggested answer:* XFF is typically a list of multiple addresses across proxies; `X-Real-IP` usually holds a single proxy-selected address. Both are HTTP data and should only be trusted when the sending source is controlled.

**Exercise 2 — HTTPS before Nginx.** A client connects to an LB over HTTPS, and the LB calls Nginx over HTTP. Nginx sets `proxy_set_header X-Forwarded-Proto $scheme;`. What value does the backend receive?

*Suggested answer:* Typically `http`, reflecting the hop arriving at Nginx, not the initial HTTPS. To preserve the original scheme, the trusted LB must generate a verified header and Nginx must accept it only over trusted ingress.

**Exercise 3 — Spoofing XFF.** Real client `198.51.100.24` sends `X-Forwarded-For: 192.0.2.99`. The proxy appends the real IP to the list. The backend takes the first IP. Is this safe?

*Suggested answer:* No. The first IP may be client-injected. Overwrite at the edge or parse the chain using a list of trusted proxies.

**Exercise 4 — Multi-hop Real IP.** Nginx receives from LB `10.0.0.10` with XFF `198.51.100.24, 203.0.113.9`. Both the LB and CDN `203.0.113.9` are trusted. Which IP does `real_ip_recursive on` select?

*Suggested answer:* `198.51.100.24`, the nearest untrusted address when walking from right to left.

**Exercise 5 — Real IP off.** With the same input, if `real_ip_recursive off`, which IP is typically received?

*Suggested answer:* `203.0.113.9`, the last address in XFF, which is the CDN.

**Exercise 6 — Nginx variables.** After Real IP, `$remote_addr` is `198.51.100.24`, while the incoming XFF is `198.51.100.24, 203.0.113.9`. What can `$proxy_add_x_forwarded_for` become?

*Suggested answer:* `198.51.100.24, 203.0.113.9, 198.51.100.24`. The variable appends the current `$remote_addr` value and does not automatically deduplicate or normalize the trusted chain.

**Exercise 7 — RFC 7239.** Write a syntactically valid `Forwarded` header carrying IPv6 address `2001:db8:cafe::17` and scheme HTTPS.

*Suggested answer:* `Forwarded: for="[2001:db8:cafe::17]";proto=https`.

**Exercise 8 — Real IP module.** Does `real_ip_header Forwarded;` automatically understand `Forwarded: for=198.51.100.24;proto=https`?

*Suggested answer:* Do not assume so. The Real IP module does not automatically parse RFC 7239 parameter syntax; use a header format supported by the module or a controlled RFC-handling component.

**Exercise 9 — Rate limiting.** All Internet requests pass through an LB, and Nginx uses `limit_req_zone $binary_remote_addr`. Logs always show `$remote_addr` as the LB IP. What is the problem?

*Suggested answer:* All clients may be grouped into the same rate-limiting key. Configure Real IP safely or design a different key with a trusted source.

**Exercise 10 — Bypass path.** The backend trusts forwarded headers only from Nginx, yet the backend port remains open publicly. Is there a risk?

*Suggested answer:* Yes. Clients can call the backend directly and send forged headers. Block non-proxied access paths and configure trusted proxies in the framework.

## 20. Pre-Production Checklist

1. **Draw the actual hop diagram:** client, CDN, WAF, LB, Nginx, backend; record peer IP/CIDR at each hop.
2. **Identify where TLS terminates:** know accurately whether Nginx's `$scheme` reflects client HTTPS.
3. **Select sources of truth:** client IP from TCP peer/metadata of trusted proxies; scheme from the TLS endpoint or verified source.
4. **Strip/overwrite headers from public sources:** do not allow client-claimed XFF, X-Real-IP, XFP, or Forwarded into security logic.
5. **Restrict `set_real_ip_from`:** only trusted proxy IPs/CIDRs, never trust the whole Internet.
6. **Choose `real_ip_recursive` matching the chain:** across multiple trusted hops, verify which result is extracted.
7. **Normalize headers sent to the backend:** explicitly set `X-Real-IP`/`X-Forwarded-For`; generate `Forwarded` only with an RFC-compliant generator/parser.
8. **Block direct backend access:** the application trusts forwarded headers only from identified proxies.
9. **Run controlled spoof tests:** send forged headers to ingress and inspect the IP/scheme received by the backend.
10. **Verify rate limiting, access control, redirects, and cookies:** these mechanisms are directly affected by the effective IP/scheme.
11. **Inspect logs on both sides:** compare peer IP, effective IP, raw headers, and application behavior.
12. **Periodically review trusted IP ranges:** when changing CDNs/LBs or modifying topology, update configs and re-test.

## 21. Conclusion

`X-Forwarded-For` stores an address chain, `X-Real-IP` usually stores one representative address, `X-Forwarded-Proto` stores the scheme observed by a proxy, and `Forwarded` provides an RFC 7239 standard representation for multiple attributes and hops.

The hardest part lies not in header names, but in **trust authority**. A header is only fit for critical decisions when the component generating it is authenticated or controlled by topology, networking, and configuration. With Nginx, distinguish `$remote_addr` from raw headers, understand `$proxy_add_x_forwarded_for` behavior, and configure Real IP for the right peers. When HTTPS terminates before Nginx, use only the scheme verified by a trusted proxy. When `Forwarded` is needed, properly handle IPv6 syntax, multiple elements, and escaping.

The best verification is comparing **TCP peer address**, **headers received by Nginx**, **effective address at Nginx**, and **headers received by the backend**. In doing so, original IP bugs, HTTP/HTTPS redirect loops, rate-limiting errors, and spoofing can be caught prior to broad rollout.

### Official references

- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): `set_real_ip_from`, `real_ip_header`, `real_ip_recursive`, and `$realip_remote_addr`.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_set_header` and `$proxy_add_x_forwarded_for`.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format` and `access_log`.
- [IETF RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): syntax for `Forwarded`, `for`, `by`, `host`, `proto`, proxy chains, and security.
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): key-based rate limiting related to `$binary_remote_addr`.
