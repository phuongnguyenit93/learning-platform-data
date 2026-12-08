# SNI and Serving Multiple Domains

When a Netty service hosts multiple hostnames on **the same IP address and TLS port**, the server must choose the right certificate **before** receiving the HTTP request. The HTTP `Host` header travels inside the established TLS stream, so waiting to read `Host` to pick a certificate is **too late**. **Server Name Indication (SNI)** solves this problem: the TLS client can include the target hostname in a `ClientHello` extension, letting the server pick the matching TLS configuration and certificate.

This lesson belongs to the **TLS and Transport Security** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** service. The service teaches building asynchronous network clients and servers in Netty—understanding `EventLoop`, `Channel`, pipelines/codecs, and TCP/UDP transport, while managing `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing without blocking the EventLoop. Within that scope, we learn how to use `SniHandler`, `SslContext`, `SslHandler`, and verify **SNI ↔ certificate ↔ HTTP authority** when serving multiple domains on Netty 4.1.x.

> **Core message:** SNI is used to *select a TLS context/certificate*, not as proof that a user owns a hostname or is authorized to call the application. After the TLS handshake, the server must still route and validate HTTP `Host` or HTTP/2 `:authority` per policy. Clients must **verify the certificate trust chain and hostname**, not merely send SNI. Passing one loopback connection does not prove a multi-domain setup is safe across proxies, ALPN, certificate rotation, and real load.

Examples use Java 11+ with Netty 4.1.x, defaulting to Java NIO and the JDK TLS provider to avoid requiring native TLS. Domains `api.example.test` and `chat.example.test` are lab examples, not live endpoints. Certificate/private key paths in code are configuration placeholders that must be provisioned cleanly in test environments. `SPECIAL_NOTE` for this lesson is empty, so no extra content constraints apply.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the certificate-selection problem when multiple hostnames share an HTTPS IP/port.
2. Describe SNI `server_name` in TLS `ClientHello`, when certificate selection occurs, and what SNI **does not** guarantee.
3. Distinguish SNI, TCP destination, TLS SNI hostname, HTTP/1.1 `Host`, HTTP/2 `:authority`, and TLS ALPN.
4. Compare a multi-SAN certificate, a wildcard certificate, and separate per-domain `SslContext` instances.
5. Select contexts using Netty's `SniHandler` with `Mapping<String, SslContext>` or `DomainNameMappingBuilder`.
6. Structure `ChannelPipeline` so SNI selection happens **before** HTTP decoders and never blocks the EventLoop.
7. Define policies for missing SNI, unrecognized SNI, or HTTP authority differing from SNI.
8. Configure clients to send proper SNI and enable hostname verification instead of trust-all.
9. Combine SNI with ALPN to choose HTTP/1.1 or HTTP/2 without conflating concepts.
10. Design certificate rotation/hot reload, security guardrails, metrics, and negative test cases.
11. Use `EmbeddedChannel` to test HTTP authority routing and TLS integration tests to verify real certificate selection.
12. Recognize risks of domain fronting, unknown-SNI fallback, wildcards/IDNs, mTLS, resource abuse, and certificate mismatches.

## 2. Why Does an HTTPS Server Need SNI?

Suppose two DNS records point to the same TCP listener:

```text
api.example.test  ─┐
                   ├─ 203.0.113.10:443 ── Netty HTTPS server
chat.example.test ─┘
```

Each domain may use a different certificate, different TLS settings, different ALPN options, or map to a separate tenant/virtual host. Before TLS is established, the server cannot read `GET /v1/users` or `Host: api.example.test`. If the listener always returned the `api.example.test` certificate, clients connecting to `chat.example.test` would fail with certificate hostname mismatch.

### 2.1. TLS Flow with SNI

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant N as Netty TCP Channel
    participant S as SniHandler
    participant T as SslHandler/Context
    participant H as HTTP handler
    C->>N: TCP connect 203.0.113.10:443
    C->>S: TLS ClientHello + SNI api.example.test
    S->>S: Select SslContext for api.example.test
    S->>T: Create SslHandler for context
    T-->>C: TLS handshake + corresponding certificate
    C->>C: Verify chain + hostname/SAN
    C->>H: HTTP GET /health + Host: api.example.test
    H->>H: Check HTTP authority against selected SNI
    H-->>C: HTTP response over TLS
```

`SniHandler` handles only TLS context selection. **The TLS handshake, client-side certificate verification, and HTTP authorization/routing are separate stages.**

### 2.2. What If There Is No SNI?

For a single-domain HTTPS listener, the server can use a default `SslContext`. For multiple domains, two policies exist:

- **Default certificate:** if `ClientHello` lacks SNI or sends an unrecognized name, the server chooses a default context. This improves compatibility with legacy clients, yet risks exposing the wrong certificate/virtual host unless HTTP routing is tightly guarded.
- **Strict SNI:** no valid matching domain → fail the handshake. This fits when tenants must stay isolated and no safe default host exists.

Never default to "missing SNI picks the first tenant" if that could let another tenant's requests reach the service. Exact TLS alerts/errors can vary by provider and how Netty handles mapping errors; test failure semantics rather than pinning a single alert string.

### 2.3. One Certificate Can Cover Multiple Domains

SNI **does not mandate** a separate certificate per hostname. One certificate can hold multiple Subject Alternative Names (SANs), such as:

```text
DNS:api.example.test
DNS:chat.example.test
DNS:admin.example.test
```

A single `SslContext` with that certificate can serve multiple domains if clients verify the SANs properly. HTTP authority checks and authorization remain mandatory to avoid cross-routing data between virtual hosts.

## 3. Distinguishing Domain Layers and Protocol Selection

| Element | When Available? | Meaning | Trusted as Identity? |
| --- | --- | --- | --- |
| DNS lookup | Before TCP | Maps domain name to IP | Not authentication evidence |
| TCP remote address | When socket opens | Connected IP and port | Does not prove hostname |
| TLS SNI `server_name` | `ClientHello` | Client *requests* a server name | No; client chooses arbitrary name |
| TLS certificate SAN | TLS handshake | DNS/IP identities asserted by certificate | Must verify trust + hostname on client |
| TLS ALPN | TLS handshake | Selects application protocol, e.g. `h2`/`http/1.1` | Not a domain name |
| HTTP/1.1 `Host` | After TLS | Target authority of HTTP request | Client-controlled; must validate |
| HTTP/2 `:authority` | HTTP/2 `HEADERS` | Request authority on a stream | Client-controlled; must validate |
| Reverse-proxy `Forwarded` | HTTP hop | Metadata forwarded by upstream proxy | Trust only authorized proxies |

SNI **is not** HTTP `Host`. A handcrafted HTTP client can send SNI `api.example.test` alongside HTTP `Host: chat.example.test`. Without clear routing boundaries, servers become exposed to **domain fronting**, cache poisoning, routing mismatches, or bypassing hostname-based controls.

### 3.1. Never Use SNI as Authorization

Never write:

```java
if ("admin.example.test".equals(sni)) {
    allowAdminActions();  // WRONG: SNI is client-controlled.
}
```

SNI is appropriate for **selecting certificates/contexts**, after which HTTP authority picks the application virtual host. **Authentication and authorization** must still rely on independent credentials and ACL/tenant policies.

### 3.2. SNI Does Not Make an HTTP Decoder Understand HTTPS

If raw TCP carries a TLS `ClientHello`, placing `HttpServerCodec` before `SslHandler` feeds TLS bytes to the HTTP parser and breaks it. Netty must inspect SNI and insert the TLS handler before HTTP decoding:

```text
Inbound:
TCP bytes
  ↓
SniHandler (inspects TLS ClientHello)
  ↓ (replaced by SslHandler for selected context)
SslHandler (TLS handshake/decryption)
  ↓
HTTP protocol selection (if ALPN)
  ↓
HttpServerCodec / HTTP2 codec
  ↓
HTTP authority validation + application
```

### 3.3. SNI Is Not ALPN

- SNI answers "**Which hostname determines the TLS configuration/certificate?**"
- ALPN answers "**After TLS, do we speak HTTP/1.1, HTTP/2, or another protocol?**"

One hostname can support both HTTP/1.1 and HTTP/2. Two hostnames can share the same ALPN set while holding different certificates. With HTTP/2 over TLS, clients normally advertise `h2` and `http/1.1`; the pipeline switches based on the negotiated ALPN rather than mistaking the SNI hostname for a protocol name.

## 4. SNI Mechanics in TLS `ClientHello`

SNI is the `server_name` TLS extension, commonly using type `host_name`. It travels in `ClientHello` so the server selects the certificate before sending handshake responses.

### 4.1. SNI and TLS 1.2/1.3

- Both TLS 1.2 and TLS 1.3 support SNI.
- In standard TLS without Encrypted ClientHello (ECH), SNI is normally visible in `ClientHello` even when using TLS 1.3.
- **TLS 1.3 does not hide SNI by default.** ECH is a separate mechanism with distinct client/server/DNS/proxy deployment requirements.
- SNI carries a DNS hostname and must never smuggle passwords, user IDs, or tenant secrets.
- Some clients connecting by IP literal omit SNI; fallback design must account for this.

Never assume SNI is encrypted on the wire; privacy requirements may call for ECH, proxies, or dedicated architectures.

### 4.2. Clients Can Spoof SNI Names

Any TCP client can connect to IP A and send `SNI: api.example.test` without owning that domain. SNI expresses **the client's requested server identity**, not client identity. The server's TLS certificate is what the client must verify; for mTLS, the server authenticates client certificates separately.

### 4.3. SNI Has Length and Syntax Limits

Valid DNS names must be normalized consistently, bounded in total length and per-label length, and free of userinfo, paths, or queries. Netty's `SniHandler` decodes SNI from the TLS handshake; applications should still use exact allowlists instead of arbitrary prefix matching or dynamic tenant paths from requests.

```text
Expected:
  api.example.test

Not the same name:
  api.example.test.attacker.invalid
  not-api.example.test
  api.example.test:8443
  https://api.example.test/
  api.example.test@attacker.invalid
```

SNI sends a hostname, **not a URL** or `host:port`.

## 5. TLS Certificates: SANs, Wildcards, Chains, and Private Keys

SNI only picks the context; the client still validates that the certificate inside that context matches the target hostname.

### 5.1. Subject Alternative Name (SAN)

Example certificate carrying:

