# Validating Destination IP Addresses, DNS Rebinding, and Internal Networks

## 1. Problem: An External URL Can Cause an HTTP Client to Call the Internal Network

Suppose a Java application provides avatar fetching, webhook verification, report downloading by URL, or document previews. A user or external system supplies an address:

```json
{
  "sourceUrl": "https://cdn.partner.example.invalid/assets/logo.png"
}
```

The application passes this value into `WebClient.get().uri(sourceUrl)` and reads the response. If the destination URL can be controlled by an untrusted actor, the application faces **Server-Side Request Forgery (SSRF)**: instead of calling a legitimate partner, the HTTP client can become a bridge to loopback, RFC1918 networks, cloud instance metadata, admin endpoints, or internal services that the requester cannot reach directly.

A subtler variant is **DNS rebinding**. At the moment the application checks it, the hostname resolves to a public address; at the moment the HTTP library resolves it again to establish a socket, the same hostname returns a private or loopback address. Because validation is **not bound to the actual socket**, a URL that appeared permitted can reach a network range that should have been denied.

This lesson belongs to the **Outbound Security** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Module scope: designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing. This lesson focuses on **validating destination IP addresses, DNS rebinding, and internal networks** during outbound HTTP requests.

### Learning Objectives

After this lesson, you will be able to:

1. Build a threat model for outbound HTTP destinations and distinguish hostname, DNS answer, remote socket address, and HTTP origin.
2. Choose positive allowlists by **scheme + host + port + destination range** instead of URL regexes or small hostname denylists.
3. Classify IPv4, IPv6, link-local, loopback, private, shared/special-use, IPv4-mapped, NAT64/transition addresses, and cloud metadata endpoints.
4. Explain DNS rebinding, redirect chaining, and **time-of-check/time-of-use (TOCTOU)**.
5. Bind validation to the **actual connection path**, rather than checking `InetAddress.getAllByName` and handing the hostname to another library to re-resolve.
6. Build safe adapters with Apache HttpClient 5/Spring RestClient; understand limitations of JDK HttpClient, WebClient/Reactor Netty, and proxies.
7. Combine application policy with egress proxies/firewalls, TLS verification, quotas, and secret protection.
8. Design regression tests using fake DNS resolvers, redirect servers, and network egress fixtures.

**Technology scope:** Java 17, Spring Framework 6.x/Spring Boot 3.x, Apache HttpClient 5.5+, Reactor Netty 1.x, and compatible releases. Primary references: OWASP SSRF Prevention Cheat Sheet, IANA Special-Purpose Address Registries, Java `InetAddress`, and Apache `DnsResolver`. Illustrative IPs/hostnames must never be used as targets to attack or test infrastructure outside your control.

## 2. SSRF Is a Trust Boundary Failure, Not Just a Bad URL

An HTTP client may possess **greater network reachability than the caller**:

- A public front-end API cannot call cloud metadata, whereas the process running on the VM can.
- SaaS users cannot reach internal VPC database/admin HTTP dashboards, whereas the backend can.
- A webhook verification service holds proxy credentials or an mTLS client identity.
- A document preview worker runs in a network with many internal DNS names and outbound routes.
- An HTTP client carries `Authorization`, cookies, API keys, or mTLS certs meant only for one upstream.

If the upstream URL is influenced by external data, a caller can make the backend:

- Send requests to targets violating policy.
- Read and **relay response data** from the internal network.
- Send sensitive headers/credentials to untrusted origins.
- Induce load or side effects on internal HTTP services.
- Probe service status via timing, status codes, or errors even when the response body is not returned verbatim.

Consequently, SSRF prevention cannot stop at "do not return the response to the user"; merely **connecting to a disallowed target** can cause side effects or leak metadata via side channels.

### 2.1. Data Sources That Can Indirectly Control URLs

| Entry Point | Data Influencing Outbound Request | Risk |
|---|---|---|
| `POST /image-preview` | User-submitted URL | Fetches arbitrary hosts |
| Webhook URL in partner profile | Destination configured via UI | Calls into internal network |
| Document/PDF/HTML renderer | `img src`, CSS import, redirect | Fetches unintended subresources |
| RSS/feed importer | Feed URL and enclosure links | Redirects to another host |
| OAuth/OIDC discovery | Tenant-supplied issuer/metadata URL | Calls token/jwks endpoints in wrong trust domain |
| URL embedded in API response | Redirect, `nextPageUrl`, link relation | Second-order SSRF |
| File downloader | Source URL and redirect chain | Reads metadata/internal URLs |
| Admin "test connection" | User-entered host/port | Probes internal network without policy |

Do not check only the initial HTTP request body. Any URL obtained from **third-party responses**, tenant-editable config files, CSV, XML, HTML, or redirects must also be treated as **untrusted** unless an explicit trust contract exists.

## 3. Defense-in-Depth Model

A safe outbound system never relies on a single regex:

```mermaid
flowchart TD
    A["User input / external link"] --> B["Strict URI parse"]
    B --> C{"Scheme, host, port, userinfo, syntax valid?"}
    C -->|"No"| X["Deny + audit"]
    C -->|"Yes"| D["Exact hostname / endpoint allowlist"]
    D -->|"No"| X
    D -->|"Yes"| E["DNS resolve A + AAAA on execution path"]
    E --> F{"All candidate IPs permitted?"}
    F -->|"No"| X
    F -->|"Yes"| G["Bind connect to verified IP"]
    G --> H["Network egress firewall / gateway"]
    H --> I{"Actual destination permitted?"}
    I -->|"No"| X
    I -->|Yes| J["TLS verification, HTTP request"]
    J --> K{"3xx redirect?"}
    K -->|"Yes"| L["Deny by default or re-validate entire chain"]
    L --> B
    K -->|"No"| M["Bounded response / safe result"]
```

In practice, the ordering of DNS and redirects may be governed by the transport library; you must ensure **checks occur on the actual connection path**, including pool reuse, proxies, and all retries.

| Layer | Policy | Why Needed |
|---|---|---|
| **Business/API** | Use IDs or partner enums instead of arbitrary URLs | Minimizes attacker control surface |
| **URI parser** | HTTPS only, valid host, restricted ports | Eliminates disallowed schemes/authorities |
| **Host allowlist** | Exact hostname from trusted config | Blocks arbitrary domains |
| **DNS/IP validation** | Check all candidate addresses and connected address | Blocks private/special-use + rebinding |
| **Redirect policy** | Disable auto redirects or validate every hop | Prevents trust-boundary switching |
| **TLS** | Verify hostname/CA, proper SNI | Never "pin IP" by disabling server verification |
| **Proxy/egress** | Central egress policy, deny-by-default firewall | Protects libraries and code paths that bypass validators |
| **HTTP semantics** | Header allowlist, response size/time limits | Reduces credential leaks, exfiltration, and resource abuse |
| **Observability** | Block reason, actual connected IP, audit | Diagnoses issues and prevents regressions |

**Strongest preference:** if you only call a few known partners, **never accept arbitrary URLs**; use a dedicated RestClient/WebClient with server-configured base URL and transport.

## 4. Hostname Checks and IP Checks Are Two Different Controls

A **hostname allowlist** answers "is this an approved partner or source?" An **IP/network policy** answers "which network segment will the socket reach?" A valid hostname can return an invalid IP; a valid public IP does not prove the hostname belongs to a partner.

Example:

```text
Business allowlist:
  media.partner.example.invalid : 443

DNS answer #1:
  media.partner.example.invalid -> public address A (allow)

DNS answer #2:
  media.partner.example.invalid -> 10.0.0.5 (deny)
```

**Never** inspect only one DNS answer and ignore the remaining A/AAAA records. The HTTP client may select another address due to Happy Eyeballs, fallback, retries, or DNS cache changes.

### 4.1. Allowlist Rules to Enforce

- Compare canonicalized ASCII hostnames using **exact equality** whenever possible.
- If wildcards are used, enforce label boundaries and domain ownership; `endsWith("example.com")` is insufficient.
- Verify `scheme=https` and `port=443` or an explicitly approved port set.
- Handle FQDN trailing dots consistently; never let parser and resolver interpret them differently.
- Disallow userinfo (`user:pass@host`), fragments, and malformed authorities.
- Never allow a tenant/attacker-managed domain to masquerade as a trusted partner via CNAME when checking host text alone; IP validation remains mandatory.
- Never use reverse DNS/PTR to decide whether a host is trusted: PTR records are controlled by the IP owner and do not guarantee forward-confirmed domain ownership.
- When business logic has a list of service IDs, map ID → server-configured URL; never forward a raw user URL.

### 4.2. A "Public IP Address" Is Not an Authorized Identity Either

A public address can still belong to an attacker host or an unintentionally exposed internal service. Public-range validation is a **filter excluding special networks**, not a replacement for positive host/partner allowlists and application authorization.

## 5. IPv4 Ranges to Recognize

A **public-internet-only** policy must reject not only RFC1918 but many other special-purpose ranges. The following table lists typical groups, **not an exhaustive list**. IANA registries evolve over time and include per-prefix exceptions/definitions for `Globally Reachable`; systems should use maintained libraries and policies.

| IPv4 Prefix | Category | Default Policy for Public-Internet-Only |
|---|---|---|
| `0.0.0.0/8` and `0.0.0.0/32` | "This network" / unspecified | Deny |
| `10.0.0.0/8` | RFC1918 private | Deny |
| `172.16.0.0/12` | RFC1918 private | Deny |
| `192.168.0.0/16` | RFC1918 private | Deny |
| `127.0.0.0/8` | Loopback | Deny |
| `169.254.0.0/16` | Link-local, many cloud services | Deny |
| `100.64.0.0/10` | Shared address space / CGNAT | Deny |
| `198.18.0.0/15` | Benchmarking | Deny |
| `192.0.2.0/24` | TEST-NET-1 documentation | Deny |
| `198.51.100.0/24` | TEST-NET-2 documentation | Deny |
| `203.0.113.0/24` | TEST-NET-3 documentation | Deny |
| `224.0.0.0/4` | Multicast | Deny |
| `240.0.0.0/4` | Reserved/limited use | Deny |
| `255.255.255.255/32` | Limited broadcast | Deny |
| `192.0.0.0/24` and carve-outs | IANA protocol assignments/special use | Per registry, deny-by-default in security policy |
| New special-use prefixes | IANA updates | Maintain policy rather than freezing old tables |

