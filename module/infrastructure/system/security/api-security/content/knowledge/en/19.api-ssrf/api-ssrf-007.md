# Never Trust a Single DNS Resolution Result

Within the **SSRF via API** chapter of the `SECURITY_API_SECURITY` module, DNS resolution must be treated as one step in determining a network destination, not sufficient proof that a URL is safe. An endpoint can inspect a hostname and receive a public IP address, after which the HTTP client resolves the hostname a second time and connects to an internal address. The gap between check and connection creates a time-of-check to time-of-use (TOCTOU) flaw, commonly exploited via DNS rebinding.

The design rule is: **the validated IP address must be the exact address used to open the connection**. If the HTTP client, proxy, redirect handler, or connection pool picks another target on its own, prior validation guarantees nothing. For APIs accepting client-supplied URLs, you must control URL parsing, hostname resolution, evaluation of every returned address, address selection, socket opening, TLS verification, and redirect handling.

## 1. Why Is One DNS Resolution Not Enough?

DNS translates names into addresses. A hostname can return multiple A (IPv4) or AAAA (IPv6) addresses, CNAMEs, or results that vary by time, resolver, network location, and DNS policy. Results can change after TTL expiration or differ between two consecutive queries.

Consider an API with a feature that fetches an image from a URL:

```text
POST /v1/preview
{
  "url": "https://images.attacker.example/photo.jpg"
}
```

The server validates the hostname via DNS resolution and sees the public address `8.8.8.8` (illustrative address). Then the server passes the original URL to the HTTP client. The HTTP client resolves the hostname again; this time DNS returns `127.0.0.1` or a private address such as `10.0.0.8`. The server validated one address but connected to another.

```mermaid
sequenceDiagram
    participant A as Attacker-controlled DNS
    participant S as API Service
    participant V as URL Validator
    participant H as HTTP Client
    participant I as Internal Service
    S->>V: Validate images.attacker.example
    V->>A: DNS query #1
    A-->>V: Public IP
    V-->>S: Host appears allowed
    S->>H: Fetch original hostname URL
    H->>A: DNS query #2
    A-->>H: Private / loopback IP
    H->>I: Connect to internal address
    I-->>H: Internal response
    H-->>S: Response received
```

This is DNS rebinding: whoever controls DNS alters answers so the hostname initially points to a public target during validation, then points to a sensitive target when the service connects. Another variant does not even require changing answers over time: DNS returns multiple addresses simultaneously, including both a public IP and a private IP; the validator checks only the first address while the HTTP client picks a different one.

### 1.1. TOCTOU in URL Validation

TOCTOU occurs when the state checked differs from the state at time of use. In SSRF, steps prone to decoupling include:

1. Parse the URL and extract the hostname.
2. Resolve the hostname to check the IP.
3. Return a "safe" verdict to the business layer.
4. HTTP client resolves the hostname again.
5. Client connects to an IP that may differ from step 2's result.

If step 2 and step 5 do not use the exact same verified result, IP validation is detached from the connection. Hostname allowlisting alone is also insufficient if an allowed hostname can suffer DNS misconfiguration, takeover, or return an internal address.

### 1.2. DNS Cache and TTL Are Not SSRF Defenses

TTL defines how long a DNS answer may be cached under DNS semantics. A short TTL does not make an answer reliable; a long TTL does not prove the IP is safe. DNS caches in the JVM, OS, resolver, proxy, and HTTP client can behave differently.

Do not rely on "we already resolved it, so the client will surely use that cache." Caches may not be shared between validator and transport, may expire between steps, or the HTTP client may use its own resolver. Disabling DNS caching does not solve TOCTOU either; it can make the client resolve more often and create more chances to receive a different answer.

DNSSEC can verify the integrity and origin of DNS data along a trust chain, yet it does not stop a legitimate domain owner from changing records to a private address. Thus, DNSSEC does not replace IP classification, address pinning, and egress controls.

## 2. DNS Scenarios to Account For

### 2.1. Time-Based DNS Rebinding

Attackers alter records after validation or serve DNS responses with ultra-low TTLs so the validator and HTTP client receive different answers. One safe lookup does not prove the subsequent connection is safe.