```text
Subject Alternative Name:
  DNS:api.example.test
  DNS:chat.example.test
```

Clients reaching `api.example.test` accept the *hostname* when SAN matches. Other requirements still apply: trusted certificate chain, validity window, signatures/algorithms, key usage, revocation policies, and trust-store checks.

**Never substitute Common Name (CN) for SAN** when modern stacks rely on DNS SANs. Never write naive hostname verifiers using `endsWith`.

### 5.2. Wildcards Do Not Match Arbitrary Subdomain Depths

A certificate with `DNS:*.example.test` normally covers single-level hostnames like `api.example.test`, yet **does not automatically** cover `example.test` or `v2.api.example.test`. Wildcard rules depend on client verifiers and standards; test against real clients.

For unrelated DNS branches, multi-SAN certificates or separate certificates/contexts are often cleaner than wildcards.

### 5.3. SNI Mapping Does Not Fix Certificate Mismatches

If you map:

```text
api.example.test → cert containing only DNS:chat.example.test
```

Netty will still select that context and start the TLS handshake; any client with proper hostname verification will reject due to SAN mismatch. Never fix this with `-k`, trust-all, or disabling hostname checks. Fix **certificate selection or certificate data**.

### 5.4. Keys and Certificate Chains

Each server `SslContext` requires a matching certificate chain and private key:

- Certificate has accurate SANs and is within validity.
- Intermediate certificate chain is included properly (when using a CA chain).
- Private key matches the certificate's public key; stored securely with least privilege.
- TLS versions/ciphers/ALPN/mTLS policies match goals.
- Certificate reload/rotation supports rollback and error observability.
- Never log PEM private keys, key passwords, or session secrets.

## 6. Multi-Domain TLS Strategies

| Strategy | Advantages | Trade-offs |
| --- | --- | --- |
| Single multi-SAN certificate + one `SslContext` | Simple deployment, fewer TLS contexts | Adding/removing hostnames requires reissuance, shared key/trust boundary |
| Single wildcard certificate | Convenient for many single-level subdomains | Wildcard scope limits, shared private key across hosts |
| Multiple `SslContext`s chosen via SNI | Separate certificates and TLS settings per domain | Needs mapping, rotation, admission policies, observability |
| TLS termination at reverse proxy | Simpler Netty backend | Must track SNI/Host/ALPN across each hop and authenticate proxy |
| Dedicated IP/port per domain | No SNI needed for simple cert selection | Consumes listeners/IPs/ports and complicates operations |

### 6.1. When Should Each Tenant Have Its Own Context?

When tenants bring distinct certificates/keys, independent renewal schedules, different mTLS/CA rules, or isolated TLS policies, an SNI → `SslContext` map provides clear separation. However, **separating contexts does not automatically isolate** Channels, EventLoops, allocators, CPU/heap, or business authorization across tenants; independent quotas and ACLs are still required.

### 6.2. When to Use a Reverse Proxy?

When deployed behind a TLS-terminating CDN/ingress, browser SNI is handled by the proxy; the Netty backend may see plaintext HTTP or a fresh backend TLS connection with a different SNI. Never assume "Netty receives the browser's SNI" when TLS terminated upstream.

### 6.3. Never Use SNI for Arbitrary Blocking Business Lookups

Picking an SNI context is latency-sensitive during the TLS handshake. Never run blocking database queries or synchronous service discovery calls on the EventLoop. **Pre-build an immutable snapshot map**, then perform O(1)/bounded lookups during the handshake. If multi-tenant domains are provisioned dynamically, update snapshots asynchronously with a clear lifecycle.

## 7. Netty APIs for SNI

Key classes to know:

| Class | Role |
| --- | --- |
| `SslContext` | Configures TLS provider, cert/key, ciphers, ALPN, mTLS policy |
| `SslContextBuilder` | Builds client/server contexts |
| `SniHandler` | Reads `ClientHello` to pick `SslContext` by hostname, then installs `SslHandler` |
| `Mapping<String, SslContext>` | Interface selecting a context for an SNI name |
| `DomainNameMappingBuilder<SslContext>` | Builds hostname → context map with a default context, supporting Netty pattern matching |
| `SslHandler` | TLS handshake, encrypt/decrypt, SSL engine |
| `SniCompletionEvent` | Event reporting SNI selection result, hostname, and error (if any) |
| `SslHandshakeCompletionEvent` | TLS handshake completion/failure event |
| `ApplicationProtocolNegotiationHandler` | Selects HTTP codec from ALPN post-TLS |
| `HttpServerCodec` | HTTP/1.1 decoder/encoder after TLS |
| `Http2FrameCodec`/`Http2MultiplexHandler` | Handles HTTP/2 binary frames and streams when ALPN picks `h2` |

### 7.1. Two Common Mapping Choices

With a default context:

```java
SslContext defaultContext = /* default certificate */;
SslContext apiContext = /* api.example.test certificate */;
SslContext chatContext = /* chat.example.test certificate */;

DomainNameMapping<SslContext> mapping =
    new DomainNameMappingBuilder<SslContext>(defaultContext)
        .add("api.example.test", apiContext)
        .add("chat.example.test", chatContext)
        .build();

pipeline.addFirst("sni", new SniHandler(mapping));
```

**Warning:** `defaultContext` may also be chosen when the hostname is absent or unmatched. This is a **security policy decision**, not merely an API convenience.

With a policy accepting only configured hostnames, supply a `Mapping<String, SslContext>` and **refuse to return a context** for unknown names:

```java
Mapping<String, SslContext> strict = hostname -> {
    SslContext ctx = knownContexts.get(
        canonicalDnsName(hostname));
    if (ctx == null) {
        throw new IllegalArgumentException(
            "Unknown TLS server name");
    }
    return ctx;
};

pipeline.addFirst("sni", new SniHandler(strict));
```

`knownContexts` and `canonicalDnsName` are application configuration/methods built in the full example. When mapping fails, ensure the TLS handshake rejects and the Channel cleans up; **never** treat a lookup error as a signal to silently fall back to a default tenant.

### 7.2. `SniHandler` Sits at the Head of the TLS-Receiving Pipeline

```text
Child TCP Channel:
  SniHandler (initial TLS ClientHello processing)
  SniCompletionEvent observer
  HTTP codec (sees only TLS-decoded plaintext)
  HTTP handler

After selection:
  SslHandler (replaces SniHandler)
  SniCompletionEvent observer
  HTTP codec
  HTTP handler
```

Netty requires no hand-rolled TLS parser: `SniHandler` parses `ClientHello` properly and hands off to the selected context's `SslHandler`. Placing `HttpServerCodec` before SNI/TLS feeds raw TLS binary into the HTTP parser.

### 7.3. Selecting a Certificate Differs from Selecting an HTTP Route

Storing the SNI-selected hostname in a Channel attribute helps **cross-check routing**. Yet an attribute `selectedSni=api.example.test` never proves the client owns that domain or the user can call the API. After TLS, validate `Host`/`:authority`; on sensitive routes, enforce independent authentication and authorization.

## 8. Hostname Canonicalization: Preventing Tenant Misrouting

Hostnames must be normalized before lookup. Sample policy:

1. Accept only DNS hostnames—no URLs, paths, userinfo, or IP literals when serving DNS virtual hosts exclusively.
2. Convert IDNs to ASCII/Punycode using `java.net.IDN.toASCII` with appropriate flags.
3. Lowercase using `Locale.ROOT`.
4. Enforce a consistent policy on FQDN trailing dots.
5. Bound total length (typically max 253 characters in presentation form without trailing dot).
6. Check each label is non-empty, at most 63 octets, and free of invalid characters.
7. Match hostnames against an **exact allowlist**; if wildcard tenants are supported, use reviewed rules rather than arbitrary `endsWith`.
8. If canonicalization fails, reject; never coerce malformed input into a default domain.

### 8.1. Java Helper for DNS-Only Demo

```java
import java.net.IDN;
import java.util.Locale;

static String canonicalDnsName(String input) {
    if (input == null || input.isEmpty()
            || input.length() > 253) {
        return null;
    }

    // Demo policy: reject trailing/leading dots instead of stripping silently
    // so every name has one canonical form that is easy to audit.
    if (input.endsWith(".") || input.startsWith(".")) {
        return null;
    }

    try {
        String ascii = IDN.toASCII(
            input, IDN.USE_STD3_ASCII_RULES)
            .toLowerCase(Locale.ROOT);

        if (ascii.length() > 253 || ascii.isEmpty()) {
            return null;
        }
        for (String label : ascii.split("\\.", -1)) {
            if (label.isEmpty() || label.length() > 63) {
                return null;
            }
        }
        return ascii;
    } catch (IllegalArgumentException invalid) {
        return null;
    }
}
```

This is the **demo's strict DNS-only policy**, not a complete RFC IDNA implementation. In production involving IDNA2008/UTS #46, trailing dots, Unicode confusables, public-suffix rules, or legacy underscore names, design and test normalization consistently across CA, client, proxy, and backend. Never relax the allowlist "just to make it run" without risk review.

### 8.2. Why Avoid `endsWith`?

```java
if (host.endsWith("example.test")) {
    // Would accept "notexample.test".
}
```

Even `endsWith(".example.test")` fails to capture single-level certificate wildcards, IDNA/homograph attacks, tenant ownership, or public-suffix limits. With two known domains, exact mapping is simpler and far less error-prone.

## 9. Pipeline Design for Multi-Hostname HTTPS

Suppose a Netty server on `127.0.0.1:8443` serves two virtual hosts:

```text
api.example.test
  → API SslContext (SAN: api.example.test)
  → GET /health → "api"
chat.example.test
  → Chat SslContext (SAN: chat.example.test)
  → GET /health → "chat"
```

Both share one listener, NIO `EventLoopGroup`, and HTTP/1.1 codec. When SNI is selected, we record the hostname in a Channel attribute via `SniCompletionEvent`, and the HTTP handler checks the `Host` authority against SNI. Flow:

```mermaid
flowchart TD
    A["TLS ClientHello"] --> B{"SNI DNS name in allowlist?"}
    B -->|"No"| X["Reject TLS handshake + close"]
    B -->|"Yes"| C["SniHandler selects SslContext"]
    C --> D["SslHandler TLS handshake"]
    D --> E{"Client verifies certificate SAN/trust?"}
    E -->|"No"| Y["Client drops connection"]
    E -->|"Yes"| F["HttpServerCodec parses request"]
    F --> G{"Host authority valid and matches SNI?"}
    G -->|"No"| Z["HTTP 400 or 421 + close"]
    G -->|"Yes"| H["Route to right virtual host"]
    H --> I["Authentication + tenant authorization"]
    I --> J["HTTP response over TLS"]
```

