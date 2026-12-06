# Forwarded and X-Forwarded-* fields: origin, protocol, and caller address

A client calls `https://api.example/v1/orders/42`. The request traverses a CDN, reverse proxy, and API gateway before reaching the order-processing service. The service sees the incoming TCP connection arriving from the gateway, not the client's IP address; the internal connection may also use HTTP while the external user used HTTPS. How does the service know the **previous caller's address**, the **public scheme**, and the **host the client requested** for logging, routing, URL generation, or policy enforcement?

HTTP provides the standard **`Forwarded`** field (RFC 7239), and the ecosystem also uses conventional fields **`X-Forwarded-For`**, **`X-Forwarded-Proto`**, **`X-Forwarded-Host`**, plus several variants. They describe what proxies know about the request on prior hops. However, **these are not authentication proof**. Any client can send identical lines; if a server trusts them unconditionally, attackers can spoof caller addresses, forge redirects to other hosts, bypass rate limits, or affect authorization.

This lesson belongs to the **HTTP Intermediaries** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module focuses on understanding the request–response journey across URL, method, status code, headers, body, protocol versions, and connections, and practicing caching, redirects, content negotiation, and transport errors. The material below focuses on **forwarding-field semantics, preserving public information, and defining trust boundaries**.

After this lesson, you will be able to:

- Explain why a backend's `remote address` is usually a proxy, **not equivalent to the end user's IP**.
- Distinguish standard `Forwarded` parameters `for`, `by`, `host`, `proto` from common `X-Forwarded-*` fields.
- Read multi-proxy chains and understand when right-to-left traversal helps and when the **original client cannot be determined**.
- Distinguish `proto=https` (scheme before a proxy) from **HTTP/1.1, HTTP/2, HTTP/3** and from TLS on the backend connection.
- Handle IPv4, IPv6, ports, `unknown`, obfuscated identifiers, commas, and quoted values.
- Design a **trusted proxy boundary**: verify the direct peer, filter client-declared data, and trust only metadata emitted by authorized gateways.
- Analyze impacts on `Host`/`:authority`, `Location`, `Secure` cookies, HSTS, CORS, caching, rate limiting, and tracing.
- Identify header bugs and spoofing in multi-tier systems; simulate processing principles in Java 11 **without sending network requests**.

## 1. Why does the backend not automatically know the client's address and URL?

Suppose a request crosses three intermediaries:

~~~mermaid
flowchart LR
    C["Client<br/>198.51.100.77"] -->|"HTTPS"| E["CDN edge<br/>192.0.2.10"]
    E -->|"HTTPS"| G["Gateway<br/>203.0.113.20"]
    G -->|"HTTP/1.1"| O["Orders backend"]
~~~

Addresses in the diagram belong to **documentation ranges**, not real hosts.

When the backend receives an HTTP request over the connection from the gateway, what it can directly observe includes:

- **Socket peer:** the gateway address to which the backend actually connects/accepts connections, e.g., `203.0.113.20`.
- **HTTP request target:** the URI/path and fields constructed by the gateway for the backend hop.
- **Current connection scheme:** if upstream uses cleartext HTTP, the backend's connection has no TLS even though the client used HTTPS externally.
- **Gateway-declared data:** fields like `Forwarded` or `X-Forwarded-*`, if present.

No transport rule automatically carries the client's address from connection C→E across two new connections E→G and G→O. **Each hop has its own peer.** To preserve information about prior hops, a proxy must emit additional metadata with explicit semantics.

### 1.1. Four concepts to keep separate

| Information | Answers the question | Evidence you can rely on |
|---|---|---|
| **Remote peer** | Who is connected directly to this server? | Socket/transport, plus peer authentication if present |
| **Previous-hop node** | From which node did the proxy receive the request on the prior hop? | Direct observation by a trusted proxy |
| **Public origin** | Through which scheme/authority did the user agent request the resource? | Target URI, TLS/HTTP context at the trusted edge |
| **Authenticated principal** | Who is the verified caller and what permissions do they hold? | Session, token, mTLS identity, or permitted auth mechanism |

**A client IP is not an authenticated principal.** An IP may represent a NAT, a forward proxy, or many users; one user may also change IPs. `Forwarded: for=...` never replaces `Authorization` or resource authorization.

### 1.2. Forwarded metadata is a statement made by an intermediary

~~~text
Actual observation at edge:
  Remote peer = 198.51.100.77
  Public request = https://api.example/v1/orders/42

Metadata the edge may generate for upstream:
  Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

The backend may use that metadata **only when it trusts the proxy that sent it**. If the backend receives that exact string from an unchecked Internet client socket, it has no basis to trust the truth of those values.

## 2. `Forwarded` per RFC 7239: one field, multiple parameters

RFC 7239 defines a standard HTTP field carrying information about prior intermediaries and requests:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

A `Forwarded` *element* contains semicolon-separated parameters. Multiple elements representing steps along a forwarding chain are separated by commas.

| Parameter | Meaning in proxy context | Example |
|---|---|---|
| `for` | Node that sent the request **to the proxy** ahead of it | `for=198.51.100.77` |
| `by` | Proxy node/interface **receiving the request** at that hop | `by=192.0.2.10` |
| `host` | Host/authority of the request before proxy forwarding | `host=api.example` |
| `proto` | Scheme/protocol used to make the request **to the proxy** at that hop | `proto=https` |

Although RFC 7239 uses the word "protocol" for `proto`, for HTTP its practical meaning is the **URI scheme** such as `http` or `https`. `proto=https` **does not mean "the backend receives HTTP/2"**, nor does it assert all internal connections use TLS.

### 2.1. `for`: the node calling into a proxy

~~~http
Forwarded: for=198.51.100.77
~~~

If a trusted edge directly observes peer `198.51.100.77` and emits this field, the value helps downstream learn **the peer address ahead of the edge**. However, if the peer in front of the edge is a forward proxy/NAT, it is **not necessarily the user's device address**.

The RFC allows non-IP-literal forms:

~~~http
Forwarded: for=unknown
Forwarded: for=_hidden-client
~~~

`unknown` states the node address is unknown or undisclosed. Names beginning with `_` represent an **obfuscated identifier**. Do not parse either into an IPv4 address or infer a human identity from them.

### 2.2. `by`: the node receiving the request at an intermediary

~~~http
Forwarded: for=198.51.100.77;by=192.0.2.10
~~~

`by` can identify the intermediary interface/node that **received the request**. It helps diagnose topology, yet is also **self-declared information**; reading a `by` value alone cannot prove a proxy truly participated.

### 2.3. `host`: authority before the proxy created a new request

~~~http
Forwarded: for=198.51.100.77;host=api.example
~~~

`host` in `Forwarded` helps backends learn the **public authority** the client used, especially when a gateway sends `Host: orders.internal` upstream. It differs from `Host`/`:authority` of the **current HTTP request**.

When a port is present, the value must follow field grammar:

~~~http
Forwarded: host="api.example:8443";proto=https
~~~

With URI schemes, host and port must be handled consistently; never assume `api.example` and `api.example:8443` are the same origin.

### 2.4. `proto`: scheme before the proxy, not HTTP version

~~~http
Forwarded: for=198.51.100.77;proto=https
~~~

This can hold in an architecture like:

~~~text
Browser --HTTPS/HTTP/3--> Edge --HTTP/2/TLS--> Gateway
         Edge sets proto=https
~~~

You cannot tell whether the client used H1, H2, or H3 from `proto=https`. Scheme specifies the URI/exchange protocol type at the request level, whereas **ALPN and HTTP protocol version** are connection-level details to observe separately.

### 2.5. Not every element needs all four parameters

An element may include only `for` or whichever parameters the proxy knows and is permitted to expose:

~~~http
Forwarded: for=198.51.100.77
~~~

Omitting `proto` means **no assertion about proto in that element**, not certainty that it is `http`. Omitting `host` means you cannot deduce the public host from this field alone. **Missing information must lead to controlled fallback choices**, never "guessing to fill in the blanks."

## 3. Forwarded syntax: lists, semicolons, and quoted-strings