### 2.2. Multiple A and AAAA Records

A hostname can return multiple IPv4 or IPv6 addresses. If the validator checks only the first address, the client may pick the second. If only A is checked and AAAA is skipped, the client may connect over IPv6 to a loopback, link-local, or unique-local address.

Collect all addresses the resolver uses for the hostname and evaluate every one. The safe default policy is to reject the hostname if any candidate address is disallowed, unless the system has a transport mechanism guaranteeing only a specific verified address is chosen with zero fallback to unchecked addresses.

### 2.3. CNAMEs and Resolution Chains

A hostname can point to a CNAME, which points to another hostname. Do not inspect only the initial hostname string; evaluate the final addresses returned by the resolver. Even when a resolver returns both aliases and addresses, connection decisions must still rest on the actual chosen IP.

Do not build a custom DNS resolver by querying records piecemeal and stitching them together inconsistently. Use a managed resolver supporting A/AAAA and enforcing network policies. When CNAME chains must be controlled, use resolver APIs providing the final resolution result and record the chain for auditing.

### 2.4. Split-Horizon DNS and Differing Resolvers

A hostname may resolve differently on the internal network versus the internet. The validator might query one resolver, while the HTTP client or egress proxy queries another. The validator's result does not necessarily reflect where the socket-opening component actually connects.

Pay special attention to container environments, service meshes, VPNs, corporate DNS, HTTP proxies, and DNS resolvers configured via environment variables. Identify explicitly which component performs the final DNS lookup.

### 2.5. DNS Rebinding via Redirects

An initial URL may point to a public IP and return `302 Location: http://internal.example/`. If the client follows redirects automatically, the second request can go to a different, unvalidated hostname or IP. Redirects can alter scheme, hostname, port, and path; every hop is a new network target requiring evaluation.

### 2.6. Connection Pools and HTTP/2 Connection Reuse

Even when DNS has been validated, a connection pool can reuse a socket created under an older decision. Conversely, the client may open a new socket after DNS changes. Some transports also support HTTP/2 connection coalescing, allowing multiple authorities to share a connection under certain conditions.

SSRF policies must bind to actual connections and authorities, not merely application-layer URLs. Define pool keys, connection lifetimes, reuse rules, and behavior when redirects or hostname changes occur.

## 3. Normalizing URLs and Hostnames Before Resolving

Before calling DNS, parse URLs with a standard URI library. Never extract hostnames with regex or split strings on `://`, `/`, or `:`, as URLs can contain userinfo, IPv6 literals, ports, percent-encoding, and varying authority forms.

### 3.1. Accept Only Required Schemes and Ports

If business logic only loads web content, usually allow only `https`. Enable `http` only with an explicit requirement and additional controls. Reject unnecessary schemes like `file`, `ftp`, `gopher`, `jar`, `data`, or special schemes that HTTP clients/handlers might interpret.

Ports should belong to a business allowlist. Never allow all ports by default, since the service can be abused to scan internal admin, database, or metadata services. If business logic only accesses public HTTPS, restricting to port 443 is easy to manage.

### 3.2. Hostname Normalization

Hostnames must be converted to canonical form before allowlist comparisons or DNS lookups:

- Normalize IDNs under appropriate IDNA rules and compare on the canonical ASCII form (A-label).
- Normalize casing since DNS hostnames are case-insensitive.
- Handle trailing dots on hostnames consistently.
- Reject empty hostnames, abnormal empty labels, or names with invalid characters.
- Distinguish hostnames from IP literals and parse IPs with a standard IP address library.
- Never ignore userinfo; ideally reject URLs containing username/password unless required by the use case.

For example, `trusted.example@127.0.0.1` has an authority containing userinfo `trusted.example` and an actual host of `127.0.0.1`. Simply searching for `trusted.example` in the URL yields the wrong conclusion. Non-standard IPv4 forms, integer IPv4, octal/hex, or IPv4-mapped IPv6 must also be handled by a standard IP parser; never convert them manually with regex.

### 3.3. Checking IP Literals

If a URL contains an IP literal, no DNS lookup is needed, yet that exact address must still be validated against policy. Reject loopback, private, link-local, multicast, unspecified, reserved, or special ranges inappropriate for the application.