**Do not infer public IPv4 solely from `!isSiteLocalAddress()`.** Java's `InetAddress.isSiteLocalAddress()` does not equate to the full list of ranges forbidden from an SSRF-sensitive endpoint. For example, `100.64/10` or `198.18/15` are not RFC1918 yet still must be denied under an internet-only policy.

### 5.1. Cloud Metadata Must Be Blocked at the Network Layer

A concrete example on AWS EC2 is the Instance Metadata Service at `169.254.169.254`; in IPv6-enabled environments, there is also `fd00:ec2::254`. The IPv4 address is link-local; the IPv6 address is unique-local. Block **the corresponding network ranges and identified metadata endpoints**, not just a single URL path.

IMDSv2's session-token requirement reduces certain risks, yet is **no excuse** to permit arbitrary URL-fetching jobs to access metadata. Egress network policies, least-privilege workload credentials, and IMDS configuration are all necessary defensive layers.

## 6. IPv6: You Cannot Filter IPv4 Alone

| IPv6 Prefix | Group | Internet-Only Policy |
|---|---|---|
| `::1/128` | Loopback | Deny |
| `::/128` | Unspecified | Deny |
| `fc00::/7` | Unique-local | Deny |
| `fe80::/10` | Link-local | Deny |
| `ff00::/8` | Multicast | Deny |
| `2001:db8::/32` | Documentation | Deny |
| `3fff::/20` | Documentation (RFC 9637) | Deny |
| `::ffff:0:0/96` | IPv4-mapped | Unwrap embedded IPv4 and apply IPv4 policy |
| `64:ff9b::/96` | Well-known NAT64 translation | Needs network and embedded-IPv4 policy, never blindly allow |
| `2002::/16` | 6to4/transition | Govern by policy; never assume all mapped IPs are public |
| Other IPv6 special-purpose ranges | IANA registry | Follow registry and actual network |

**`Inet6Address.isSiteLocalAddress()` is not a complete check for `fc00::/7`**; do not rely solely on `InetAddress.isAnyLocalAddress()`, `isLoopbackAddress()`, `isLinkLocalAddress()`, `isSiteLocalAddress()`, and `isMulticastAddress()` to declare an IP permitted.

An IPv6 global-looking address can still route to internal infrastructure over a VPN/overlay, or belong to a special-purpose registry. Define an appropriate network policy instead of hardcoding the assumption "IPv6 with `:` means public."

### 6.1. IPv4-Mapped and Translation Addresses

`::ffff:127.0.0.1` represents an IPv4 loopback address in mapped form. Depending on parser, OS, and JDK, it may normalize to IPv4 `127.0.0.1` or remain in 16-byte form. Security code must guarantee **equivalent policy outcomes**.

With NAT64 (which may use network-customized prefixes, not just the well-known prefix), IPv6 addresses can represent/route to IPv4. You cannot ensure protection for IPv4 private networks merely by filtering `64:ff9b::/96`; policies and egress enforcement must understand the environment's NAT64 configuration.

### 6.2. Scope IDs and Zone Identifiers

IPv6 link-local addresses often require zone/scope identifiers (`%eth0` or URI-escaped forms). For a public-internet-only fetch service, there is no valid business reason to accept zone IDs in user URLs: reject them.

Do not write string-splitting logic at `%` and treat the remainder as a hostname or IP. URI parsers, percent-encoding, and IP literal syntax have specific semantics; use trusted libraries and test them.

## 7. IP Literals Have Multiple Representations

Never compare user URLs/IPs as raw strings. Some URL parsers and libraries interpret numeric host notations or percent-encoding differently from regex validators.

| Input Category | Risk of String-Only Checks | Handling |
|---|---|---|
| IPv4 dotted decimal | Text prefix check misses CIDR boundaries | Parse 4 bytes and test network |
| Numeric, octal/hex/mixed forms | Parsers accept them inconsistently | Reject noncanonical IP literals; do not "guess" |
| Shortened/varied IPv6 forms | String comparison misses equivalences | Parse canonical 16 bytes |
| IPv4-mapped IPv6 | Private address hidden inside IPv6 syntax | Normalize and apply IPv4 policy |
| IPv6 zone/scope | Can select an internal interface | Deny for untrusted public fetch |
| Percent-encoded authority | Validator and HTTP library decode differently | Strict parsing, reject anomalies |
| Unicode/IDN hostname | Confusable characters/labels | IDNA/ASCII normalization + exact allowlist |
| Trailing FQDN dot | `example.com.` and `example.com` may resolve identically | Canonicalize consistently before comparing |

OWASP recommends Apache Commons Validator's `InetAddressValidator.isValid` for Java IP literal validation because it catches tricky representations. **Never call `InetAddress.getByName(untrustedText)` just to decide whether a string is an IP literal**: that API can perform a DNS lookup and turn parsing into a network action.

### 7.1. Do Not Use Regex Blacklists for Hostnames

Patterns like the following are insufficient:

```java
// Anti-pattern: text check does not prove actual connected IP.
if (!url.contains("localhost")
        && !url.contains("127.0.0.1")) {
    webClient.get().uri(url).retrieve(); // Unsafe.
}
```

Even with careful string handling, a hostname can still resolve to a private IP **at a later moment**. The goal is binding **canonicalized URI, DNS answer, and socket destination** together.

## 8. DNS Rebinding: Time-of-Check Is Not Time-of-Use

Suppose an adapter does:

```java
InetAddress[] checked = InetAddress.getAllByName(host);
assertAllPublic(checked);

// Dangerous: HTTP library may re-resolve host itself.
return HttpClient.newHttpClient().send(
    requestFor("https://" + host + "/resource"),
    HttpResponse.BodyHandlers.ofString());
```

Race diagram:

```mermaid
sequenceDiagram
    participant A as Attacker-controlled DNS
    participant V as URL validator
    participant H as HTTP transport
    participant I as Internal endpoint
    V->>A: DNS query for allowlisted-looking host
    A-->>V: Public address (pass check)
    Note over V,H: Time gap / cache difference
    H->>A: DNS query at connect
    A-->>H: Private address
    H->>I: TCP connection and HTTP request
    I-->>H: Internal response
```

The problem is not merely low DNS TTL. The HTTP client may use a **different DNS resolver**, DNS cache, proxy, IPv6 family, fallback address, or run well after validation. If the validator and transport **do not use the exact same verified address set**, policy can be bypassed.

### 8.1. "Caching DNS Longer" Is Not a Complete Solution

- JVM DNS caching depends on security properties like `networkaddress.cache.ttl` and runtime implementation.
- Reactor Netty has its own resolver and cache.
- A proxy may resolve hostnames on **another machine**.
- Connection pools may reuse sockets without performing a new DNS lookup.
- Redirects introduce a **new hostname or URL** requiring independent policy checks.
- DNS answers can contain multiple A + AAAA records within a single lookup.

Setting TTL to 60 seconds does not guarantee requests go to the address inspected by the validator. Caching improves performance and some stability; it does not replace connect-time policy.

## 9. Connection Rule: Verify the Exact IPs the Transport Uses

A trustworthy design must pick one of these clear approaches:

1. **Application-controlled transport resolver**: the exact resolver used to connect queries DNS, verifies **all addresses**, returns **only approved addresses** to the connection operator, with no second lookup afterward.
2. **Explicit validated address binding**: connects to the checked IP address while **preserving the original hostname** for HTTP `Host`, TLS SNI, and hostname verification; requires full transport API support.
3. **Trusted egress proxy/gateway**: the proxy enforces allowlist + DNS/IP checks **at the exact point of opening the outgoing socket**; the application cannot bypass the proxy.
4. **Dedicated fixed-destination client**: accepts no arbitrary URLs; routes, pools, TLS, and hostnames are pre-configured and network egress permits only those targets.

In every approach, verify **both IPv4 and IPv6**, handle all addresses/alternative records/fallbacks, and fail closed when no permitted address exists.

### 9.1. Validate All, Then Connect

Under a public-only policy, the logically safest rule is: if any DNS answer falls in a denied range, **reject the entire hostname resolution**. Never let the HTTP library pick the first address from a mixed `public + private` set.

Another option is filtering to **return only allowed addresses** and connecting to one of them; however, you must ensure no fallback/unvalidated lookup occurs and maintain clear policy for misconfigured hostnames. In security-sensitive systems, rejecting the entire answer set when any suspicious address appears is easier to reason about and audit.

### 9.2. Preserve TLS Hostname When Pinning an IP

Do not do:

```text
URI = https://203.0.113.10/
Host: partner.example.invalid
TLS verify: disabled
```

Changing the URI to an IP and disabling HTTPS verification is **not** a secure solution. The transport must support connecting TCP to the checked IP while keeping **TLS SNI/hostname verification** on the approved target hostname, alongside protocol-compliant HTTP authority/`Host`. For HTTP/2, `:authority` and connection coalescing must also be accounted for.

## 10. Redirects: A Checked URL Can Still Switch Destinations

301, 302, 303, 307, or 308 redirects can cause the client to change scheme, host, port, or path. A redirect from an approved public hostname to an internal target is a **new request needing full re-evaluation**.

Default policy for SSRF-sensitive fetches:

- **Disable automatic redirects**.
- If business logic must follow redirects, application code must extract `Location`, resolve relative URIs with **proper semantics**, re-verify scheme/host/port/IP/destination from scratch, and cap hop counts.
- Every hop must preserve method/body/authorization policy: never send Bearer tokens, cookies, or proxy credentials to unapproved origins.
- Disallow `https` → `http` redirects when policy requires TLS.
- Block cycles, long chains, cross-origin hops, and redirects to non-HTTP schemes.
- Bound total timeout, bytes, and retries across the whole chain rather than resetting budgets per hop.

### 10.1. JDK HttpClient Can Disable Redirects

```java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .connectTimeout(Duration.ofSeconds(2))
    .build();
```