In the standard `Forwarded` field, delimiters operate at multiple levels:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example, for=192.0.2.10;by=203.0.113.20
~~~

Conceptually parsed as:

~~~text
Element 1:
  for   = 198.51.100.77
  proto = https
  host  = api.example

Element 2:
  for   = 192.0.2.10
  by    = 203.0.113.20
~~~

In the example, **commas** separate elements; **semicolons** separate parameters within an element. However, do not naively run `split(",")` then `split(";")` on raw fields and treat it as an RFC parser: delimiters can appear **inside quoted-strings**, and quoted-strings also support escapes.

### 3.1. IPv6 and ports commonly require quotation marks

An IPv6 address with a port:

~~~http
Forwarded: for="[2001:db8:cafe::17]:4711";proto=https;host="api.example:8443"
~~~

The `[ ]` brackets delimit the IPv6 literal, while `4711` is the node port. The `"..."` quotes matter because strings containing `:` and `[ ]` are not plain tokens under field grammar.

**Do not use `split(":")` to extract host/port**: IPv6 contains multiple colons. And never parse `for=unknown` or `for=_hidden` as IP addresses.

### 3.2. Parameter names and value types

The RFC specifies syntax and matching rules for parameter names. **Parameter names like `for`/`proto` are case-insensitive** per registration semantics; do not assume everything after `=` is also case-insensitive:

- DNS hostnames and URI schemes have their own comparison rules.
- Obfuscated identifiers carry specific semantics, not free text to casually lowercase.
- If quoted-strings/escapes appear, the parser must process them per grammar before validation.

In production, prefer an RFC-compatible library/parser, bound sizes, and **reject malformed values** rather than choosing an unverified lenient parse.

### 3.3. Repeated field lines

In HTTP/1.1, multiple field lines with the same name may arrive when list syntax is allowed:

~~~http
Forwarded: for=198.51.100.77;proto=https
Forwarded: for=192.0.2.10
~~~

An intermediary/recipient must handle the list semantics of the field, preserving element order per rules. **Never assume only the first or last line is right.**

In HTTP/2/3, field names must be transmitted in lowercase. A logical display like:

~~~text
forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

is a readable depiction of the field block, not raw H2/H3 wire bytes.

### 3.4. Syntactic validity does not create proof

Even a 100% syntactically valid header:

~~~http
Forwarded: for=127.0.0.1;proto=https;host=admin.example
~~~

can still be **attacker-supplied data**. A parser only answers "is the string grammatically valid?", not "who observed it?" or "was the sender authorized to declare it?".

## 4. Common X-Forwarded-* fields and their limitations

Before standard `Forwarded`, many proxies adopted ad-hoc fields. The **`X-Forwarded-*`** conventions remain widespread in infrastructure, yet lack a single universal grammar guaranteeing identical parsing across implementations.

~~~http
X-Forwarded-For: 198.51.100.77
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

| Field name | Common deployed meaning | Caveats |
|---|---|---|
| `X-Forwarded-For` | List of prior-hop nodes/IPs | String syntax, whitespace, IPv6, ports, and ordering vary by proxy; needs trust model |
| `X-Forwarded-Proto` | External scheme, usually `http` or `https` | Not HTTP version; does not prove TLS |
| `X-Forwarded-Host` | Original authority/host requested by client | Spoofable by clients; may include port |
| `X-Forwarded-Port` | Public port by implementation convention | No uniform ecosystem-wide format or meaning |
| `X-Real-IP` | Usually a single proxy-declared client address | Non-standard; inherently no more trustworthy than `X-Forwarded-For` |
| `X-Forwarded-Ssl` / similar | Legacy TLS indicator in some systems | Not equivalent to `X-Forwarded-Proto`; do not generalize |

**RFC 6648** advises against minting new `X-` prefixes because they hinder standardization and interoperability. That **does not mean** existing `X-Forwarded-*` deployments are invalid HTTP or must be renamed immediately. Use existing proxy contracts carefully; for new designs, consider standard `Forwarded` or dedicated identity mechanisms.

### 4.1. X-Forwarded-For is usually a list

~~~http
X-Forwarded-For: 198.51.100.77, 192.0.2.10
~~~

Along a path where edge and gateway **actually append properly**, two addresses can represent previous peers. Yet **the leftmost entry is not by default the real client**: clients can inject their own `X-Forwarded-For` before reaching the proxy.

### 4.2. X-Forwarded-Host may include a port

~~~http
X-Forwarded-Host: api.example:8443
X-Forwarded-Proto: https
~~~

If a backend uses these to build URLs, consider scheme + host + port without blindly stripping non-default ports. Still, only use them when **emitted or normalized by a trusted edge** over a protected channel.

### 4.3. Do not treat all X-Forwarded fields the same way

`X-Forwarded-For` usually uses list-of-addresses syntax, whereas `X-Forwarded-Proto` is normally **a single scheme value**. Never apply one blanket `split(",")`, `firstValue()`, or "take last" logic across all fields.

Where a gateway contract expects **exactly one normalized proto/host**, duplicate or conflicting values should be rejected per policy rather than arbitrarily picking one.

### 4.4. Do not assume lossless mapping into Forwarded

Some proxies translate:

~~~http
X-Forwarded-For: 198.51.100.77
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

into:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

Yet general conversion requires confirming:

- Do the X-headers describe the **same hop** or were they appended at different stages?
- Are IPv6/ports quoted correctly?
- Has spoofed client input already been stripped?
- Does `X-Forwarded-Host` represent the public target or an intermediate upstream?
- Are there multiple proto/host values with no precedence rule?

Until those conditions are established, **do not turn them into a standardized assertion and trust it**.

## 5. Multi-proxy chains: read hop by hop, not blindly by position

A request traverses:

~~~mermaid
flowchart LR
    C["Client<br/>198.51.100.77"] --> E["Edge<br/>192.0.2.10"]
    E --> G["Gateway<br/>203.0.113.20"]
    G --> O["Origin backend"]
~~~

Suppose the edge is the public entry point that **stripped spoofed client metadata**, then emitted:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

The gateway receives the request from the edge and **appends** the hop it observed:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example, for=192.0.2.10;by=203.0.113.20
~~~

The backend receives a **direct** connection from `203.0.113.20`. If topology and contracts hold, we have:

~~~text
Final hop to backend:
  Socket peer: 203.0.113.20 (gateway)

Element added by gateway:
  for=192.0.2.10 (edge calling gateway)
  by=203.0.113.20 (receiving interface at gateway, illustrative)

Element created by edge:
  for=198.51.100.77 (peer observed by edge)
  proto=https;host=api.example (public request observed by edge)
~~~

**Do not use this diagram to conclude "the first element is always the user."** That only holds with proof that **the edge actually stripped untrusted client input** and subsequent proxies appended according to contract.

### 5.1. Distinguish the metadata chain from the connection chain

A header may contain:

~~~http
Forwarded: for=198.51.100.77, for=192.0.2.10
~~~

yet by itself **cannot authenticate** which socket connected to which socket. This data can be modified, truncated, dropped, or regenerated by intermediaries; networks may involve branches, cache hits, load balancers, or TLS tunnels.

When debugging, combine:

- Actual **observed socket peer** on the current hop.
- Configured **trusted proxies** / mTLS peer identities.
- Each proxy's **strip, replace, or append** rules.
- Per-hop logs/traces with sensitive data redacted.

### 5.2. If a client injects X-Forwarded-For before the edge

Client sends to the public edge:

~~~http
GET /account HTTP/1.1
Host: api.example
X-Forwarded-For: 127.0.0.1

~~~

An append-only proxy can produce:

~~~http
X-Forwarded-For: 127.0.0.1, 198.51.100.77
~~~

If the backend **takes the leftmost address** as the real client, the attacker has forged `127.0.0.1`. Leftmost data can be **a client claim**, not a verified observation.

A safer design has the edge **strip/replace** incoming values before emitting metadata, or has the backend run a trusted-chain algorithm aligned with topology.

### 5.3. Is walking right-to-left universal?

