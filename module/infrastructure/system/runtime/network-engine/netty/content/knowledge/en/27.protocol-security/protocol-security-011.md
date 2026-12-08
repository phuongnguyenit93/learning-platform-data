# Controlling Connection Destinations When Building Proxies or Multi-Target Clients

## 1. Why Must Connection Destinations Be Controlled?

In a Netty application, an HTTP client can send requests to many servers; a forward proxy can receive a target address from a client and open a TCP connection on the client's behalf. This feature is convenient yet introduces a critical trust boundary: **the requester can influence where our server connects**.

For example, a service receives a request to fetch a document:

~~~http
POST /fetch HTTP/1.1
Content-Type: application/json

{"url":"https://api.partner.example/reports/42"}
~~~

If the service simply takes the URL string and opens a connection, an attacker can try directing the request to loopback addresses, internal services, admin ports, cloud infrastructure metadata endpoints, or a public domain whose DNS answer changes. This is a form of **Server-Side Request Forgery (SSRF)**. With HTTP CONNECT or TCP proxies, the impact can be larger because callers can establish tunnels to non-public services.

The goal of this lesson is to build **destination authorization** in Netty: from receiving authority/URL, resolving DNS, picking IP addresses, opening sockets, and verifying TLS, to handling redirects and connection pooling.

After this lesson, learners can:

- Distinguish the domain name requested by the user, the IP addresses returned by DNS, and the server identity verified by TLS.
- Block SSRF, DNS rebinding, and bypasses using IPv4/IPv6 representations or ambiguous URL syntax.
- Use Netty's asynchronous DNS, validate results, and **connect to the exact approved IP**.
- Identify when policies must be re-evaluated during HTTP redirects, HTTP CONNECT, connection pooling, and multi-hop proxies.
- Design tests, logging, and network-layer defenses supporting application policies.

## 2. Threat Model and Three Identities That Must Stay Consistent

For an HTTPS request, these three values are related yet cannot substitute for one another:

| Value | Example | What It Is Used For | Risk If Confused |
|---|---|---|---|
| **Logical destination** (hostname/authority) | api.partner.example:443 | Apply name and port allowlists; set HTTP Host or HTTP/2 :authority | Client-supplied headers may not reflect the actual target |
| **Socket address** | A resolved A/AAAA address | Enforce network policy; open TCP to this exact address | DNS may return internal IPs or change between two lookups |
| **TLS identity** | Certificate valid for api.partner.example | Verify certificate, hostname verification, and SNI | Connect to the right IP yet accept the wrong TLS server |

Do not treat URL or Host header validation as sufficient. DNS results and TCP addresses must be controlled separately; TLS then verifies the server cryptographically.

Common untrusted destination sources:

1. URL parameters in image fetchers, webhook testers, RSS fetchers, URL previews, callback checkers.
2. `host:port` values in HTTP CONNECT, SOCKS, reverse tunnels.
3. Host headers, HTTP/2 :authority, or tenant/user-supplied upstream configs.
4. HTTP Location headers returned by remote servers on redirects.
5. Next-hop proxy configs, service discovery entries, or new addresses from retries/failover.

**Principle:** every code path opening outbound connections must go through the same policy decision; checking only at the input-receiving API is insufficient.

## 3. Defining Policy Before Implementation

Destination policies should clearly answer these questions:

| Component | Recommended Default Policy | Controlled Exception Example |
|---|---|---|
| Scheme/protocol | Only required application protocols, usually HTTPS | HTTP for a separately identified test upstream |
| Hostname | Exact name allowlist; disallow arbitrary client-sent hostnames | Subdomain pattern with explicit label boundaries and authorized tenant |
| Port | Fixed list per service, e.g., 443 | Other ports only if explicitly approved for app needs |
| Destination IP | Only permitted addresses or CIDR ranges; block special-purpose ranges per policy | Specific internal CIDRs for internal-ops proxies |
| DNS | Resolve on a controlled path; validate all returned A/AAAA records | Private corporate DNS under controlled routing |
| Redirects | Every Location is a new target that must be re-checked | Disable automatic redirects |
| TLS | Verify certificate chain and hostname; keep SNI as logical name | mTLS with registered identities |