This is only **one defensive layer**. It does not include a custom public-IP connect-time resolver; see Section 17. On other libraries, verify default redirect behavior and effective settings, especially when the backend changes via Spring request factories.

### 10.2. Do Not Read Location and Blindly Resend

```java
// Anti-pattern: Location is untrusted data.
String next = response.headers()
    .firstValue("Location").orElseThrow();
return fetch(next);  // Lacks validation, hop limit, deadline.
```

Even when a redirect points to the same hostname, DNS can change on the new connection. **Every connect** must pass consistent enforcement.

## 11. Define an Explicit Policy Before Writing Java

A destination policy should not just return a Boolean from a regex. It needs a **business definition**:

```text
DestinationPolicy {
  purpose: media-import
  schemes: [https]
  allowed_hosts:
    - media.partner.example.invalid
  allowed_ports: [443]
  allowed_ip_ranges: maintained, approved public destinations
  denied_ranges: current IANA special-purpose + organization private
  dns:
    validate_every_connect: true
    reject_mixed_public_private_answers: true
  redirects: disabled
  proxy: direct OR explicitly trusted egress proxy
  tls: hostname_verification_required
  credentials: none for user-provided media URLs
  limits:
    max_response_bytes: bounded
    max_redirects: 0
    deadline: bounded
}
```

This is a **policy sketch**, not a Spring YAML schema. Its purpose is separating policy decisions from request configuration so they can be reviewed and tested.

### 11.1. Two Distinct Business Models

| Application Capability | Preferred Protection Strategy |
|---|---|
| Call only known partner APIs | Accept no URLs; map partner ID → fixed client/base URL |
| Download images from known CDNs | Host/scheme/port allowlist + IP/connect guards |
| Let users check arbitrary Internet URLs | Isolated egress proxy, public-only destination guard, sandbox, strict quotas |
| Connect to an authorized internal API | **Exact** positive allowlist for private CIDR/host/port and separate identity |
| Accept tenant callback/webhook URLs | Review/registration + restricted probing, per-tenant egress guard |
| Fetch subresources inside HTML/PDF | Renderer sandbox + same policy on all subresource fetches |
| Use cloud SDK against metadata/credential endpoint | Only dedicated trusted component allowed, never shared with generic URL fetches |

**Deny-by-default:** if you cannot define what constitutes an allowed address for a request, never let the HTTP client emit the request and decide afterward.

## 12. Strict URI Parsing: Java 17 Example for a Trusted Partner

First validate **URL structure and hostname**. The following example intentionally allows only **allowlisted ASCII DNS hostnames**, rejecting IP literals and direct Unicode. This is Layer 1; **it is not full SSRF protection**.

```java
public final class PartnerUrlPolicy {
    private static final Set<String> HOSTS = Set.of(
        "media.partner.example.invalid"
    );

    public static URI validate(String raw) {
        final URI uri;
        try {
            uri = URI.create(raw);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid URI", ex);
        }

        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.isOpaque()
                || uri.getRawAuthority() == null
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException(
                "Unsupported URL structure");
        }

        String host = uri.getHost();
        if (host == null || !host.equals(
                host.toLowerCase(Locale.ROOT))) {
            // Example accepts only canonical lowercase hosts.
            throw new IllegalArgumentException("Invalid host");
        }

        // FQDN policy intentionally rejects IP literals, trailing dots,
        // percent-encoded authority, Unicode hosts, or zone IDs.
        if (!HOSTS.contains(host)
                || !host.equals(uri.getRawAuthority()
                    .replaceFirst(":443$", ""))) {
            throw new IllegalArgumentException(
                "Host not allowlisted");
        }

        int port = uri.getPort();
        if (port != -1 && port != 443) {
            throw new IllegalArgumentException(
                "Disallowed destination port");
        }

        return uri;
    }
}
```

This example prioritizes **readability of a fixed-domain policy** over supporting the entire URI grammar. It forbids userinfo, fragments, non-standard ports, redirects, and arbitrary hostnames. `getRawAuthority()` holds host and port; the text comparison here intentionally enforces strict syntax to reject unusual forms. In production, use a trusted URI parser/canonicalizer that is fuzz-tested and matches your HTTP library's contract; avoid rebuilding full URL grammar via regexes or `replaceFirst` chains when general IDN/IPv6/ports are needed.

**Key limitation:** even with an allowlisted hostname, this step **does not confirm the actual IP that will be connected**. You must apply a `DnsResolver` or egress gateway from Sections 15–18.

### 12.1. Conditionally Allowing IDN

If a partner genuinely uses Internationalized Domain Names, normalize via IDNA/`IDN.toASCII(..., IDN.USE_STD3_ASCII_RULES)` before comparing against the canonical ASCII allowlist; test Unicode confusables, dot variants, uppercase, trailing dots, and parser behavior. Never convert arbitrary Unicode user text into a domain and accept it just because a suffix resembles a brand.

### 12.2. Avoiding URL Parsing Discrepancies

Only one policy function should be invoked at the endpoint adapter. Never use one parser to validate and then concatenate raw URL strings to a transport using another parser. Fields to inspect include:

- `scheme`, `authority`, `host`, `port`, `userInfo`, `rawPath`, `rawQuery`, `fragment`.
- `@`, percent-encoding, control characters, and backslashes.
- `[IPv6]` host literals, Unicode/IDN, trailing dots, uppercase.
- Relative URIs and base URL resolution.
- How the HTTP client handles default ports.
- Queries/paths used to invoke side-effecting internal APIs.
- Hostless URIs, oversized URIs, or embedded URLs in queries.

**Some parsers accept syntax that others reject**. Pick one clear canonical standard, pass only the **validated URI** into the matching adapter, and block raw user input from bypassing this API.

## 13. CIDR: Compare by Bytes, Not String Prefixes

Checking `ip.startsWith("10.")` is not equivalent to RFC1918 CIDR membership, and certainly does not work for IPv6.

Prefix-matching algorithm:

```java
public record Cidr(byte[] network, int prefixBits) {

    public Cidr {
        network = network.clone();
        if (prefixBits < 0 ||
                prefixBits > network.length * 8) {
            throw new IllegalArgumentException(
                "Invalid CIDR prefix length");
        }
    }

    @Override
    public byte[] network() {
        return network.clone();
    }

    public boolean contains(InetAddress address) {
        byte[] ip = address.getAddress();

        if (ip.length != network.length) {
            return false;
        }

        int fullBytes = prefixBits / 8;
        int leftBits = prefixBits % 8;

        for (int i = 0; i < fullBytes; i++) {
            if (ip[i] != network[i]) {
                return false;
            }
        }

        if (leftBits == 0) {
            return true;
        }

        int mask = (0xFF << (8 - leftBits)) & 0xFF;
        return ((ip[fullBytes] & 0xFF) & mask)
                == ((network[fullBytes] & 0xFF) & mask);
    }
}
```

Construct `Cidr` from **verified prefix byte arrays**, or use a trusted IP/CIDR library. The `record` clones the array in both constructor and accessor to prevent silent policy mutation through a mutable byte array.

### 13.1. This Is Not a Complete Public-IP Classifier

`contains` checks membership only for **one given CIDR**. It **does not** know which ranges are reserved/private/CGNAT/metadata. Prefix lists must come from IANA registries and maintained network policies with tests and update mechanisms.

Specifically:

- Do not mark all of `2001::/16` private just because certain exceptions live inside it.
- Do not confuse a `2001:db8::/32` documentation address with a production destination.
- Do not treat `InetAddress.isSiteLocalAddress() == false` as sufficient to allow an address.
- When environments use NAT64/dual-stack, check routing/policy accordingly rather than inferring from string representations.
- If business logic allows only a partner with stable official IP prefixes, **allowlisting those prefixes** can be simpler and safer than maintaining a full public-IP classifier.

### 13.2. IP Policy Interface Concept

```java
@FunctionalInterface
public interface DestinationAddressPolicy {
    boolean isAllowed(InetAddress candidate);
}
```

In production, implementations of this interface must be tested against IANA special-use prefixes, enterprise-denied subnets, public-only rules, or partner-approved network allowlists. **Never return `true` by default when classification fails**; fail closed and record the reason in sanitized metrics/logs.

## 14. Combining Host Policy and IP Policy

The final decision:

\[
\operatorname{Allow}(request, ip) =
\operatorname{SchemeAllowed}(request)
\land \operatorname{HostAllowed}(request)
\land \operatorname{PortAllowed}(request)
\land \operatorname{AddressAllowed}(ip)
\land \operatorname{EgressAllowed}(ip)
\]

If DNS returns set `A = {ip1, ip2, ..., ipN}`, a strict policy can require:

\[
\forall ip \in A:\ \operatorname{AddressAllowed}(ip)
\]

One public IP and one private IP in the same DNS response → **refuse connection**. This is a consistent, auditable choice for generic fetchers.

### 14.1. When Policy Takes Effect

| Moment | Action Required | Risk if Omitted |
|---|---|---|
| On receiving URL | Check URI/host/port | Off-allowlist domains |
| On resolving hostname | Check all A/AAAA candidates | Private/special-use DNS answers |
| On connecting socket | Use only checked IP, or egress gateway checks | DNS rebinding/TOCTOU |
| On reusing pooled connection | Pool bound to proper origin/trust policy | Reusing connection from another client |
| On redirect | Repeat from URI validation | Cross-origin/redirect SSRF |
| On retry | Never bypass policy via another socket/DNS path | Retrying to an unchecked endpoint |
| With proxy | Policy at proxy or controlled direct route | Destination resolved on proxy side |
| On response | Size/time limits, no secret forwarding | Data exfiltration/resource exhaustion |

## 15. Apache HttpClient 5: Validating DNS Inside the Connection Resolver

Apache HttpClient 5.x allows passing a custom `DnsResolver` into `PoolingHttpClientConnectionManagerBuilder.setDnsResolver(...)`. Crucially, **this DNS resolver is invoked by the connection operator at socket-creation time**; the returned addresses are the candidates for the library's connection.

### 15.1. `GuardedDnsResolver` with a Hostname Allowlist

