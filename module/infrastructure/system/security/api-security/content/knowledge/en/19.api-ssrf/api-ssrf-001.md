# APIs That Accept URLs or Destination Addresses from Users

## 1. What Is SSRF and Why Are APIs Easily Turned Into Intermediaries?

Server-Side Request Forgery (SSRF) occurs when an attacker causes a server to send a request to a destination that the attacker cannot or should not access directly. APIs often have broader network access than external users: they can connect to admin databases, internal services, control planes, cloud metadata endpoints, or systems exposed only within a private network. If an API accepts a URL/hostname/IP from a client and accesses it without validating the destination, the server can become a "confused deputy" using its own network privileges on the attacker's behalf.

Features at risk include:

- Downloading avatars, documents, or files from a URL.
- Generating link previews, thumbnails, or extracting web page metadata.
- Calling customer-configured webhooks, callbacks, or integration endpoints.
- Importing data from a URL, syncing feeds, or reading remote OpenAPI/schemas.
- Checking website health, proxying requests, or fetching content to display in the application.
- Converting documents, processing media, or generating PDFs from a source URL.

For example, an API has an endpoint `POST /api/previews` that accepts `{ "url": "https://example.com/article" }`. If the server fetches the requested URL without enforcing a policy, an attacker can try replacing the URL with a loopback address, private IP, administrative service, or cloud metadata address. Even if the response is not returned to the client, the request can still have an impact; this is blind SSRF.

SSRF is not just a URL issue. The input can be a hostname, IP, port, service name, proxy address, webhook destination, or a URL stored in configuration and used later. Every flow that causes the server to open a connection to a user-controlled destination needs threat modeling.

## 2. Identifying Trust Boundaries and Assets to Protect

Before implementing a fetch feature, determine where the server will make outbound calls, over which protocol, using which credentials, and how the response will be handled.

| Component | Question to Answer | Risk if Ignored |
|---|---|---|
| Input | Does the client control the full URL, hostname, IP, port, path, or only an ID? | Attacker can choose an unintended destination. |
| DNS | Who resolves the hostname and at what point is the result validated? | DNS rebinding or A/AAAA changes after validation. |
| Connection | Does the HTTP client, proxy, service mesh, or network layer open the socket? | Validation at one layer while another layer connects to a different IP. |
| Redirect | Does the client follow redirects automatically? | A public URL redirects into the internal network. |
| Credential | Does the outbound request carry cookies, bearer tokens, API keys, or client certificates? | Server credentials are sent to an attacker-chosen host. |
| Response | How many bytes, what content types, and for how long does the server read? | DoS, decompression bombs, parser exploits, or storing malicious content. |
| Network permissions | Which subnets/services is the workload allowed to access? | SSRF becomes an entry point into internal infrastructure. |

Assets to protect include internal data, credentials, cloud metadata, control planes, administrative services, billing systems, and outbound network availability. A seemingly valid URL can still lead to sensitive assets if infrastructure routes it into the internal network.

## 3. Common Types of SSRF Destinations

### Loopback and Private Addresses

The following addresses should generally not be permitted as destinations for a public URL fetch feature:

| Category | Examples | Reason to Block by Policy |
|---|---|---|
| IPv4 loopback | `127.0.0.1`, all of `127.0.0.0/8` | Can reach services bound only on the local machine. |
| IPv4 private | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Can reach internal services or tenant networks. |
| IPv4 link-local | `169.254.0.0/16` | May contain cloud metadata or link-local services. |
| IPv4 unspecified/current network | `0.0.0.0/8` and other unspecified addresses | OS interpretation may differ from application expectations. |
| Carrier-grade NAT | `100.64.0.0/10` | May be used in infrastructure/provider networks. |
| IPv4 multicast/reserved | `224.0.0.0/4`, `240.0.0.0/4` | Not normal public unicast destinations. |
| IPv6 loopback/unspecified | `::1`, `::` | IPv6 equivalents of loopback/unspecified. |
| IPv6 unique-local | `fc00::/7` | IPv6 private range. |
| IPv6 link-local | `fe80::/10` | Meaningful only on-link; can reach local infrastructure. |
| IPv6 multicast | `ff00::/8` | Not normal unicast destinations. |