In many append-style `X-Forwarded-For` setups, a common technique **walks leftward from the trusted socket peer**, skipping proxies in the trust set to find **the first address outside the trusted proxy set**. That is a **configuration-contract algorithm**, not a law replacing hop authentication.

Example:

~~~text
socket peer             = 203.0.113.20 (verified gateway)
X-Forwarded-For         = 198.51.100.77, 192.0.2.10
trusted proxies         = gateway 203.0.113.20, edge 192.0.2.10

Walk from right:
  192.0.2.10    = trusted edge → skip
  198.51.100.77 = first untrusted peer → observed point outside trust boundary
~~~

Still, if an external forward proxy or NAT sits ahead of `198.51.100.77`, that may merely be the **nearest proxy outside the trust boundary**, not the user's device IP. And if any hop **did not append**, dropped an entry, or emitted malformed syntax, the chain cannot be reliably reconstructed.

### 5.4. Mixing Forwarded and X-Forwarded-For

A request sometimes carries both:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
X-Forwarded-For: 127.0.0.1, 198.51.100.77
~~~

**No universal HTTP rule** says which automatically wins in every infrastructure. Applications need a **single source of truth emitted/normalized by trusted ingress**, avoiding scenarios where auth reads `Forwarded` while rate limiting reads a client-forged X-header.

## 6. Trust boundaries: conditions matter more than header names

A practical model:

~~~mermaid
flowchart LR
    U["Internet client<br/>UNTRUSTED"] --> E["Public edge<br/>normalize headers"]
    E -->|"Controlled mTLS/TLS"| G["Gateway<br/>TRUSTED"]
    G -->|"Protected channel"| B["Backend<br/>trust only gateway"]
~~~

**Principle:** Only when a trusted component **actually observes** prior-hop details and **actively creates/overwrites** metadata does downstream have grounds to use it within permitted scope.

### 6.1. Verify the direct peer first

A backend should verify **who is directly connected**:

- TCP/QUIC peer address from transport.
- mTLS/service identity or appropriate proxy authentication when used.
- Network policy preventing the Internet from bypassing the gateway to call the backend.
- Allowlist of proxies permitted to pass trusted forwarding metadata.

If a request does not arrive from an authorized peer, **never use headers inside that request to prove it came from a proxy**.

### 6.2. At the public edge: strip/normalize/replace

A secure perimeter typically performs:

1. Parse raw request with a valid HTTP parser; validate target authority and field sizes.
2. Identify the **socket peer** of the client observed by the edge.
3. Determine **public scheme/host** from the connection, target URI, and verified virtual-host policy.
4. **Strip or normalize** inbound `Forwarded`/`X-Forwarded-*` not permitted from clients.
5. Emit fresh metadata under a single contract (`Forwarded` or equivalent X-headers).
6. Forward over a protected connection to authorized proxies/services.

The edge must establish the **start of the trust chain**, rather than blindly appending to a list provided by an Internet client and leaving downstream to guess.

### 6.3. At internal proxies: append only after verifying the source

A gateway must verify the request truly came from a trusted edge, and when appending know which fields the edge emitted and with what semantics. If an upstream is directly reachable from the Internet or untrusted services, attackers can still inject forged metadata.

In multi-zone networks, the trust set must be **small and specific**. Do not trust all of `10.0.0.0/8` just because it is "internal," as machines in that range might be controlled by partners or other tenants.

### 6.4. At the backend: fail closed when evidence is missing

A backend can be designed as:

| Request arrives from | Forwarded/X-Forwarded headers | Recommended handling |
|---|---|---|
| Verified gateway, normalized metadata | Present, valid per contract | Use within appropriate scope |
| Verified gateway, yet headers missing | Missing | Use safe fallback or error per contract; never guess client IP |
| Unauthorized peer | Present or missing | Distrust metadata; usually reject connection/request |
| Trusted gateway, yet conflicting/duplicate fields | Differing proto/host values | Reject or handle per explicit policy, never pick arbitrarily |
| Direct client sending `X-Forwarded-For: 127.0.0.1` | Present | Never treat as localhost |

Distinguish **useful observability data** from **mandatory authorization evidence**. An IP address is not enough to prove user identity; security-sensitive actions require dedicated authentication.

### 6.5. Hop-count proxy trust breaks when topology changes

Some frameworks allow configuring "trust the last N proxies." That is only safe when **every request genuinely traverses the exact same hop count** with no bypass paths. If traffic arrives over two paths (CDN→gateway and client→gateway), attackers can exploit the hop-count difference.

Whenever possible, prefer **explicit trusted peer identities/addresses**, enforce network isolation, strip input at the edge, and test all ingress paths. If hop count must be used, prove topology invariants and block unauthorized entry paths.

## 7. Caller addresses: IPv4, IPv6, NAT, proxies, and privacy

An IP literal in `for` or `X-Forwarded-For` is the **node address a proxy declares it observed**, not an "end-user device address" with absolute certainty.

### 7.1. IPv4 does not prove a device

~~~http
Forwarded: for=198.51.100.77
~~~

This address could be:

- The user's device/network IP when connecting directly to the edge.
- The public IP of a NAT router shared by many users.
- The exit address of a corporate forward proxy or VPN.
- Another intermediary **outside the trusted proxy boundary**.

Therefore, never use an IP as a **unique account identifier** and never rely solely on IP to skip MFA or authorization.

### 7.2. IPv6 uses brackets and may include a port

~~~http
Forwarded: for="[2001:db8::5]";proto=https
~~~

~~~http
Forwarded: for="[2001:db8::5]:51515";proto=https
~~~

This is RFC 7239's quoted syntax. In legacy `X-Forwarded-For`, IPv6/port formatting is **not standardized uniformly** across proxies; naive comma/colon splitting in apps can record wrong addresses.

### 7.3. IPv4-mapped IPv6 and canonicalization

Operating systems and libraries may represent equivalent addresses in different formats. If trusted proxies are configured via arbitrary **string comparison**, the same peer can be misidentified. Production systems should use libraries handling **IP literals and CIDR ranges** properly, avoiding DNS lookups just to validate an IP reported in a header.

Specifically, never allow arbitrary strings like `localhost`, `127.0.0.1.example`, or obfuscated identifiers to be interpreted as trusted loopback.

### 7.4. Do not turn Forwarded into default fingerprinting

Client IP, port, and chain metadata can be sensitive data. Collect only for legitimate purposes (e.g., abuse prevention or diagnostics), restrict log access, limit retention, minimize analytics data, and respect data-protection policies.

`Forwarded: for=unknown` or obfuscated identifiers can be used when addresses should not be exposed. Do not force every layer to store raw IPs when business logic does not require them.

### 7.5. Rate limiting and geo-IP

IP-based rate limiting **can be useful** for unauthenticated traffic, provided it uses **source-verified addresses from a trusted edge** and accounts for NAT/IPv6. Once an API authenticates a principal, quotas by user/API key/tenant are usually steadier. Geo-IP is merely a **network-address inference**, not proof of exact location or nationality.

## 8. `proto` and TLS termination: why does the backend see HTTP?

A TLS-terminating reverse proxy:

~~~mermaid
flowchart LR
    C["Browser"] -->|"HTTPS / TLS A"| E["Edge"]
    E -->|"Cleartext HTTP / hop B"| B["Backend"]
~~~

The browser really called:

~~~text
https://api.example/login
~~~

The backend may see its direct connection as HTTP. To help the backend build public URLs and cookies accurately, the edge can send:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

or under legacy convention:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

**`proto=https` is a statement about the scheme observed by the edge before forwarding**; it does not encrypt hop B into HTTPS nor guarantee remaining proxies use TLS.

### 8.1. Redirect loop when the backend infers scheme from the internal connection

~~~text
Browser GET https://api.example/login
  → Edge TLS termination, forwards http://backend/login
  → Backend sees HTTP and thinks public request is HTTP
  → Returns 301 Location: https://api.example/login
  → Browser requests same URL again
  → Loop
~~~

Fixes:

1. Define a **public base URL** or backend proxy-awareness.
2. Have the edge emit trusted public scheme metadata; never keep spoofed client values.
3. Have the backend trust forwarded scheme only from trusted ingress.
4. Designate clearly which layer issues canonical HTTPS redirects.
5. Also inspect cached redirect responses, especially `301`/`308`.

### 8.2. Secure cookies do not depend on the backend connection

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

Browsers decide whether to send cookies using the **public URL and cookie policy**, not whether the edge called the backend over HTTP or HTTPS. The backend needs the trusted public scheme to emit `Secure` properly; never drop `Secure` just because the backend connection is cleartext.

### 8.3. HSTS does not turn on TLS for the backend

~~~http
Strict-Transport-Security: max-age=31536000
~~~

HSTS instructs user agents to use HTTPS for the public host per standard conditions. It **does not create TLS** between edge and origin. If hop B must be protected, configure upstream HTTPS/mTLS separately and verify certificate identity.

### 8.4. `X-Forwarded-Proto` does not prove HTTP version

A path might be:

~~~text
Client -- HTTP/3 over QUIC/TLS --> CDN
CDN    -- HTTP/2 over TLS      --> Gateway
Gateway -- HTTP/1.1 cleartext  --> Backend
~~~

All three hops can pass `proto=https` for the public scheme without contradiction. To debug HTTP versions, observe **ALPN/HTTP version per hop**, never infer it from `proto`.

## 9. `host` and X-Forwarded-Host: public authority before rewriting

Client calls:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Accept: application/json

~~~

Reverse proxy chooses upstream:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal:8080
Forwarded: for=198.51.100.77;proto=https;host=api.example

~~~

**`Host: orders.internal:8080`** gives the authority of the request received by the backend per the upstream contract; **`host=api.example`** in `Forwarded` can describe the public authority received earlier by the proxy. The two values can intentionally differ.

### 9.1. Current request's Host is not Forwarded host

| Field or source | Meaning |
|---|---|
| HTTP/1.1 `Host` | Target authority of the request on the current hop, per H1 rules |
| HTTP/2/3 `:authority` | Target authority in the request's field block |
| `Forwarded: host=...` | Prior-hop host/authority **declared by a proxy** |
| `X-Forwarded-Host` | Similar convention, requiring a clear contract |
| `Origin` | Origin of the request-initiating context per browser/CORS, **not target authority** |
| TLS SNI | Hint name in the TLS handshake, **contains no path** |

### 9.2. Redirect Location needs a public URL

Backend creates a resource:

~~~http
HTTP/1.1 201 Created
Location: http://orders.internal:8080/orders/42
Content-Length: 0

~~~

Internet clients cannot reach the internal hostname. Backend or gateway must construct Location per the public API contract:

~~~http
HTTP/1.1 201 Created
Location: https://api.example/v1/orders/42
Content-Length: 0

~~~

`201 Created` **is not an automatic HTTP redirect**; `Location` identifies the newly created resource. For `303`/`307`/`308` responses, clients evaluate creating a new request per redirect semantics.

### 9.3. Never derive Host from an arbitrary X-header

An attacker-sent request:

~~~http
GET /reset HTTP/1.1
Host: api.example
X-Forwarded-Host: attacker.example

~~~

If a backend uses untrusted `X-Forwarded-Host` to build account-recovery links, attackers can trigger **host header poisoning, reset-link poisoning, or open redirects**.

The safe path is a **configured/allowlisted public origin** or metadata verified by trusted ingress. Never merely validate that a string looks syntactically like a hostname and allow it as the public host.

### 9.4. Port and scheme belong together

~~~http
Forwarded: proto=https;host="api.example:8443"
~~~

If the public origin actually uses port 8443, dropping the port can send clients to a different service. Conversely, leaking an upstream port like `8080` into a public `Location` can expose internal targets. URI builders must handle **scheme, host, port, path, and query** per policy; avoid `"https://" + host + path` concatenation with unvalidated hosts.

## 10. Forwarded, Via, Connection, and PROXY protocol: not the same thing

Technologies often casually grouped as "proxy headers" live at distinct layers with distinct purposes:

| Mechanism | What information does it carry? | Boundary to understand |
|---|---|---|
| `Forwarded` | for/by/host/proto declared by HTTP intermediaries | HTTP field; not inherently trustworthy |
| `X-Forwarded-*` | Similar conventions from legacy systems | No single shared grammar |
| `Via` | Info about HTTP intermediaries participating in message forwarding | Not authentication proof |
| `Connection` | Options **for the current hop only** in HTTP/1.x | Must not be forwarded verbatim to another hop |
| **PROXY protocol** | Transport-layer connection metadata sent before app bytes by some load balancers | **Not an HTTP header**; only for properly protected listeners/trust boundaries |

### 10.1. Via is not X-Forwarded-For

~~~http
Via: 1.1 edge-proxy
~~~

`Via` describes intermediaries/protocols, without necessarily conveying client IP. It neither replaces `Forwarded: for=...` nor authenticates proxy identity.

### 10.2. Forwarded is not connection-specific

~~~http
Connection: X-Hop-Debug, close
X-Hop-Debug: edge-7
Forwarded: for=198.51.100.77
~~~

An HTTP/1.1 intermediary must remove `Connection` and nominated fields before forwarding. However, `Forwarded` **is not automatically hop-by-hop** just because it carries hop metadata; it has its own semantics for propagating information across proxy chains.

Never forward H1 fields like `Connection` or `Transfer-Encoding: chunked` into HTTP/2/3, which use dedicated frame/stream mechanisms. `Forwarded` can still appear in H2/H3 field blocks when appropriate and allowed.

### 10.3. PROXY protocol is not an ad-hoc HTTP header

Some L4 load balancers need to pass source/destination addresses across a transport connection without decrypting HTTP. They can use the **PROXY protocol** when both sides agree to support it. However:

- You cannot send PROXY protocol bytes to a plain HTTP listener that does not expect them.
- Listeners accepting PROXY protocol must be **protected**, allowing connections only from trusted load balancers; otherwise attackers can spoof transport metadata.
- Never assume an HTTP `Forwarded` field completely replaces transport-layer PROXY protocol.

### 10.4. CONNECT tunnel

For HTTPS through a forward proxy:

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

Once the tunnel succeeds, HTTP inside TLS between client and target TLS endpoint is **invisible to the forward proxy**. Hence, a tunneling forward proxy lacks sufficient visibility to emit `Forwarded: host=...;proto=https` for each inner HTTP request unless decrypting HTTP.

Authorized TLS inspection/termination is a different architecture. Do not confuse the two proxy types merely because both sit between client and origin.

## 11. Caching, CORS, and content negotiation when proxies retain origin info

Proxies do more than forward requests. CDNs can answer from cache; API gateways can enforce CORS or rate limits before calling origins. **Client and public host/scheme info can guide policy choices**, yet must never become arbitrary cache keys or authorization sources.

### 11.1. Cache keys must distinguish public resources

Two URLs:

~~~text
https://tenant-a.example/profile
https://tenant-b.example/profile
~~~

have different **target authorities** despite sharing path `/profile`. If a reverse proxy rewrites both upstream `Host` headers to `profiles.internal`, a shared cache must never merge them into one entry just because the backend hop shares a host.

When representations vary by request fields:

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120

~~~

caches must check target URI, freshness, `Vary`, and other restrictions per RFC 9111. **`Forwarded: host=...` does not replace proper target URI determination**, since a client can spoof it if the trust boundary fails.

### 11.2. Do not blindly add `Vary: X-Forwarded-For`

Correlation/tracing IDs or client addresses do not automatically produce different representations. If a response is identical for all clients, setting:

~~~http
Vary: X-Forwarded-For
~~~

ruins cache reuse and inflates key cardinality unnecessarily. If a response **is truly personalized**, design proper authentication and cache policies; putting IPs into `Vary` **does not make a shared cache safe for user data**.

### 11.3. Requests with Authorization and private data

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

Shared caches impose special constraints on requests containing `Authorization`. For account responses, a common policy is:

~~~http
Cache-Control: private, no-store
~~~