**Allowlists are preferred over denylists.** For instance, allowing only api.partner.example:443 is far easier to audit than "allow any website except internal IPs". Still, domain allowlists require IP checks because a DNS record for an allowed domain could be hijacked or return disallowed addresses.

Never assume all public IPs are safe for every business case. If you only need to reach one partner, partner CIDR ranges (when stable and verifiable) plus egress network rules narrow exposure further.

## 4. Normalizing URLs and Authorities Before DNS Resolution

Input strings must be parsed by **a reliable parser**, then normalized into an immutable structure containing scheme, logical host, port, and required app attributes. Never split addresses by searching for colons or extracting substrings with regexes.

For an HTTPS client, a strict flow includes:

1. Cap string length, require an absolute URL, and permit only desired schemes.
2. Reject malformed URIs, missing hostnames, userinfo, or ambiguous authority syntax; never unpredictably auto-correct malformed inputs.
3. Normalize casing, trailing domain dots, and internationalized domain names (IDN/Punycode) via a single library/mechanism. Compare allowlists against the **normalized hostname**.
4. Determine effective port: HTTPS defaults to 443, then check port per hostname.
5. Do not treat path, query, or fragment as proof of authorization to reach a host; if the app may call only a specific API, apply path allowlists at the HTTP layer too.

For HTTP CONNECT, input is a **host:port authority**, not a URL. IPv6 syntax uses square brackets, e.g., `[2001:db8::1]:443`; never split on the first colon. Proxies should use a dedicated authority parser, apply host and port policies, and reuse the same DNS/IP filter before opening tunnels.

Inputs to consider:

| Input/Behavior | Action |
|---|---|
| https://api.partner.example/v1 | Passes hostname check if in allowlist; continue to IP check |
| https://api.partner.example:8443/ | Reject if 8443 is outside policy |
| https://api.partner.example.evil.example/ | Reject; never use substring checks |
| https://user:pass@api.partner.example/ | Reject userinfo under this proxy policy |
| http://127.0.0.1:8080/ or http://[::1]/ | Reject by scheme/host/IP |
| URL with shorthand IPs, integer IPs, encoded forms, or backslashes | Reject abnormal syntax; avoid letting different parsers interpret differently |
| Host with Unicode/IDN | Normalize consistently or reject if app permits ASCII only |

If allowing subdomains, verify exact DNS label boundaries—for example, name equals example.com **or** ends with `.example.com`. Strings like notexample.com or example.com.attacker.invalid must fail. Broad wildcards still carry risk if others can create or take over subdomains.

## 5. DNS Is One Step of Decision-Making, Not Proof of Safety

Checking the hostname before DNS is necessary but insufficient. Attackers can exploit:

- **DNS rebinding:** first lookup returns a public IP to pass checks; next lookup for connection returns an internal IP.
- **Multiple records:** valid A alongside disallowed AAAA or A; client might pick an address different from the one inspected.
- **CNAMEs and dynamic DNS:** initial name is permitted, yet the resolution chain ends at a forbidden target.
- **TTLs, retries, reconnects, and connection pools:** every new socket open may see a different DNS result than before.

Safe implementation for a strict-policy proxy:

1. Resolve DNS asynchronously from the approved hostname using an app-managed resolver.
2. Retrieve all needed A/AAAA results; reject if empty or if any address violates policy. Under strict fail-closed policy, **a single forbidden IP in the result set fails the entire connection**.
3. Pick one **resolved InetSocketAddress** from that exact validated set.
4. Call connect with that chosen address; never pass an unresolved hostname back into Netty to trigger a second lookup.
5. When opening a new socket for redirects, retries, or dead-connection replacement, rerun the entire process.