### 9.1. `421 Misdirected Request`

If TLS negotiated SNI `api.example.test` yet HTTP arrives with `Host: chat.example.test`, the application must never accidentally serve Chat data. A clear approach is returning **HTTP `421 Misdirected Request`** and closing the Channel. Status 421 specifically addresses requests directed to a server/connection not configured to serve the target authority; servers may also choose another appropriate rejection. For syntactically invalid HTTP `Host` headers, `400 Bad Request` is more appropriate.

This represents the **strict one-SNI-per-connection policy** for this lesson. HTTP/2 permits connection coalescing under specific conditions; applications intentionally supporting coalescing must design matching certificate/authority/routing policies rather than applying a blanket SNI=authority rule everywhere.

### 9.2. SNI Lookups Must Be Non-Blocking

Never look up certificates by querying a database or reading PEM files from disk per handshake. At startup or during rotation, load and test `SslContext` instances off the request path; during handshakes, look up an immutable snapshot. For dynamic multi-tenant provisioning, have a background control plane swap maps atomically without blocking the `EventLoop`.

### 9.3. One TLS Session Per Channel, Many HTTP Requests

With HTTP/1.1 keep-alive, multiple requests share a single TLS connection; the certificate selected during the handshake **does not change per HTTP `Host`**. If a client sends a subsequent request with a different `Host` on the same connection, the handler must enforce policy on every request. With HTTP/2 multiplexing, many streams share one TLS connection, and `:authority` must be validated **per stream**.


## 10. Netty Server Example: Multiple TLS Certificates on One Port

The server below selects one of two `SslContext` instances via TLS SNI:

- `api.example.test` uses the API certificate and key.
- `chat.example.test` uses the Chat certificate and key.
- Other names or `ClientHello` messages omitting SNI are rejected at lookup.
- After selection, `SelectedSniRecorder` saves the selected name in `Channel.attr`.
- `VirtualHostHandler` serves HTTP requests only when HTTP `Host` is valid and **matches SNI**; otherwise it returns `400` or `421`.
- `GET /health` returns body `api` or `chat`, solely to prove virtual-host routing without business logic.
- No blocking APIs run inside TLS/HTTP handlers.
- The demo listens on `127.0.0.1:8443` (do not expose to the Internet without hardening).

Code uses the JDK TLS provider and **requires neither Epoll nor native OpenSSL**. Certificate files are provisioned externally—either test-CA lab certificates or valid production certificates. **Never** embed PEM private keys in source code.

### 10.1. `MultiDomainTlsServer.java`

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.ssl.SniCompletionEvent;
import io.netty.handler.ssl.SniHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;
import io.netty.util.AttributeKey;
import io.netty.util.Mapping;

import java.io.File;
import java.net.IDN;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Map;

public final class MultiDomainTlsServer {
    static final int PORT = 8443;
    static final AttributeKey<String> SELECTED_SNI =
        AttributeKey.valueOf("demo.tls.selected-sni");

    // DNS-only strict policy for the demo.
    static String canonicalDnsName(String raw) {
        if (raw == null || raw.isEmpty()
                || raw.length() > 253
                || raw.startsWith(".")
                || raw.endsWith(".")) {
            return null;
        }
        try {
            String ascii = IDN.toASCII(
                    raw, IDN.USE_STD3_ASCII_RULES)
                .toLowerCase(Locale.ROOT);
            if (ascii.isEmpty() || ascii.length() > 253) {
                return null;
            }
            for (String label : ascii.split("\\.", -1)) {
                if (label.isEmpty() || label.length() > 63) {
                    return null;
                }
            }
            return ascii;
        } catch (IllegalArgumentException invalid) {
            return null;
        }
    }

    // Accept only Host formatted as DNS or DNS:8443.
    // Never treat raw HTTP Host as a trusted tenant identity.
    static String hostFromAuthority(String raw) {
        if (raw == null || raw.length() > 512
                || raw.isBlank()) {
            return null;
        }
        try {
            URI uri = URI.create("https://" + raw);
            if (uri.getHost() == null
                    || uri.getRawUserInfo() != null
                    || uri.getRawQuery() != null
                    || uri.getRawFragment() != null
                    || (uri.getRawPath() != null
                        && !uri.getRawPath().isEmpty())) {
                return null;
            }

            int port = uri.getPort();
            if (port != -1 && port != PORT) {
                return null;
            }

            String host = canonicalDnsName(uri.getHost());
            if (host == null) {
                return null;
            }

            // URI parser must not skip odd syntax:
            // permit only exact DNS or DNS:8443.
            String authority = uri.getRawAuthority();
            String expected = uri.getHost()
                + (port == -1 ? "" : ":" + port);
            if (!expected.equalsIgnoreCase(authority)) {
                return null;
            }
            return host;
        } catch (IllegalArgumentException invalid) {
            return null;
        }
    }

    private static SslContext serverContext(
            File chain, File privateKey) throws Exception {
        return SslContextBuilder
            .forServer(chain, privateKey)
            .sslProvider(SslProvider.JDK)
            .protocols("TLSv1.3", "TLSv1.2")
            .build();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            System.err.println(
                "Usage: java MultiDomainTlsServer "
                + "api-chain.pem api-key.pem "
                + "chat-chain.pem chat-key.pem");
            return;
        }

        SslContext api = serverContext(
            new File(args[0]), new File(args[1]));
        SslContext chat = serverContext(
            new File(args[2]), new File(args[3]));

        Map<String, SslContext> contexts = Map.of(
            "api.example.test", api,
            "chat.example.test", chat
        );

        // Fast lookup on EventLoop. No file reads,
        // no DB queries, no cert loading per ClientHello.
        Mapping<String, SslContext> strict = hostname -> {
            String dns = canonicalDnsName(hostname);
            if (dns == null) {
                throw new IllegalArgumentException(
                    "Invalid TLS SNI hostname");
            }
            SslContext selected = contexts.get(dns);
            if (selected == null) {
                throw new IllegalArgumentException(
                    "Unknown TLS SNI hostname");
            }
            return selected;
        };

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        try {
            Channel listening = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(
                    new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            // Each Channel gets a stateful SniHandler.
                            ch.pipeline()
                                .addLast("sni", new SniHandler(strict))
                                .addLast("capture",
                                    new SelectedSniRecorder())
                                .addLast("http",
                                    new HttpServerCodec(
                                        4096, 8192, 8192))
                                .addLast("aggregate",
                                    new HttpObjectAggregator(
                                        8 * 1024))
                                .addLast("virtual-host",
                                    new VirtualHostHandler());
                        }
                    })
                .bind("127.0.0.1", PORT)
                .sync() // Wait only on main thread.
                .channel();

            System.out.println(
                "TLS multi-domain demo on 127.0.0.1:" + PORT);
            listening.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    // Receives SNI selection result event from SniHandler.
    static final class SelectedSniRecorder
            extends ChannelInboundHandlerAdapter {
        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof SniCompletionEvent) {
                SniCompletionEvent sni =
                    (SniCompletionEvent) evt;
                if (sni.isSuccess()) {
                    String canonical =
                        canonicalDnsName(sni.hostname());
                    ctx.channel()
                        .attr(SELECTED_SNI).set(canonical);
                }
            }
            ctx.fireUserEventTriggered(evt);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Never log raw credentials or full TLS input.
            System.err.println(
                "TLS/HTTP pipeline failure: "
                + cause.getClass().getSimpleName());
            ctx.close();
        }
    }

    static final class VirtualHostHandler
            extends SimpleChannelInboundHandler<FullHttpRequest> {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, FullHttpRequest req) {
            if (!req.decoderResult().isSuccess()) {
                respond(ctx,
                    HttpResponseStatus.BAD_REQUEST,
                    "Malformed request", false);
                return;
            }

            // No trusted SNI on Channel → do not route.
            String sni =
                ctx.channel().attr(SELECTED_SNI).get();
            if (sni == null) {
                respond(ctx,
                    HttpResponseStatus.valueOf(421),
                    "Unknown TLS authority", false);
                return;
            }

            // HTTP/1.1 requires Host; reject duplicates.
            java.util.List<String> hostValues =
                req.headers().getAll(HttpHeaderNames.HOST);
            if (hostValues.size() != 1) {
                respond(ctx, HttpResponseStatus.BAD_REQUEST,
                    "Invalid Host", false);
                return;
            }

            String host = hostFromAuthority(hostValues.get(0));
            if (host == null) {
                respond(ctx, HttpResponseStatus.BAD_REQUEST,
                    "Invalid Host", false);
                return;
            }

            if (!sni.equals(host)) {
                respond(ctx, HttpResponseStatus.valueOf(421),
                    "Misdirected Request", false);
                return;
            }

            if (req.method() != HttpMethod.GET
                    || !"/health".equals(req.uri())) {
                respond(ctx, HttpResponseStatus.NOT_FOUND,
                    "Not found", false);
                return;
            }

            // Demo: route only to selected host;
            // production still needs authN/authZ and tenant quotas.
            boolean keepAlive = HttpUtil.isKeepAlive(req);
            respond(ctx, HttpResponseStatus.OK,
                "api.example.test".equals(sni) ? "api" : "chat",
                keepAlive);
        }

        private static void respond(
                ChannelHandlerContext ctx,
                HttpResponseStatus status,
                String message,
                boolean keepAlive) {
            byte[] payload =
                message.getBytes(StandardCharsets.UTF_8);
            FullHttpResponse response =
                new DefaultFullHttpResponse(
                    HttpVersion.HTTP_1_1, status,
                    Unpooled.wrappedBuffer(payload));

            response.headers().set(
                HttpHeaderNames.CONTENT_TYPE,
                "text/plain; charset=utf-8");
            HttpUtil.setContentLength(response, payload.length);
            HttpUtil.setKeepAlive(response, keepAlive);

            ChannelFuture write = ctx.writeAndFlush(response);
            write.addListener(keepAlive
                ? ChannelFutureListener.CLOSE_ON_FAILURE
                : ChannelFutureListener.CLOSE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }
}
```

### 10.2. Why Check the Domain Name Twice?

First, `SniHandler` chooses the certificate from TLS `ClientHello`. Second, `VirtualHostHandler` validates every HTTP request to ensure the target authority is allowed on that connection. You cannot omit the second check assuming "TLS picked the right cert so the request must target the right tenant."

A custom client can send `SNI=api.example.test` and then send `Host: chat.example.test`. Certificate validation does not prevent a client from sending a different `Host` inside the encrypted stream; that belongs to server-side routing enforcement.

### 10.3. Why Use `SniCompletionEvent`?

`SniHandler` can replace itself with `SslHandler` in the pipeline after parsing `ClientHello`. Therefore, application handlers should never assume `pipeline.get(SniHandler.class).hostname()` remains available. `SniCompletionEvent` and a Channel attribute capture the SNI selection decision at the right phase.

The event reports only *context selection*; it **does not** mean the TLS handshake succeeded, the peer authenticated, or the client trusted the certificate. To observe the TLS handshake itself, use `SslHandshakeCompletionEvent`/`SslHandler.handshakeFuture()` and track causes/states independently.

### 10.4. Why Not Store Raw Tokens in `Channel.attr`?

In this example, `SELECTED_SNI` stores a normalized hostname (not a secret). In real applications, never store raw bearer tokens or private keys in Channel attributes. With client authentication, store only the verified identity/principal and minimal metadata, and clean up resources on `channelInactive`.

### 10.5. Why Not Mix an NIO Group with an Epoll Channel?

This example pairs `NioEventLoopGroup` with `NioServerSocketChannel` from the same transport family. If switching to native Epoll/KQueue, match both `EventLoopGroup` and `Channel` to the same family and verify native availability and dependencies; SNI/TLS logic remains an independent layer above I/O transport.

### 10.6. Additions Needed Before Production

- TLS 1.2 cipher policy, TLS 1.3 suites, handshake timeouts, and rate limits.
- Trust chains, certificate SANs, expiration tracking, and OCSP/revocation policies per PKI.
- TLS certificate context lifecycle and rotation.
- HTTP header limits, request body caps, and read/write timeouts.
- mTLS/client identity if required by the application.
- HTTP authentication, authorization, and tenant isolation.
- Redacted access logs and metrics keyed only by allowlisted virtual hosts.
- Integration tests for hostname verification, cross-SNI `Host`, unknown SNI, and keep-alive.
- If adding ALPN, select HTTP/1.1/HTTP/2 codecs cleanly.
- Bounded connection/session counts, CPU/memory budgets, and outbound queues.
- Monitoring and rollback when a domain certificate fails.

## 11. Configuring the TLS Client: Sending SNI and Enforcing Hostname Verification

A proper HTTPS client must:

1. Connect to an IP/port (resolved by DNS or `--resolve`).
2. Send **SNI matching the expected server DNS hostname**.
3. Receive the certificate and **verify the trust chain plus SAN/hostname**.
4. Send HTTP requests with matching `Host`/`:authority` only after a valid handshake.

### 11.1. Client SSL Context Without Trust-All

```java
SslContext clientTls = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .trustManager(new File("lab-ca.pem"))
    .build();