`private` and `no-store` have distinct meanings under HTTP Caching; never merge them into "the same no-cache flag." Never use `Forwarded: for=...` or an unverified `X-User-ID` to decide who can read a cached response.

### 11.4. CORS Origin differs from Forwarded host

A browser may send:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example
Origin: https://app.example

~~~

- `Host` describes the **target request's** authority.
- `Origin` describes the **origin of the request-initiating context** per browser rules.
- `Forwarded: host=api.example`, if present, is a claim about the host before a proxy.

Never take `Forwarded: host=...` instead of `Origin` for CORS decisions. If CORS responses vary by Origin and may be cached, consider:

~~~http
Access-Control-Allow-Origin: https://app.example
Vary: Origin
~~~

These values merely illustrate a policy allowing a specific origin. With credentials, CORS carries additional restrictions; avoid arbitrary wildcards. **CORS is not authentication**: non-browser clients can send or omit `Origin`.

### 11.5. A cache hit short-circuits the path to the origin for the current request

~~~mermaid
flowchart TD
    A["Client HTTPS GET"] --> E["Trusted CDN edge"]
    E --> C{"Valid cached response?"}
    C -->|"Hit"| R["Return from cache"]
    C -->|"Miss / revalidate"| U["Build metadata and upstream request"]
    U --> O["Origin / API gateway"]
    O --> R
~~~

On a cache hit, the backend **never receives the request**, so no corresponding `Forwarded` entry appears in backend logs for that call. That does not prove the request was lost. Check CDN logs and cache policies before investigating transport.

## 12. Security risks when trusting Forwarded/X-Forwarded-* wrongly

### 12.1. Spoofing loopback IP to bypass authorization

Client sends:

~~~http
GET /admin HTTP/1.1
Host: api.example
X-Forwarded-For: 127.0.0.1

~~~

If the backend has logic like "grant admin if client address is localhost" reading an unverified `X-Forwarded-For`, an attacker can claim localhost. **Header addresses are not verified socket peers**, and certainly not credentials.

Defense: never grant privileges based on spoofable IPs; trust forwarded addresses only across a valid proxy boundary; enforce proper authentication/authorization on sensitive resources.

### 12.2. Spoofing proto to trick HTTPS policies

~~~http
GET /sensitive HTTP/1.1
Host: api.example
X-Forwarded-Proto: https

~~~

If a server treats client-sent values as proof that "the request was definitely TLS-protected," an unprotected request can slip past policy. **TLS state must be observed at a trusted hop**; downstream metadata has value only once a trusted edge measures and normalizes it.

### 12.3. Spoofing host to poison reset links or redirects

~~~http
GET /reset-password HTTP/1.1
Host: api.example
Forwarded: host=attacker.example;proto=https

~~~

A backend trusting client-supplied `host` may emit:

~~~http
HTTP/1.1 302 Found
Location: https://attacker.example/reset-password

~~~

This can enable **open redirects, password-reset poisoning, cache poisoning, or phishing links**. Protect with public-origin allowlists/configs, host/port/scheme validation, and accepting trusted proxy metadata only over authorized channels.

### 12.4. Mis-parsing multi-valued headers

~~~http
X-Forwarded-Proto: http, https
~~~

Because X-headers lack a universal grammar ensuring uniform parsing across products, layer A taking `http` while layer B takes `https` can cause HTTPS policy bypasses or redirect loops. If the contract expects one edge-emitted proto, **reject conflicting lists**.

Similarly, never let routing take the first `X-Forwarded-Host` while a host validator checks the last. **Critical metadata must be resolved by one consistent rule across the whole pipeline.**

### 12.5. Header injection and CRLF

Never construct HTTP responses via string concatenation:

~~~text
responseLine = "Location: https://" + untrustedForwardedHost + "/login\r\n"
~~~

If source input contains CR/LF and a stack fails to sanitize it properly, header injection or response splitting can occur. Use HTTP libraries, grammar-compliant parsers, output host/URI validation, length limits, and never assemble raw header bytes manually.

### 12.6. Request smuggling is a distinct issue sharing the same trust boundary

An HTTP/1.1 message with:

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

Senders must not emit messages containing both `Transfer-Encoding` and `Content-Length`. If proxy and origin disagree on boundaries, **request smuggling** risks arise. Never let a "valid" `Forwarded` header cause a gateway to skip framing validation; inspect each layer.

### 12.7. Trust zones do not expand because headers look "well-formatted"

A request carrying:

~~~http
Forwarded: for=198.51.100.77;by=192.0.2.10;proto=https;host=api.example
~~~

contains only **self-declared data** when arriving from an untrusted peer. Even if `for`/`by` addresses belong to trusted proxy ranges, **an attacker can type those strings**. Trust must start from the actual connection/peer and ingress policy.

## 13. Different decisions require matching data sources

Instead of using one `clientIp` or `originalHost` variable everywhere, map data by purpose:

| Decision | Appropriate source | Do not rely solely on |
|---|---|---|
| Should the gateway accept forwarding metadata from this peer? | Network/TLS/mTLS peer identity | Self-declared `Forwarded: by=...` |
| Which virtual host does the request target? | Validated target URI/`Host`/`:authority` | External `X-Forwarded-Host` |
| Which public URL builds `Location`? | Configured public base URL/route, plus trusted metadata if needed | Unverified raw `Host` or `Forwarded` |
| Which user may view order 42? | Token/session, resource authorization | IP address or self-declared `X-Authenticated-User` |
| Pre-login rate limiting? | Address from trusted edge, request behavior, anti-abuse policy | Unvalidated first `X-Forwarded-For` |
| Post-login rate limiting? | Authenticated principal, API key, tenant quota | IP as sole identity |
| Did client originally use HTTP or HTTPS? | TLS/public listener at trusted edge; verified metadata | Client-sent `X-Forwarded-Proto` |
| CORS for browsers? | Checked `Origin` and CORS policy | `Forwarded: host=...` instead of Origin |
| Can a cache entry be reused? | Target URI, cache policy, Vary, and auth rules | Upstream Host or forwarded IP alone |
| Tracing requests across proxies? | Normalized correlation ID/tracing spans, per-hop logs | `Via`/`Forwarded` as identity proof |

### 13.1. "Original client IP" may be unknowable

In many environments, the server can learn only the **IP of the outermost peer that connected to the trusted edge**, not the actual device/end user. A corporate request exiting an external forward proxy carries that proxy's IP. Describe the data accurately: **observed client-side peer at trusted edge**, without turning it into "the verified user."

### 13.2. When stronger identity is needed

For sensitive access, use:

- `Authorization` with verified tokens and proper scope/audience authorization.
- Protected and verified sessions/cookies bound to accounts/tenants.
- mTLS/service identity for component-to-component authentication.
- Protected/authorized identity assertions between gateway and backend.

`Forwarded` helps with routing/logging/observability, yet **does not become an identity system**.

## 14. HTTP/1.1, HTTP/2, HTTP/3, and TLS across hops

`Forwarded` preserves HTTP semantics across versions:

~~~text
Client -- HTTP/3 / QUIC-TLS --> CDN
CDN    -- HTTP/2 / TLS      --> Gateway
Gateway -- HTTP/1.1 / TCP   --> Backend
~~~

The gateway may receive:

~~~text
forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

in an H2 field block, then emit an H1 request:

~~~http
GET /orders/42 HTTP/1.1
Host: orders.internal
Forwarded: for=198.51.100.77;proto=https;host=api.example, for=192.0.2.10

~~~

This is a **logical example**; H3/H2 endpoints do not emit raw H1 text on the wire. Field names in H2/H3 must be lowercase; pseudo-headers `:scheme`/`:authority`/`:path` describe the request target, not `Forwarded` syntax.

### 14.1. `Forwarded: proto=https` does not reveal ALPN

All of these can hold at once:

- Public scheme `https`.
- HTTP/3 on client→CDN.
- HTTP/2 on CDN→gateway.
- Cleartext HTTP/1.1 on gateway→backend.

To learn the **HTTP version**, check the protocol actually negotiated/observed per hop rather than reading `proto`.

