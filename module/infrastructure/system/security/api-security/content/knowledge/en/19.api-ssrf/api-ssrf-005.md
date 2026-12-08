# DNS Rebinding and Redirect Chains

An API can validate a user-submitted URL, resolve DNS, and reject private addresses, yet still suffer from SSRF if the HTTP client resolves the hostname again when connecting. An attacker can return a public address in the initial DNS check and then switch to a loopback, private network, or metadata address on the subsequent connection lookup. This is a form of DNS rebinding and a time-of-check/time-of-use (TOCTOU) vulnerability.

Another bypass arises when the API allows the HTTP client to follow redirects automatically. The initial URL may point to a valid public host, while a `302` response redirects the request to `http://127.0.0.1`, an internal hostname, or a cloud metadata endpoint. If only the first URL is checked, the server itself proceeds to request the disallowed destination.

In the `SECURITY_API_SECURITY` module, SSRF defense must protect the entire outbound request lifecycle: parsing and normalizing the URL, checking hostname/port, resolving and checking all IP addresses, binding the connection to the validated IP, and then revalidating every redirect. Checking the URL string once or relying solely on a hostname allowlist is insufficient.

## Learning Objectives

After completing this lesson, learners can:

- Explain DNS rebinding and TOCTOU in server-side HTTP request flows.
- Identify risks from multiple A/AAAA records, CNAME chains, IPv4/IPv6, and mixed public/private answers.
- Design DNS validation bound to the actual IP address used to open the socket.
- Understand why DNS caching, DNSSEC, or standalone hostname allowlists do not solve DNS rebinding on their own.
- Control redirect chains by disabling auto-follow, limiting hop counts, and revalidating each destination.
- Prevent redirects from leaking Authorization headers, cookies, or credentials to other origins.
- Build a safe HTTP fetcher with timeouts, response-size limits, egress policies, and TLS hostname verification.
- Test DNS rebinding, redirect-to-private, redirect loops, IPv6, and parser differential scenarios.

## 1. What Are DNS Rebinding and TOCTOU?

### 1.1. DNS Rebinding

DNS rebinding is a technique that causes the same hostname to resolve to different IP addresses over time or across queries. An attacker controlling an authoritative DNS server for a domain changes answers to bypass initial validation.

For example, the API receives the URL:

```text
https://fetch.attacker.example/image
```

The flow may proceed as follows:

1. The API resolves `fetch.attacker.example`; DNS returns an attacker-controlled public IP.
2. The validator sees a public IP and allows the URL.
3. The HTTP client opens the connection but re-resolves the hostname.
4. DNS now returns `127.0.0.1`, `10.0.0.8`, or another private address.
5. The server opens a connection to the internal resource using its own network privileges.

```mermaid
sequenceDiagram
    participant A as Attacker DNS
    participant S as API Service
    participant I as Internal Service

    S->>A: Validation DNS lookup
    A-->>S: Permitted public IP
    S->>S: Validate IP and allow
    S->>A: Connection DNS lookup
    A-->>S: Private/loopback IP
    S->>I: Connect to internal address
```

Very low TTLs, answers varying per query, or multiple A/AAAA records can increase the likelihood of this scenario. DNS cache poisoning is not required: an attacker-controlled domain can directly serve tailored DNS responses.

### 1.2. TOCTOU: Checking One Address While Connecting to Another

TOCTOU is the gap between checking a condition (time of check) and using the resource (time of use). In SSRF:

- **Check:** the application verifies that the hostname resolves to an allowed IP.
- **Use:** the HTTP library performs another DNS lookup or picks a different address and opens the socket.

If both steps do not use the exact same verified DNS result, the security check is no longer bound to the actual connection.

The core principle is: **the validated IP address must be the exact IP address the socket connects to**. If the transport cannot guarantee this, the DNS validation step cannot be considered sufficient.

### 1.3. DNSSEC Does Not Replace Address Validation