```

`lab-ca.pem` is the test CA certificate so the client trusts demo certificates per policy. In production, use a managed trust store or proper chain; never switch to `InsecureTrustManagerFactory` or disable hostname checks just to make tests pass.

### 11.2. Specifying SNI and Hostname Verification with JDK `SSLEngine`

When using the JDK TLS provider with Java 11+:

```java
SslHandler tls = clientTls.newHandler(
    channel.alloc(), "api.example.test", 8443);

javax.net.ssl.SSLEngine engine = tls.engine();
javax.net.ssl.SSLParameters params =
    engine.getSSLParameters();

// DNS name sent inside TLS ClientHello.
params.setServerNames(java.util.Collections.singletonList(
    new javax.net.ssl.SNIHostName("api.example.test")));

// Require HTTPS-style hostname verification.
params.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(params);

channel.pipeline().addFirst("tls", tls);
```

Two independent settings: `setServerNames` sets **the name sent in SNI**, while `setEndpointIdentificationAlgorithm("HTTPS")` enables **hostname verification** inside the TLS engine under HTTPS rules. Passing peer host to `newHandler(allocator, host, port)` is helpful, yet when security policy matters you must verify endpoint identification and SNI behavior on the actual provider.

**Never** set SNI to an IP literal when connecting by IP address; SNI `host_name` is strictly for DNS names. You can connect TCP to loopback while setting TLS peer name/SNI to the target DNS hostname and verifying the certificate for that hostname.

## 12. Netty Client Example Selecting Hostnames Over Loopback

The following client connects to `127.0.0.1:8443` while deliberately sending TLS SNI and HTTP `Host` for `api.example.test` or `chat.example.test`. It trusts certificates signed by `lab-ca.pem` and enables HTTPS hostname verification. Binding a DNS TLS name while connecting TCP to an IP is useful for testing multiple virtual hosts without modifying real DNS.

### 12.1. `MultiDomainTlsClient.java`

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class MultiDomainTlsClient {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println(
                "Usage: java MultiDomainTlsClient "
                + "lab-ca.pem api.example.test|chat.example.test");
            return;
        }

        String hostname = args[1];
        if (!"api.example.test".equals(hostname)
                && !"chat.example.test".equals(hostname)) {
            throw new IllegalArgumentException(
                "Unknown lab hostname");
        }

        SslContext ssl = SslContextBuilder.forClient()
            .sslProvider(SslProvider.JDK)
            .trustManager(new File(args[0]))
            .build();

        EventLoopGroup group = new NioEventLoopGroup(1);
        CompletableFuture<String> result =
            new CompletableFuture<>();
        Channel channel = null;

        try {
            channel = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        SslHandler tls = ssl.newHandler(
                            ch.alloc(), hostname, 8443);

                        SSLEngine engine = tls.engine();
                        SSLParameters parameters =
                            engine.getSSLParameters();
                        parameters.setServerNames(
                            Collections.singletonList(
                                new SNIHostName(hostname)));
                        parameters.setEndpointIdentificationAlgorithm(
                            "HTTPS");
                        engine.setSSLParameters(parameters);

                        ch.pipeline()
                            .addLast("tls", tls)
                            .addLast("http", new HttpClientCodec())
                            .addLast("aggregate",
                                new HttpObjectAggregator(
                                    8 * 1024))
                            .addLast("app",
                                new ResponseHandler(result));
                    }
                })
                .connect("127.0.0.1", 8443)
                .sync() // Wait for connect only on main thread.
                .channel();

            FullHttpRequest req = new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1,
                HttpMethod.GET, "/health");
            req.headers().set(
                HttpHeaderNames.HOST, hostname + ":8443");
            HttpUtil.setKeepAlive(req, false);
            HttpUtil.setContentLength(req, 0);

            channel.writeAndFlush(req).addListener(write -> {
                if (!write.isSuccess()) {
                    result.completeExceptionally(write.cause());
                    write.channel().close();
                }
            });

            String body = result.get(10, TimeUnit.SECONDS);
            System.out.println("Response body: " + body);
        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class ResponseHandler
            extends SimpleChannelInboundHandler<FullHttpResponse> {
        private final CompletableFuture<String> result;

        ResponseHandler(CompletableFuture<String> result) {
            this.result = result;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx,
                FullHttpResponse response) {
            if (!response.decoderResult().isSuccess()) {
                result.completeExceptionally(
                    new IllegalArgumentException(
                        "Malformed HTTP response"));
                ctx.close();
                return;
            }

            if (response.status().code() != 200) {
                result.completeExceptionally(
                    new IllegalStateException(
                        "HTTP status " + response.status()));
                return;
            }

            // SimpleChannelInboundHandler releases response
            // after callback; copy to String immediately.
            result.complete(response.content().toString(
                StandardCharsets.UTF_8));
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (!result.isDone()) {
                result.completeExceptionally(
                    new java.nio.channels.ClosedChannelException());
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            result.completeExceptionally(cause);
            ctx.close();
        }
    }
}
```

### 12.2. Expectations

```text
Client to 127.0.0.1:8443, TLS SNI api.example.test:
  certificate SAN api.example.test verified
  HTTP Host api.example.test:8443
  response 200, body "api"

Client to 127.0.0.1:8443, TLS SNI chat.example.test:
  certificate SAN chat.example.test verified
  HTTP Host chat.example.test:8443
  response 200, body "chat"
```

If the API certificate is invalid for `api.example.test` or untrusted by the CA file, **the client must fail during the TLS handshake**—never fix it by disabling trust or hostname verification.

### 12.3. Client Must Still Control TLS Handshake Failures

In real production code, observe `SslHandler.handshakeFuture()` and `SslHandshakeCompletionEvent`, configure handshake timeouts, and classify `certificate_unknown`, `unknown_ca`, hostname mismatch, and ALPN mismatch errors. The demo uses `CompletableFuture`/deadline and `exceptionCaught` for brevity; do not mistake it for a full production client with retry policies, resolvers/caches, pooling, tracing, and circuit breakers.

### 12.4. Right SNI Yet Wrong Host

If you keep TLS SNI `api.example.test` yet change HTTP `Host` to `chat.example.test:8443`, the client still finishes TLS with the API cert; the server must return `421 Misdirected Request`. This is a vital test proving TLS certificate selection and HTTP virtual-host routing are not conflated.

## 13. Testing Real TLS with `curl` and OpenSSL

`EmbeddedChannel` helps test handler logic, yet **cannot replace handshakes against a real peer**. Use a loopback listener and certificates signed by a lab CA, then inspect certificates, SNI, and HTTP `Host`.

### 13.1. `curl --resolve` Preserves SNI and Hostname

Assuming `lab-ca.pem` trusts the certificates of both virtual hosts:

```bash
# Connects to 127.0.0.1 while keeping URL hostname api.example.test.
# SNI and hostname verification still use api.example.test.
curl -v \
  --resolve api.example.test:8443:127.0.0.1 \
  --cacert lab-ca.pem \
  https://api.example.test:8443/health

# Second virtual host on the exact same TCP port.
curl -v \
  --resolve chat.example.test:8443:127.0.0.1 \
  --cacert lab-ca.pem \
  https://chat.example.test:8443/health
```

Expected bodies are `api` and `chat` respectively, with valid SSL certificate chains and SANs matching the URL hostnames.