### 14.2. H2/H3 forbid H1-style connection-specific fields

Never send:

~~~text
connection: keep-alive
transfer-encoding: chunked
~~~

in an H2/H3 field block. Meanwhile, `Forwarded` can be used as an HTTP field with its own semantics if policy permits and it is valid. When a gateway translates H1 chunked to H2/H3, it must dechunk/frame properly rather than dropping `Transfer-Encoding` while leaving chunk markers.

### 14.3. TLS passthrough and CONNECT limit what proxies can observe

An L4 passthrough or HTTP CONNECT tunnel normally **cannot read HTTP requests inside TLS**. It may know socket peers, tunnel destination, or partial handshake metadata, yet **lacks direct evidence of path, Cookies, or Host of the encrypted HTTP message** without decryption.

Do not ask a component that never inspects HTTP to assert `Forwarded: host=...;proto=...` for every logical request. If accurate metadata is required, place that responsibility on an authorized HTTP intermediary with proper visibility.

## 15. Java 11+: simulating a trusted edge without reading spoofed headers as truth

The example below simulates **two boundaries**: the edge observes the socket peer and public URL; the backend accepts a context only after a **trusted gateway delivers it over a protected channel**. The code uses `HttpHeaders` to show that a client can send forged `Forwarded` headers, yet **does not use those values to determine the source**.

This is an **in-memory simulation**: no network connections, no HTTP server, and no real TLS/mTLS. `TrustedContext` is merely a Java object in the demo, not a self-signed header.

~~~java
import java.net.http.HttpHeaders;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class ForwardedTrustBoundaryDemo {
    static final Set<String> ALLOWED_PUBLIC_HOSTS =
        Set.of("api.example", "docs.example");
    static final Set<String> ALLOWED_SCHEMES =
        Set.of("https");

    static final String TRUSTED_GATEWAY_PEER = "203.0.113.20";

    static final class TrustedContext {
        final String observedPeer;
        final String publicScheme;
        final String publicHost;

        TrustedContext(String observedPeer,
                       String publicScheme,
                       String publicHost) {
            this.observedPeer = observedPeer;
            this.publicScheme = publicScheme;
            this.publicHost = publicHost;
        }
    }

    // Simulates data observed by the edge FROM THE REAL CONNECTION, not headers.
    static TrustedContext atPublicEdge(
        String directlyObservedSocketPeer,
        String verifiedListenerScheme,
        String validatedRequestAuthority,
        HttpHeaders untrustedIncomingHeaders
    ) {
        String scheme = verifiedListenerScheme.toLowerCase(Locale.ROOT);
        String host = validatedRequestAuthority.toLowerCase(Locale.ROOT);

        if (!ALLOWED_SCHEMES.contains(scheme)
                || !ALLOWED_PUBLIC_HOSTS.contains(host)) {
            throw new IllegalArgumentException("Public origin not allowed");
        }

        // Intentionally does NOT read untrustedIncomingHeaders to infer client IP.
        // A real edge must strip/overwrite Forwarded fields sent by clients.
        return new TrustedContext(
            directlyObservedSocketPeer, scheme, host);
    }

    // Simulates backend verifying the connection from the gateway before accepting context.
    static TrustedContext atBackend(
        String directlyObservedUpstreamPeer,
        TrustedContext contextDeliveredByGateway
    ) {
        if (!TRUSTED_GATEWAY_PEER.equals(directlyObservedUpstreamPeer)) {
            throw new SecurityException("Untrusted gateway peer");
        }
        return contextDeliveredByGateway;
    }

    public static void main(String[] args) {
        // Any client can write these headers.
        HttpHeaders attackerSupplied = HttpHeaders.of(
            Map.of(
                "Forwarded",
                List.of("for=127.0.0.1;proto=http;host=admin.example"),
                "X-Forwarded-For", List.of("127.0.0.1"),
                "X-Forwarded-Proto", List.of("http")
            ),
            (name, value) -> true
        );

        TrustedContext atEdge = atPublicEdge(
            "198.51.100.77",     // socket peer observed by edge
            "https",            // TLS/public listener at edge
            "api.example",      // allowlisted authority
            attackerSupplied
        );

        TrustedContext atService = atBackend(
            "203.0.113.20",      // simulated authenticated gateway peer
            atEdge              // context over simulated protected channel
        );

        System.out.println(atService.observedPeer);
        // 198.51.100.77, NOT 127.0.0.1
        System.out.println(atService.publicScheme);
        // https, NOT client-declared http
        System.out.println(atService.publicHost);
        // api.example, NOT admin.example

        System.out.println(
            attackerSupplied.firstValue("Forwarded").orElse(""));
        // Only proves forged headers still exist on INPUT;
        // in practice they must be STRIPPED before forwarding to backend.
    }
}
~~~

### 15.1. What the example illustrates

1. **Socket peer** and **public scheme/host** must be observed or verified by a trusted edge, not read from client-sent data.
2. The backend must verify the **direct peer is an authorized gateway**, not rely on `Forwarded: by=...` as self-proof.
3. Forged `Forwarded` inputs do not switch the context to localhost/HTTP/admin host.
4. When identity assertions cross hops, a real **protected channel and verification mechanism** are required; a JVM object does not replace them.

### 15.2. Why is this not a complete Forwarded parser?

- The example **does not parse RFC 7239**; a production parser must handle quoted-strings, escaped delimiters, elements, IPv6, `unknown`, obfuscated nodes, and size bounds.
- Comparing `TRUSTED_GATEWAY_PEER` here is illustrative; production should use network isolation, authenticated proxy identity/mTLS, or an appropriate trust policy. String IP comparison **is not a strong identity guarantee**.
- There are no H1/H2/H3 listeners, nor checks for duplicate `Host`, `:authority`, SNI, or TLS certificates.
- No `SSLContext`, credentials, response emission, rate limiting, caching, redirects, or authorization exist.
- `untrustedIncomingHeaders` is passed to demonstrate the hazard; **never forward this raw header set** to a service in real deployments.
- The code allows only `api.example`/`docs.example` and `https` under a hypothetical policy; other applications may allow different valid schemes, hosts, or ports.

### 15.3. What more is needed to parse chains yourself?

At minimum:

1. Identify **which hops are trusted** via connection identity/ingress path.
2. Identify which proxy **reset** or **appended** which fields.
3. Parse strictly per RFC 7239 or the product's X-header contract, rather than running `split(",")` on every header.
4. Handle IPv4/IPv6 IP literals and `unknown`/obfuscated forms.
5. Limit element count, field-line count, total bytes, and trust-chain depth.
6. Reject conflicting proto/host values or hosts outside the public-origin allowlist.
7. Document why a given address was selected rather than arbitrarily taking first/last.

A framework's built-in **trusted proxy/forwarded header handling** is often preferable to a hand-rolled parser, provided hop counts/proxy identities are configured and actual ingress paths are tested.

## 16. Practical debugging across CDN, gateway, and backend

Suppose the browser shows:

~~~text
https://api.example/v1/orders/42
~~~

while the backend logs:

~~~text
remote_peer=203.0.113.20
scheme=http
host=orders.internal
~~~

Looking at that single log line cannot prove the public request was HTTP or the client IP was `203.0.113.20`. Inspect hop by hop.

### 16.1. Per-hop snapshot table

| Hop | Direct peer seen by hop | Protocol on hop | Target/metadata |
|---|---|---|---|
| Client → CDN | CDN observes `198.51.100.77` | HTTPS/H3 (illustrative) | Public `api.example`, path `/v1/orders/42` |
| CDN → gateway | Gateway observes `192.0.2.10` | HTTPS/H2 (illustrative) | `Forwarded` emitted by CDN after strip |
| Gateway → backend | Backend observes `203.0.113.20` | HTTP/1.1 (illustrative) | `Host: orders.internal`, verified metadata |

Do not assume this example describes every real system. Practice may involve a corporate forward proxy, CDN cache hit, gateway mTLS, H2 backend, or hops lacking HTTP parsers.

### 16.2. Investigation checklist