```java
public final class GuardedDnsResolver implements DnsResolver {
    private final Set<String> approvedHosts;
    private final DestinationAddressPolicy addressPolicy;

    public GuardedDnsResolver(
            Set<String> approvedHosts,
            DestinationAddressPolicy addressPolicy) {

        this.approvedHosts = Set.copyOf(approvedHosts);
        this.addressPolicy =
            Objects.requireNonNull(addressPolicy);
    }

    private void ensureHost(String host)
            throws UnknownHostException {
        String normalized = host.toLowerCase(Locale.ROOT);

        if (!approvedHosts.contains(normalized)) {
            throw new UnknownHostException(
                "Destination host is not approved");
        }
    }

    @Override
    public InetAddress[] resolve(String host)
            throws UnknownHostException {

        ensureHost(host);

        // This is also the resolution used by the connect operator.
        InetAddress[] candidates =
            SystemDefaultDnsResolver.INSTANCE.resolve(host);

        if (candidates == null || candidates.length == 0) {
            throw new UnknownHostException(
                "No DNS addresses available");
        }

        for (InetAddress candidate : candidates) {
            if (!addressPolicy.isAllowed(candidate)) {
                throw new UnknownHostException(
                    "DNS answer contains disallowed address");
            }
        }

        return candidates.clone();
    }

    @Override
    public String resolveCanonicalHostname(String host)
            throws UnknownHostException {
        ensureHost(host);
        return host;
    }
}
```

Imports include `org.apache.hc.client5.http.DnsResolver`, `SystemDefaultDnsResolver`, `InetAddress`, `UnknownHostException`, `Objects`, `Set`, and `Locale`.

**Why this option beats preflight-only DNS:** the resolver is used by the connection manager at connect time and returns only the approved address set. Still, it is **sufficient only** when:

- The HTTP transport **actually** uses this resolver on every direct path.
- No proxy independently resolves hostnames elsewhere.
- No fallback/redirect/alternate HTTP client skips the guard.
- Pre-checked URI hosts are already constrained to partner hosts; `ensureHost` adds an extra layer.
- `addressPolicy` covers all IPv4/IPv6 and network restrictions.
- The connection pool is not shared with an out-of-policy workload/host.

For IPv4/IPv6 literals, Apache connection code may behave differently from DNS hostnames; the example URI validator itself accepts only **fixed DNS hosts**, rejecting IP literals. If business rules allow literals, check them **at the connect boundary** rather than assuming `resolve(String)` is always called.

### 15.2. Apache 5.5+ API Notes

The `DnsResolver` interface defines `resolve(String host)`, `resolveCanonicalHostname(String host)`, and in newer versions a default `resolve(host, port)`. When using a specific version, check which overload the connection operator calls and verify default implementations delegate to your guarded method. Never introduce an overload returning an unvalidated `InetSocketAddress` that creates a bypass.

If a custom resolver caches without honoring TTL and policy, it may use a stale address after the organization revokes it. You can bound pool TTL, yet **cache TTL does not replace an egress firewall**. When policies update, ensure pooled connections are refreshed or drained.

## 16. Spring RestClient Using Apache Guarded Resolver

Configuration for a partner whose hostname/URI is server-defined:

```java
@Bean(destroyMethod = "close")
CloseableHttpClient safePartnerHttpClient(
        DestinationAddressPolicy ipPolicy) {

    DnsResolver guarded = new GuardedDnsResolver(
        Set.of("media.partner.example.invalid"),
        ipPolicy
    );

    PoolingHttpClientConnectionManager cm =
        PoolingHttpClientConnectionManagerBuilder.create()
            .setDnsResolver(guarded)
            .setMaxConnTotal(20)
            .setMaxConnPerRoute(8)
            .build();

    return HttpClients.custom()
        .setConnectionManager(cm)
        .disableRedirectHandling()
        .disableAutomaticRetries()
        .build();
}

@Bean
RestClient mediaRestClient(
        @Qualifier("safePartnerHttpClient")
            CloseableHttpClient httpClient,
        RestClient.Builder builder) {

    return builder
        .baseUrl("https://media.partner.example.invalid")
        .requestFactory(
            new HttpComponentsClientHttpRequestFactory(
                httpClient))
        .build();
}
```

At call sites, **never** accept raw arbitrary URLs:

```java
public byte[] downloadApprovedMedia(String imageId) {
    // imageId is validated as an identifier, not a URL or path.
    return mediaRestClient.get()
        .uri("/assets/{id}", imageId)
        .retrieve()
        .body(byte[].class);
}
```

**This example illustrates network destination enforcement only.** In production, add maximum response byte caps (never hold large files in `byte[]`), request/response deadlines, content-type checks, redirect policy, safe logging, and trust-boundary credentials. In practice, `RestClient.Builder` may carry Spring Boot interceptors/customizations; make sure no other interceptor redirects or rewrites hosts after validation.

A Java caller could still try passing `.uri("https://different-host...")` into `RestClient` even with `baseUrl` configured. Therefore:

- Do not expose the `RestClient` bean to arbitrary code; wrap it in an adapter accepting business IDs.
- Scope the custom resolver strictly to the exact hostname.
- Restrict outbound network traffic to partner destinations.
- Create separate clients/guards for other APIs.
- Never share the same closeable HTTP client/pool between an authorized partner and an arbitrary fetcher.

### 16.1. Proxies Shift Where DNS Is Resolved

If the Apache client connects through an HTTP proxy, the client machine may resolve **only** the proxy's address. The target host is resolved by the proxy, so a client-side guarded resolver **is not enough** to enforce target IP policy. In that setup, enforce checks at the egress proxy or disable the proxy for that client if network policy permits, while blocking bypass paths.

### 16.2. Connection Pool Reuse Does Not Run DNS on Every Request

An established and verified connection may be reused for requests to the same route/origin. The guarded resolver may not execute on every request because no new socket is opened. That alone is not a vulnerability when the pool contains only connections opened under the same policy, though pool TTL/eviction and policy-change draining are still required.

## 17. JDK HttpClient 17: Limits of Preflight DNS Validation

`java.net.http.HttpClient` supports configuring TLS, proxies, redirects, timeouts, and HTTP versions. However, **JDK 17 has no builder API for custom DNS resolvers equivalent to Apache's `setDnsResolver`** to enforce an IP allowlist right at the connect point.

**Insufficient** example:

```java
URI uri = PartnerUrlPolicy.validate(rawUrl);
InetAddress[] ips = InetAddress.getAllByName(uri.getHost());
validateAll(ips); // Checked upfront, not bound to the socket.
HttpResponse<String> response = client.send(
    HttpRequest.newBuilder(uri).GET().build(),
    HttpResponse.BodyHandlers.ofString());
```

`client.send` may use a different DNS/cache/proxy path at connect time. This snippet still has **TOCTOU**. It can serve only as secondary detection/control, never as a complete SSRF boundary.

If you only call a few approved partners:

1. Never accept arbitrary URLs; fix host/port in application config.
2. Set `HttpClient.Redirect.NEVER`.
3. Use a managed egress firewall/proxy enforcing IP policy at the network boundary.
4. Keep TLS hostname verification on and never send secrets to other origins.
5. Bound pools/concurrency/timeouts and response bytes.

If attacker-controlled domains must be supported, prefer a transport with a capable connect-time resolver or a trusted security egress service. **Never** change the URI to an IP literal and disable hostname verification to simulate "IP pinning."

### 17.1. `ProxySelector` Is Not a Custom DNS Resolver

`ProxySelector` only chooses direct vs. which proxy to use. It **does not** prove the destination hostname was resolved/validated like a custom connect resolver. Besides code-configured proxies, check system/default proxy settings and the deployment environment.

### 17.2. Do Not Treat the JVM DNS Cache as a Fix

`InetAddress` has positive/negative caches and `networkaddress.cache.ttl`, yet other libraries may maintain their own resolvers/caches. Setting a long TTL does not bind validated addresses to actual network connections. When egress policy is a security requirement, enforcement must occur where sockets are opened.

## 18. Spring WebClient/Reactor Netty: Guarding the Async Resolver Without Blocking the Event Loop

Reactor Netty uses an asynchronous DNS resolver by default and exposes `HttpClient.resolver(...)`, `NameResolverProvider` configuration, and `ConnectionProvider`. A validator placed in an `ExchangeFilterFunction` before `next.exchange` **does not automatically ensure connect-time enforcement** if Netty's resolver performs a separate DNS lookup.

Structural sketch:

```java
// guardResolverGroup is an AddressResolverGroup<InetSocketAddress>
// implemented by the platform team, checking all DNS candidates
// on the exact resolution path used to establish TCP sockets.
// This dependency must be tested; it is not a built-in class.

HttpClient netty = HttpClient.create(
        ConnectionProvider.builder("media-egress")
            .maxConnections(20)
            .pendingAcquireMaxCount(40)
            .build())
    .resolver(guardResolverGroup)
    .followRedirect(false)
    .responseTimeout(Duration.ofSeconds(5));

WebClient mediaWebClient = WebClient.builder()
    .baseUrl("https://media.partner.example.invalid")
    .clientConnector(
        new ReactorClientHttpConnector(netty))
    .build();
```

**This is an integration skeleton**, not runnable code until `guardResolverGroup` implements the policy. Writing a custom Netty `AddressResolverGroup` that is properly asynchronous, memory-safe, and safe under concurrent resolutions carries significant complexity; test against your exact Netty/Reactor versions and DNS provider.

An implementation must ensure:

- A/AAAA DNS lookups never block the Netty event loop.
- All returned IP addresses are checked; private/special-use addresses are rejected.
- Never return an unresolved `InetSocketAddress` that lets a lower layer re-resolve and bypass the guard.
- Never allow a fallback resolver to inject unchecked IPs.
- Never re-resolve after validation at socket connect.
- Cancellation/aborted resolutions leak neither connections, futures, nor DNS buffers.
- IPv6, TTL caching, negative caching, and Happy Eyeballs/address selection behave properly.
- Redirects or other `WebClient` instances cannot bypass the guard.
- Metrics track denied destinations and connected remote addresses.
- If routed through a proxy, enforcement happens at the proxy (Section 20).