This list only highlights important examples, not a complete policy for every network. You must also account for reserved, documentation, and benchmark ranges, organization-specific internal addresses, peered subnets, service meshes, and cloud-specific routes. Public addresses are not automatically safe either: a public IP may be routed via VPN, NAT, or a gateway to a sensitive service.

### Cloud Metadata and Control Planes

Cloud environments often expose metadata endpoints or identity services attached to instances/workloads. If SSRF reaches such an endpoint, an attacker can attempt to retrieve information about the machine, roles, or temporary credentials. Some platforms require specific protections for metadata; enable provider-supported hardening configurations, restrict IAM/workload identity permissions, and block access paths from workloads that do not need them.

Do not rely on a single metadata hostname for protection. Metadata may have IP addresses, DNS aliases, or platform-specific access mechanisms. Network egress controls and identity policies must complement application validation.

### Unexpected Protocols

If a feature only needs to fetch web content, typically allow only `https`, and allow `http` only when genuinely required by business logic. Reject unnecessary schemes such as `file:`, `ftp:`, `gopher:`, `jar:`, `data:`, `ldap:`, or any scheme that an HTTP client/plugin might interpret unexpectedly. Do not let a library's URL parser turn input into a file path or another protocol handler.

## 4. Why Regex-Based URL Validation Is Insufficient

URLs have a complex structure: scheme, authority, userinfo, hostname, port, path, query, and fragment. Different parsers can handle backslashes, percent-encoding, Unicode/IDN, trailing dots on hostnames, IPv6 literals, `@` signs, `#` signs, or non-standard IP representations differently.

For example, checking that a string contains `example.com` does not prove the actual hostname is `example.com`. A URL can contain userinfo or another hostname after a delimiter. Similarly, using a regex to check that a URL starts with `https://` does not verify the IP that the socket ultimately connects to.

Rules to apply:

- Parse with a standard URI/URL parser; never extract the authority manually with substrings or regex.
- Validate scheme, host, port, userinfo, and components according to contract.
- Canonicalize the hostname using a consistent rule, including IDN if supported; match allowlists against the canonicalized hostname.
- Reject ambiguous URLs or cases where the parser cannot extract a clear hostname.
- Do not decode/encode repeatedly across multiple layers; clearly define which components are decoded and when.
- Validate both IP literals and DNS resolution results; do not check only the hostname string.

If business requirements allow a fixed list of partners, an exact hostname allowlist is usually safer and easier to govern than trying to block every dangerous hostname. Do not use checks like `host.endsWith("example.com")` without handling label boundaries; `evil-example.com` or `example.com.attacker.test` are not valid subdomains of `example.com`. If subdomains are needed, check at label boundaries such as `host.equals(base) || host.endsWith("." + base)` after canonicalization.

## 5. DNS Rebinding and TOCTOU

A subtle vulnerability occurs when an application resolves DNS to inspect the address, sees a valid public IP, and then the HTTP client resolves the hostname again and receives a private IP. This is DNS rebinding, a form of Time-of-Check to Time-of-Use (TOCTOU): the validated address is not the address actually connected to.

Example of an unsafe flow:

1. The API receives `https://attacker-controlled.example/`.
2. The application queries DNS, receives a public IP, and passes validation.
3. The TTL expires or DNS returns a different result.
4. The HTTP client re-resolves the hostname and connects to a private/loopback IP.

Calling `InetAddress.getAllByName()` and then using `WebClient`/`RestTemplate` with the original hostname does not automatically solve this problem. The client may re-resolve DNS at connect time, use a proxy, or go through a different resolver.

Stronger mitigations:

- Prefer a fixed allowlist of destination hosts combined with an egress policy allowing only required IPs/subnets.
- For dynamic hosts, perform DNS resolution and validate the entire A/AAAA/CNAME chain against policy; reject if any disallowed address is present.
- Ensure the validated address is the exact address used when opening the socket. Use an egress proxy/controlled fetch service that performs resolution, validation, and connection within a single control point.
- If pinning an IP, preserve the original hostname for TLS SNI and hostname verification; never disable certificate validation to "match the IP".
- Revalidate on retries or reconnects; do not reuse stale validation results beyond policy lifetime.
- Enforce a network egress firewall to block private, link-local, metadata, and internal subnets even if application validation fails.