Network policies should cover both IPv4 and IPv6. Ranges to block in Internet-facing proxies typically include loopback (127.0.0.0/8, ::1), private/ULA (10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, fc00::/7), link-local (169.254.0.0/16, fe80::/10), multicast, unspecified, reserved or non-globally-routable ranges, shared address space like 100.64.0.0/10, and cloud metadata addresses. Also check IANA special-purpose ranges and IPv4-mapped IPv6 forms; never rely on a couple of private-IP helper functions and treat everything else as safe.

If reaching internal networks is genuinely required, authorize **specific services/ports/CIDRs**, isolating caller roles, DNS, and network egress. Never delete the general filter just to support one exception.

## 6. Safe Connection Flow with Netty

~~~mermaid
flowchart TD
    A[Receive URL or CONNECT authority] --> B[Parse and normalize]
    B --> C{Scheme, hostname, port<br/>permitted?}
    C -- No --> X[Reject and record reason]
    C -- Yes --> D[Netty DNS resolveAll A/AAAA]
    D --> E{All IPs satisfy policy?}
    E -- No or error --> X
    E -- Yes --> F[Pick resolved InetSocketAddress]
    F --> G[Bootstrap.connect to approved IP]
    G --> H[Set SNI to logical hostname<br/>and verify TLS certificate]
    H --> I{TLS handshake valid?}
    I -- No --> X
    I -- Yes --> J[Send HTTP with matching Host/:authority]
    J --> K{Redirect or new socket?}
    K -- Yes --> B
    K -- No --> L[Return result and close/pool properly]
~~~

The crux is **binding the IP decision directly to the connect call**. The diagram also highlights two checks in HTTPS: the IP for network policy and the domain name for the TLS certificate.

### 6.1. Java/Netty Implementation Pattern

The example illustrates an HTTPS client connecting to a fixed host list. `api.partner.example` is a lesson placeholder; replace with real hostnames in deployment. Assume the base Bootstrap already has an EventLoopGroup and channel factory, `resolverGroup` is an app-configured Netty DNS resolver, and `sslContext` is a client context with an appropriate trust store. The `allowedCidr` predicate checks whether an address belongs to an **approved CIDR set**; that predicate must be built and tested separately.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoop;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;
import io.netty.resolver.AddressResolver;
import io.netty.resolver.AddressResolverGroup;
import io.netty.resolver.NoopAddressResolverGroup;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.FutureListener;
import io.netty.util.concurrent.Promise;

import javax.net.ssl.SSLParameters;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.function.Predicate;

public final class GuardedHttpsConnector {
    private static final Set<String> ALLOWED_HOSTS =
            Set.of("api.partner.example");

    private final Bootstrap baseBootstrap;
    private final AddressResolverGroup<InetSocketAddress> resolverGroup;
    private final SslContext sslContext;
    private final Predicate<InetAddress> allowedCidr;

    public GuardedHttpsConnector(
            Bootstrap baseBootstrap,
            AddressResolverGroup<InetSocketAddress> resolverGroup,
            SslContext sslContext,
            Predicate<InetAddress> allowedCidr) {
        this.baseBootstrap = baseBootstrap;
        this.resolverGroup = resolverGroup;
        this.sslContext = sslContext;
        this.allowedCidr = allowedCidr;
    }