DNSSEC can authenticate the integrity and origin of DNS data within a trust chain. However, it does not prove the returned IP address is safe. An attacker controlling a domain can validly sign records pointing to a private IP. Therefore, even when DNSSEC is used, the application must still enforce address policies and bind connections.

## 2. DNS Answer Patterns to Handle

### 2.1. Check Both A and AAAA

A hostname can return:

- A records: IPv4 addresses.
- AAAA records: IPv6 addresses.
- Multiple addresses within the same record type.
- A result set that varies by resolver, time, or network location.

Do not inspect only the first IPv4 address. If the application checks A records while the HTTP client prefers AAAA records, requests can go over IPv6 without passing IPv4 policy.

For hostnames allowed only to access the public internet, a cautious policy is to reject the hostname if any selectable A/AAAA address in the result set falls into a forbidden range. After validation, connect strictly to an approved address pinned to that connection attempt.

Do not let the library choose freely from a mixed public/private list. If using Happy Eyeballs or IPv4/IPv6 fallback, every candidate that could be tried must be checked, and only approved candidates may enter the connection attempt.

### 2.2. Follow CNAME Chains

A hostname can be a CNAME pointing to another hostname. DNS policy must account for the final result after the resolver processes the alias chain. Cap chain depth, detect loops, and validate all final addresses.

Do not check only whether the CNAME name looks valid while ignoring the target's A/AAAA records. A CNAME pointing to an attacker-controlled domain can still change the target address. When using domain allowlists, verify both the initial hostname and alias rules per policy; most importantly, verify the final socket address.

### 2.3. Mixed Public/Private Answers

A hostname can return both a public IP and a private IP simultaneously. If the application checks only the first address while the HTTP client selects the second, SSRF still occurs.

Example:

```text
fetch.example.test A     1.1.1.1
fetch.example.test A     10.10.4.12
fetch.example.test AAAA  2606:4700:4700::1111
```

Addresses in this example are for illustration only. Under a public-internet-only policy, never pick a public address casually and let the transport fall back on its own. Inspect all candidates, reject mixed sets, or construct a transport that connects strictly to a single approved IP.

### 2.4. Special and Non-Public Addresses

Policy must recognize at least the following categories for both IPv4 and IPv6:

| Category | Examples | Risk |
|---|---|---|
| Unspecified | `0.0.0.0`, `::` | Addresses not representing normal public targets |
| Loopback | `127.0.0.1`, `::1` | Accessing processes on the API host itself |
| Private IPv4 | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Accessing internal networks |
| IPv6 Unique Local | `fc00::/7` | Accessing private IPv6 networks |
| Link-local | `169.254.0.0/16`, `fe80::/10` | Can reach metadata or local link services |
| Multicast | `224.0.0.0/4`, `ff00::/8` | Not valid public unicast targets for normal fetching |
| Shared address space | `100.64.0.0/10` | Carrier-grade NAT shared address space |
| Reserved/special-purpose | IANA reserved, benchmark, or documentation ranges | Can cause unexpected behavior or special routing |
| IPv4-mapped IPv6 | `::ffff:127.0.0.1` | Can conceal IPv4 loopback inside IPv6 notation |
| Cloud metadata | Commonly `169.254.169.254` | Can expose workload credentials and metadata |

This list must not be hardcoded as the sole exhaustive list. Use a trusted IP/CIDR library and policy updated against IANA special-purpose registries and your deployment platform. Normalize IPv4-mapped IPv6 to the corresponding IPv4 address before checking. Reject IPv6 zone identifiers unless explicitly required by the use case.

In some environments, public addresses may be NATed or proxied to internal systems. Therefore, IP classification must combine with egress firewalls and real network policies; never treat a "global unicast" label as an absolute guarantee that the target has no internal impact.

## 3. Designing Anti-Rebinding DNS Validation

### 3.1. Prefer Fixed Destination Allowlists

The strongest solution is not accepting arbitrary URLs when business logic only needs to call known providers. Instead of accepting:

```json
{
  "url": "https://any-host.example/resource"
}
```