Do not write a custom low-level HTTP client solely to pin DNS unless you properly handle proxies, IPv4/IPv6, TLS, connection pooling, redirects, and hostname verification. A dedicated egress proxy enforcing policy at connect time is usually an easier boundary to manage.

## 6. Redirects Can Turn a Safe URL into a Dangerous Destination

A public URL can return `301`, `302`, `303`, `307`, or `308` redirecting to another address. If the HTTP client follows redirects automatically, initial validation only protects the first URL. A redirect can change hostname, port, scheme, or switch from public to private.

Safe policy:

- Disable automatic redirects if the feature does not need redirects.
- If redirects are needed, cap the redirect count and revalidate the destination URL on every hop.
- Reapply scheme, hostname, port, DNS/IP, and egress policies for each redirect.
- Do not forward `Authorization`, cookies, API keys, or internal headers to a new host.
- Disallow downgrades from HTTPS to HTTP unless explicitly required and permitted by policy.
- Prevent redirect loops and bound the total duration of the entire chain.

A redirect can come from the response of a legitimate server or from an attacker-controlled service. Therefore, trust in the initial URL must not be inherited automatically by subsequent URLs.

## 7. Destination Allowlisting Strategies

Choose a policy based on the business purpose. No single strategy fits every feature.

| Strategy | When Appropriate | How to Implement |
|---|---|---|
| Exact hostname allowlist | Fetching only from a known set of partners/services. | Compare canonical hostname against a fixed list; restrict scheme and port. |
| Subdomain allowlist | Partners using multiple subdomains with clear conventions. | Check label boundaries; restrict suffixes and verify DNS/IP at connect time. |
| IP/CIDR allowlist | Destination systems with stably managed IPs/subnets. | Allow only required ranges; check connected addresses and infrastructure changes. |
| Controlled egress proxy | Need to access arbitrary public hosts on demand. | Proxy resolves DNS, checks IP/port, controls redirects, and logs destinations. |
| Private integration connector | Calling admin-configured webhooks/partners. | Admins verify endpoints, store trusted configuration, issue dedicated credentials, and revalidate on changes. |

Avoid relying entirely on a denylist. Lists of private/metadata IPs are useful, but they can miss organization-specific or cloud-specific ranges. Whenever a feature can restrict destinations, an allowlist is the preferred choice. If broad internet access must be supported, combine connect-time IP checks with an egress proxy/firewall.

### If the API Accepts a Hostname or IP Instead of a URL

Do not construct targets by arbitrarily concatenating hostname, port, and path. Define a separate contract for each field:

- Hostname: parse and canonicalize the DNS name; reject userinfo, schemes, slashes, and ports embedded in the hostname field.
- IP: parse into an IP address type; reject ambiguous representations; apply IPv4/IPv6 policy.
- Port: parse as an integer and allow only the required set of ports.
- Path: treat as path segments; prevent path traversal and do not let it alter the authority.
- Scheme: server-defined enum; never accept arbitrary handlers.

If an API accepts `host` and `port` to test connectivity, the server must still verify that the principal is authorized to use the feature and rate-limit/scope destinations. An unscoped "TCP ping" or "check host" endpoint can become an internal port scanner.

## 8. Protecting Credentials and Headers in Outbound Requests

SSRF becomes much more dangerous when an HTTP client automatically attaches credentials. Never share an HTTP client configured with default internal token headers for requests to user-supplied URLs.

- Never forward user access tokens, service tokens, session cookies, `Authorization`, `Proxy-Authorization`, or administrative headers to a client-chosen host.
- Never automatically send broadly privileged client certificates/mTLS identities to arbitrary destinations.
- Never forward all inbound headers; build a fresh outbound request with a minimal header allowlist.
- If calling an authenticated partner is required, retrieve credentials scoped to that admin-managed integration and attach them only after the hostname/tenant/endpoint has been verified.
- Never place secrets in URL query strings; URLs frequently appear in logs and traces.
- Verify that redirects do not leak credentials to another origin.