**Never use `curl -k` as proof of success.** `-k` disables verification; it hides certificate SAN, trust chain, or expiry defects that this lesson exists to catch. When the lab CA is not configured yet, fix the trust setup rather than disabling validation.

### 13.2. `openssl s_client` Checks Handshake Only

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -CAfile lab-ca.pem \
  -showcerts

openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername chat.example.test \
  -verify_hostname chat.example.test \
  -CAfile lab-ca.pem \
  -showcerts
```

Inspect `Verify return code`, SANs, certificate chains, and TLS version/cipher. `openssl s_client` is a TLS diagnostic tool and does not automatically send an HTTP request when invoked as above.

### 13.3. Testing Missing SNI or Unknown SNI

```bash
# Depending on OpenSSL version support for -noservername:
openssl s_client \
  -connect 127.0.0.1:8443 \
  -noservername \
  -CAfile lab-ca.pem

# Choose an SNI absent from the strict mapping:
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername unknown.example.test \
  -CAfile lab-ca.pem
```

With strict mapping, neither scenario **may** reach a valid API/Chat route. Observe handshake failure/closure; never assert exact TLS alert text tied to a single provider.

### 13.4. Do Not Misuse `-resolve`

`curl --resolve` overrides only DNS resolution for a hostname+port; it **does not** change the URL authority. To test SNI/Host mismatches, use the Netty client separating SNI and Host or an HTTP/TLS test client allowing independent configuration of both. Distinguish clearly between "host to connect to" and "hostname to verify in certificate."

## 14. Testing the HTTP Authority Gate with `EmbeddedChannel`

`VirtualHostHandler` should be unit-tested independently: once an SNI is selected, an HTTP request routes only to that same hostname. This test **simulates the selected SNI event**, not a TLS `ClientHello` or certificate negotiation.

### 14.1. `VirtualHostEmbeddedTest.java`

Place the test in the same package as `MultiDomainTlsServer` to access package-private nested classes.

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.ssl.SniCompletionEvent;

public final class VirtualHostEmbeddedTest {
    static FullHttpRequest request(String host) {
        FullHttpRequest r = new DefaultFullHttpRequest(
            HttpVersion.HTTP_1_1, HttpMethod.GET, "/health");
        if (host != null) {
            r.headers().set(HttpHeaderNames.HOST, host);
        }
        return r;
    }

    static void check(String sni, String host,
                      int expectedStatus, String expectedBody) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new MultiDomainTlsServer.SelectedSniRecorder(),
            new MultiDomainTlsServer.VirtualHostHandler());

        try {
            if (sni != null) {
                // Synthetic event: tests routing after SNI only,
                // does NOT prove certificate selection.
                ch.pipeline().fireUserEventTriggered(
                    new SniCompletionEvent(sni));
            }

            FullHttpRequest input = request(host);
            ch.writeInbound(input);

            FullHttpResponse out = ch.readOutbound();
            if (out == null) {
                throw new AssertionError("Missing HTTP response");
            }
            try {
                if (out.status().code() != expectedStatus) {
                    throw new AssertionError(
                        "Wrong status: " + out.status());
                }
                String body = out.content().toString(
                    java.nio.charset.StandardCharsets.UTF_8);
                if (!expectedBody.equals(body)) {
                    throw new AssertionError(
                        "Wrong response body: " + body);
                }
            } finally {
                // readOutbound transfers ownership to test.
                out.release();
            }

            if (input.refCnt() != 0) {
                throw new AssertionError(
                    "Inbound FullHttpRequest was not released");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        check("api.example.test", "api.example.test:8443",
              200, "api");
        check("chat.example.test", "chat.example.test:8443",
              200, "chat");

        // SNI differs from Host: never misroute across tenants.
        check("api.example.test", "chat.example.test:8443",
              421, "Misdirected Request");

        // Missing or malformed Host.
        check("api.example.test", null,
              400, "Invalid Host");

        // Missing selected SNI.
        check(null, "api.example.test:8443",
              421, "Unknown TLS authority");

        System.out.println("Virtual-host routing checks passed");
    }
}
```

### 14.2. Invariants Proven by the Test

- The same `/health` URI returns the matching virtual host body per selected SNI.
- SNI=API with Host=Chat is rejected with `421`.
- Missing Host → `400`.
- Missing selected SNI → not routed, returns `421`.
- `SimpleChannelInboundHandler<FullHttpRequest>` auto-releases the inbound request; the test asserts `refCnt()==0`.
- The test owns outbound `FullHttpResponse` after `readOutbound()` and releases it exactly once.

### 14.3. Limitation: Does Not Test Real Certificates

`SniCompletionEvent` in this test is **synthetically fired**. It does not prove Netty's `SniHandler` parsed `ClientHello` or chose a certificate with the right SAN. Real socket TLS integration tests using a client/CA as in section 13 are required to verify the full data path. Avoid reporting "SNI integration PASS" solely from attribute tests.

### 14.4. Testing Multiple HTTP Requests on One Channel

In production pipelines with keep-alive, selected SNI is **per connection** while `Host` is **per request**. Advanced tests should send two requests on one Channel with SNI=API: the first with Host=API (succeeds), the second with Host=Chat. The server must reject the second request rather than caching the first request's route unconditionally.


## 15. Combining SNI and ALPN: HTTP/1.1 and HTTP/2 on the Same TLS Listener

When a server supports HTTP/2 over TLS, `SniHandler` and ALPN cooperate yet answer **two different questions**: SNI picks the context/certificate by DNS name; ALPN picks the application protocol such as `h2` or `http/1.1`; the application then installs the right HTTP codec and checks authority/authorization per request or stream.

```mermaid
flowchart TD
    A["TLS ClientHello"] --> B["SniHandler selects SslContext"]
    B --> C["SslHandler TLS/ALPN"]
    C --> D{"Selected protocol"}
    D -->|"http/1.1"| E["HttpServerCodec + Host validation"]
    D -->|"h2"| F["Http2FrameCodec + MultiplexHandler"]
    F --> G["Per-stream :authority validation"]
    E --> H["Business + tenant ACL"]
    G --> H
```

### 15.1. ALPN Must Live Inside the Server TLS Context

Partial configuration example for one hostname:

```java
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;
import java.io.File;

SslContext apiContext = SslContextBuilder
    .forServer(new File("api-chain.pem"),
               new File("api-key.pem"))
    .sslProvider(SslProvider.JDK)
    .applicationProtocolConfig(
        new ApplicationProtocolConfig(
            ApplicationProtocolConfig.Protocol.ALPN,
            ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
            ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
            ApplicationProtocolNames.HTTP_2,
            ApplicationProtocolNames.HTTP_1_1))
    .build();
```

This is a **configuration illustration**, not a standalone Java file; the server in section 10 speaks HTTP/1.1 only and has not enabled HTTP/2. To run `h2`, confirm JDK/provider ALPN support, attach `ApplicationProtocolNegotiationHandler` after TLS, and install `Http2FrameCodec`/`Http2MultiplexHandler` when `h2` is negotiated. Never feed HTTP/2 frames through `HttpServerCodec`.

### 15.2. Validating HTTP/2 `:authority`

HTTP/2 uses the `:authority` pseudo-header per stream. Depending on pipeline design, read `Http2Headers.authority()` directly or inspect how `Http2StreamFrameToHttpObjectCodec` maps it into HTTP objects. Never assume every adapter translates `:authority` identically to HTTP/1.1 `Host`.

```text
TLS SNI api.example.test:
  Stream 1 :authority api.example.test  → route if authorized
  Stream 3 :authority chat.example.test → 421 per strict demo
```

**Important exception:** HTTP/2 allows reusing/coalescing TLS connections across multiple origins under strict rules tied to certificate SANs and server authority. The demo's SNI=authority rule is a conservative baseline, not an absolute ban for all HTTP/2 deployments. Any server permitting coalescing must **prove authority** to serve another domain alongside SNI without breaking tenant ACLs, caches, routing, or header/connection state; `421 Misdirected Request` remains the right response when unable to serve.

### 15.3. ALPN Does Not Prove Tenant Identity

ALPN `h2` means both sides agreed on HTTP/2, not which tenant the client belongs to or which streams are permitted. Authentication and authorization must still run independently, especially across multiplexed connections.

### 15.4. HTTP/3 Does Not Use TCP `SniHandler` This Way

HTTP/3 uses QUIC/TLS 1.3 over UDP. QUIC still carries server name and ALPN info, yet you cannot simply plug this TCP `SniHandler` and `SslHandler` into `NioDatagramChannel`. It requires a dedicated QUIC/HTTP/3 stack, matching versions/native dependencies, and separate testing.

## 16. SNI and mTLS for Multiple Domains

SNI lets the server pick TLS contexts with distinct client-authentication policies:

```text
api.example.test:
  Server certificate A, HTTP bearer/session auth

internal.example.test:
  Server certificate B, requires mTLS client certificate
  Separate internal CA trust, certificate→principal mapping
```

Example configuration (include necessary imports in source):

```java
SslContext internal = SslContextBuilder
    .forServer(new File("internal-chain.pem"),
               new File("internal-key.pem"))
    .sslProvider(SslProvider.JDK)
    .trustManager(new File("trusted-client-ca.pem"))
    .clientAuth(ClientAuth.REQUIRE)
    .build();
```

`ClientAuth` is `io.netty.handler.ssl.ClientAuth`. In real systems, client certificates still require verification, identity mapping, revocation/policy enforcement, and application authorization; holding a certificate from a trusted CA **never grants blanket permission** to call all APIs.

### 16.1. mTLS Policy Is Chosen During the Handshake

The server must know whether to demand a client certificate **before the handshake finishes**. SNI helps choose that mTLS-enabled context. Never wait for HTTP `Host` and try to switch an already-handshaken connection to `mTLS REQUIRE`.

### 16.2. Proxies Change Client Identity Boundaries

If a proxy terminates mTLS and forwards client-cert metadata in internal headers, the backend must trust those headers only when the proxy→backend link is authenticated and the proxy strips/overwrites client-supplied values. SNI, `Host`, and `X-Client-Cert` are distinct signals requiring explicit trust boundaries.

## 17. Certificate Rotation and Updating SNI Mappings

Multi-domain listeners hold multiple certificates that expire and rotate independently. Never reload PEMs **per `ClientHello`**, because disk I/O and `SslContext` creation can block the EventLoop, burn CPU, and leak TLS engines.

### 17.1. Changes Requiring Management