accept an identifier such as:

```json
{
  "provider": "catalog-partner",
  "resourceId": "item-1001"
}
```

The server maps `catalog-partner` to a preconfigured base URL, restricts path and method, and constructs the request itself. This eliminates most attacker control over hostnames.

If business logic must accept URLs, combine hostname allowlisting with IP validation. A hostname allowlist does not replace IP validation, because an allowed hostname can still suffer from DNS misconfiguration or takeover.

### 3.2. Normalize Hostnames Before Validation

URL parsers and hostnames must be normalized consistently before enforcing policy:

- Allow only the `https` scheme if business logic does not require HTTP; if both are supported, allow only `http`/`https` and restrict ports.
- Reject userinfo such as `https://trusted.example@evil.example/`.
- Normalize internationalized hostnames using IDNA/ASCII under a consistent rule.
- Normalize case and handle trailing dots per DNS policy.
- Parse IPv4/IPv6 literals with a standard address parser, not simple regexes.
- Reject empty or malformed hostnames, zone IDs, or unsupported IP notations.
- Strip fragments before sending requests; fragments are not transmitted in HTTP request targets.
- Restrict allowed ports, usually only 443 and 80 when genuinely needed.

Do not use string checks like `host.contains("trusted.example")` or `host.endsWith("trusted.example")` because they can accept `eviltrusted.example` or `trusted.example.attacker.test`. If subdomains are allowed, match exact hostnames or dot-bounded suffixes: `host == domain` or `host.endsWith("." + domain)` after normalization.

Avoid writing custom URL parsers by splitting strings on `://`, `/`, or `@`. Use a proven URI parser, while still accounting for differences between the parser and the actual HTTP client. The same canonical host, scheme, and port must be used across validation, routing, TLS, and logging.

### 3.3. Resolve, Validate, and Pin Addresses

A safe flow can be described as:

1. Parse the URL and normalize scheme, hostname, and port.
2. Verify the hostname is allowlisted and contains no userinfo or ambiguous syntax.
3. Resolve all CNAME/A/AAAA records via the configured resolver.
4. Reject if no results exist, a CNAME loop is detected, the chain limit is exceeded, or any candidate is in a forbidden range.
5. Select a validated address.
6. Open the socket directly to the selected IP address; do not let the HTTP client resolve the hostname again.
7. Keep the original hostname for HTTP `Host`, TLS SNI, and certificate hostname verification.
8. Verify the actual remote peer address matches the pinned IP.
9. Do not fall back to an unchecked IP if the connection fails.

This is the core anti-TOCTOU defense. Pinning is meaningful only if the transport genuinely connects to the supplied IP. Calling `InetAddress.getAllByName()` and then standard `httpClient.send(uri)` is insufficient if the HTTP client resolves `uri.getHost()` again on its own.

### 3.4. Preserve TLS Hostname Verification When Pinning IPs

When connecting a socket to a pinned IP, never disable TLS certificate verification or change the verified hostname to the IP if the certificate is issued for the original hostname.

The transport must:

- Open TCP to the approved IP.
- Send TLS SNI matching the original hostname.
- Verify the certificate chain and hostname against the original hostname.
- Send HTTP Host/:authority matching the hostname and port.
- Verify the actual remote socket address.

Never use a "trust all certificates" mode to work around connecting directly to an IP. Never omit SNI or hostname verification, as doing so weakens TLS security and can route the request to the wrong virtual host.

### 3.5. DNS Caching Is Not a Pinning Solution

DNS caching can reduce lookup frequency, but it does not guarantee the used address is the validated address. Caches can expire between check and connect; different layers may use different resolvers/caches; HTTP clients may maintain separate caches or re-resolve on retry.

Pinning must bind to each connection attempt or connection pool entry. When using connection pooling, pool keys must bind hostname, port, policy, and the appropriate pinned IP; never reuse connections opened under an old policy after policy changes or credential revocation.

## 4. Redirect Chains Are a New Trust Boundary

### 4.1. Redirects Can Change the Destination