    public Future<Channel> connect(String rawUrl, EventLoop eventLoop) {
        Promise<Channel> outcome = eventLoop.newPromise();
        final Target target;
        try {
            target = validateTarget(rawUrl);
        } catch (IllegalArgumentException ex) {
            outcome.tryFailure(ex);
            return outcome;
        }

        AddressResolver<InetSocketAddress> resolver =
                resolverGroup.getResolver(eventLoop);

        // DNS must run asynchronously; never call InetAddress.getAllByName
        // directly on the EventLoop.
        Future<List<InetSocketAddress>> lookup = resolver.resolveAll(
                InetSocketAddress.createUnresolved(target.host, target.port));

        lookup.addListener((FutureListener<List<InetSocketAddress>>) dns -> {
            if (!dns.isSuccess()) {
                outcome.tryFailure(dns.cause());
                return;
            }

            List<InetSocketAddress> answers = dns.getNow();
            if (answers == null || answers.isEmpty()
                    || answers.stream().anyMatch(address ->
                    address.isUnresolved()
                    || !isPermittedIp(address.getAddress()))) {
                outcome.tryFailure(new SecurityException(
                        "DNS returned disallowed destination address"));
                return;
            }

            // Use the exact approved address, avoiding a second DNS lookup.
            InetSocketAddress pinned = answers.get(0);
            Bootstrap client = baseBootstrap.clone();
            client.resolver(NoopAddressResolverGroup.INSTANCE);
            client.handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel channel) {
                    // Logical hostname provides SNI and peer identity,
                    // while TCP socket connects to the pinned address.
                    SslHandler ssl = sslContext.newHandler(
                            channel.alloc(), target.host, target.port);
                    SSLParameters parameters = ssl.engine().getSSLParameters();
                    parameters.setEndpointIdentificationAlgorithm("HTTPS");
                    ssl.engine().setSSLParameters(parameters);
                    channel.pipeline().addLast(ssl);
                    // After TLS, attach HTTP codec and app handlers.
                }
            });

            client.connect(pinned).addListener((ChannelFutureListener) tcp -> {
                if (!tcp.isSuccess()) {
                    outcome.tryFailure(tcp.cause());
                    return;
                }

                SslHandler ssl = tcp.channel().pipeline().get(SslHandler.class);
                ssl.handshakeFuture().addListener(
                        (FutureListener<Channel>) handshake -> {
                    if (handshake.isSuccess()) {
                        outcome.trySuccess(tcp.channel());
                    } else {
                        tcp.channel().close();
                        outcome.tryFailure(handshake.cause());
                    }
                });
            });
        });
        return outcome;
    }

    private boolean isPermittedIp(InetAddress ip) {
        if (ip.isAnyLocalAddress() || ip.isLoopbackAddress()
                || ip.isLinkLocalAddress() || ip.isSiteLocalAddress()
                || ip.isMulticastAddress()) {
            return false;
        }
        // True only when inside approved CIDRs, also handling
        // IPv4/IPv6, mapped addresses, and special-purpose ranges.
        return allowedCidr.test(ip);
    }

    private static Target validateTarget(String rawUrl) {
        URI uri = URI.create(rawUrl);
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("Invalid HTTPS URL");
        }
        // Example accepts only normalized ASCII hostnames;
        // IDN names require a dedicated canonicalization flow.
        String host = uri.getHost().toLowerCase(Locale.ROOT);
        if (host.endsWith(".")) {
            host = host.substring(0, host.length() - 1);
        }
        int port = uri.getPort() == -1 ? 443 : uri.getPort();
        if (!ALLOWED_HOSTS.contains(host) || port != 443) {
            throw new IllegalArgumentException("Unauthorized destination");
        }
        return new Target(host, port);
    }

    private static final class Target {
        final String host;
        final int port;

        Target(String host, int port) {
            this.host = host;
            this.port = port;
        }
    }
}
~~~

Key characteristics of this pattern:

- **resolveAll** runs asynchronously in Netty; the EventLoop is never blocked by synchronous JDK DNS calls.
- Every returned address is checked before selecting an IP. Policies may vary by business need, yet must never accidentally connect to an unapproved address.
- **NoopAddressResolverGroup** paired with a resolved socket address prevents a second resolution inside Bootstrap. If another connection layer has proxy chaining or custom resolvers, ensure it preserves the IP pinning.
- **SslContext.newHandler(alloc, host, port)** receives the logical hostname; HTTPS endpoint identification enforces that the certificate matches the hostname. The context must keep certificate chain validation with a trusted trust manager—never install trust-all.
- The connect future succeeds only after TLS handshake succeeds; close the channel on failure. Apps must also handle timeouts, request cancellation, resource caps, and resolver/SSL context lifecycles.
- The example illustrates only **outbound HTTPS connections**; CONNECT parsers, HTTP codecs, request-sending handlers, and CIDR policies must be implemented for real functionality.