- Renewing certificates and rotating intermediate chains/CAs.
- Rotating private keys or revoking compromised keys.
- Adding/removing hostnames/tenants; updating mappings and certificate SANs.
- Updating ciphers/TLS versions, ALPN policies, or mTLS trust.
- Replacing wildcard certificates with SAN/tenant-specific certificates.
- Verifying certificates at every edge/proxy hop.

### 17.2. Safe Update Pattern

```mermaid
flowchart LR
    A["Cert rotation event"] --> B["Off-EventLoop: load/validate PEM"]
    B --> C["Build new SslContext"]
    C --> D["Canary TLS cert/SAN test"]
    D --> E["Atomic mapping snapshot swap"]
    E --> F["New TLS handshakes use new context"]
    E --> G["Existing SSL engines remain active"]
    G --> H["Retire old context when safe"]
```

Conceptual snippet for a validated map:

```java
AtomicReference<Map<String, SslContext>> live =
    new AtomicReference<>(initialValidatedContexts);

Mapping<String, SslContext> resolver = hostname -> {
    String dns = canonicalDnsName(hostname);
    if (dns == null) {
        throw new IllegalArgumentException("Invalid SNI");
    }
    SslContext chosen = live.get().get(dns);
    if (chosen == null) {
        throw new IllegalArgumentException("Unknown SNI");
    }
    return chosen;
};

// Only after validating new data/certificates:
live.set(Map.copyOf(newValidatedContexts));
```

Names like `initialValidatedContexts` and `newValidatedContexts` belong to the application's control plane, not built-in Netty utilities.

### 17.3. Never Release Native Contexts Before It Is Safe

`AtomicReference.set` **does not** complete resource lifecycle cleanup. With native `ReferenceCountedOpenSslContext`, you must guard in-flight lookups, SSL engines still using the old context, cancellation/handshake races, and exact retain/release semantics of your Netty version. Never blindly call `old.release()` immediately after swapping. Use a state manager with reference ownership and safe retirement.

JDK contexts also require cache/old-instance management when tenant counts are large, even without native OpenSSL reference counting.

### 17.4. Existing Connections Do Not Swap Certificates

A TLS session's certificate is fixed during its handshake. Rotating the map affects **new handshakes**, not certificates on already-established connections. When key revocation requires cutting old connections, enforce graceful drain/disconnect policies with deadlines.

### 17.5. Rotation Checklist

1. Validate PEM chain, private key, SANs, validity period, and policy.
2. Build new contexts off the EventLoop.
3. Run a TLS client with hostname verification over loopback/canary.
4. Test both valid hosts and unknown SNI/Host mismatch cases.
5. Swap the snapshot with lifecycle protection.
6. Verify certificate serial/expiry and handshake metrics on **new connections**.
7. Retire old contexts cleanly without use-after-release or leaks.
8. Roll back on candidate errors, never rolling back to a revoked key.

## 18. Virtual-Host Security: Domain Fronting and Authority Confusion

| Scenario | Risk | Policy |
| --- | --- | --- |
| SNI API, HTTP Host Chat | Domain fronting / misdirected route | Strict 421 rejection or verified coalescing policy |
| Missing or unknown SNI | Unintended default tenant/cert | Fail handshake or benign guarded default |
| Matching Host yet unauthenticated user | Cross-tenant data exposure | Independent authentication and authorization |
| Trusting `X-Forwarded-Host` from Internet clients | Virtual-host routing spoof | Trust only authenticated reverse proxies |
| Overly broad wildcard mapping | Tenant/subdomain takeover | Enforce tenant ownership, SANs, and allowlists |
| IDN/homograph hostname | Misrouted virtual host | Canonicalization and IDNA policy |
| Expired certificate | TLS clients reject | Alerts and canary rotation |
| TLS client disables hostname verification | Wrong certificate accepted | Enable `HTTPS` endpoint identification |
| HTTP/2 coalescing ignoring authority | Tenant isolation bypass | Per-stream authority/ACL checks |

### 18.1. Never Use SNI as User Authorization

Clients can send any SNI string. It is strictly input for TLS server certificate selection. Never use SNI to identify logged-in users, hostname ownership, mTLS client identity, or resource permissions.

### 18.2. Host Header Injection

Attackers can tamper with HTTP `Host`/`:authority`. Never use it raw to generate password-reset links, OAuth redirect URLs, tenant file paths, dynamic certificate lookups, or unbounded metric labels. Validate authority against public virtual-host config, then enforce tenant authorization.

### 18.3. SNI and Privacy

In standard TLS without ECH, the SNI hostname is visible on `ClientHello` even though HTTP payloads are encrypted. TLS 1.3 does not automatically hide SNI. If hiding accessed domains is required, evaluate ECH/edge support separately—never claim SNI is encrypted simply because TLS 1.3 is used.

### 18.4. IP-Literal / No-SNI Monitoring

Health checks hitting `https://127.0.0.1:8443` typically omit DNS SNI, causing strict mappings to reject them. The proper fix is configuring a DNS hostname and overriding resolution via `curl --resolve` or a properly configured TLS client—never enabling an accept-all default cert just to pass probes.

## 19. Resource Limits: TLS Handshakes and SNI Floods

Public TLS listeners must resist malformed `ClientHello`s, stalled handshakes, and excessive SSL engines. Multi-SNI adds the risk of cardinality explosions in logs/metrics from attacker-supplied hostnames.

### 19.1. Minimum Limits

- Cap TCP connections, concurrent handshakes, and handshakes/sec.
- TLS handshake timeout and incomplete `ClientHello` deadline.
- Length caps on `ClientHello`/SNI and header/hostname parsing.
- Admission controls by network source/tenant without treating IP as user identity.
- Bounded `SslContext` count and native resource lifetimes.
- TLS cipher/version/certificate chain limits and mTLS policies.
- Max HTTP headers/bodies and HTTP/2 stream caps if applicable.
- `Channel.isWritable()` and hard outbound pending byte quotas.
- Async/bounded workers for certificate loading and control-plane updates.
- Metrics for unknown/malformed SNI without logging unbounded raw hostnames.

### 19.2. Never Build `SslContext` Inside the `SniHandler` Mapping

Wrong:

```java
Mapping<String, SslContext> slow = sni -> {
    // WRONG: blocks EventLoop and allocates a TLS context per handshake.
    return SslContextBuilder.forServer(
        new File("cert.pem"), new File("key.pem")).build();
};
```

Replace with an O(1) immutable lookup or safely managed mapping. Never run synchronous JDBC/HTTP calls or file reads on the EventLoop during SNI selection. Provision new certificates in the control plane before exposing public hostnames.

### 19.3. SSL/TLS Bytes Still Have Ownership

`SslHandler` consumes encrypted `ByteBuf`s and emits plaintext buffers to HTTP codecs. Downstream handlers must still release per Netty reference-counting rules. `SimpleChannelInboundHandler<FullHttpRequest>` auto-releases inbound messages; `writeAndFlush(response)` transfers outbound ownership to the pipeline.

TLS does not prevent `ByteBuf` leaks. When handing data to async executors, use bounded copies or retains paired with releases on every success/failure/cancellation branch, and throttle output when clients read slowly.

### 19.4. Slow Handshakes and EventLoop Starvation

Attackers can open sockets, drip a few `ClientHello` bytes, and stall. Enforce timeouts, connection admission, and metrics to prevent unbounded buffer/FD retention. Behind proxies/load balancers, identify source IPs via trusted boundaries before rate-limiting; never trust raw `X-Forwarded-For` from arbitrary clients.

## 20. Observability and Multi-SNI Governance

Metrics should separate domain selection, handshakes, and HTTP routing:

| Metric | Purpose |
| --- | --- |
| `tls_handshake_total{result=...}` | TLS handshake success/failure |
| `tls_sni_selection_total{host=...}` | Allowlist-matched hosts |
| `tls_sni_rejected_total{reason=...}` | Missing/unknown/malformed SNI |
| `tls_handshake_duration_seconds` | Handshake p95/p99 latency |
| `tls_alpn_selected_total{protocol=...}` | `h2`/http1 negotiation outcome |
| `tls_certificate_expiry_timestamp_seconds{context=...}` | Certificates approaching expiration |
| `tls_context_reload_total{result=...}` | Rotation success/failure |
| `tls_context_active_count` | Live contexts |
| `http_authority_mismatch_total` | SNI differs from `Host`/`:authority` |
| `http_421_total` | Requests rejected for misdirection |
| `tls_connections_active{host=...}` | Active connections per allowlisted host |
| `netty_direct_memory_bytes` | Allocator memory pressure |
| `tls_client_auth_failures_total` | mTLS failures |
| `eventloop_task_delay_seconds` | Detects stalled EventLoops |

### 20.1. Never Use Raw SNI as a Metric Label

Attackers can send millions of random names. Keying metric labels by raw SNI causes unbounded cardinality. Emit hostnames **only from the allowlist**, mapping unknowns to `host="other"` with a reason class. Use log sampling and redaction to prevent log floods.

### 20.2. Certificate Errors Differ from HTTP 421

Certificate mismatches occur before HTTP, during the TLS handshake or hostname verification. HTTP `421` occurs after TLS succeeds when an HTTP handler detects an unserved authority. ALPN/HTTP2 codec mismatches sit at yet another layer. Classify accurately so you never "fix" an HTTP error by removing TLS validation.

### 20.3. Monitor Certificate Rotation Per Hostname

One domain can break after a deploy while others keep working. Monitor certificate expiry, selected contexts, and handshake failures per allowlisted domain, paired with canary/rollback policies rather than relying on a single listener-wide aggregate.