### 18.1. Caution with `resolver(spec -> ...)`

Settings like `cacheMaxTimeToLive`, `queryTimeout`, `resolvedAddressTypes`, and `roundRobinSelection` tune how Netty DNS behaves; **they do not turn Netty's resolver into an SSRF filter**. They do not check private vs. public ranges automatically. Likewise, `.doOnConnected(...)` observes only after the connection is already established—too late to count as prevent-by-design.

If your team lacks capacity to implement a rock-solid custom resolver, use a **dedicated egress proxy** with connect-time policy instead of writing a security-sensitive resolver vulnerable to concurrency or caching bugs.

### 18.2. SSL/TLS and Host Headers When Selecting a Validated IP

When running with a custom resolver, preserve the original URL hostname for TLS SNI, hostname verification, and HTTP Host/HTTP2 authority. Never switch to `https://<validated-ip>` and install `InsecureTrustManagerFactory` or disable SNI just to make the server accept the request. Private-IP filtering and TLS server authentication are **two independent, mandatory layers**.

## 19. The Actually Connected IP Address Can Differ from What the DNS Validator Saw

Distinguish four values:

| Value | Layer Creating It | How Can It Differ? |
|---|---|---|
| URI hostname | Parsed input | Controllable by user/tenant |
| Resolver answers | DNS/system hosts file/cache | Multiple A/AAAA, CNAME, split-horizon |
| Chosen remote socket address | Connection operator/OS | Specific address, possibly a proxy |
| HTTP Host / HTTP2 `:authority` / TLS SNI | HTTP/TLS transport | Logical origin identity, not necessarily socket IP |

Example with `CONNECT` proxy:

```text
Requested origin : media.partner.example.invalid:443
Connected socket : egress-proxy.corp.example:3128
Proxy connects   : remote DNS-resolved target
TLS peer         : partner server if tunnel is passthrough
```

Checking Java `socket.getRemoteSocketAddress()` shows only the **proxy IP**, proving nothing about whether the partner target IP was validated. If the proxy performs TLS inspection, the client sees the proxy as the TLS peer rather than the partner origin.

### 19.1. DNS CNAMEs and Split-Horizon

A hostname can have a CNAME pointing to another name before resolving to A/AAAA. **Never trust the canonical hostname/CNAME text alone**; verify the **final IP addresses used to connect**. Enterprise networks may run split-horizon DNS: the same FQDN returns a private IP inside the VPC and a public IP outside. Never assume a public-looking hostname implies a public IP.

### 19.2. Multiple A/AAAA Records and Happy Eyeballs

HTTP transports may race multiple addresses to reduce latency when IPv4 or IPv6 is slow. A validator that inspects only `InetAddress.getByName` (one address) can miss results from `getAllByName` or a separate async resolver. Under a strict public-only policy, **reject the whole set if any disallowed IP appears** and prevent connect fallbacks from taking another path.

### 19.3. Stale Connections and Policy Updates

An older socket created under policy version A may stay alive after the network allowlist updates to version B. When policy changes, drain/rebuild connection pools in the old trust boundary and update egress firewalls. "DNS is rechecked every 5 seconds" does not mean an active pooled TLS connection is re-evaluated every 5 seconds.

## 20. Egress Proxy: The Checkpoint Must Be Where the Target Connection Opens

An organization-wide central egress proxy/gateway can lower risk compared to maintaining 10 different validators across 10 HTTP libraries.

```mermaid
flowchart LR
    A["Application / fetch worker"] --> B["Approved egress proxy"]
    B --> C["Parse target + hostname policy"]
    C --> D["Proxy DNS resolve A/AAAA"]
    D --> E["Proxy validates final IPs"]
    E --> F["Proxy connects approved address"]
    F --> G["Public partner API"]
    H["Egress firewall"] -. "Block all direct bypass" .-> A
    H -. "Block private/metadata networks" .-> B
```

The proxy must check the **actual chosen destination** at connect time, not rely on a single DNS check in the application. A proxy that blindly forwards any `CONNECT host:port` without validating the target is an SSRF bridge, not a security control.

### 20.1. CONNECT, Proxy-Auth, and Hostname Resolution

In HTTPS via an explicit HTTP proxy:

1. Client opens TCP to the proxy.
2. Sends `CONNECT hostname:443`.
3. Proxy resolves the hostname and opens the target socket (if allowed).
4. TLS to the origin runs through the tunnel.
5. After TLS handshake, the HTTP request is sent.

A client-local `DnsResolver` typically does not resolve the destination when the proxy handles resolution. Reactor Netty is proxy-aware and may use `NoopAddressResolverGroup` to delegate resolution to the proxy; configuring a custom resolver can change behavior across versions. **Never** conclude you are SSRF-safe simply because a custom resolver on WebClient worked in a direct environment.

### 20.2. No-Proxy Rules Can Create Bypasses

`NO_PROXY`, `nonProxyHosts`, and JVM proxy selectors vary across libraries. When direct outbound is accidentally permitted by the firewall, a URL can bypass central egress policy if it matches `*.internal` or an unusual hostname.

**Safety condition:** network policy blocks direct outbound from the workload, permitting traffic only to the proxy. The proxy enforces per-target DNS/IP policy and records logs/audits. A proxy setting in Java alone **never guarantees** there is no OS/network bypass path.

### 20.3. Proxies and Redirects

If an HTTP proxy permits `CONNECT` to multiple hosts and the application follows redirects, every new hop must undergo proxy policy evaluation again. Never assume that because the proxy approved the first domain it implicitly approves the next. A proxy can enforce scheme/host/port, while the application still must handle Authorization headers, method semantics, and response validation.

### 20.4. TLS Interception Is Another Trust Boundary

A TLS-inspecting proxy terminates the origin's TLS and opens a new TLS session. That requires enterprise CA/inspection trust policies, credential protection, and proxy-level target validation. Never install `trustAll` in the application to "stay compatible" with an inspection proxy; use approved certificate trust and proper TLS hostname verification.

## 21. Mandatory Network Layer: Blocking Disallowed Routes

Application-level validation can have bugs, be bypassed, or cover only one HTTP client. Network egress controls provide an independent defensive layer.

| Location | Control Example | Limitations to Understand |
|---|---|---|
| Host/container firewall | Deny outbound to private/link-local/metadata except explicit policy | Must cover IPv6/NAT/overlay policies as well |
| Kubernetes CNI egress | Egress policy by namespace/workload/pods/IP CIDRs | Semantics depend on CNI and NAT order |
| Egress gateway/proxy | Central target validation + logs | Must block bypass and resolve DNS at the gateway |
| Cloud VPC routes/firewall | Route/ACL/SG/network firewall | Some link-local/metadata traffic bypasses standard SG/ACL paths |
| Service mesh egress policy | ExternalService allowlist, identity enforcement | Must account for sidecar vs. app DNS and TLS |
| Dedicated isolated worker | No routes to internal services, minimal credentials | Still requires egress restrictions and resource quotas |

**Default deny** means a workload fetching external content must not be able to reach both the arbitrary Internet and RFC1918/metadata. If a job genuinely needs to call an internal private API, separate that workload/service account/route for that privilege; never open all private ranges to solve one exception.

### 21.1. Do Not Forget IPv6 and NAT Traversal Paths

A network rule blocking only IPv4 RFC1918 **does not block** IPv6 ULA/link-local or IPv4-mapped/NAT64 translation paths. Test against the actual OS/kernel/CNI/NAT64/IPv6 configuration.

If a cloud provider uses overlay/network appliances, traffic to cloud metadata addresses sometimes follows special paths outside standard Internet firewall rules. Apply cloud-provider controls and test explicitly rather than assuming "outbound security group deny" covers everything.

### 21.2. Network Policy Must Also Govern DNS Resolvers

An application may use internal recursive DNS for approved domains. Allowing DNS queries to approved resolvers **does not** imply allowing HTTP to every returned IP. Prevent DNS resolvers from being manipulated by tenants or per-pod overrides to return bypass addresses.

Where possible, use a protected internal resolver, collect telemetry on DNS answer changes, and alert when an approved hostname suddenly flips from public to RFC1918/link-local.

## 22. Cloud Instance Metadata, Credential Services, and Control Planes

Cloud metadata endpoints expose environment information and sometimes credentials/identity materials depending on provider and workload role. Generic URL fetchers must not be allowed to reach them. AWS EC2 lists these addresses:

- IPv4 IMDS: `169.254.169.254`.
- IPv6 IMDS when supported/enabled: `fd00:ec2::254`.

Some environments also run internal control planes, DNS services, time sync, Kubernetes APIs, container runtimes, local admin APIs, and secret/identity agents. **Never** block only `169.254.169.254` and call it done; these services can reside at other addresses and routes.

### 22.1. Additional Cloud Protections

- Disable the metadata endpoint if the workload does not need it.
- Enforce stricter metadata versions/protocols where available (such as AWS IMDSv2).
- Restrict IAM/workload identity permissions to least privilege.
- Use firewall/route/host policies to stop generic fetch workers from reaching metadata.
- Isolate external content fetchers from workloads holding high-privilege credentials.
- Never forward metadata responses or credentials back to callers.
- Audit IPv4/IPv6, localhost agent sockets, and proxy bypasses.

IMDSv2's token requirement lowers exploitability for some SSRF flaws, yet does not replace **denying generic clients any connection access** to metadata IPs.

### 22.2. Kubernetes API and Service Discovery

In Kubernetes, internal services resolve via cluster DNS names, hold private cluster IPs, or are reachable at `kubernetes.default.svc`. Generic URL fetchers must have no network reachability to these services. A domain allowlist without IP/network policy will not stop a public hostname whose DNS resolves to a cluster IP.

If an application can read mounted ServiceAccount tokens, SSRF plus network reachability escalates risk. Limit token mounts and RBAC under least privilege, avoiding cluster-admin privileges on workers downloading files from the Internet.

## 23. When You Must Call a Private IP: Positive Internal Allowlist

Not every private IP is malicious. An integration application may **intentionally** call `https://inventory.internal.example.invalid` in an approved subnet. In that case, do not turn off SSRF protections; switch from `public-internet-only` to a **partner-specific internal allowlist**.