A public server can return:

```http
HTTP/1.1 302 Found
Location: http://127.0.0.1:8080/admin
```

If the HTTP client follows redirects automatically, the subsequent request can reach loopback. Redirects can also point to private IPs, internal hostnames, cloud metadata, admin ports, or disallowed schemes.

Therefore, checking only the initial URL is insufficient. Each `Location` is a new URL that must be parsed, normalized, hostname-verified, DNS-resolved, IP-checked, and connection-pinned from scratch.

### 4.2. Disable Automatic Redirects

For HTTP clients handling untrusted URLs, disable auto-follow redirects by default. The application handles redirects manually so every hop can be inspected.

Do not assume all libraries behave identically. Some clients follow redirects by default; some follow only certain statuses; some convert `POST` to `GET` on 301/302/303 while preserving method/body on 307/308. Verify actual configuration and write tests against the exact transport in use.

If business logic does not require redirects, reject all 3xx responses. That is the simplest and safest option for many URL fetchers.

### 4.3. Validate Every Location

When redirects must be supported:

1. Accept only redirect statuses defined in the contract.
2. Require exactly one valid `Location` header; reject malformed or ambiguous values.
3. Resolve relative Location values against the current URL per URI semantics.
4. Parse and canonicalize the destination URL.
5. Permit only schemes and ports within policy; typically reject HTTPS downgrades to HTTP.
6. Reapply hostname allowlists, DNS resolution, IP classification, and pinning.
7. Check that the redirect does not create a loop and stays within the maximum hop limit.
8. Send the next request only after all checks succeed.

Cap redirects, such as 3 to 5 hops depending on business needs. This limit curbs loops and keeps costs predictable; it does not replace per-hop validation.

### 4.4. Relative Redirects and URL Parsing

`Location` can be an absolute URL, a relative path, or a protocol-relative path starting with `//`. Examples:

```text
/next
../image.png
//other.example/resource
https://other.example/resource
```

Use standard URI resolution to build the target URL, then rerun the full policy. Never concatenate `baseUrl + location`, as that can produce wrong hosts/paths or miss a new authority.

Reject userinfo, unusual schemes (`file:`, `gopher:`, `ftp:`, etc.), and disallowed ports. If the target URL changes origins, do not forward credentials bound to the old origin.

### 4.5. Redirect Chains and Credential Leakage

Redirects can lead to a different origin. Never automatically forward sensitive headers such as:

- `Authorization` or API keys.
- `Cookie` and session credentials.
- `Proxy-Authorization`.
- Internal headers carrying user, tenant, or service identities.
- Headers carrying signed request metadata.

If business logic requires authentication to multiple destinations, issue separate credentials scoped per destination; never forward system bearer tokens to user-controlled hosts. For public URL fetchers, ideally never pass inbound cookies or Authorization headers to outbound requests.

## 5. Combining Hostname Allowlists, IP Policies, and Egress Controls

These three layers reinforce each other:

| Layer | Controls | Cannot Solve Alone |
|---|---|---|
| Hostname allowlist | Restricts domains and ports permitted by business logic | DNS rebinding, domain takeover, redirects to other hosts |
| IP validation + pinning | Ensures sockets connect only to validated, permitted IPs | A public host can proxy to internal services; IP policies can lag updates |
| Egress firewall/proxy | Restricts networks the workload can physically reach | Lacks full business authorization context, redirect logic, or credential forwarding rules |

For integrations with a few fixed providers, allowlists should rely on exact hostnames, ports, and required paths. If using wildcards, define explicitly which subdomains are allowed and who can create subdomains. Never permit all of `*.example.com` if other teams can create records pointing to untrusted assets.

Egress firewalls should block loopback, private, link-local, metadata, and unnecessary networks at the network layer. If an outbound proxy is used, the proxy must perform DNS validation and destination enforcement itself. Having the application check an IP locally and then pass the URL to a proxy that re-resolves it still leaves TOCTOU at the proxy.