Credentials should have narrow scopes, proper audiences, short lifetimes, and least privilege. SSRF prevention and secret management must be designed together.

## 9. Response Limits and Resource Impact

Even when the destination is valid, the server must treat the response as untrusted data. A public server can return a massive response, an infinite stream, a spoofed MIME type, compressed content with an extreme compression ratio, or a file that causes high CPU usage when parsed.

Limit the following:

- Connect timeout, response timeout, and total operation deadline.
- Redirect count and total retry count.
- Decompressed response size, not only the declared `Content-Length`.
- Bytes read, concurrent connections, queue depth, and fetch tasks per user/tenant.
- Accepted content types and file types; inspect magic bytes if processing files.
- Image dimensions, pixel counts, media duration, document depth, and parsing time.
- Number of URLs processed per request/batch and call rate per principal/tenant.

Do not load the entire response into RAM when you can stream it through a byte counter and abort immediately upon exceeding the limit. Do not trust `Content-Length`, `Content-Type`, or filenames declared by the remote server. If storing content, use server-generated object names, store in a quarantine area, and scan/inspect before allowing other users to download it.

## 10. Safe Implementation Patterns in Java/Spring

### Best Case: Known Destination Hosts

The following example illustrates a feature that only fetches metadata from a few configured partner hosts. It validates URL structure, restricts scheme/port, and rejects userinfo and redirects. This is only part of the design; an egress firewall/proxy must still ensure connected addresses comply with policy.

```java
@Component
public class PartnerUrlPolicy {
    private static final Set<String> ALLOWED_HOSTS = Set.of(
        "status.partner.example",
        "catalog.partner.example"
    );

    public URI validate(String rawUrl) {
        if (rawUrl == null || rawUrl.length() > 2048) {
            throw new IllegalArgumentException("Invalid URL");
        }

        final URI uri;
        try {
            uri = URI.create(rawUrl).parseServerAuthority();
        } catch (URISyntaxException | IllegalArgumentException ex) {
            throw new IllegalArgumentException("Malformed URL", ex);
        }

        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getRawUserInfo() != null
                || uri.getHost() == null
                || (uri.getPort() != -1 && uri.getPort() != 443)) {
            throw new IllegalArgumentException("URL is not allowed");
        }

        String host = IDN.toASCII(uri.getHost()).toLowerCase(Locale.ROOT);
        if (!ALLOWED_HOSTS.contains(host)) {
            throw new IllegalArgumentException("Destination is not allowed");
        }

        return uri;
    }
}
```

In this example, the allowlist contains exact hostnames only; no wildcards are used. For URIs with IDN, define a consistent Unicode/IDNA and canonicalization policy across the parser, allowlist, DNS resolver, and egress proxy. Reject IP-literal hosts if the use case only allows DNS names.

The HTTP client should disable automatic redirects, enforce deadlines, and send only minimal headers:

```java
HttpClient httpClient = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

URI target = partnerUrlPolicy.validate(request.url());
HttpRequest outbound = HttpRequest.newBuilder(target)
    .timeout(Duration.ofSeconds(5))
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<InputStream> response = httpClient.send(
    outbound, HttpResponse.BodyHandlers.ofInputStream());
```

This snippet only illustrates host allowlisting and redirect policy. Production code must read the stream with a byte limit, verify status/content type, close the stream properly, limit concurrency, and route requests through a controlled egress path. For dynamic hosts, hostname allowlisting is not enough to prevent DNS rebinding; the proxy/connector must validate the actual IP at connect time. Never disable TLS certificate or hostname verification.

### Designing a Controlled Fetch Service

If the product must fetch from arbitrary internet hosts, isolate this capability into a dedicated service:

1. The business API authenticates the user and checks authorization to use the fetch feature.
2. The API sends the URL along with verified tenant/principal context to the controlled fetch service over an internal channel.
3. The fetch service parses the URL, applies scheme/port/hostname policies, resolves DNS, and validates all addresses.
4. The egress proxy/network policy allows connections only to permitted public addresses and blocks internal networks/metadata.
5. Every redirect is revalidated; outbound headers/credentials are freshly constructed via an allowlist.
6. The fetch service enforces byte/time/concurrency limits and returns validated content or an object reference.
7. The business API checks permissions on the object/result before returning it to the caller.