Logical example:

```text
Policy for inventory-adapter:
  approvedHost: inventory.internal.example.invalid
  approvedScheme: https
  approvedPort: 8443
  approvedNetwork: 10.42.8.0/24
  allowedMethods: [GET, POST]
  auth: mTLS identity inventory
  redirects: none
  responseBytes: bounded
  credentials: least privilege

Policy for generic-media-fetcher:
  approvedHost: public partner CDN
  approvedNetworks: public, no private/link-local
  cannot use inventory mTLS credential
  cannot route to 10.42.8.0/24
```

These values are **architectural examples**. In reality, `10.42.8.0/24` is RFC1918 and permitted solely for the inventory-specific client, never inside the public-only policy.

### 23.1. Never Create a Wildcard Exception

Wrong: "Inventory is in `10/8`, so allow all private `10/8` URLs." Risk: callers can reach databases, admin panels, metadata, and proxies across every subnet. Right: constrain **exact hostname + exact route/port + approved CIDR + dedicated identity + allowed methods**, enforcing both in the application and at network egress.

### 23.2. Service-to-Service mTLS Does Not Replace IP Policy

mTLS authenticates peers, yet if an outbound client can connect to an attacker-specified host, it could present its workload identity to an unintended peer or attach bearer tokens alongside it. Isolate clients, `SSLContext`s, and truststores per upstream and never expose free-form URIs.

## 24. HTTP Methods, Headers, and URLs Can Carry Side Effects

SSRF is not just `GET` reading data. An HTTP client can issue `POST`, `PUT`, `DELETE`, or `PATCH` to internal services if the API lets callers pick methods, headers, or bodies. Even `GET` can trigger side effects if an upstream is poorly designed.

### 24.1. Restrict Request Capabilities

- For media previews, allow only `GET`/`HEAD` per contract.
- Never let callers set arbitrary `Authorization`, `Cookie`, `Host`, `Forwarded`, or cloud-metadata-specific headers.
- Never relay application tokens to an un-allowlisted URL.
- Restrict custom headers, request body size, content type, URL length, and queries.
- Avoid permitting arbitrary ports like 22, 2375, 5432, or admin UIs.
- Block redirects/retries that alter methods or unexpectedly resend bodies.
- Never let clients transmit arbitrary raw bytes/`CONNECT` to the private network.
- For user-provided content, process responses only for expected data formats; never reflect full responses/headers verbatim.

### 24.2. "Blocked Internal IPs, Yet Still Sent Secrets"

An HTTP client with `defaultHeaders(h -> h.setBearerAuth(...))` or an automatic OAuth2 filter can send a bearer token to an **unaffiliated** public host if arbitrary URLs are accepted. That is credential leakage even when the destination IP is public and no private-IP SSRF occurs.

**Both are required:** egress destination policy and **credential scoping** by exact origin, audience, and trust boundary.

### 24.3. Never Return Raw Upstream Responses to Clients

If a feature "fetches a URL and echoes body/status/headers verbatim," callers can extract sensitive data or abuse response headers. Use DTOs, sanitization, and expected content types; never forward `Set-Cookie`, proxy headers, or internal stack traces. Apply byte limits before materializing full bodies; an uncapped `byte[].class` invites memory exhaustion.

## 25. URLs Embedded Inside Document Content Must Also Be Checked

An HTML-to-PDF renderer can automatically fetch CSS, fonts, images, and linked resources. Even when the initial endpoint accepts no direct URL, **externally supplied HTML/CSS** can still make the renderer connect to other destinations.

Threat model example:

```text
User uploads HTML
  -> document conversion worker
       -> loads external CSS
       -> CSS loads font/image
       -> HTML references image URL
       -> renderer follows redirect
       -> each subrequest has separate DNS/connect
```

Policy must apply to the **entire networking stack of the renderer**, not just `RestClient` in the API controller. Browser engines and headless renderers have their own proxy/URL handling, making network egress isolation vital.

The same applies to XML external entities, archive processors, metadata extractors, link previews, image processing libraries, webhook URLs, and GraphQL-based URL fetchers: any library capable of opening sockets is an **outbound sink** requiring control.

## 26. SSRF Protection Must Coexist with Timeouts, Retries, and Connection Pools

A guard blocking private IPs is not enough if an attacker feeds 10,000 public URLs to open massive numbers of connections and exhaust file descriptors, heap, CPU, or bandwidth.

Required limits:

| Limit | Why |
|---|---|
| Max inbound fetch jobs | Prevent unbounded queue growth |
| Max concurrent outbound HTTP calls | Protect process and upstreams |
| Per-user/tenant rate limiter | Prevent abuse |
| DNS resolution timeout | Prevent DNS sink/cascading stalls |
| Pool acquire timeout | Avoid waiting indefinitely for connections |
| TCP connect/TLS/read timeout | Avoid holding resources too long |
| Overall deadline | Covers DNS, redirects, retries, and body download |
| Max redirects/hops | Prevent loops and permission bypasses |
| Max response bytes/records | Prevent OOM/exfiltration via large payloads |
| Max request URL/headers | Prevent parser/memory abuse |
| Retry budget | Avoid amplification against the same endpoint |
| Egress bandwidth budget | Prevent excessive data extraction |

### 26.1. Retries Must Not Bypass Destination Policy

Retries may re-resolve the hostname. If attempt 1 received a public IP and DNS returns a private IP on the next attempt, resolver/connect policy must **reject** the later attempt. Never cache "hostname is allowed" as a permanent flag that skips subsequent IP checks.

### 26.2. Circuit Breakers and Bulkheads Do Not Replace Network Guards

`CircuitBreaker` manages dependency health; `Bulkhead` bounds concurrency; `RateLimiter` caps request rates. None of those decides whether remote IP `10.0.0.1` is authorized. These policies **complement**, never replace, URL/IP/egress guards.

### 26.3. Timeouts Do Not Prove a Request Was Stopped

A request timing out after a few seconds may still have reached an internal target and triggered side effects. For SSRF, the security objective is **never opening out-of-policy connections**, not merely "canceling quickly."

## 27. Observability: Know Which Targets Are Blocked and Why

A dashboard should distinguish:

| Metric / Audit Field | Meaning |
|---|---|
| `outbound.policy.requests.total` | Logical outbound attempts subject to policy |
| `outbound.policy.denied.total{reason}` | Denies by scheme/host/port/IP/redirect/proxy |
| `outbound.dns.answers.count` | Number of A/AAAA records per resolution |
| `outbound.dns.mixed_answers.total` | Host returned both public and private/special-use IPs |
| `outbound.connect.validated.total` | Connections that passed the guard |
| `outbound.socket.remote_family` | IPv4 or IPv6 |
| `outbound.redirect.denied.total` | Policy-violating redirects |
| `outbound.proxy.bypass.detected` | Out-of-policy direct connection attempt |
| `outbound.blocked.metadata.total` | Attempts targeting cloud metadata |
| `outbound.http.timeouts.total` | Timeouts by phase |
| `outbound.response.size.rejected` | Oversized responses |
| `outbound.policy.version` | Active ruleset version |

Metric names are **suggestions**, not Java/Spring defaults. Never place raw URLs, paths, queries, user IDs, access tokens, or attacker-controlled raw hostnames into high-cardinality metric labels. Audit logs may retain sanitized/hashed hostnames alongside correlation IDs under security policy; internal IP addresses also warrant restricted access.

### 27.1. Warning Signals

- Many requests denied for loopback/metadata from the same feature → likely abuse, apply rate limiting/user review.
- A previously public host suddenly returns private IPs → DNS misconfiguration, split-horizon issue, or DNS rebinding attempt.
- Sudden spike in cross-origin redirects.
- Proxy `CONNECT` requests targeting out-of-policy private ranges.
- Outbound HTTP attempts rising without matching user operations → retry amplification/bot abuse.
- High DNS lookup failures after deploy → resolver/cert/egress config issue; never weaken security policy to "make it work."

### 27.2. Never Dump Full DNS Answers in General Logs

Raw domain names can carry tenant/user data; DNS answers can expose internal IP topology. Use metrics by IP family and deny reasons; enable deeper debugging strictly under incident-response controls.

## 28. Real-World Incidents and Root-Cause Analysis

### 28.1. Blocking Localhost via Substring Only

**Symptom:** the team checks `url.contains("localhost")`, yet requests still reach internal endpoints.

**Cause:** IP literals/hostname aliases, IPv6, DNS, or redirects differ. Text regexes do not represent network destinations.

**Fix:** strict URI/hostname allowlist, connect-boundary IP policy, and egress firewall.

### 28.2. Validation Lookup Differs from Transport Lookup

**Symptom:** preflight DNS logs show a public IP, yet network logs record a socket connecting to RFC1918.

**Cause:** DNS rebinding or the transport/proxy re-resolving the hostname after the check.

**Fix:** use a connection-operator resolver returning **only validated addresses** or an enforcing egress proxy. Test controlled DNS flips.

### 28.3. WebClient Guard Works Direct, Fails Through Proxy

**Symptom:** custom Netty resolver always logs public addresses in test environments, yet production via proxy connects to private IPs.

**Cause:** target DNS resolution occurs at the proxy. A client-local guard does not govern the proxy's outgoing socket.

**Fix:** enforce at the proxy connect boundary; block bypasses with network policy; test direct, `CONNECT`, and HTTPS proxy paths.

### 28.4. Public Docker/Kubernetes Hostname Becomes a Private IP

**Symptom:** an allowlisted hostname returns an internal address when deployed in a different cluster.

**Cause:** split-horizon DNS, service discovery, or differing resolver search domains.

**Fix:** inspect final IPs on every connect, separate approved internal partner policies from generic public-only fetchers, and forbid fallback to arbitrary private subnets.

### 28.5. System Blocks IPv4 While Missing IPv6

**Symptom:** metadata/loopback endpoints remain reachable over IPv6.

**Cause:** validator checked only `Inet4Address`, failed open for `Inet6Address`, or missed IPv4-mapped addresses.

**Fix:** default-deny unknown families, enforce full IPv6 + translation policies, and block dual-stack egress.