Note: JDK methods like `isSiteLocalAddress` block only part of special-purpose networks. CIDR matchers and special-purpose sets must be maintained and tested independently; never implement `allowedCidr` to return true for all remaining IPs.

### 6.2. Binding HTTP Requests to the Exact Approved Identity

Once the channel connects, the HTTP client must build `Host` (HTTP/1.1) or `:authority` (HTTP/2) from the **approved Target**, never taking arbitrary header values from callers. HTTP/2 connection coalescing and pools must avoid reusing a connection approved for origin A to send requests to origin B unless B is likewise authorized and authenticated.

For CONNECT-style HTTPS proxies, clearly distinguish the model:

- **Plain tunnel:** the proxy checks CONNECT permission, validates destination, checks DNS/IP, and opens TCP; the end client runs TLS through the tunnel. The proxy cannot verify the inner server's certificate without decrypting TLS.
- **TLS-terminating / upstream HTTP client proxy:** the proxy acts as TLS client to upstream; it must verify certificates and hostnames as in the example.

Separating these two models prevents false security promises: filtering IPs on a CONNECT tunnel does not mean the inner application's certificate was verified.

## 7. Redirects, Retries, DNS Caches, and Connection Pools

An allowed destination can return HTTP 302 pointing somewhere else. For instance, the initial request goes to api.partner.example, yet the response Location points to an internal address. If the HTTP client follows redirects automatically without re-running checks, the policy is bypassed.

Handling rules:

1. Disable automatic redirects by default, or wrap redirect handling with the full validate → DNS → IP → connect flow.
2. Cap redirect counts and total duration to stop loops and resource abuse.
3. When Location is relative, resolve against the current origin using a standard parser; then re-check scheme, host, and port of the resulting target.
4. When changing origins, never automatically forward Authorization, Cookies, or sensitive credentials to the new origin.
5. On retries opening a new socket, re-resolve and re-validate; an existing live connection may be reused only if identity and authorization scope are unchanged.

DNS caching does not remove IP validation requirements: even cache hits must pass address policy before every new connection. Avoid treating an "approved hostname" as a permanent pass. If policy changes to revoke access, provide mechanisms to close or evict matching pooled connections.

Pools should be keyed by **scheme + logical hostname + port + auth/tenant context + connection policy**, and track the active IP address. Never share a channel merely because two destinations share an IP. For HTTP/2, connection coalescing across origins may be enabled only when both origins are authorized and all auth, certificate, and isolation requirements hold.

## 8. Network-Layer and Operational Defenses

The application is only one defense layer. When a check has a bug or a protocol bypasses the helper, firewalls or egress gateways must still limit access to sensitive resources.

- **Egress firewall / NetworkPolicy:** block internal ranges, metadata services, and targets outside the proxy's allowed scope; prefer network allowlists where supported.
- **Controlled DNS:** know which resolver is used, timeouts, TTLs, A/AAAA handling, oversized responses, and failures; never let arbitrary code paths use another resolver.
- **Caller and tenant permissions:** permission to call the proxy and permission to reach each destination are separate decisions. Bound concurrency, bytes, duration, redirects, connections, and DNS rates.
- **Observability:** log request ID, privacy-compliant tenant/caller, normalized hostname/port, chosen IP, rejection reason codes, and TLS outcome. Never log full URLs if queries contain tokens or sensitive data.
- **Policy changes:** version allowlists and CIDRs, assess impact on open connections, provide revocation paths, and maintain audit logs.