## 21. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Client sees another domain's cert | Missing/wrong SNI, default mapping | `ClientHello` SNI, map, cert SAN |
| Certificate hostname mismatch | Certificate lacks matching DNS SAN | SAN + `HTTPS` hostname verifier |
| `unknown_ca` | Client distrusts chain / missing intermediate | Trust store, CA file, chain |
| TLS fails when using IP URL | Client omits DNS SNI | DNS URL + `--resolve` |
| Unknown SNI returns HTTP 200 API | Default context + unguarded route | Fail handshake or benign fallback |
| SNI API with Host Chat gets routed | Missing HTTP authority check | Strict comparison / 421 |
| TLS OK yet HTTP parser fails | Wrong codec order or wrong ALPN | Pipeline ordering |
| `h2` ALPN succeeds yet request fails | Missing HTTP/2 frame/stream codec | ALPN route / `Http2MultiplexHandler` |
| CPU spikes during handshakes | Building contexts inside EventLoop | Preload + map lookup |
| Native memory grows after rotation | Old contexts/engines not retired safely | Lifecycle, references |
| Cert rotated yet clients still see old one | Reused connection, upstream proxy cache/TLS edge | Test new connections, check every hop |
| One hostname fails | Wrong cert/key/SAN/tenant map | Per-host integration tests |
| mTLS client hits wrong trust CA | SNI picked wrong `clientAuth`/trust policy | Context config per host |
| IDN/trailing-dot mismatch | Inconsistent canonicalization | Normalize and test |
| No-SNI monitoring fails | Health probe omits DNS name | SNI-aware health checks |
| 421s spike after enabling HTTP/2 | Coalescing conflicts with strict routing | Authority/coalescing review |
| TLS link error after upgrading Netty | Module/class/native version skew | Dependency graph / BOM |

### 21.1. Three Diagnostic Layers

```text
TLS SNI / certificate:
  Which context was chosen? Do certificate SANs and chain match?

TLS ALPN:
  Are both sides speaking h2 or http/1.1? Do codecs match?

HTTP authority / application:
  What is Host/:authority? Is it allowed on this connection?
  Are credentials and tenant authorization valid?
```

Never lump every error into "SSL error" and retry blindly. Log causes at safe detail without exposing private keys, credentials, or raw `ClientHello` payloads.


## 22. SNI and Virtual-Host Routing Test Matrix

A single test connecting successfully to `api.example.test` is insufficient. Test **positive**, **negative**, **boundary**, and **lifecycle** cases, separating TLS evidence from HTTP evidence.

| Test | Expected Behavior | Layer |
| --- | --- | --- |
| SNI API, cert API, Host API | TLS verify PASS, HTTP 200 `api` | TLS + HTTP |
| SNI Chat, cert Chat, Host Chat | TLS verify PASS, HTTP 200 `chat` | TLS + HTTP |
| SNI API, Host Chat | TLS PASS, HTTP 421 per strict policy | HTTP authority |
| SNI Chat, Host API | TLS PASS, HTTP 421 per strict policy | HTTP authority |
| SNI absent from map | Handshake rejected | SNI mapping |
| `ClientHello` omits SNI | Handshake rejected per demo | SNI mapping |
| SNI is an IP literal | Reject or apply no-SNI policy, never route tenant | SNI policy |
| Mixed-case SNI | Consistent normalization | Canonicalization |
| SNI domain with trailing dot | Strict demo rejects; never falls into another host | Canonicalization |
| Attacker suffix SNI | Never receives real cert/tenant | Allowlist |
| Malformed HTTP `Host` | HTTP 400 | HTTP parser/route |
| Empty or duplicate HTTP `Host` | HTTP 400 | HTTP route |
| HTTP `Host` with wrong port | HTTP 400 | Authority policy |
| Certificate SAN mismatch | Client hostname verify FAIL | TLS client |
| Untrusted certificate chain | Client trust verification FAIL | TLS client |
| Expired certificate | Client verify FAIL, alert before expiry | PKI |
| Mismatched private key and certificate | Context build/handshake fails | TLS config |
| SNI API yet wrong cert swapped in | Client verify FAIL | SNI/cert mapping |
| TLS 1.2 vs. TLS 1.3 | Negotiates per policy | TLS provider |
| ALPN `h2` vs. `http/1.1` | Matching codecs and handshake | ALPN/HTTP |
| HTTP/2 cross-authority stream | Reject or verified coalescing policy | H2 stream |
| HTTP/2 multiple streams on one connection | Per-stream quotas/ACLs enforced | H2 multiplex |
| Keep-alive multiple `Host` requests | Every request validated independently | HTTP/1.1 |
| mTLS internal host | Client cert matches CA/policy | TLS mTLS |
| Missing or wrong mTLS cert | Rejected per tenant/policy | TLS mTLS |
| New cert rotation | New handshakes observe new cert | Lifecycle |
| Old connections after rotation | No crash/leak, drained per policy | Lifecycle |
| Parallel handshakes during rotation | No race or use-after-release | Concurrency |
| Handshake flood | CPU/buffers/FDs stay within quotas | Security/perf |
| Slow `ClientHello` | Timeout triggers, connection freed | Security |
| Proxy TLS termination | SNI/Host per hop verified | Integration |
| Alternate native TLS provider | ALPN, SNI, and cert verification work | Portability |
| IDNA/Punycode host | Consistent canonicalization | Internationalization |
| Logs/metrics for unknown SNI | No cardinality explosion, no secret leaks | Observability |

### 22.1. Separate Routing Tests from TLS Tests

`VirtualHostEmbeddedTest` in section 14 synthesizes `SniCompletionEvent`. It **only** proves attribute-based HTTP routing. Socket client/server tests using `curl --resolve`, OpenSSL, or a Netty TLS client are required to verify certificate selection from `ClientHello`.

### 22.2. Verify Certificates by SAN, Not Just HTTP Body

A server could return body `api` for both hostnames while picking the wrong cert; with `curl -k`, tests would falsely "pass." Tests must check the trust chain + hostname SAN with a strict client and optionally verify serial/fingerprint against certificate inventory.

### 22.3. Test Proxies Hop by Hop

In production with ingress/CDN, document:

```text
Browser → Edge:
  What is the browser's TLS SNI?
  Which certificate does the edge return?
  Does ALPN select h2 or http/1.1?

Edge → Netty:
  Is TLS enabled?
  What is the upstream SNI?
  How is the backend certificate verified?
```

If TLS terminates at the proxy, Netty never directly chooses certificates for the browser's `ClientHello`. Never blame "Netty SNI" when an edge misroutes a hostname.

## 23. Pre-Production Checklist for Multi-Domain Serving

This checklist is built for code reviews, deployment reviews, and operations. Record PASS/FAIL based on **evidence**, not merely "configured."

| Item | Question to PASS | Evidence |
| --- | --- | --- |
| Domain inventory | Which hosts are served and who owns them? | Hostname allowlist |
| Certificate SANs | Does each host's cert carry the right SANs? | Verification test |
| Trust/chain | Do clients trust chains, and do keys/chains match? | Strict TLS client check |
| SNI selection | Does `ClientHello` select the right context? | TLS handshake test |
| Unknown/missing SNI | Is default/fail policy defined? | Negative tests |
| Normalization | Do case, IDN, port, and trailing dots follow policy? | Parser unit tests |
| HTTP authority | Are `Host`/`:authority` validated? | Routing tests, 400/421 |
| Tenant permissions | Is SNI never used as authN/authZ? | Security review |
| HTTP/2 | Are ALPN, codecs, and coalescing policies right? | H2 interop tests |
| mTLS (if used) | Are client cert trust/identity configured per host? | mTLS tests |
| TLS policy | Are versions, ciphers, and timeouts compliant? | TLS scanner / config review |
| Transport | Do `EventLoopGroup` and `Channel` match family? | NIO/native target test |
| Backpressure | Are in-flight and outbound bytes capped? | Load / slow-client tests |
| Native lifecycle | Do old contexts/engines retire safely? | Rotation concurrency tests |
| Certificate rotation | Are canaries and rollbacks ready? | Runbook/drill |
| Proxy hops | Are TLS SNI/Host defined per hop? | End-to-end trace |
| Observability | Do per-host metrics keep bounded cardinality? | Dashboards/alerts |
| Secrets | Are PEM keys/passwords absent from logs/artifacts? | Secret management review |
| Rollout | Are canary, SLOs, and rollback defined? | Deployment plan |

### 23.1. Sample Configuration Decision Record

```text
Listener: 127.0.0.1:8443 (lab)
Protocol: HTTPS HTTP/1.1, JDK TLS, Java NIO
Domains:
  api.example.test  → api SslContext
  chat.example.test → chat SslContext
SNI policy: strict; no SNI/unknown SNI rejected
HTTP Host policy: must equal selected SNI
Authority mismatch: HTTP 421 + close
Invalid/duplicate Host: HTTP 400 + close
Certificates: test CA + per-host DNS SAN, verified by client
TLS version policy: TLSv1.3/TLSv1.2 per configured provider
ALPN: not enabled in demo
mTLS: not enabled in demo
Rotation: offline/canary before atomic replacement
Byte quotas/handshake caps: required before public rollout
Status: learning demo; not a hardened Internet service
```

This template illustrates documentation only and does not describe the live state of any workspace or specific deployment. Never copy production secrets or private keys into documentation.

### 23.2. Canary and Rollback Procedure

1. Deploy the certificate/mapping in staging.
2. Run TLS/hostname tests for **each** domain.
3. Run mismatched SNI/Host and no-SNI tests.
4. Check reverse proxies/CDNs and HTTP/1.1/`h2` if enabled.
5. Canary a slice of traffic, tracking handshake failures, `421`s, and latency.
6. Scale traffic per SLO if no regressions appear.
7. On rollback, preserve old contexts for active SSL engines still referencing them.
8. Keep rotation/expiry alerts active to prevent recurrence.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Waiting to read HTTP `Host` before choosing TLS cert | Too late after handshake | SNI picks `SslContext` at `ClientHello` |
| One default certificate for all hostnames | Hostname verification fails | SANs or per-domain certs |
| Trusting SNI as user authentication | Client spoofs hostnames | Independent authN/authZ |
| Assuming SNI and `Host` always match | Domain fronting / misdirected route | Validate authority on every request |
| Default context routes into a real tenant | Unknown-SNI confusion | Strict SNI or benign default |
| Matching hostnames with `startsWith` | Suffix/domain spoofing | Canonicalize + exact allowlist |
| Ignoring IP/no-SNI client behavior | Health checks fail | DNS name + `--resolve` |
| Client uses trust-all | Hides CA/SAN/expiry bugs | Trust chain and hostname verification |
| Disabling hostname verification while setting SNI | MITM/cert mismatch unblocked | `HTTPS` endpoint identification |
| Assuming wildcards match any depth | Certificate mismatch | Verify SAN/wildcard rules |
| Passing URL/path/port as SNI | Invalid `ClientHello` extension | Send DNS hostname only |
| Placing HTTP codec before `SniHandler`/`SslHandler` | HTTP parser reads TLS bytes | Pipeline TLS before HTTP |
| Confusing ALPN with SNI | Wrong codec or cert chosen | SNI picks domain, ALPN picks protocol |
| Enabling HTTP/2 while leaving only `HttpServerCodec` | Binary framing errors | HTTP/2 frame/stream codecs |
| Ignoring `:authority` on HTTP/2 streams | Misroutes tenants | Per-stream authority validation |
| Applying strict SNI=authority ignoring H2 coalescing | Excessive `421`s | Documented coalescing policy |
| Building `SslContext` on every handshake | Blocks EventLoop, burns CPU/memory | Preload, cached mapping |
| Swapping map and immediately releasing old native context | Race / use-after-release | Lifecycle-aware rotation |
| Checking new cert only on old connections | New cert never observed | Test fresh TLS handshakes |
| Using `curl -k` to test SANs | False pass | Use `--cacert`, verify hostname |
| Testing only `EmbeddedChannel` attributes | Proves neither TLS nor certs | Socket TLS integration tests |
| Logging raw unknown SNI as metric label | Cardinality explosion | Bounded host labels |
| Omitting handshake timeouts | Slow-ClientHello DoS | Deadlines + connection quotas |
| Trusting `X-Forwarded-Host` directly | Proxy spoofing | Trusted boundary / overwrite |
| Treating cert SAN as tenant permission | Cross-tenant data leak | Authentication + authorization |
| Using `Host` to build password-reset links | Host header injection | Canonical public base URL |
| No rotation/expiry monitoring | Cert expiration outages | Cert inventory + alerts |