## 6. URL Fetcher Resource Limits

SSRF often pairs with resource abuse. A valid destination can still return huge responses, stream indefinitely slow data, or create long redirect chains.

A URL fetcher must limit:

- Connect, TLS handshake, response read timeouts, and total duration across the entire redirect chain.
- Maximum redirects and URL loop detection.
- Header size, body size, and decompressed byte counts.
- Accepted content types and actual content formats.
- Concurrent connections, requests per principal, and per-tenant quotas.
- Retry counts; never retry to an unvalidated IP or a new destination.
- Stored file sizes, retention periods, and post-download processing costs.

Do not trust `Content-Length` alone; responses can omit it or misreport it. Count actual streamed bytes and abort immediately upon hitting the limit. If gzip/br is supported, cap both compressed and decompressed bytes to stop decompression bombs.

Do not buffer entire responses into RAM before checking size. Stream with hard caps and close the socket once limits are exceeded.

## 7. Example Design of a Safe HTTP Fetcher

### 7.1. Separating URL Policy from HTTP Transport

A reviewable design separates responsibilities:

| Component | Responsibility |
|---|---|
| `UrlCanonicalizer` | Parses URLs, normalizes scheme/host/port, and rejects ambiguous syntax |
| `DestinationPolicy` | Validates hostname allowlists, ports, and allowed destination types |
| `SafeDnsResolver` | Resolves CNAME/A/AAAA, detects loops, and returns all candidates |
| `IpAddressPolicy` | Classifies IPv4/IPv6 and rejects special-purpose/private addresses |
| `PinnedHttpTransport` | Connects to the exact approved IP, preserves TLS SNI/hostname verification, and avoids re-resolving |
| `RedirectController` | Disables auto-follow, validates each Location, and enforces hop limits |
| `ResponseLimiter` | Caps timeouts, headers, bodies, decompression, and content types |
| `Audit/Telemetry` | Records logical destination names, policy decisions, and request IDs without logging secrets |

### 7.2. Pseudocode for a Safe Fetch with Redirects

```text
function safeFetch(inputUrl):
    current = canonicalizeAndValidateUrl(inputUrl)
    visited = emptySet()

    for hop from 0 to MAX_REDIRECTS:
        key = canonicalUrlKey(current)
        require(key not in visited)
        visited.add(key)

        require(destinationPolicy.allowsHostAndPort(current))

        dnsResult = resolver.resolveAll(current.hostname)
        require(dnsResult.hasAddresses)
        require(not dnsResult.hasCnameLoop)
        require(dnsResult.chainLength <= MAX_CNAME_DEPTH)

        candidates = normalizeAll(dnsResult.ipv4 + dnsResult.ipv6)
        require(candidates are not empty)
        require(all candidates pass ipAddressPolicy)

        pinnedIp = chooseOneApprovedAddress(candidates)
        response = pinnedTransport.get(
            url = current,
            connectTo = pinnedIp,
            tlsServerName = current.hostname,
            verifyCertificateFor = current.hostname,
            autoRedirect = false,
            timeout = TOTAL_DEADLINE,
            maxHeaderBytes = HEADER_LIMIT,
            maxBodyBytes = BODY_LIMIT
        )

        require(response.remotePeerIp == pinnedIp)

        if response.status is not redirectStatus:
            return validateAndReturnResponse(response)

        require(hop < MAX_REDIRECTS)
        location = requireSingleValidLocation(response)
        nextUrl = resolveRelativeUri(current, location)
        nextUrl = canonicalizeAndValidateUrl(nextUrl)
        require(not isHttpsDowngrade(current, nextUrl))
        current = nextUrl

    reject("redirect limit exceeded")
```

This pseudocode describes required guarantees, not a complete HTTP client. `pinnedTransport` must guarantee connecting strictly to the passed IP, never re-resolving the hostname, still verifying TLS against the original hostname, and never auto-following redirects. Checking `remotePeerIp` only after connecting is too late if the request was already sent to a disallowed address; pinning must take effect before sending data.