If the business case does not require IP literals, reject all URLs using direct IPs and permit only controlled hostnames. This minimizes differences across IPv4/IPv6 notations and simplifies allowlisting.

### 3.4. Avoid Naive Substring or Suffix Checks

Checking `host.endsWith("example.com")` can accept `evil-example.com`. If subdomain allowlisting is needed, compare canonical hostnames with exact boundary conditions:

```text
host == "example.com"
OR host ends with ".example.com"
```

Disallow hostnames with unusual dots or delimiters that distort semantics. Whenever possible, use full-hostname allowlists rather than broad suffix allowlists.

## 4. Resolving and Evaluating All Addresses

After parsing and normalizing the hostname, the resolver must return the candidate address set usable by the transport. Every address must be classified before opening a connection.

### 4.1. Fetch Both IPv4 and IPv6

Resolve both A and AAAA using the same resolver the transport will use. Never invoke an API returning only IPv4. Evaluate all addresses after CNAME resolution. If a hostname has one public IP and one private IP, rejecting the entire hostname is the safe default, because the transport might try the private address if the public one fails.

If the design must pick one address from the set, select it after checking all candidates and pass that exact chosen address to the transport. When falling back to a second address, that address must also belong to the verified set. Never let the transport re-resolve or add new addresses itself.

### 4.2. Classify Addresses Against Network Policy

Do not block only `127.0.0.1` and `10.0.0.0/8`. Account for at least:

| Address Group | Examples | Reason to Block in Public SSRF Flows |
|---|---|---|
| IPv4 loopback | `127.0.0.0/8` | Accesses the host/container itself |
| IPv4 private | `10/8`, `172.16/12`, `192.168/16` | Internal network |
| IPv4 link-local | `169.254.0.0/16` | May contain metadata or link-local services |
| Shared address space | `100.64.0.0/10` | CGNAT range, not a normal public internet target |
| Unspecified/current network | `0.0.0.0/8` and unspecified addresses | Not a valid public target for normal use cases |
| Multicast/reserved | `224.0.0.0/4`, `240.0.0.0/4`, and special ranges | Not normal public unicast targets |
| IPv6 loopback | `::1/128` | Loopback access |
| IPv6 unique-local | `fc00::/7` | IPv6 private network |
| IPv6 link-local | `fe80::/10` | Link-local network |
| IPv6 multicast | `ff00::/8` | Not suitable unicast targets |
| IPv4-mapped IPv6 | `::ffff:0:0/96` | Can mask IPv4 addresses inside IPv6 notation |
| IPv4-embedded transition | NAT64 like `64:ff9b::/96`, 6to4 `2002::/16`, Teredo `2001::/32` | Can carry target IPv4 inside IPv6; decode and apply IPv4 policy or reject |

These are key examples, not a complete list of every special-purpose range. Reserved, documentation, benchmarking, transition, NAT64, and specially routed ranges depend on the environment. Use a maintained IP/CIDR classification library and policies aligned with IANA special-purpose address registries plus your organization's actual internal ranges. Check IPv4-mapped IPv6 after converting to the corresponding IPv4 address; for NAT64/transition prefixes, reject by default or extract the embedded IPv4 address and enforce the same policy before permitting connections.

A simple policy for internet content fetching is permitting only global unicast addresses routable under environment policy, after excluding special ranges. However, "global" in a registry does not always imply the target service can or should be reached; business hostname/destination allowlists and egress firewalls remain necessary.

### 4.3. Do Not Check Only the First Address

The following logic is unsafe:

```java
InetAddress address = InetAddress.getAllByName(host)[0];
if (isPublic(address)) {
    return true;
}
```

It inspects only the first element. The transport may pick another element, and address ordering can change. Inspect the entire set:

```java
List<InetAddress> addresses = resolver.resolveAll(canonicalHost);

if (addresses.isEmpty()) {
    throw new DestinationRejectedException("No DNS address");
}

for (InetAddress address : addresses) {
    if (!addressPolicy.isAllowedPublicDestination(address)) {
        throw new DestinationRejectedException("DNS answer contains a disallowed address");
    }
}
```

This only evaluates the address set. It does not solve TOCTOU if the HTTP client re-resolves the hostname afterward. Results must be retained in a validated target object and used directly at connection time.