```mermaid
flowchart TD
    A[Client sends URL] --> B[API authenticates and authorizes]
    B --> C[Controlled fetch service]
    C --> D[Parse URL and apply destination policy]
    D --> E[Resolve DNS and check A/AAAA]
    E --> F[Egress proxy checks IP at connect time]
    F --> G{Redirect?}
    G -->|Yes| D
    G -->|No| H[Read response with limits]
    H --> I[Validate content and store in quarantine]
    I --> J[Return object reference]
    J --> K[API checks permissions and returns result]
```

This architecture provides a single enforcement point for outbound policies and reduces the number of services requiring arbitrary internet access. The fetch service still needs least privilege, workload isolation, and dedicated monitoring.

## 11. Protecting Webhooks and Callback URLs

Webhook URLs are typically configured by tenants or administrators and invoked later by the server. This is stored/second-order SSRF: a URL may be saved today and only used when an event fires days later.

- Allow only roles authorized to manage integrations to create or modify destinations.
- Validate the destination on save and revalidate on delivery; DNS and routes can change over time.
- Use a host/port allowlist or a controlled egress service; never treat a URL validated once as permanently safe.
- Disallow callbacks to loopback, private, link-local, metadata, or internal subnets.
- Send minimal payloads, sign webhooks with a per-integration secret, and never send internal bearer tokens.
- Limit timeouts, retries, response sizes, and delivery rates; support pausing integrations that exhibit anomalous behavior.
- Verify endpoint ownership during onboarding if required by business logic, but do not treat a one-time challenge as a substitute for connect-time destination checks.

When a tenant changes a webhook URL, audit who changed it, when, and the normalized/appropriately masked destination value. Never log webhook signing secrets.

## 12. Common Anti-Patterns

| Anti-Pattern | Risk | Fix |
|---|---|---|
| Checking only that the URL starts with `https://` | Does not validate the actual hostname/IP. | URL parsing, destination policy, and egress enforcement. |
| Blocking a few strings like `localhost` | Misses IP literals, aliases, IPv6, and DNS. | Validate IPs after resolution and use allowlists. |
| Resolving DNS to check, then letting the client re-resolve | DNS rebinding/TOCTOU. | Validate at connect time or use a controlled egress proxy. |
| Allowing automatic redirects | Redirects can reach private/metadata targets. | Disable redirects or validate each hop. |
| Trusting `X-Forwarded-For`/client-sent headers as destination policy | Headers can be spoofed and do not prove the network destination. | Use socket addresses/egress policies enforced by trusted proxies. |
| Using an HTTP client preconfigured with bearer tokens | SSRF can leak internal credentials to an attacker host. | Dedicated client, header allowlist, per-integration credentials. |
| Allowing all ports/protocols | Enables port scanning or invoking unintended protocol handlers. | Restrict scheme and port; allow HTTP(S) only when needed. |
| Validating a URL only when saving a webhook | DNS/routes may change before delivery. | Revalidate on every connection attempt. |
| Reading responses without limits | DoS or storing oversized/malicious content. | Byte/time/concurrency limits and content validation. |
| Relying on a standalone hostname denylist | Aliases/CNAMEs and new internal ranges can be missed. | Allowlist or IP/CIDR-based egress proxy/firewall. |

## 13. Testing SSRF

Testing should cover URL inputs, DNS, connections, redirects, and responses. Execute tests in a controlled test environment; use mock endpoints to verify requests are blocked rather than probing production infrastructure.