## 25. Practice Exercises

**Exercise 1 — Trace the TLS handshake.** Sketch the data path from TCP accept to TLS `ClientHello` with SNI, context selection, certificate, client hostname verification, and HTTP `Host`. Show why HTTP `Host` cannot pick the initial certificate.

**Exercise 2 — Multi-SAN certificate.** Host both API and Chat domains on one certificate with appropriate SANs. Compare with two separate certs/contexts regarding key ownership, rotation, blast radius, and operational overhead.

**Exercise 3 — Wildcard certificate.** Test a `DNS:*.example.test` certificate with `api.example.test`, `example.test`, and `v2.api.example.test`. Predict outcomes, verify with a compliant HTTPS client, and explain.

**Exercise 4 — Strict SNI.** Build a `Mapping<String,SslContext>` containing only `api.example.test` and `chat.example.test`. Ensure unknown/missing SNI never routes to any tenant.

**Exercise 5 — `DomainNameMappingBuilder`.** Use a default context and test missing/unknown SNI. Explain when a default helps and why business routing afterward still needs guards.

**Exercise 6 — Pipeline ordering.** Place `HttpServerCodec` before TLS in a lab and observe the failure; fix using `SniHandler` then `SslHandler` ahead of the HTTP codec.

**Exercise 7 — HTTP Host mismatch.** Send SNI API with Host Chat. Test HTTP `421` and verify no Chat payload is emitted.

**Exercise 8 — Duplicate Host.** Send two `Host` headers, userinfo, path, wrong port, and empty `Host`. Ensure the handler rejects with `400` rather than silently picking the first value.

**Exercise 9 — Client SNI vs. verify.** Split experiments: SNI only, hostname verification only, and both enabled. Explain why production needs chain + host verification, not SNI alone.

**Exercise 10 — DNS override.** Run `curl --resolve` with the lab CA for API and Chat on one IP. Verify distinct bodies, matching cert SAN/trust, and avoid `curl -k`.

**Exercise 11 — No-SNI.** Use OpenSSL `-noservername` or equivalent to verify strict rejection. Update health probes to supply the exact DNS name.

**Exercise 12 — IDNA/canonicalization.** Test uppercase domains, Unicode IDNs, Punycode, trailing dots, long hostnames, and attacker suffixes. Write unit tests for the published policy.

**Exercise 13 — Keep-alive.** Over one TLS connection with SNI API, send two HTTP/1.1 requests: Host API then Host Chat. Verify `Host` is validated on every request.

**Exercise 14 — HTTP/2 ALPN.** Configure one host supporting `h2` and `http/1.1`; test ALPN negotiation. When `h2` is selected, install the HTTP/2 frame/stream pipeline and check `:authority` per stream.

**Exercise 15 — Connection coalescing.** Design a policy allowing two origins to share an HTTP/2 connection when covered by certificate authority. Compare trade-offs against strict `421`.

**Exercise 16 — Per-hostname mTLS.** Make an internal virtual host mandate client certificates while the API host does not. Verify policy selection happens via SNI before the handshake completes.

**Exercise 17 — Rotation.** Build snapshot swapping for context maps, rotating the API cert without interrupting Chat. Add lifecycle management if using native ref-counted contexts.

**Exercise 18 — Parallel handshake race.** In the lab, open concurrent TLS connections during rotation. Verify zero crashes, leaks, or use-after-release, and consistent snapshot selection.

**Exercise 19 — Handshake flood.** Generate unknown-SNI and slow-`ClientHello` traffic in a bounded test environment. Configure timeouts, quotas, and sampled metrics; measure EventLoop lag and resource usage.

**Exercise 20 — Reverse proxy.** Diagram SNI and certificates on browser→proxy and proxy→Netty. Point out where TLS terminates and why the backend may never see browser SNI.

**Exercise 21 — Observability.** Build a dashboard keyed by allowlisted hostnames: cert expiry, handshake outcomes, ALPN, `421` rates, context reloads, active connections, and EventLoop lag. Keep raw unknown SNIs out of labels.

**Exercise 22 — Security review.** List risks for domain fronting, wildcard ownership, Host header injection, proxy trust, IDNA spoofing, and SNI privacy; pair each with a test or mitigation.

### Guided Answers for Selected Exercises

- **Exercise 1:** Certificates are selected during the TLS handshake before HTTP `Host` can be read. `SniHandler` inspects `ClientHello` and swaps in `SslHandler`; the HTTP decoder sees plaintext only after TLS.
- **Exercise 7:** TLS still succeeds with the API cert because a `Host` mismatch occurs at the HTTP layer; the strict virtual-host handler must return `421`.
- **Exercise 9:** SNI is only the name sent to the server; hostname verification and trust chains authenticate the **server's** identity. Both checks are independent and essential.
- **Exercise 11:** Health probes targeting an IP omit DNS SNI and are rightly rejected by strict policy. Use a DNS URL with DNS override instead of enabling risky tenant fallbacks.
- **Exercise 17:** Build/verify contexts off the EventLoop; swap maps atomically; keep old contexts/engines alive until safe retirement. Rotation does not update certificates on existing TLS connections.

## 26. Self-Check Questions

1. In which TLS message is SNI sent, and why must it precede HTTP requests?
2. Is it structurally valid for a client to connect to an IP while sending SNI for a different hostname?
3. Does SNI prove the client owns that domain?
4. Why can HTTP `Host` not pick the certificate in a standard handshake?
5. How do SNI and ALPN differ in responsibility?
6. How does the client verify certificate SANs independently of SNI?
7. Does a multi-SAN certificate require a separate `SslContext` per hostname?
8. Does wildcard `*.example.test` cover the apex domain or two subdomain levels?
9. When should you pick one multi-SAN cert versus per-domain contexts?
10. Where must `SniHandler` sit relative to `HttpServerCodec`?
11. What does `SniHandler` do after selecting a context?
12. Why should you avoid DB lookups or reading PEMs inside the SNI mapping callback?
13. What risk comes with a `DomainNameMappingBuilder` default context?
14. When is strictly failing unknown SNI safer than falling back?
15. Why must clients enable `setEndpointIdentificationAlgorithm("HTTPS")`?
16. Should `SNIHostName` hold a URL or a DNS hostname?
17. How does `curl --resolve` help test multiple DNS hosts on one IP?
18. Why does `curl -k` fail to prove a certificate matches a hostname?
19. How do `SniCompletionEvent` and `SslHandshakeCompletionEvent` differ?
20. Should you call `pipeline.get(SniHandler.class)` after the handshake assuming it is still there?
21. Why must HTTP `Host`/`:authority` be validated on every request/stream?
22. When is `421 Misdirected Request` returned in the strict demo?
23. What exception does HTTP/2 connection coalescing introduce to strict SNI=authority?
24. When should mTLS policy be selected by SNI?
25. Is SNI server authentication or client authentication?
26. Is SNI encrypted by default in TLS 1.3?
27. When rotating certificates, do open TLS connections automatically receive the new cert?
28. Why must old native `SslContext` instances not be released immediately on map swap?
29. If unknown SNIs cause unbounded metric growth, where is the design flaw?
30. What evidence is required before declaring multi-SNI production-ready?

**Conclusion:** Serving multiple domains on a single TCP/TLS listener requires coordinating **SNI to choose the right TLS context/certificate**, **client verification of the certificate chain and SAN**, and **independent HTTP `Host`/HTTP/2 `:authority` checks** before routing to tenants. Netty provides `SniHandler`, `SslContext`, `SslHandler`, `SniCompletionEvent`, and HTTP codecs to handle this asynchronously. A resilient server also needs strict unknown-SNI policies or intentional defaults, properly layered ALPN/mTLS, certificate rotation off the EventLoop, handshake/`ByteBuf` quotas, and monitoring keyed by allowlisted domains. Attribute tests with `EmbeddedChannel` alone are never enough: test real TLS handshakes, certificate SAN/trust, and proxy hops in realistic environments.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — SniHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SniHandler.html)
- [Netty 4.1 API — SniCompletionEvent](https://netty.io/4.1/api/io/netty/handler/ssl/SniCompletionEvent.html)
- [Netty 4.1 API — SslContext](https://netty.io/4.1/api/io/netty/handler/ssl/SslContext.html)
- [Netty 4.1 API — SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html)
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
- [Netty 4.1 API — DomainNameMappingBuilder](https://netty.io/4.1/api/io/netty/util/DomainNameMappingBuilder.html)
- [Netty 4.1 API — SslHandshakeCompletionEvent](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandshakeCompletionEvent.html)
- [Netty 4.1 API — ApplicationProtocolNegotiationHandler](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html)
- [Netty 4.1 API — HttpServerCodec](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpServerCodec.html)
- [Netty 4.1 API — HttpObjectAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpObjectAggregator.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [RFC 6066 — TLS Extensions: Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation](https://www.rfc-editor.org/rfc/rfc7301.html)
- [RFC 6125 — Service Identity (historical reference)](https://www.rfc-editor.org/rfc/rfc6125.html)
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html)