1. **Who is the backend's peer?** Do socket address and mTLS/service identity match a trusted proxy?
2. **What is the public URL?** Scheme, host, port, path, and query sent by the real client?
3. **Where does TLS terminate?** Did the edge observe HTTPS directly or via tunnel/passthrough?
4. **Who emitted `Forwarded`?** Did the edge strip/replace, gateway append, or client inject?
5. **Do X-headers share consistent semantics?** Are `X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto` a single trusted source?
6. **Can ingress be bypassed?** Can clients hit the gateway/backend directly, breaking hop-count assumptions?
7. **Are there multiple/duplicate values?** Were quoted IPv6, `unknown`, and duplicate proto/host parsed properly?
8. **Are virtual-host/routing right?** Do `Host`/`:authority` on the current hop fit the upstream target?
9. **Do redirects/cookies/HSTS match the public origin?** Any `301`/`308` loops, missing `Secure`, or wrong `Domain`?
10. **Are cache/CORS involved?** Did a CDN hit keep the request off the backend? Is `Vary: Origin` set when policy depends on Origin?
11. **What sources drive rate limiting/auth?** Are spoofable IPs or headers being read?
12. **Do logs redact secrets?** Never log raw Authorization/Cookie/URL tokens or full forwarded chains unnecessarily.

### 16.3. One scenario, two different calls

**Call 1 — CDN miss:**

~~~text
Client GET /docs → CDN → Gateway → Origin
  CDN strips inbound Forwarded
  CDN creates valid Forwarded from observation
  Gateway appends its hop
  Origin logs request
~~~

**Call 2 — CDN hit:**

~~~text
Client GET /docs → CDN cache → Client
  No Gateway → Origin request
  Origin has no log for this call
~~~

The origin not seeing call 2 **does not necessarily mean packet loss**. `Cache-Control`, `Vary`, `Age`, and edge logs supply the explanation.

## 17. Misconfiguration and symptom table

| Symptom | Primary hypothesis | Inspection action |
|---|---|---|
| Backend always sees gateway IP | App only reads remote socket peer | Check trusted forwarded metadata and trust config |
| Client sending `X-Forwarded-For: 127.0.0.1` gets internal rights | Backend trusts unverified header | Fix trust boundary and authorization; never treat headers as credentials |
| Rate limit bypassed by changing declared IP | Rate-limit key reads leftmost XFF | Check edge stripping and first-untrusted selection |
| HTTPS redirect loop after TLS termination | Backend infers public scheme from HTTP upstream | Trusted `proto=https` or public base URL |
| Reset links point to strange domain | Host/Forwarded host not allowlisted | Strip spoofed headers and configure canonical host |
| Cookie fails to save | Domain/Path/Secure wrong for public origin | Inspect response `Set-Cookie` in browser |
| `400 Bad Request` after adding Forwarded | Malformed/duplicate field syntax or header parser | Quoted IPv6, commas/semicolons, invalid header values |
| `431 Request Header Fields Too Large` | Forwarding chain/tracing headers too long | Cap size/hop count; avoid unbounded appending |
| `403 Forbidden` only through proxy | WAF/authorization misreading source metadata | Distinguish edge vs backend rule |
| `429 Too Many Requests` for entire company | Many users behind shared NAT/proxy IP | Pick appropriate rate-limit key and NAT policy |
| `421 Misdirected Request` on H2 | Unsuitable authority/connection/origin | `:authority`, TLS certificate, coalescing/routing |
| `502 Bad Gateway` when enabling upstream TLS | Gateway cannot verify certificate/ALPN | Inspect gateway→backend hop; Forwarded does not fix TLS |
| `503 Service Unavailable` | Gateway has no healthy backends / overloaded | Pool health, service discovery, capacity |
| `504 Gateway Timeout` | Upstream did not respond in time | Per-hop deadlines, logs, retry/idempotency |
| Origin has no log while client got 200 | CDN/cache answered | Check cache hit and `Vary` |
| HTTP/2 malformed fields | H1 connection-specific fields leaked into H2 | Protocol conversion; do not copy `Connection` |

### 17.1. 400 and 431 are message errors, not proof of claims

`400` can arise from malformed HTTP messages, and `431` from oversized header sections. Yet a `Forwarded` header parsing cleanly **does not make it trustworthy**. Syntax validation and security trust validation are two separate gates.

### 17.2. 401 and 407 are not directly solved by client IP

`401 Unauthorized` requires HTTP authentication for the resource; `407 Proxy Authentication Required` requires authenticating to a forward proxy. Neither is fixed by adding `X-Forwarded-For` or `Forwarded: for=...`.

## 18. Practice exercises with solutions

### Exercise A — Remote peer or original client?

Backend sees TCP peer `203.0.113.20`; trusted gateway passes `Forwarded: for=198.51.100.77`.

**Question:** Which address connected directly to the backend?

**Solution:** `203.0.113.20`. `198.51.100.77` is the prior node **per gateway-declared metadata**, not the backend's socket peer.

### Exercise B — Proto is not HTTP version

~~~http
Forwarded: for=198.51.100.77;proto=https
~~~

**Question:** Is the client definitely using HTTP/2?

**Solution:** No. `proto=https` describes the scheme at the described hop. The client may use H1, H2, or H3 over HTTPS depending on protocol negotiation.

### Exercise C — Four standard parameters

~~~http
Forwarded: for=198.51.100.77;by=192.0.2.10;host=api.example;proto=https
~~~

**Question:** What does each name represent?

**Solution:** `for`: node calling the intermediary; `by`: intermediary interface/node receiving the request; `host`: host/authority before the proxy; `proto`: scheme/protocol of the request to the proxy. All are **proxy-declared** metadata requiring a trust boundary.

### Exercise D — IPv6 with port

~~~http
Forwarded: for="[2001:db8::5]:51515"
~~~

**Question:** Is splitting IP/port at the first `:` correct?

**Solution:** No. IPv6 contains multiple colons; use a parser supporting quotes, `[ ]`, and ports per RFC 7239 syntax.

### Exercise E — Value unknown

~~~http
Forwarded: for=unknown;proto=https
~~~

**Question:** Can `unknown` be replaced with `0.0.0.0` and used as a user key?

**Solution:** No. `unknown` means no specific IP is present in this field. Never invent an address and never treat an IP as user identity.

### Exercise F — Leftmost in XFF

~~~http
X-Forwarded-For: 127.0.0.1, 198.51.100.77
~~~

**Question:** Should `127.0.0.1` be treated as the real client?

**Solution:** No. Leftmost values can be sent by an attacker. You must know whether the edge stripped/replaced or appended, who the direct peer is, and the trusted proxy set.

### Exercise G — Scanning right to left

Backend receives from gateway `203.0.113.20`, with XFF `198.51.100.77, 192.0.2.10`. Both gateway and edge `192.0.2.10` are verified, and the edge strips incoming XFF.

**Question:** What is the first entry outside the trusted proxy set?

**Solution:** `198.51.100.77`. That is the **peer outside the trust boundary** observed by the edge—not necessarily the user's end device IP if external NAT/forward proxies sit outside.

### Exercise H — Missing metadata

A trusted gateway sends a request without `Forwarded`/`X-Forwarded-*`; the backend only sees the socket peer.

**Question:** Can the backend deduce the public client IP?

**Solution:** No. Fall back to "unknown"/current-hop peer data or error if required by contract; never fabricate a client IP.

### Exercise I — Two conflicting headers

~~~http
Forwarded: proto=https;host=api.example
X-Forwarded-Proto: http
X-Forwarded-Host: admin.example
~~~

**Question:** Is there a default HTTP rule requiring trusting `Forwarded` over X-headers?

**Solution:** There is no universal rule covering all cases. Establish one normalized source of truth at trusted ingress, strip forged data, or reject conflicts.

### Exercise J — HTTP backend, public HTTPS

Browser uses HTTPS to edge; edge uses HTTP/1.1 to backend.

**Question:** Can `Forwarded: proto=https` be accurate?