`InetAddress.getAllByName()` in Java can help fetch addresses, yet it does not expose full TTL/CNAME chain metadata that strict policies may need. The resolver above is an intentional abstraction; in implementation, use a managed resolver returning the record chain, TTL, and A/AAAA results, then bind the approved result to the transport.

### 4.4. Handling DNS Errors and Incomplete Results

If the resolver times out, returns NXDOMAIN, SERVFAIL, or incomplete results, never switch to a "skip checks" mode or fall back to another resolver lacking the same policy. Reject the request or return a transient error per contract.

Never fall back arbitrarily to public DNS when internal resolvers fail; that can alter split-horizon semantics and bypass policy. Record resolver errors, but do not log URLs containing tokens or userinfo.

## 5. Binding Validated IPs to Actual Connections

This is the most critical point: the validator and HTTP transport must use the exact same verified address. A validated target object should hold the normalized URL, canonical hostname, port, allowed IP set, scheme, and required policy metadata.

```text
ValidatedTarget
  normalizedUri
  canonicalHost
  approvedPort
  validatedAddresses[]
  policyVersion
  expiresAt
```

When opening a socket, the transport receives `validatedAddresses` and may connect only to an address in that set. It must never invoke an independent resolver to find a new IP. If the first address fails to connect, fallback is permitted only to another checked address within the same set while still valid under policy.

### 5.1. Pinning Addresses per Connection Attempt

Pinning here means binding the checked address decision to the connection operation—not certificate pinning. It can be implemented via:

- An HTTP client allowing per-request DNS resolver or route planner injection that returns the exact verified IP set.
- A custom transport opening sockets to verified IPs while keeping the original hostname for TLS and HTTP.
- A trusted egress proxy receiving hostname requests, resolving, checking policy, and connecting to the validated IP inside the same component.

Do not store verified IPs in a global hostname map shared across requests without binding tenant, expiration, port, policy version, and connection lifecycle. A target validated for one request is not automatically valid for another request after DNS or policy changes.

### 5.2. Preserve Hostname for TLS SNI and Certificate Verification

When a socket connects directly to a pinned IP, HTTPS must still verify the certificate for the original hostname. TLS SNI and hostname verification must use the URL's canonical hostname, not the pinned IP, unless the URL genuinely uses an IP literal and the certificate is issued for that IP.

Never disable certificate validation, use a trust-all manager, or skip hostname verification to "fix" IP-based connections. If the transport cannot connect to a fixed IP while preserving hostname-based TLS identity, do not swap the URL hostname for the IP yourself; use a transport or egress proxy that supports the proper semantics.

The HTTP `Host` header (or `:authority` in HTTP/2) must also reflect the valid URL authority. Never let clients arbitrarily override this header, as mismatches among connected IP, TLS SNI, and HTTP authority can cause routing-layer request smuggling or reach the wrong virtual host.

### 5.3. Retry Only Within the Verified IP Set

If one verified IP fails to respond, you may try another IP in the same verified set within retry limits. Never re-resolve the hostname and connect to a new result without re-running full validation and pinning. Retries also need timeouts, maximum counts, and overall time caps to prevent load amplification or DoS.

If re-resolution is needed due to TTL expiration or a new connection, start a fresh validation cycle: resolve, check all addresses, build a new target, and only then open a connection. Never reuse stale addresses indefinitely.

### 5.4. Lifecycle and Cache Constraints

A validated target should expire no later than the shortest TTL among relevant CNAME records and final addresses, as well as an application-enforced maximum lifetime; policy may mandate shorter lifetimes or re-resolution on every new connection. DNS TTL is not proof an address is safe; it is merely one bound on the lifetime of a checked result.

If an address is removed from an allowlist or moves into a disallowed range, an existing connection pool might still hold an open socket. For high-risk targets, cap connection lifetimes, close connections when `policyVersion` changes, and block stale connections from serving new requests after approval expires.

## 6. Redirects Are New Destinations Requiring Verification

Disabling automatic redirects is the safest and easiest-to-govern option for URL fetchers. If business logic requires redirects, process each hop manually:

1. Receive the redirect status and read `Location` with a length limit.
2. Resolve relative URLs against the current URL using a standard URI library.
3. Parse, normalize scheme/host/port, and check the allowlist.
4. Perform fresh DNS resolution and evaluate all A/AAAA/CNAME results.
5. Build a new validated target and pin the verified IP.
6. Enforce hop limits, loop detection, and total duration limits.
7. Never forward Authorization, Cookie, or sensitive headers to a different authority.

Do not assume a redirect to the same hostname is safe: the hostname can resolve differently on the new connection. A redirect to the same hostname that changes port or scheme also requires revalidation. Redirects to another hostname must be treated as completely new requests.

If a redirect downgrades from HTTPS to HTTP, reject by default unless explicitly permitted by the use case. If a redirect points to an IP literal, apply the same IP policy. Every hop must use the controlled transport; never let the library auto-follow redirects after the validator runs.

## 7. Proxies, Service Meshes, and Egress Gateways

A proxy can change where DNS resolution happens. With an HTTP forward proxy, the client may send `CONNECT hostname:port`; the proxy resolves the hostname and opens the connection. In that setup, having the API service resolve the hostname locally and check the IP does not guarantee the proxy connects to the same IP.

### 7.1. Identify the Final Resolver

Before selecting a control, determine:

- Does DNS lookup happen in the application, HTTP client, sidecar, or proxy?
- Does the proxy receive a hostname or a pinned IP?
- Does the proxy re-resolve the hostname?
- Does the proxy validate private/link-local addresses and ports?
- Can the service mesh route a hostname to an internal service via its own rules?
- Can environment variables `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, or runtime settings alter the path?

Never rely on proxy settings controlled by the request or user. Outbound proxies must be trusted, managed configurations with dedicated policies.

### 7.2. Destination-Validating Egress Proxies

In multi-service systems, a centralized egress proxy is often easier to govern than having every application implement socket pinning. The proxy should:

- Parse the URL and determine the actual authority.
- Resolve hostnames via a managed resolver.
- Check all A/AAAA addresses and CNAME results.
- Connect to the validated IP without re-resolving.
- Block private, loopback, link-local, metadata, and organizational internal ranges.
- Revalidate redirects if the proxy fetches rather than merely tunneling.
- Log destinations and policy decisions without recording secrets or sensitive queries.

If the proxy only creates TCP tunnels to hostnames and delegates DNS elsewhere, verify policy enforcement at the socket-opening point. Egress firewalls should act as the final defense layer, permitting only genuinely needed networks and ports.

### 7.3. Network Policies Do Not Replace Application Validation

Egress firewalls or network policies can block connections to internal subnets, metadata services, and admin ports even when a validator has a bug. This is defense in depth. Applications still must validate URLs and IPs to return proper errors, restrict destinations, and disallow access to out-of-scope public services.

Do not assume container networks automatically isolate workloads from metadata or cluster services. Verify actual routing, IPv4/IPv6, NAT, service meshes, DNS search domains, and egress paths.

## 8. Connection Pools and HTTP Protocols

Connection pooling improves performance but complicates connection lifecycles. Ensure a socket opened to a verified address is never reused for a different authority or policy.

### 8.1. Pool Keys and Authorities

Pool keys must distinguish at least scheme, hostname, port, TLS identity, and route/proxy. Never share sockets carelessly across hostnames merely because they share an IP. When using HTTP/2 connection coalescing, verify the transport can enforce SSRF policy for the new authority before reusing a connection; if this cannot be proven, disable coalescing for URL fetchers.

### 8.2. Prevent DNS Rebinding from Changing New Request Targets

An open connection does not switch IPs if DNS changes, yet new requests can open different sockets when the pool creates new connections. Therefore, every new socket creation must go through the resolver and IP policy. When sending a request over an existing socket, ensure that socket remains bound to the same validated authority and is still valid under policy.

### 8.3. Time and Connection Limits

Configure connect timeouts, response timeouts, total deadlines, per-host connection caps, and overall concurrency limits. An attacker-controlled hostname can return many addresses or hang to tie up connection slots. Quotas and bulkheads prevent one fetch request from exhausting resources for the entire service.

### 8.4. Response Limits

SSRF concerns not only where connections go, but also the data returned. Cap response body bytes, decompressed bytes, redirect counts, and read durations. Never download unbounded files or decompress responses without limits. Validate content types and magic bytes if downstream components process files; never trust `Content-Type` returned by external servers.

## 9. Designing a Safe URL Fetcher

A safe flow can be broken into clear steps:

```mermaid
flowchart TD
    A[URL from client] --> B[Parse with standard URI parser]
    B --> C[Canonicalize scheme / host / port]
    C --> D{Scheme, port, and host allowed?}
    D -->|No| X[Reject]
    D -->|Yes| E[Resolve A + AAAA + CNAME]
    E --> F{All IPs permitted?}
    F -->|No| X
    F -->|Yes| G[Build ValidatedTarget with pinned IPs]
    G --> H[Connect only to verified IP]
    H --> I[TLS SNI and hostname verification per original host]
    I --> J[Read response with limits]
    J --> K{Redirect?}
    K -->|No| L[Return filtered result]
    K -->|Yes| M[Resolve and validate new hop]
    M --> H