### 7.3. Java/Spring: Designing Safe APIs

In Java, dedicated types help avoid passing unvalidated URLs directly to an HTTP client:

```java
record ApprovedTarget(
    URI uri,
    String hostname,
    int port,
    InetAddress pinnedAddress
) {}

interface DestinationPolicy {
    ApprovedTarget validateAndPin(URI uri);
}

interface PinnedHttpTransport {
    SafeResponse get(
        ApprovedTarget target,
        Duration timeout,
        long maxResponseBytes
    );
}
```

`DestinationPolicy.validateAndPin` must handle canonicalization, allowlisting, resolving all A/AAAA records, IP classification, and picking a valid IP. `PinnedHttpTransport.get` must open a socket to `pinnedAddress` while using `hostname` for SNI, the Host header, and certificate verification. This is a design contract; implement it using an HTTP stack supporting custom DNS resolvers/connection routes and verify the remote peer address in tests.

With Apache HttpClient or similar clients, configure a redirect strategy that disables automatic redirects and use a resolver/route planner capable of pinning addresses. With `java.net.http.HttpClient`, setting `followRedirects(NEVER)` is necessary when managing redirects manually; however, the standard API lacks a straightforward way to pass a per-request pinned IP while keeping TLS hostname handling. Never conclude that setting `NEVER` alone stops DNS rebinding. If a transport does not support pinning, use a dedicated egress proxy with destination validation or select a library/connector allowing control over DNS and sockets.

Example of creating a client that does not auto-follow redirects:

```java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .connectTimeout(Duration.ofSeconds(3))
    .build();
```

This client only illustrates disabling auto-redirects and setting a connect timeout. It does not implement DNS pinning, IP policies, response body caps, or per-hop validation on its own. Those controls must be built into the fetcher/transport layer before handling untrusted URLs.

### 7.4. Exact Hostname Allowlist Example

```java
boolean isAllowedHost(String host) {
    String normalized = normalizeHostname(host);
    return normalized.equals("images.partner.example")
        || normalized.equals("cdn.partner.example");
}
```

This example only shows exact host allowlisting. It does not replace DNS/IP validation and redirect validation. If subdomains are allowed, check suffix boundaries after normalization rather than using `contains` or broad regexes.

## 8. Common Implementation Mistakes

| Mistake | Why It Is Unsafe | Remediation |
|---|---|---|
| Resolving DNS to check, then calling `httpClient.get(url)` | Client may re-resolve and get a different IP | Pin the validated IP into the socket/transport |
| Checking only A records | Client may use AAAA | Validate all A and AAAA records |
| Checking only the first IP | Other candidates may be private | Validate every selectable candidate |
| Allowing mixed public/private answers | Happy Eyeballs or retries may select private IP | Reject mixed sets or pass only approved IPs to transport |
| Allowlisting only hostnames | Valid hosts can rebind or redirect | Combine allowlists, IP validation, and pinning |
| Trusting DNS caches or TTLs | Caches may differ between check and connect | Bind sockets to the approved IP |
| Enabling auto-follow redirects | Subsequent hops can target internal resources | Disable auto-follow and validate every hop |
| Checking only the first redirect | Second or third hop can alter destination | Validate the entire chain with a hop cap |
| Forwarding Authorization/Cookies across redirects | Credentials can leak to an attacker origin | Strip credentials on origin changes; ideally send no inbound credentials |
| Blocking only RFC1918 IPv4 | Misses loopback, link-local, IPv6 ULA, and mapped IPv4 | Use full IPv4/IPv6 classification |
| Using `endsWith("trusted.example")` | Accepts suffix-spoofed hostnames | Match exact hosts or dot-bounded suffixes |
| Disabling TLS hostname verification when pinning IPs | Enables MITM or wrong virtual host | Keep SNI and verify certificates against original hostname |
| Checking IP locally while using a resolving proxy | Proxy can still connect to a private IP | Enforce policy at the proxy or use a directly pinned transport |
| Omitting response/redirect/time limits | Can be abused for resource exhaustion | Enforce deadlines, hop limits, byte limits, and concurrency limits |