DNS errors, missing target metadata, or unloaded policies must cause calls to **fail closed**. Never fall back to unchecked direct connections to "preserve availability".

## 9. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Blocking only literal `127.0.0.1` | Misses IPv6, aliases, encoded IPs, many private ranges | Validate binary addresses post-DNS against full policy |
| Checking only the URL before DNS | Public names can resolve to internal IPs | Validate every address in DNS results |
| Checking DNS then calling `connect(hostname)` | Can re-resolve and pick a different IP | Connect using the resolved `InetSocketAddress` |
| Checking `endsWith("example.com")` | Matches `notexample.com` | Match exact names or label boundaries |
| Trusting the `Host` header as decision source | Header can differ from SNI and socket | Build headers from the approved `Target` |
| Disabling TLS verification for IP connects | Risks MITM or connecting to wrong upstream | Keep peerHost/SNI and verify cert against logical hostname |
| Auto-following redirects unchecked | Redirects to disallowed targets | Validate every hop as a fresh request |
| Calling `InetAddress.getAllByName` in handlers | Blocks EventLoop, kills throughput | Use Netty's async DNS resolver |
| Trusting all CIDRs outside RFC1918 | Misses special-purpose or sensitive networks | Allowlist CIDRs and manage IANA special-purpose ranges |

## 10. Security Testing and Practice Scenarios

Separate parser/policy tests from Netty integration tests. Use fake DNS resolvers or controllable test DNS servers returning A/AAAA records to prove the address **checked is the exact address connected to**, without relying on Internet DNS in tests.

| Test Case | Expectation |
|---|---|
| Allowlisted host returning only approved IP and valid cert | HTTPS connection succeeds |
| Non-allowlisted host resolving to valid IP | Rejected before DNS |
| Permitted host whose DNS returns loopback/private/link-local/metadata IP | Rejected before connect |
| DNS returns both valid A and forbidden AAAA | Entire attempt rejected under strict policy |
| First DNS valid, second lookup on reconnect returns internal IP | New connection rejected |
| Final CNAME resolves to forbidden range | Rejected after resolution |
| TLS cert matches IP yet wrong logical hostname | TLS handshake fails and channel closes |
| HTTP 302 from valid host to invalid destination | Redirect not followed |
| URL with userinfo, spoofed suffix, disallowed port, odd IPv6 | Rejected by parser or policy |
| DNS timeout, empty records, IP classification error | Fails closed without falling back to another route |
| HTTP CONNECT to internal service from unauthorized caller | Tunnel not opened |
| Policy changes while pool holds open channel | Channel revoked or not reused outside new permissions |

**Practice task:** build a Netty proxy that allows fetching HTTPS data from only two specified hostnames. Create a `DestinationPolicy` interface to validate hostname, port, and `InetAddress` lists; use a fake resolver emitting valid, mixed valid/invalid, and time-varying DNS results. Log `(logical hostname, socket IP)` pairs and prove no `Bootstrap.connect` call ever receives an unapproved IP. Then add handling for an HTTP 302 to an unauthorized host and verify the proxy returns an error instead of opening another connection.

### Self-Assessment Questions

1. Why does a hostname allowlist still need an IP address filter after DNS?
2. What problem arises from resolving to check IP and then calling connect with the hostname?
3. When TCP connects to an approved IP, which value should SNI and hostname verification use?
4. In an HTTP CONNECT tunnel, what does the proxy know and not know about the end client's TLS?
5. At what points must destination authorization be re-evaluated for redirects, retries, or connection pools?

## 11. Takeaways When Applying

A trustworthy outbound connection must complete the entire chain: **consistently parsed input → authorized hostname and port → all DNS results verified → TCP connects to chosen IP → TLS verifies logical hostname → target transitions re-checked**. In Netty systems, asynchronous DNS paired with connecting via resolved addresses both protects the EventLoop and closes the gap between destination checks and socket creation.