| Test Category | Scenario | Expected Result |
|---|---|---|
| Scheme | `file:`, `ftp:`, `gopher:`, `data:`, or unconfigured schemes. | Rejected before creating a connection. |
| URL parsing | Userinfo, empty hostname, unusual ports, ambiguous delimiters/encoding. | Parsing fails or policy rejects. |
| Loopback/private | IPv4/IPv6 loopback, RFC1918, ULA, link-local, and organization internal ranges. | No outbound connection made to the destination. |
| Metadata | Metadata addresses/hostnames for the cloud environment. | Network egress blocks; application rejects per policy. |
| DNS multi-answer | Hostname returns multiple A/AAAA records, including a forbidden address. | Rejected by policy; do not pick one safe IP and ignore the rest. |
| DNS rebinding | DNS answer changes between validation and connect. | Actual IP at connect time is still validated/blocked. |
| Redirect | Public URL redirects to another host or private IP. | Redirects disabled or hop revalidated and invalid destination rejected. |
| Credential leakage | Redirect/host outside allowlist while request has sensitive headers. | Tokens/cookies/API keys are not sent to a different origin. |
| Response limits | Long stream, missing Content-Length, large compressed payload, or timeout. | Aborted at byte/deadline limit; resources released. |
| Stored webhook | URL stored while valid, then DNS/destination changes before later delivery. | Revalidated at connect time; audited and invalid new destination blocked. |
| Authorization | User lacks permission to create integration/fetch URL. | Rejected before calling the fetch service. |
| Egress policy | Attempt to connect to internal subnets from the fetch workload. | Firewall/proxy denies even if application validation has a bug. |

Measure the actual requests leaving the workload, connected IPs/ports, redirect chains, bytes received, processing duration, and policy decisions. A `403` response from the API is not enough to prove SSRF was prevented if an outbound request still occurred before the response was denied.

## 14. Monitoring and Incident Response

Log outbound requests with enough detail for investigation without storing secrets or full query strings that might contain sensitive data. Useful fields include principal/tenant, calling feature, canonicalized hostname, actual destination IP/port, scheme, redirect count, policy decision, response status, byte count, duration, and request/correlation ID.

Monitor for signals such as:

- Repeated requests to private, loopback, link-local, metadata IPs, or internal hostnames.
- A single user/tenant creating many new destinations or probing multiple ports/hostnames.
- Unusual DNS answer changes, long redirect chains, or many blocked redirects.
- Spikes in outbound traffic, response sizes, timeouts, concurrency, or retries.
- Webhook URLs modified right before sensitive events occur.
- The fetch service attempting connections to subnets outside the allowlist or using disallowed protocols.

When SSRF is detected, disable the affected integration/fetch job, block the destination at the egress layer, revoke any credentials that may have been transmitted, inspect audit logs of target services, and determine what data/metadata may have been accessed. If cloud credentials or service tokens are at risk of exposure, rotate/revoke them and review IAM permissions. Preserve evidence of URLs, DNS answers, connected IPs, and redirect chains in accordance with data protection policies.

## 15. Checklist for APIs Accepting URLs or Destination Addresses

- [ ] Is there a clear business reason for the server to open connections to a client-provided destination?
- [ ] Is the principal authenticated and authorized to use the fetch/webhook/import feature?
- [ ] Is input parsed using a standard URI/IP parser rather than relying on regex or substrings?
- [ ] Are scheme, hostname, port, userinfo, and path restricted by contract?
- [ ] Is an exact allowlist used where possible; if hosts are dynamic, is destination policy enforced at connect time?
- [ ] Are DNS A/AAAA/CNAME records and IPv4/IPv6 validated; is DNS rebinding/TOCTOU prevented?
- [ ] Are redirects disabled or revalidated on every hop?
- [ ] Does an egress proxy/firewall block private, loopback, link-local, metadata, and internal subnets?
- [ ] Do outbound requests avoid automatically sending cookies, bearer tokens, API keys, or internal headers?
- [ ] Are timeouts, byte limits, response types, redirect counts, retries, and concurrency bounded?
- [ ] Are webhook URLs validated both on save and on delivery; are integration changes audited?
- [ ] Are there tests for parser ambiguity, DNS changes, redirects, credential leakage, and egress denial?
- [ ] Are there logs/alerts for actual destinations and IPs without exposing secrets?

When an API accepts URLs or destination addresses from users, the server uses its own network privileges to act on the caller's behalf. Therefore, SSRF protection must control destinations at connect time, restrict protocols and redirects, protect outbound credentials, limit responses, and enforce egress at the network layer. Regexes or a single URL check at the start of a request cannot replace these layers of control.