```

Steps should live in a single module or adapter so every URL-fetching feature enforces the same policy. Do not let one controller validate URLs manually, another service call `RestTemplate`, and a worker use a default HTTP client.

### 9.1. Pseudocode for the Validate-and-Connect Flow

The Java snippet below illustrates design boundaries rather than a specific HTTP client API. `PinnedTransport` must be implemented with an HTTP client capable of opening sockets to the supplied IP while retaining the original hostname for TLS SNI/hostname verification. If the library does not support this, use a controlled egress proxy instead of passing raw URLs to a default client.

```java
public record ValidatedTarget(
        URI uri,
        String canonicalHost,
        int port,
        List<InetAddress> approvedAddresses,
        Instant expiresAt,
        long policyVersion
) {}

public final class SafeUrlFetcher {
    private final DestinationResolver resolver;
    private final AddressPolicy addressPolicy;
    private final UrlPolicy urlPolicy;
    private final PinnedTransport transport;

    public FetchResult fetch(URI input) {
        ValidatedTarget target = validateAndPin(input);

        // Transport may connect only to target.approvedAddresses.
        // TLS SNI and hostname verification still use canonicalHost.
        return transport.execute(target, RedirectPolicy.DISABLED,
                ResponseLimits.DEFAULT);
    }

    private ValidatedTarget validateAndPin(URI input) {
        URI normalized = urlPolicy.parseAndNormalize(input);
        String host = urlPolicy.canonicalHost(normalized);
        int port = urlPolicy.requireAllowedPort(normalized);

        List<InetAddress> answers = resolver.resolveAllAAndAAAA(host);
        if (answers.isEmpty()) {
            throw new DestinationRejectedException("No DNS result");
        }

        for (InetAddress address : answers) {
            if (!addressPolicy.isAllowed(address)) {
                throw new DestinationRejectedException(
                        "DNS answer contains a disallowed address");
            }
        }

        return new ValidatedTarget(
                normalized,
                host,
                port,
                List.copyOf(answers),
                Instant.now().plusSeconds(30),
                urlPolicy.currentVersion());
    }
}
```

`30` seconds is only an illustrative target lifetime; the system must choose based on the shortest received TTL and application policy. Right at socket open, `PinnedTransport` must reject expired targets or stale `policyVersion`s, connect strictly to `approvedAddresses` without re-resolving, and preserve TLS SNI/hostname verification for `canonicalHost`. `DestinationResolver` must return final A/AAAA results after CNAMEs; `AddressPolicy` uses a maintained CIDR list. The code omits manual redirects, retries within verified IPs, proxy policies, connection pools, and cancellation; those components must follow the same principles.

### 9.2. Why Can't You Just Replace the Hostname with the IP in the URL?

If you rewrite `https://example.com/path` to `https://8.8.8.8/path`, the TLS client may validate the certificate against the IP instead of the hostname and send the wrong SNI. Even if you manually add `Host: example.com` without preserving TLS identity, the request can still fail or hit the wrong virtual host. The right approach is for the transport to open the socket to the pinned IP while TLS and HTTP authority keep using the original valid hostname.