## 9. Testing DNS Rebinding and Redirect Chains

Tests must verify the actual connected address, not only the return value of a URL validator. Use mock DNS and HTTP servers in an isolated test environment; never probe production metadata or real internal systems.

| Test Group | Scenario | Expected Result |
|---|---|---|
| DNS rebinding | First resolve returns public IP, next returns loopback/private | Transport does not re-resolve; connects only to pinned IP |
| DNS TTL | Zero or very short TTL, constantly changing answers | No TOCTOU between validation and connect |
| Multiple A | One public, one private | Reject mixed answer or use only approved candidate without fallback |
| AAAA | Public A, loopback/ULA/link-local AAAA | IPv6 does not bypass policy |
| IPv4-mapped IPv6 | `::ffff:127.0.0.1` | Normalized and rejected as IPv4 loopback |
| CNAME chain | CNAME spanning domains to a private IP | Chain and final address checked; depth limited |
| CNAME loop | Alias forming a cycle | Rejected safely without infinite resolution |
| Special addresses | Loopback, private, link-local, multicast, reserved | Rejected per IP policy |
| Host canonicalization | Uppercase, trailing dot, IDN, IP literals, ambiguous authorities | Same canonical form used in policy and transport |
| Host allowlist | `trusted.example.attacker.test`, `eviltrusted.example` | Not accepted as valid subdomains |
| Redirect to loopback | Public URL returns `Location: http://127.0.0.1/` | Next hop rejected before connecting |
| Redirect to metadata/private | Location points to link-local or private range | Rejected |
| Redirect chain | Hop 1 public, hop 2 public, hop 3 private | Hop 3 rejected; zero requests sent to private IP |
| Relative redirect | `../next`, `/path`, `//other-host` | Resolved per standard URI rules then policy re-run |
| Redirect loop | A → B → A | Stopped by duplicate URL check or hop limit |
| Scheme/port change | `https` to `http`, `file:`, admin ports | Rejected per policy |
| Credential forwarding | Redirect to a different origin | Authorization, cookies, and secret headers are not forwarded |
| TLS verification | Certificate mismatches original hostname | Handshake fails; verification never disabled as fallback |
| Proxy behavior | Proxy re-resolves hostname after app check | Policy enforced at proxy or request blocked |
| Peer verification | Socket remote IP differs from pinned IP | Request aborted and security event logged |
| Resource limits | Oversized, slow, or overly redirected responses | Aborted at byte, deadline, and hop limits |

### 9.1. Controlled TOCTOU Testing

An essential test simulates a resolver returning two different answers:

1. Resolver returns an allowed test address on the first lookup.
2. The HTTP transport is invoked with the pinned target.
3. The mock resolver is configured to return a different address if queried a second time.
4. The test confirms the transport never invokes the resolver a second time and targets the exact approved IP.

This test proves the binding between check and use. Unit tests on `isPublicIp()` or `isAllowedHost()` alone do not prove the transport is safe.

### 9.2. Redirect Chain Testing

Create a mock HTTP server with routes:

- `/start` returns a redirect to an allowed public test hostname.
- `/second` returns a redirect to a forbidden hostname.
- `/loop-a` and `/loop-b` redirect back and forth.
- `/large` returns a body exceeding the limit.
- `/slow` sends no data before the deadline.

Verify requests never reach forbidden destination servers, never forward credentials on origin changes, and never exceed time/response caps.

## 10. Logging, Monitoring, and Incident Response

### 10.1. Log Enough for Investigation Without Storing Secrets

Outbound request logs should record:

- Request ID/trace ID and calling service.
- Logical destination name or normalized hostname as needed.
- Scheme, port, redirect hop count, and policy decision.
- Classified DNS answers as appropriate metadata, avoiding unnecessary data retention.
- Pinned IP or target fingerprint if allowed by policy.
- TLS outcome, peer IP, timeouts, response status, and byte count.
- Rejection reason codes such as `HOST_NOT_ALLOWED`, `PRIVATE_ADDRESS`, `REDIRECT_BLOCKED`, or `DNS_REBIND_SUSPECTED`.