### 28.6. Redirect Leaks Bearer Token

**Symptom:** initial URI was valid, yet a second request went to another origin carrying `Authorization`.

**Cause:** automatic redirects and unscoped default credentials on the HTTP client/filter.

**Fix:** disable redirects or revalidate every hop, never copy auth headers across foreign origins, and isolate clients per partner.

### 28.7. IP Literal "Pinned" by Disabling TLS Verification

**Symptom:** team swapped the URI to an IP and installed trust-all so the handshake would pass.

**Cause:** the server certificate's hostname SAN no longer matched the IP in the URI.

**Fix:** choose a transport that pins the connection address while keeping the original hostname for SNI, TLS validation, and HTTP authority—or use an approved egress proxy. Never disable server verification.

### 28.8. Valid Internal API Blocked by Public-Only Policy

**Symptom:** an approved Inventory API uses RFC1918, so the generic public-IP guard rejects it.

**Cause:** policies were not separated by business function.

**Fix:** build a **dedicated internal connector** with an exact host/CIDR/port/mTLS/permissions allowlist and dedicated network policy. Never open all RFC1918 addresses to generic URL fetchers.

## 29. Testing Input Parsers and IP/CIDR Classification

A URL validator must not be considered complete after testing only `https://partner.example.invalid`.

### 29.1. URI Test Matrix to Include

| Test Input | Expected with Fixed-Partner Policy |
|---|---|
| `https://media.partner.example.invalid/assets/42` | Allow past URI layer; still must check DNS/IP |
| `http://media.partner.example.invalid` | Deny: scheme |
| `https://other.example.invalid` | Deny: hostname |
| `https://media.partner.example.invalid:8443` | Deny: port |
| `https://media.partner.example.invalid:443` | May allow if policy accepts explicit 443 |
| `https://user:pass@media.partner.example.invalid` | Deny: userinfo |
| `https://media.partner.example.invalid/path#fragment` | Deny or strip fragment per contract; above example denies |
| `https://127.0.0.1/` | Deny: IP literal not in allowlist |
| `https://[::1]/` | Deny: IPv6 loopback |
| `https://media.partner.example.invalid./` | Deny under current strict canonical format |
| `https://MEDIA.PARTNER.EXAMPLE.INVALID` | Deny under current strict lowercase, or canonicalize per prod policy |
| `https://media.partner.example.invalid.evil.invalid` | Deny: not an exact match |
| URL with control chars, unusual percent-encoded authority | Deny |
| Relative URI or hostless URI | Deny if API expects full URL |
| `file:`, `jar:`, `ftp:`, `gopher:` | Deny: scheme |
| IPv6 zone identifier in authority | Deny for generic public fetch |
| 302 redirect to another host | Deny when auto redirects disabled |
| Looping redirect chain | Terminate within hop budget if business permits redirects |

**Important:** "allowed past URI layer" is **not yet approval to open a network connection**. Your suite needs integration tests verifying DNS/connect enforcement.

### 29.2. IP Classification Tests

Build test suites from IANA registries and network-specific policies:

- IPv4 private: `10/8`, `172.16/12`, `192.168/16`.
- IPv4 loopback, link-local, shared/CGNAT, benchmarking, multicast, limited broadcast, documentation.
- IPv6 `::1`, `::`, `fc00::/7`, `fe80::/10`, `ff00::/8`, documentation.
- IPv4-mapped forms carrying embedded private/loopback IPv4.
- NAT64/6to4 if allowed by the environment and covered by policy.
- Dual-stack A+AAAA: both public, both private, and mixed.
- CIDR boundaries: first/last address in prefix, adjacent outside addresses, `/0`, `/32`, `/128`, mismatched family.
- Unresolvable names, empty answers, hosts outside allowlist.
- Deny-by-default behavior when the parser meets unsupported input or unclassified special addresses.

Under a production public-only policy, documentation ranges `192.0.2/24`/`198.51.100/24`/`203.0.113/24` **must not be allowed**. When using documentation addresses as test data, clearly document them as **simulated addresses** and never make live Internet connections to them.

### 29.3. Standalone Prefix Helper Test

```java
@Test
void cidrMatchesByBytes() throws Exception {
    Cidr privateNet = new Cidr(
        new byte[] {10, 42, 8, 0}, 24);

    assertTrue(privateNet.contains(
        InetAddress.getByAddress(
            new byte[] {10, 42, 8, 15})));

    assertFalse(privateNet.contains(
        InetAddress.getByAddress(
            new byte[] {10, 42, 9, 15})));

    assertFalse(privateNet.contains(
        InetAddress.getByAddress(new byte[16])));
}
```

This tests `CIDR.contains` only; it does not prove a classifier covers all IANA ranges. Use `InetAddress.getByAddress` with raw test bytes so unit tests perform zero DNS lookups.

## 30. Testing DNS Rebinding and Connect Time

### 30.1. Controllable Fake DNS Resolver Needed

A test fixture can implement `DnsResolver` returning scripted answers:

```java
final class ScriptedDnsResolver implements DnsResolver {
    private final Queue<InetAddress[]> answers =
        new ArrayDeque<>();

    void enqueue(InetAddress... addresses) {
        answers.add(addresses.clone());
    }

    @Override
    public InetAddress[] resolve(String host)
            throws UnknownHostException {
        InetAddress[] next = answers.poll();
        if (next == null) {
            throw new UnknownHostException("No test answer");
        }
        return next.clone();
    }

    @Override
    public String resolveCanonicalHostname(
            String host) throws UnknownHostException {
        return host;
    }
}
```

**This fixture is for unit/integration tests only**; its queue is not thread-safe/synchronized and it is not a production resolver. For production, `GuardedDnsResolver` from Section 15 wraps a real resolver, validates all candidates, and plugs into the real connection manager.

### 30.2. Four Mandatory Scenarios

| First DNS Answer | Next DNS Answer | Test Architecture | Expected Result |
|---|---|---|---|
| Address allowed by test policy | Denied private/loopback | Separate preflight check vs. HTTP resolver | Test demonstrates **failure** of preflight-only design |
| Allowed address | Private/loopback | Guarded connect-time resolver | New connection rejected, zero requests sent |
| Public A + private AAAA | Same resolution | Guarded resolver | Reject entire set |
| Valid test address | Valid test address | Guarded resolver | HTTP request to test server succeeds |
| Empty DNS set | N/A | Guarded resolver | Fail closed |
| DNS timeout/failure | N/A | Transport + overall deadline | No fallback to unchecked network |
| Public on attempt 1 | Private on retry attempt 2 | Retry via guarded resolver | Attempt 2 blocked |
| Allowlisted host | Redirect to private host | Redirect policy | Zero requests emitted to private target |

### 30.3. Assert via Server Request Count

Tests should inspect the **actual count of HTTP requests hitting the server stub**, not just logs claiming "validator rejected."

Sample procedure:

1. Run a controlled `MockWebServer`/WireMock HTTPS or HTTP test server in CI.
2. Use a test resolver returning the fixture's loopback address and a **test-only** policy permitting that fixture loopback.
3. Assert the request reaching the stub carries the contract's original Host/TLS authority.
4. Switch the resolver to return a private/loopback address disallowed by the active policy.
5. Force a new connection (avoid pool reuse skewing the test).
6. Assert the client fails before hitting the network and the server records no new request.
7. Also test redirects and retries to ensure every attempt/hop passes through the guard.

**Never** run tests by calling real internal APIs or cloud instance metadata. Use test-controlled loopback fixtures or isolated network namespaces/containers; restrict test egress so tests cannot accidentally emit external traffic.

### 30.4. Test Connect TOCTOU Rather Than Only DNS Unit Tests

A unit test asserting `getAllByName` returned `127.0.0.1` and the validator rejected it **does not prove** the HTTP transport uses the same resolver. Build a test assembling the client with the **production connection manager/connector** and observe remote addresses/server fixtures. An implementation might call your custom resolver in precheck while connecting via system DNS—layered tests catch this divergence.

## 31. Integration Testing Redirects, Proxies, and TLS

### 31.1. Redirects

Stand up server A returning `302 Location: http://127.0.0.1:port` or a disallowed test-range IP; server B counts incoming requests. With redirects disabled:

- Caller receives 3xx per contract or a domain exception.
- Server B receives **0 requests**.
- No tokens/headers are transmitted to B.
- Total timeout/response size budgets remain enforced.

When business logic permits redirects, every hop must trigger the same validation, and tests must cover HTTPS → HTTP, absolute/relative URLs, Unicode authorities, max hops, and cycles.

### 31.2. Proxies

Create a proxy stub counting `CONNECT` calls and controlling target selection. Test:

- Proxy rejects private/special-use destinations even when client-local URL validation passes.
- App network policy prevents direct bypasses when `NO_PROXY` or `nonProxyHosts` matches a host.
- Proxy DNS answer flips between requests, with proxy policy validating at connect.
- HTTPS proxy/`CONNECT` tunnels preserve TLS SNI/hostname verification.
- Proxy 407 reports a proxy-auth error rather than masquerading as target 401.

### 31.3. Pinning IP While Still Verifying TLS Hostname

In an HTTPS test with a CA and test DNS you own, connect to a validated socket address while keeping the original hostname for TLS verification. Assert that a matching SAN certificate completes the handshake while a SAN mismatch fails.

**Never** add trust-all or an always-true hostname verifier to make tests pass. Security evidence must verify **two independent conditions**: the IP belongs to an allowed network and the TLS peer presents the right hostname identity.

### 31.4. HTTP/2 and Connection Coalescing

HTTP/2 multiplexes streams over a single TLS connection. Some HTTP stacks implement connection coalescing or Alt-Svc behavior, which can reuse a connection for another host covered by the certificate. Enforce route/origin policy **per request**, and verify connection reuse never skips destination checks for a new host.

If an application builds a single-partner adapter, disable/restrict cross-origin coalescing on the backend where needed. Never rely on socket count as proof that only one protected resource was accessed.

## 32. Defense-Layer Evaluation Matrix