Never use a client-supplied `Host` header in place of the hostname parsed from the URL. The URL authority is the source of truth for the host; headers must be generated consistently by the transport.

## 10. Testing DNS Rebinding and TOCTOU

Unit tests for `isPublicIp()` are necessary but insufficient. DNS rebinding occurs between the resolver and transport, requiring integration tests with a controllable DNS server and mock target servers.

### 10.1. Testing a Resolver Returning Public Then Private

Set up a test authoritative DNS server for a test hostname. The first lookup returns an allowed public test IP; the next lookup returns loopback/private. Invoke the URL fetcher and verify the transport uses only addresses in the pinned set or rejects before opening a socket. Zero requests may reach the internal test server.

Tests should distinguish:

- Validator and transport share the same verified result.
- Transport re-resolves the hostname independently: the test must detect and fail this.
- Resolver cache TTL expires between validation and connect.
- Concurrent requests receive differing DNS answers.

### 10.2. Testing Multiple Records and Dual Stack

Craft DNS responses with:

- One public IPv4 and one private IPv4.
- One public IPv4 and one loopback/link-local IPv6.
- Multiple public addresses where one is blocked.
- CNAME chain ending at a private IP.
- Only AAAA records or only A records.
- IPv4-mapped IPv6 containing a private IPv4.

Under default-deny policy, a hostname with any disallowed address must be rejected. If the implementation selects a single address, tests must prove the transport cannot silently fall back to an unapproved address.

### 10.3. Testing Redirects

Set up a mock public server returning `302` to loopback, private IP, another hostname, or a disallowed port. Verify automatic redirects are disabled; if manual redirects are supported, each hop must rerun parsing, resolution, IP policy, and pinning. Test redirect loops, relative URLs, exceeding hop limits, and HTTPS-to-HTTP downgrades.

### 10.4. Testing Proxies and Connection Pools

If production uses a proxy/sidecar, test in an environment with the same egress path or an equivalent proxy. Verify the proxy does not re-resolve hostnames to private IPs after application validation. For pools, verify:

- New connections always use validated addresses.
- Connections are never reused across different authorities.
- Policy version changes or target expiration stop connections from serving new requests.
- HTTP/2 coalescing cannot bypass policy.
- Proxy settings cannot be overridden by requests.

### 10.5. Testing Both IPv4 and IPv6 in Real Environments

Tests running only on a developer laptop do not prove production egress policies. Pipelines and staging must test IPv4/IPv6 routing, NAT64 if present, service meshes, DNS search domains, and metadata endpoints. Network policy tests should confirm connections are blocked at the network layer even when the application has a bug.

### 10.6. Recommended Test Matrix

| Case | Input/Scenario | Expected Result |
|---|---|---|
| Rebinding | 1st resolve public, 2nd resolve private | Transport does not re-resolve or rejects |
| Mixed A records | Public + private in same answer | Hostname rejected per default-deny |
| Mixed A/AAAA | Public A, loopback AAAA | Hostname rejected |
| CNAME | Alias ending at private IP | Rejected after final resolution |
| DNS error | Timeout, NXDOMAIN, SERVFAIL | Fail closed, no uncontrolled fallback |
| IP literal | Loopback/private/link-local | Rejected |
| Redirect | Public URL redirects to internal | New hop rejected |
| Redirect chain | Multiple hops or loops | Bounded hop count and total deadline |
| Proxy | Proxy re-resolves hostname | Proxy enforces destination policy; no bypass |
| Pool | DNS/policy changes, new connection needed | New connection goes through fresh validation and pinning |
| IPv4-mapped IPv6 | Mapped address containing private IPv4 | Rejected after canonicalization |
| Response size | Server returns oversized body or gzip | Reading aborted and resources freed |

## 11. Monitoring and Incident Response

URL fetchers should log security decisions with enough detail for investigation:

- Canonical hostname and port evaluated.
- Resolver or egress proxy used.
- Count of returned A/AAAA addresses and per-address policy decisions.
- Rejection reasons such as private range, link-local, unsupported scheme, redirect target, or DNS error.
- Redirect count, connection outcome, timeouts, and response size.
- Policy version and correlation ID.