Do not log Authorization headers, cookies, API keys, URLs with query secrets, or full response bodies. If user-provided hostnames may contain personal data, restrict read access and retention periods.

### 10.2. Metrics and Alerts

Track:

- Number of rejected URLs by policy reason.
- Rate of DNS answers containing mixed public/private addresses.
- Overly long CNAME chains, loops, or resolution errors.
- Average/maximum redirect hops and blocked redirects.
- Peer IP mismatches against pinned IPs.
- Timeouts, TLS failures, response-size rejections, and connection errors.
- Egress attempts to private, link-local, or non-allowlisted hosts.

A spike in `PRIVATE_ADDRESS` or blocked redirects can indicate scanning or SSRF probing. Never alert on a single hostname alone; correlate caller identity, endpoint, tenant, and frequency.

### 10.3. When Confirmed or Suspected SSRF Occurs

1. Identify the endpoint, principal, URL, DNS answers, pinned/peer IPs, and redirect chain involved.
2. Revoke credentials or tokens that could have been accessed via metadata/internal services.
3. Isolate affected workloads or egress paths if needed.
4. Review internal service access logs, metadata access, and credential usage after the suspected exposure window.
5. Block the exploited destination/redirect policy and audit other URL fetchers sharing the transport.
6. Add regression tests for the specific DNS rebinding and redirect chain pattern.
7. Verify egress firewall, proxy, and peer-IP enforcement after deployment.

Never just update DNS or block one domain and close the investigation. Determine whether requests actually accessed internal data or credentials.

## 11. Pre-Release Checklist

- [ ] Fixed destination allowlist preferred over accepting arbitrary URLs.
- [ ] URLs parsed and canonicalized with a standard parser; userinfo and unnecessary schemes/ports rejected.
- [ ] Hostnames normalized for IDNA, case, and trailing dots before allowlist checks.
- [ ] Allowlists use exact hostname matching or dot-bounded suffix matching.
- [ ] CNAME chains and all A/AAAA records resolved; depth capped and loops detected.
- [ ] All IPv4/IPv6 candidates checked, including loopback, private, link-local, ULA, multicast, reserved, and mapped IPv4.
- [ ] Mixed public/private answers rejected, or transport constrained strictly to approved IPs without fallback.
- [ ] Sockets connect to the exact validated IP without re-resolving the hostname.
- [ ] TLS SNI, Host header, and certificate hostname verification still use the original hostname.
- [ ] Remote peer address verified; TLS verification never disabled for pinning.
- [ ] Auto-follow redirects disabled; every Location parsed, normalized, resolved, and revalidated.
- [ ] Redirect chains enforce hop limits, loop detection, and block HTTPS downgrades if prohibited by policy.
- [ ] Credential headers never forwarded to different origins.
- [ ] Proxies enforce destination validation if the proxy performs DNS resolution/connections.
- [ ] Egress firewalls block unnecessary internal networks and metadata.
- [ ] Timeouts, body/header caps, decompression limits, concurrency, and quotas enforced.
- [ ] Tests cover DNS rebinding, multiple A/AAAA, CNAMEs, IPv6, redirect chains, proxies, and peer-IP mismatches.
- [ ] Logs/metrics capture policy decisions without exposing tokens, cookies, or query secrets.

## Conclusion

DNS rebinding exploits the gap between the checked address and the connected address; redirect chains alter the destination after the initial URL passes checks. Defending against both requires binding DNS validation to the socket via IP pinning, checking all A/AAAA and CNAME records, preserving TLS hostname verification, disabling auto-redirects, and revalidating every hop. Combining hostname allowlists, egress controls, resource limits, logging, and TOCTOU testing keeps URL fetchers from becoming bridges from public APIs into internal networks.