| Countermeasure | Blocks Wrong-Host URL | Blocks Private IP | Blocks DNS Rebinding | Blocks Redirect SSRF | Prevents HTTP Library Bypass |
|---|---|---|---|---|---|
| Regex deny `localhost` | Unreliable | Incomplete | No | No | No |
| Parse URI + exact host allowlist | Yes | Not automatically | No | Only if every hop revalidates | No |
| Preflight `getAllByName` | Can assist | Checked once | **Not guaranteed** | No | No |
| Guard inside actual DNS/connect resolver | Combines with host policy | Yes if classifier accurate | Yes on sockets using guard | Yes if every hop uses guard | Only inside configured client |
| Disable redirects | No | No | No | Yes for auto-hops | No |
| Egress proxy enforces final IP | If proxy enforces host policy | Yes | Yes when checked at connect | Yes if all hops use proxy | Yes if network blocks bypass |
| Network egress deny-by-default | By route/network policy | Yes | Yes for reachable destinations | Yes at network boundary | Yes, including other clients |
| TLS certificate/hostname verification | Verifies TLS peer | Not an IP classifier | Does not replace policy | Mitigates MITM, does not stop hops | Does not block private connects |
| Resource quotas/deadlines | No | No | No | Limits blast radius | Only reduces resource exhaustion |

**Matrix takeaway:** the high-assurance approach combines **positive host/scheme/port allowlist + connect-time IP enforcement + disabled/revalidated redirects + network egress guard + scoped credentials**. No single technique suffices across every deployment.

## 33. Production Deployment Checklist

- [ ] Inventoried all outbound sinks: RestClient, WebClient, JDK, Feign, renderers, SDKs, webhook/URL fetchers.
- [ ] Accepted user URLs only when genuinely necessary; preferred ID → fixed partner endpoint.
- [ ] Defined separate policies per function, tenant, and trust boundary; no over-privileged global HTTP fetcher.
- [ ] Parsed URIs with a trusted library rather than relying on regex blacklists.
- [ ] Permitted only exact scheme/hostname/port; rejected userinfo/fragments/malformed authorities.
- [ ] Host allowlists compare exact canonical names, not blind substring/suffix checks.
- [ ] IDN/IPv6/numeric host variants normalized or rejected consistently.
- [ ] Checked both A and AAAA and all candidate addresses, not just the first `getByName`.
- [ ] Maintained current IANA special-purpose policies and organization private ranges.
- [ ] Tested `100.64/10`, `198.18/15`, RFC1918, loopback/link-local/metadata, and IPv6 ULA.
- [ ] Enforced policies for IPv4-mapped IPv6, NAT64/translation, and IPv6 zone IDs.
- [ ] Placed DNS/IP validation in the actual connect resolver or egress proxy, not preflight only.
- [ ] Ensured clients with custom resolvers perform no unchecked second lookup or fallback.
- [ ] Enforced HTTPS with TLS chain + hostname verification; never trust-all to pin IPs.
- [ ] Disabled redirects or revalidated **every hop** with a hop limit.
- [ ] Prevented forwarding Authorization, cookies, or API keys to arbitrary origins.
- [ ] Documented proxy CONNECT/HTTPS proxy/TLS inspection and verified where DNS resolution happens.
- [ ] Enforced network policy blocking direct bypasses, private/metadata IPv4/IPv6, and unapproved routes.
- [ ] Minimized cloud metadata access and workload IAM permissions.
- [ ] Configured dedicated host/CIDR/port/mTLS allowlists for legitimate internal APIs instead of opening all RFC1918.
- [ ] Isolated HTTP client pools by trust boundary and drained pools appropriately when policies change.
- [ ] Configured DNS/acquire/connect/TLS/read timeouts and overall deadlines.
- [ ] Ensured retry budgets cannot bypass IP policy on subsequent attempts.
- [ ] Bounded response bytes/content types and avoided relaying raw internal responses.
- [ ] Applied tenant/user rate limiting, bulkheads, and network egress quotas.
- [ ] Excluded raw tokens, user URLs, and secrets from logs and metric tags.
- [ ] Tested parser fuzzing, mixed DNS A/AAAA, DNS flips, and IP literal variants.
- [ ] Added integration tests exercising actual connections via guarded resolvers/gateways.
- [ ] Added redirect, `CONNECT`, proxy bypass, and TLS verification tests.
- [ ] Maintained incident-response audit trails, policy versions, and egress firewall logs.

## 34. Self-Check Questions and Exercises

1. Why is SSRF a **network access privilege** issue rather than merely a "bad URL" issue?
2. Can a hostname in an allowlist still return a private IP? What additional controls are needed?
3. How does DNS rebinding differ from a DNS answer that returns a private IP right away?
4. Why do two independent DNS lookups lead to TOCTOU?
5. Why is `InetAddress.getAllByName` before `HttpClient.send` insufficient as a security boundary?
6. How can you bind a socket destination to an approved IP while preserving TLS hostname verification?
7. Why does `isSiteLocalAddress() == false` not guarantee an IP is safe?
8. Name special-use IPv4 prefixes beyond RFC1918 that need consideration.
9. How do IPv6 `fc00::/7`, `fe80::/10`, and `::1/128` differ?
10. Why do IPv4-mapped IPv6 and NAT64 require dedicated policy?
11. Under a strict policy, what should happen if an A record is public while an AAAA record is private?
12. Must `Host` header and TLS SNI equal the socket IP?
13. How can a 302 redirect invalidate initial URI validation?
14. Why is disabling automatic redirects a good default for SSRF-sensitive HTTP clients?
15. How does JDK HttpClient's `ProxySelector` differ from a custom connect-time DNS resolver?
16. Why is Apache `PoolingHttpClientConnectionManagerBuilder.setDnsResolver` useful for direct routes?
17. When sending outbound traffic through a `CONNECT` proxy, who must validate the destination IP: client, proxy, or both?
18. Why is Reactor Netty `cacheMaxTimeToLive` not SSRF protection?
19. One HTTP/2 connection can serve multiple streams; how does that affect host/identity enforcement?
20. Which range does cloud metadata `169.254.169.254` belong to, and what IPv6 endpoint should also be considered?
21. Why must a network egress firewall enforce both IPv4 and IPv6 policies?
22. How can a legitimate internal inventory API be permitted without opening the entire private network?
23. Why should default tokens on RestClient/WebClient never be attached to arbitrary URLs?
24. Design a test returning a public IP first and a private IP second, asserting **no socket** opens to the forbidden target.
25. What evidence proves a custom DNS guard actually executed on the real connect path?
26. When a proxy uses its own DNS, why can the JVM's validator observe a different IP?
27. Why is a fast timeout not proof that SSRF was prevented?
28. At which points can an HTML-to-PDF renderer emit outbound HTTP requests?
29. When DNS policy changes, why must existing connection pools be evaluated?
30. Design a policy for an image preview service allowed to fetch only from partner CDNs with zero access to internal services.

## 35. Official Documentation and Standards

- **OWASP — Server Side Request Forgery Prevention Cheat Sheet:** hostname/IP allowlisting, validation, DNS, redirects, network segmentation, and metadata. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP — SSRF Bible (appendix):** illustrates DNS, redirect, and parsing discrepancy issues; for threat modeling/authorized testing only. https://cheatsheetseries.owasp.org/assets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet_SSRF_Bible.pdf
- **IANA — IPv4 Special-Purpose Address Space:** up-to-date special-use prefixes. https://www.iana.org/assignments/iana-ipv4-special-registry/iana-ipv4-special-registry.xhtml
- **IANA — IPv6 Special-Purpose Address Space:** ULA, link-local, documentation, mapped, and special-use IPv6 prefixes. https://www.iana.org/assignments/iana-ipv6-special-registry/iana-ipv6-special-registry.xhtml
- **RFC 1918 — Address Allocation for Private Internets:** RFC1918 prefixes. https://www.rfc-editor.org/rfc/rfc1918
- **RFC 6598 — Shared Address Space:** `100.64.0.0/10`. https://www.rfc-editor.org/rfc/rfc6598
- **RFC 6890 — Special-Purpose IP Address Registries:** special-purpose block semantics. https://www.rfc-editor.org/rfc/rfc6890
- **RFC 4193 — Unique Local IPv6 Addresses:** `fc00::/7`. https://www.rfc-editor.org/rfc/rfc4193
- **RFC 4291 — IPv6 Addressing Architecture:** IPv6 loopback, link-local, and mapped addresses. https://www.rfc-editor.org/rfc/rfc4291
- **RFC 6052 — IPv6 Addressing of IPv4/IPv6 Translators:** IPv4-embedded IPv6 prefixes and NAT64. https://www.rfc-editor.org/rfc/rfc6052
- **Java SE 17 — InetAddress:** lookup/caching, address categories, and `getAllByName`. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html
- **Java SE 17 — HttpClient/Builder:** redirects, `ProxySelector`, TLS, and timeout configuration. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Apache HttpClient 5.6 — DnsResolver:** `resolve`, `resolveCanonicalHostname`, and port overload. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/DnsResolver.html
- **Apache HttpClient 5.6 — PoolingHttpClientConnectionManagerBuilder:** `setDnsResolver` and pool connection policy. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html
- **Spring Framework — RestClient:** `ClientHttpRequestFactory` and response processing. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** `ClientHttpConnector`, request/filter/response handling. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Reactor Netty — HTTP Client Reference:** DNS resolver configuration, proxy resolution, redirects, TLS, and pooling. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **AWS EC2 — Instance Metadata Service:** IMDS endpoints, IMDSv2, and IPv6 metadata. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-service.html
- **AWS EC2 — Limit access to IMDS:** host/network restrictions and caveats. https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/instance-metadata-limiting-access.html

**Key Takeaway:** Preventing SSRF is not merely glancing at `https://...` and querying DNS once. It demands a **URI/host/port allowlist**, classifying **all IPv4/IPv6 candidates**, and forcing the **actual socket** to connect only to approved addresses—or enforcing checks at an **unbypassable egress proxy/gateway**. Redirects, retries, DNS rebinding, IPv4-mapped/IPv6, proxy DNS, and connection reuse must be covered in your test model. Combine these with TLS hostname verification, scoped credentials, response limits, and default-deny networking so generic HTTP clients never become a bridge into your internal network.