Do not log raw URLs if query strings may contain tokens, signed URLs, emails, or personal data. Never log Authorization, Cookie, proxy credentials, or sensitive response bodies. You may log the canonicalized hostname and a request hash/identifier per data policies.

Watch for anomalous signals: one hostname returning many different IPs in a short span, rising blocked DNS answer rates, high redirect counts, frequent connection timeouts, requests to unusual ports, or large responses. These can indicate SSRF probing or DNS misconfiguration.

When an unintended internal network connection is detected:

1. Block egress to the affected ranges/ports at the network layer.
2. Pause or restrict the URL-fetching feature until scope is determined.
3. Preserve DNS logs, policy decisions, connection metadata, and correlation IDs.
4. Identify the service, principal, tenant, and resources potentially accessed.
5. Check credentials or metadata endpoints for possible exposure and rotate if needed.
6. Patch resolver/transport/redirect/pool policies, then rerun rebinding and staging egress tests.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Resolving once then passing original URL to HTTP client | Client may re-resolve to a different IP | Pin validated addresses to the connection |
| Checking only the first IP | Client may pick a remaining IP | Validate all A/AAAA answers |
| Checking only IPv4 | Misses private/loopback IPv6 | Resolve and evaluate both A and AAAA |
| Ignoring CNAMEs | Final target can be a private IP | Evaluate final addresses after CNAMEs |
| Trusting TTL or DNS caching | Caches are not necessarily shared with transport | Bind verified results to the actual socket |
| Auto-following redirects | New hops remain unvalidated | Disable redirects or validate every hop |
| Connecting by IP while disabling TLS verification | Opens path to MITM | Keep SNI/hostname verification against original host |
| Validating only in the app when using a proxy | Proxy may resolve to another address | Enforce policy at egress proxy/socket-opening point |
| Pooling connections without authority binding | Reuse/coalescing can bypass policy | Key pools strictly and check every new connection |
| Using regex to parse URLs/IPs | Misses special representations | Standard URI/IP parser and canonicalization |
| Blocking only RFC1918 | Misses loopback, link-local, CGNAT, IPv6, and special ranges | Comprehensive IP policy plus egress firewall |
| Skipping validation on DNS errors | Fails open to unknown targets | Fail closed and log resolver errors |

## 13. Pre-Release Review Checklist

- [ ] URLs parsed with standard libraries; no regex host extraction.
- [ ] Schemes and ports allowlisted per use case.
- [ ] Hostnames canonicalized, handling IDN and trailing dots consistently.
- [ ] Userinfo and IP literals governed by explicit policy.
- [ ] DNS resolver identified; clear which component performs the final lookup.
- [ ] Both A and AAAA resolved; final addresses evaluated after CNAMEs.
- [ ] All candidate IPs checked; mixed public/private rejected per default-deny.
- [ ] IP policy covers loopback, private, link-local, CGNAT, multicast, reserved, IPv6, and mapped IPv4.
- [ ] DNS errors or incomplete results fail closed.
- [ ] Verified IPs pinned to sockets; transport does not re-resolve hostnames.
- [ ] TLS SNI and hostname verification still use the original hostname.
- [ ] Redirects disabled or each hop revalidated and re-pinned.
- [ ] Proxies/sidecars/egress gateways enforce policy where connections open.
- [ ] Connection pools, HTTP/2 coalescing, and connection lifetimes cannot bypass policy.
- [ ] Connect/read timeouts, concurrency, retries, response sizes, and decompression sizes are bounded.
- [ ] Egress firewall blocks internal subnets, metadata, and unnecessary ports.
- [ ] Tests cover rebinding, mixed A/AAAA, CNAMEs, redirects, proxies, pools, and IPv6.
- [ ] Logs support investigation without storing secret URLs, tokens, or sensitive response bodies.

## Conclusion

A valid DNS result at check time does not guarantee subsequent connections go to the same address. DNS rebinding, multiple A/AAAA records, CNAMEs, redirects, proxies, and connection pools can all alter the actual destination. Evaluate all addresses, pin verified IPs to connections, preserve hostnames for TLS, revalidate every redirect, and enforce policy where sockets open. Combining varying-DNS tests with egress firewalls mitigates SSRF risk even if one control layer is misconfigured.