**Solution:** Yes, if the edge genuinely observed public HTTPS and emitted the field. It **does not prove the edge→backend hop is encrypted**.

### Exercise K — Redirect loop

Backend receives upstream HTTP and returns `301 Location: https://api.example/login` for the exact URL the client already called.

**Solution:** Either the backend was not given the true public scheme or multiple layers are redirecting. Use public base URL/trusted proto and identify where redirects originate.

### Exercise L — Secure cookie

Backend connects over HTTP while the browser accesses HTTPS.

**Question:** Is omitting `Secure` right because the backend sees HTTP?

**Solution:** No. Browser cookie scope and Secure enforcement follow the public URL; the backend must obtain the public scheme from configuration/trusted edge.

### Exercise M — Forwarded host and Location

Client sends `Forwarded: host=attacker.example;proto=https`.

**Question:** May the backend build reset links directly from this value?

**Solution:** No. Validate public hosts via allowlist/trusted metadata and keep authentication separate from self-declared headers.

### Exercise N — IP and authorization

~~~http
X-Forwarded-For: 127.0.0.1
~~~

**Question:** Should admin rights be granted because it looks like loopback?

**Solution:** No. Headers are neither credentials nor unspoofable. Authorization must rely on verified principals and permissions.

### Exercise O — CORS Origin

~~~http
Host: api.example
Origin: https://app.example
Forwarded: host=api.example;proto=https
~~~

**Question:** Which origin should CORS inspect?

**Solution:** CORS checks `Origin: https://app.example` per browser/server policy; `Host` and `Forwarded host` describe targets/forwarded targets, not Origin.

### Exercise P — Cache keys

A CDN serves `tenant-a.example/profile` and `tenant-b.example/profile`, yet the cache key is only `/profile`.

**Solution:** Risk of cross-tenant data mixing. Distinguish target URI/authority, auth, and `Vary` appropriately; a spoofable forwarded host is not a safe cache boundary.

### Exercise Q — Why not Vary on client IP?

A gateway adds `X-Forwarded-For`, yet the public response does not depend on IP.

**Solution:** Adding `Vary: X-Forwarded-For` is usually unnecessary, destroys cache reuse, and inflates cardinality. Vary only on request fields that affect representation selection per cache semantics.

### Exercise R — H2 field names

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /items
forwarded: for=198.51.100.77;proto=https
~~~

**Question:** Is `forwarded` forbidden because it carries proxy info?

**Solution:** Not forbidden by default. It is an HTTP field with its own semantics; H2 forbids H1-style connection-specific headers like `connection` and `transfer-encoding`. `forwarded` must still be valid and governed by trust policy.

### Exercise S — Inside a CONNECT tunnel

A forward proxy opens a TLS tunnel to `api.example:443` without decrypting inner TLS.

**Question:** Does it know the `/account` path of the HTTP request?

**Solution:** Not from encrypted HTTP payloads inside a standard tunnel. It knows tunnel destination and applicable metadata, not inner TLS-protected Host/path/body.

### Exercise T — XFF is not an authenticated user

A company has hundreds of employees reaching the Internet through one NAT public IP.

**Question:** Does that IP identify individual users?

**Solution:** No. Many people share the IP; user identity requires auth/sessions/tokens. IP-based rate limiting must also account for impacting the whole group.

### Exercise U — PROXY protocol and Forwarded

**Question:** Can a TCP load balancer using PROXY protocol send metadata by inserting raw `Forwarded` at the start of the TLS byte stream?

**Solution:** No. PROXY protocol has its own transport framing and requires listener support/trust; `Forwarded` is an HTTP field meaningful only inside protocol-valid HTTP messages.

### Exercise V — Oversized headers

Because an XFF chain is appended over many hops or padded by a client, the server returns `431`.

**Solution:** Bound total bytes/hop count and strip untrusted client input at the edge. Do not merely raise header size limits indefinitely or dump the entire chain into logs.

### Exercise W — Cache hit, no backend log

Client receives `200` from the CDN, yet the backend sees no request and no `Forwarded` log.

**Solution:** The CDN may have served a valid cacheable response. Inspect cache hit/freshness/`Vary` before assuming the request was dropped.

### Exercise X — Most important principle

**Question:** What is the minimum prerequisite for a backend to trust `Forwarded: for=...;proto=...;host=...`?

**Solution:** Authenticate the **peer delivering the metadata**, maintain a contract on how the trusted edge observes/strips/overwrites/appends values, and validate syntax, allowed origins, and trust chain. RFC 7239 syntactic correctness alone is insufficient.

## 19. Design and operations checklist

When deploying an HTTP intermediary or a backend behind proxies:

1. **Draw real topology:** Internet client, CDN, forward proxy, reverse proxy, gateway, service; where is HTTP visible?
2. **Specify socket peer:** Which direct connection addresses does the backend see, and are they verified via mTLS/network policy?
3. **Establish trusted ingress:** Where are inbound `Forwarded` and `X-Forwarded-*` stripped/overwritten from untrusted sources?
4. **Pick one contract:** Standard RFC 7239 `Forwarded` or a specific proxy-normalized X-header set; avoid mixing conflicting sources.
5. **Define strip/append:** Which layer writes the first element, which layers append, and in what order?
6. **Parse syntactically properly:** Quotes/escapes, IPv6, ports, `unknown`, obfuscated identifiers, duplicate fields, size caps.
7. **Do not treat client IP as absolute:** NAT/proxies alter observation points; never use IP as user identity.
8. **Separate scheme and HTTP version:** `proto=https` proves neither H2/H3 nor upstream TLS.
9. **Validate public hosts:** Interpret `Host`/`:authority`, `Forwarded host`, TLS SNI, and public URL per layer.
10. **Prevent wrong redirects/cookies:** Use public base URL/trusted proto when emitting `Location`, `Set-Cookie`, and HSTS.
11. **Protect cache/CORS:** Keep target URI, `Vary`, `Origin`, `Authorization`, cookies, and tenant policies consistent.
12. **Protect rate limits/auth:** Never trust client-declared IP/role headers; favor authenticated principals and per-route policies.
13. **Block bypass paths:** Internet clients must not call backends directly to spoof gateway metadata.
14. **Cap sizes and logs:** Prevent unbounded appending, redact PII/secrets, and minimize retention when unnecessary.
15. **Test across versions:** H1/H2/H3, TLS termination, CONNECT, HTTP header normalization, and protocol conversion.
16. **Debug hop by hop:** Identify who emitted the status, cache hit vs origin call, and who observed what, rather than looking only at final headers.

**Conclusion:** `Forwarded` and `X-Forwarded-*` help preserve **caller source, scheme, and authority** as HTTP messages cross intermediaries. Yet they are **proxy-declared metadata**, not self-verifying proof. To use them safely, start from an **authenticated direct peer**, define how a trusted edge strips/normalizes/appends, parse strictly, and separate public origin, request target, peer IP, user identity, and per-connection protocol.

## 20. Normative sources and further reading

- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): syntax and semantics of `Forwarded`, `for`, `by`, `host`, `proto`, node identifiers, and multiple proxies.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP fields, authority, origin, request forwarding, caching/representation, and status codes.
- [RFC 9110 — Section 7.6: Message Forwarding](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6): intermediary duties and connection-specific fields.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): `Host`, request target, framing, and `Transfer-Encoding`/`Content-Length` safety.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): `:authority`, streams, field blocks, and connection-specific field restrictions.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP over QUIC, fields, and per-hop protocols.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): target URI, `Vary`, `Cache-Control`, and response reuse.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): scheme, authority, host, port, path, and URI references.
- [RFC 6648 — Deprecating the X- Prefix](https://www.rfc-editor.org/rfc/rfc6648.html): guidance against minting `X-` prefixes for new protocol elements.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS connections, peer authentication, and handshakes.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797.html): user-agent HSTS on public origins.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie Domain, Path, Secure, and user-agent rules.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` and `431 Request Header Fields Too Large`.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC connections/streams for understanding HTTP/3.
- [PROXY Protocol Specification](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt): transport metadata format coordinated between load balancer and receiver, **not an HTTP field**.
