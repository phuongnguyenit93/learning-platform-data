# Dependency protection, SSRF defense, and egress control

## 1. Why are outbound dependencies a trust boundary?

An API does not merely receive requests from clients; it also actively calls other systems to fetch data, verify tokens, deliver webhooks, load images, process URL imports, call payment providers, or access object storage. Every outbound request creates a new trust boundary: the destination may be untrusted, returned data may be malicious, and the connection may be abused to reach internal resources.

Server-Side Request Forgery (SSRF) occurs when an attacker causes the server to send a request to a destination the attacker is not permitted to access directly. Because servers typically have broader network reach than external browsers or clients, SSRF can turn an API into a pivot point to access:

- Cloud metadata services and workload credentials.
- Loopback interfaces, private networks, Kubernetes services, and database admin endpoints.
- Internal control planes, monitoring, debug, or management APIs.
- Other services in the same VPC/VNet or cluster.
- Endpoints reachable only from trusted egress IPs.
- Third-party services holding permissions or data maintained by the server.

SSRF is not just a URL validation bug. An apparently valid URL can still resolve to an internal IP; redirects can point to forbidden destinations; DNS can change between validation and connection; proxies can resolve hostnames differently; and responses can exhaust parsers or leak data.

Within the scope of **SECURITY_API_SECURITY**, dependency protection must combine application validation, DNS and connection controls, network egress policies, credential isolation, response limits, and monitoring. The goal is to let services call only the exact dependencies required, with least privilege and verifiability.

After this lesson, learners will be able to:

1. Recognize SSRF in URL imports, webhooks, image fetches, document previews, and outbound integrations.
2. Validate destinations by scheme, hostname, port, and resolved IP addresses.
3. Prevent DNS rebinding, redirect bypasses, and proxy confusion.
4. Design egress allowlists across application, proxy, service mesh, and network layers.
5. Protect cloud metadata, internal services, and workload credentials.
6. Configure Spring HTTP clients to restrict redirects, timeouts, bodies, and parsers.
7. Isolate credentials per dependency and avoid sending secrets to wrong destinations.
8. Test SSRF across IPv4, IPv6, DNS, redirects, proxies, and network paths.

## 2. Threat model for outbound requests

Before choosing controls, determine who controls the destination and what the server can reach.

| Flow | Who controls input? | Primary risk |
|---|---|---|
| Import from URL | User or tenant | SSRF to internal/cloud metadata |
| Avatar/preview fetch | User profile or content | SSRF, response parser abuse |
| Webhook delivery | Tenant-configured callback URL | Egress to internal hosts, credential leaks |
| OAuth/JWKS discovery | Issuer/configuration | Trusting attacker-controlled issuer/JWKS URLs |
| PDF/document conversion | User-supplied URL or file reference | SSRF from converter/renderer |
| URL unfurl/link preview | User-supplied link | Redirects, DNS rebinding, internal access |
| Third-party API client | Application configuration | Dependency compromise, credential exfiltration |
| Service-to-service | Workload identity | Lateral movement and excessive trust |

### 2.1. Questions that must be answered

- Is the destination supplied by a user or tenant?
- Can hostname, scheme, port, path, or redirects be controlled by the caller?
- Which network does the service run in, and which subnets can it route to?
- Does the HTTP client use a proxy or separate DNS resolver?
- Does the request carry cookies, Authorization headers, client certificates, or cloud credentials?
- Which library parses the response, and what limits apply?
- Can the destination return redirects, compressed bodies, or complex parser inputs?
- Is there any way to reach dependencies directly while bypassing the egress gateway?

### 2.2. SSRF can be blind SSRF

Attackers do not need to read the response to exploit SSRF. Simply forcing the server to initiate an outbound connection can:

- Send requests to internal endpoints that cause side effects.
- Trigger callbacks or scan ports via timing differences.
- Issue DNS queries to attacker-controlled domains.
- Call metadata endpoints and exfiltrate credentials through another channel.
- Reach services that trust requests based on source network.

Therefore, checking only response bodies or withholding responses from clients does not prevent SSRF.

## 3. Reference architecture for outbound dependencies

A secure outbound flow has multiple layers. The application understands business intent and destination policy; the egress layer verifies the network destination at connection time; responses are bounded before reaching parsers.

```mermaid
flowchart TD
    A["Inbound API request"] --> B["Authenticate caller"]
    B --> C["Authorize action and tenant"]
    C --> D["Resolve business destination policy"]
    D --> E["Parse and canonicalize URL"]
    E --> F["Scheme / host / port allowlist"]
    F --> G["Resolve DNS and classify all IPs"]
    G --> H["Egress proxy / controlled connector"]
    H --> I["Network egress firewall"]
    I --> J["Approved external dependency"]
    J --> K["Bounded response reader"]
    K --> L["Content-type and parser limits"]
    L --> M["Validated business result"]
    G -->|Denied| N["Reject and audit"]
    I -->|Denied| N
```

These layers do not replace each other:

- Application validation understands which endpoints are allowed by business logic.
- DNS/IP policies verify the actual network destination.
- Egress proxies/firewalls constrain network paths even if application logic has bugs.
- HTTP clients bound redirects, timeouts, connection pools, and responses.
- Parser sandboxes/limits reduce risks from returned content.

If a controller only checks a URL regex, SSRF can still happen via redirects, DNS rebinding, or differing client behavior.

## 4. Designing destination policies by business intent

Ideally, the application never accepts an arbitrary URL when business logic only requires a known dependency type.

For example, instead of letting clients send a payment provider URL, clients send `providerCode`, and the server maps `providerCode` to a fixed configured endpoint. Instead of letting users enter a JWKS URL, the server fetches the issuer from a governed identity provider list.

### 4.1. Prefer destination identifiers over raw URLs

API design:

- Requests accept `sourceId`, `providerId`, or `integrationId`.
- The server loads a registered destination approved by an owner.
- Policies bind tenant, operation, scheme, hostname, port, and credentials.
- Users can select only integrations belonging to their own tenant.
- Changing destinations requires administrative permissions and auditing.

This drastically shrinks attacker-controlled input.

### 4.2. When business requirements force accepting URLs

Features like link previews or public website imports may require user-supplied URLs. In that case:

- Permit only required schemes, typically HTTPS.
- Reject userinfo and ambiguous URL syntax.
- Use a standard parser and a single canonicalization pipeline.
- Allowlist hostnames/ports whenever possible.
- Verify DNS/IPs immediately prior to connection.
- Disable redirects or re-validate every hop.
- Never forward application credentials/cookies.
- Route through a policy-enforcing egress gateway.
- Enforce limits on time, bytes, content types, and parsers.

Never treat a validated URL as an unlimited capability. It is permitted only for a specific operation within defined bounds.

### 4.3. Allowlists are better than denylists

Denylists must anticipate every internal hostname/IP, alias, encoding trick, and special protocol. Allowlists permit only known destinations.

Even when business needs require broad Internet access, maintain a deny policy for non-publicly-routable address spaces, metadata, loopback, link-local, private, and special destinations—paired with mandatory egress proxies/firewalls. For critical integrations, use exact domain allowlists.

## 5. Parsing and canonicalizing URLs properly

Never validate URLs with simple regexes or substring checks. URL parsers and HTTP clients can interpret authority components differently when inputs contain encodings, userinfo, IPv6 literals, or unusual delimiters.

### 5.1. Accept only required schemes

For typical HTTP fetches, permit only `https`. Reject unnecessary schemes such as:

- `file:`
- `ftp:`
- `gopher:`
- `jar:`
- `data:`
- `javascript:`
- `ldap:`
- `dict:`
- `smb:`

Your application's HTTP client may not support some schemes, yet parsers, converters, or other libraries might. Policies should reject them immediately at the boundary.

### 5.2. Reject URLs containing userinfo

Reject forms like `https://user:password@host.example/`. Userinfo introduces ambiguity across parsers, logs, and proxies; it can also carry secrets that should not be stored or forwarded.

Never use the substring before `@` to determine the host. Use a standard URI parser and inspect authority components directly.

### 5.3. Validate host and port separately

- The host must parse cleanly and be non-empty.
- The port must be in the allowlist; if unspecified, apply the scheme's default port.
- Never accept arbitrary ports just because the scheme is HTTPS.
- Reject IPv6 zone identifiers unless business requirements explicitly need them.
- If only hostnames are allowed, reject IP literals.
- Reject hosts with ambiguous syntax or forms the parser cannot canonicalize safely.

### 5.4. Canonicalize hostnames

A workflow can include:

1. Parse the authority with a standard URI parser.
2. Extract the hostname separated from userinfo/port.
3. Convert internationalized domain names to ASCII using a consistent IDNA policy.
4. Lowercase the result.
5. Normalize trailing dots per policy.
6. Match the allowlist against the canonical hostname.
7. Retain one single canonical value for DNS, policy, logging, and the HTTP client.

Do not decode `%2f`, `%40`, or authority characters via an ad-hoc helper and re-parse differently. Reject non-standard forms whenever layers do not interpret them identically.

### 5.5. Match domain suffixes at exact label boundaries

If policy permits all subdomains of `example.com`, the condition must check that the hostname equals `example.com` or ends with `.example.com`. Never use a bare `endsWith("example.com")`, because `evil-example.com` would also pass.

Even suffix allowlists must consider who controls subdomains, CNAMEs, and DNS records. For sensitive destinations, exact hostname allowlists are generally safer.

### 5.6. Java URL structural validation example

This example illustrates syntax checks and host allowlisting. It does not replace DNS/IP validation, connection pinning, or egress firewalls:

```java
URI uri = URI.create(rawUrl);

if (!"https".equalsIgnoreCase(uri.getScheme())) {
    throw new IllegalArgumentException("Unsupported scheme");
}

if (uri.getRawUserInfo() != null || uri.getFragment() != null) {
    throw new IllegalArgumentException("Ambiguous URL components");
}

String host = uri.getHost();
if (host == null || host.isBlank()) {
    throw new IllegalArgumentException("Missing host");
}

String canonicalHost = IDN.toASCII(
    host,
    IDN.USE_STD3_ASCII_RULES
).toLowerCase(Locale.ROOT);

if (canonicalHost.endsWith(".")) {
    canonicalHost = canonicalHost.substring(
        0, canonicalHost.length() - 1
    );
}

int port = uri.getPort() == -1 ? 443 : uri.getPort();
if (port != 443 || !allowedHosts.contains(canonicalHost)) {
    throw new IllegalArgumentException("Destination not allowed");
}
```

Production code must properly handle IPv6 literals, IDN versions/policies, malformed authorities, default ports, paths/queries, and HTTP client parser differences. If the URI parser does not yield an unambiguous host, reject instead of guessing.

## 6. DNS resolution and IP address validation

Allowlisting hostnames is insufficient if a hostname can resolve to an internal IP. Attackers may control DNS records, or an allowlisted domain may have tenant-managed subdomains.

### 6.1. Check all A and AAAA records

When resolving a hostname, inspect every returned IPv4 and IPv6 address:

- If any address is disallowed, reject the destination or enforce a strict policy over the selected address set.
- Do not check only the first record.
- Do not ignore AAAA records just because IPv4 looks safe.
- Do not let Happy Eyeballs pick a different address than the one checked.

Rejecting any mixed public/private answer set is usually easier to audit and safer.

### 6.2. Address ranges to block by default

If a service may only call the public Internet, block special-purpose groups such as:

| Group | Example | Reason |
|---|---|---|
| Unspecified | `0.0.0.0`, `::` | Not a valid public destination |
| Loopback | `127.0.0.0/8`, `::1` | Accesses the host/container itself |
| Private IPv4 | `10/8`, `172.16/12`, `192.168/16` | Internal networks |
| Shared address space | `100.64.0.0/10` | Carrier-grade/shared networks |
| Link-local | `169.254.0.0/16`, `fe80::/10` | Can reach metadata or link-local services |
| Unique-local IPv6 | `fc00::/7` | Private IPv6 |
| Multicast | `224.0.0.0/4`, `ff00::/8` | Not a unicast destination |
| Documentation/test ranges | IANA documentation/test ranges | Not public production targets |
| Reserved/future-use | IANA reserved ranges | Should not be treated as Internet destinations |
| IPv4-mapped IPv6 | `::ffff:127.0.0.1` | Can disguise internal IPv4 addresses |

This list is illustrative. Use the IANA Special-Purpose Address Registries and current network policies to build a complete classifier; avoid maintaining stale regexes or hand-written lists.

### 6.3. Java InetAddress flags are not enough

Methods such as `isLoopbackAddress()`, `isSiteLocalAddress()`, or `isLinkLocalAddress()` are helpful, but they do not classify all special-purpose ranges, shared address spaces, mapped IPv6 addresses, or cloud-specific ranges.

Use a maintained IP address parser/validator library or network-layer egress policy. IP parsing must normalize IPv4/IPv6 and handle mapped addresses, zone identifiers, and unusual textual representations.

### 6.4. Handling CNAMEs and DNS chains

A hostname can be a CNAME pointing to another hostname. Policies must evaluate the final IP addresses the socket actually connects to, not just the initial record.

If using a custom resolver, inspect the end of the CNAME chain and all A/AAAA records. Never let a CNAME chain point to an out-of-policy destination.

### 6.5. Never accept mixed answers blindly

A hostname can return both public and private IPs. If the HTTP client chooses addresses by order, family preference, or Happy Eyeballs, checking one record while connecting to another creates a bypass.

Default policy should reject if any returned record falls in a blocked range. If business logic necessitates picking one specific address, the connection layer must be pinned to that exact policy-approved address.

## 7. DNS rebinding and time-of-check/time-of-use

DNS rebinding occurs when a hostname resolves to a public IP at check time yet resolves to a private IP when the HTTP client opens the connection. This is a time-of-check/time-of-use (TOCTOU) vulnerability.

Dangerous sequence:

1. Application checks `download.example` and sees a public IP.
2. TTL expires or the attacker swaps the DNS response.
3. HTTP client re-resolves the same hostname.
4. DNS returns `127.0.0.1` or a private IP.
5. Server connects to an internal service.

### 7.1. Checking DNS once is insufficient

Safety cannot be guaranteed if the application checks DNS and then lets another HTTP client re-resolve without binding. Ensure the IP checked is the exact IP used for the socket connection.

### 7.2. Connection pinning

A safe pattern:

- Resolve the hostname through a controlled resolver.
- Canonicalize and validate all returned IPs.
- Select one permitted IP.
- Connect the socket directly to that exact IP.
- Keep the original hostname for TLS SNI and certificate hostname verification.
- Send the `Host` header matching the canonical hostname.
- Prevent the client from re-resolving or falling back to unchecked IPs.

Connection pinning must be implemented in the DNS resolver/HTTP transport layer; never naively rewrite the URL hostname to an IP, as that breaks TLS hostname verification and virtual hosting.

### 7.3. Egress proxies can enforce checks at connect time

A dedicated egress proxy can receive the hostname, resolve DNS, validate IPs, and establish the upstream connection under one unified policy. The proxy must block private/special IPs at connection time and prevent clients from bypassing via direct egress.

This is often easier to govern than implementing custom DNS pinning in every service.

### 7.4. DNS caching and TTLs

DNS caching reduces latency, but it is not a standalone security control. Account for resolver caches across the JVM, HTTP client, sidecar, proxy, and operating system. Long TTLs retain stale IPs; short TTLs do not prevent rebinding if the connection layer re-resolves without checking.

## 8. Redirects are a common SSRF bypass

An initial URL may point to a public host whose response returns a `Location` header pointing to loopback, a private IP, or a metadata endpoint.

Example:

```http
GET /preview HTTP/1.1
Host: public.example

HTTP/1.1 302 Found
Location: http://169.254.169.254/latest/meta-data/
```

If the HTTP client follows redirects automatically, the initial validation becomes meaningless.

### 8.1. Disable auto-redirect for caller-controlled URLs

For fetchers exposed to SSRF risk, disable automatic redirect following by default. If business logic requires redirects:

1. Read `Location`.
2. Resolve relative URIs against the current URI with a standard parser.
3. Re-parse and canonicalize the new URL.
4. Re-run the scheme/host/port allowlist.
5. Re-resolve DNS and validate new IPs.
6. Enforce a small redirect count limit.
7. Only then issue the next request.

### 8.2. Never forward credentials across redirects

Do not carry `Authorization` headers, cookies, client certificates, or custom secret headers to a different destination. Cross-origin redirects must be treated as new requests with fresh credential policies.

For third-party dependencies, credentials should be bound to exact destinations and never inherited automatically.

### 8.3. Redirect loops and method semantics

Bound hop counts, total deadlines, and total bytes across all hops. Understand 301/302/303/307/308 method/body semantics; never let a side-effecting POST silently turn into a GET or replay unexpectedly.

## 9. Proxies, environment variables, and route confusion

HTTP clients may pick up proxy settings from the application, JVM, or environment. Proxies may resolve hostnames on the proxy side, meaning application-side DNS checks may not match the actual destination IP.

Verify:

- Whether `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, or equivalent settings are active.
- JVM system properties and HTTP client proxy selectors.
- Whether the proxy resolves DNS itself and enforces destination policies.
- Whether clients can submit absolute-form requests or override proxy routing.
- Whether `NO_PROXY` wildcards/suffix rules behave safely.
- Whether internal services bypass the egress proxy.
- Whether TLS CONNECT tunnels validate hostnames/ports/IPs.

Never trust `X-Forwarded-Host`, `Forwarded`, or proxy headers sent by inbound clients to decide outbound destinations. Trusted proxy metadata must come only from explicitly configured, authenticated proxies.

### 9.1. Direct egress bypass

If the network allows pods/containers to reach the Internet directly, an attacker can bypass the egress proxy through another code path or library. Use network policies/firewalls so workloads can reach the outside only via the required egress gateway.

### 9.2. Proxy credentials

Proxy authentication credentials are also secrets. Never place them in URLs, exception messages, or access logs. Ensure external destinations never receive proxy headers or proxy credentials.

## 10. Blocking cloud metadata and internal control planes

Cloud metadata services often expose workload identities or credentials. SSRF reaching metadata can escalate a URL fetch flaw into a cloud account compromise.

### 10.1. Cloud metadata

Cloud environments use dedicated metadata endpoints. Many platforms use link-local `169.254.169.254`; AWS IMDS, Azure IMDS, and Google Cloud metadata each have distinct protocol/header behaviors. Some platforms use different metadata addresses or hostnames.

Do not block just a single URL. You must:

- Block link-local metadata IPs at the egress network layer.
- Enforce hardened metadata service modes (e.g., IMDSv2 on AWS).
- Restrict IAM/workload identity permissions to least privilege.
- Deny metadata endpoint access entirely to workloads that do not need it.
- Never expose metadata proxies to untrusted containers.
- Monitor requests targeting metadata destinations.

IMDSv2 mitigates certain simple SSRF attacks, but it does not replace egress restrictions or least-privilege IAM permissions.

### 10.2. Kubernetes and platform endpoints

Block or strictly allowlist:

- The Kubernetes API server.
- Kubelet/read-only ports or node management interfaces.
- Internal DNS/admin endpoints.
- Service mesh admin/metrics endpoints.
- Container runtime socket proxies.
- Cloud control plane private endpoints.
- Database, cache, and message broker management interfaces.

Kubernetes `NetworkPolicy` semantics depend on the CNI and are not enforced identically everywhere. Verify with real network tests and combine with firewalls/security groups where needed.

### 10.3. Do not protect only HTTP

Some libraries can open raw TCP/UDP sockets or use FTP, SMB, or other protocols. When attackers influence URLs and parsers, egress policies must restrict protocols and ports at the network layer, not merely validate HTTP schemes.

## 11. Network egress control

Egress control is a defense layer independent of the application. It limits where workloads can connect, over which protocols/ports, and through which enforcement points.

### 11.1. Default deny

A solid baseline:

- Deny outbound traffic by default.
- Allow DNS only to designated resolvers.
- Allow required egress gateways/proxies.
- Allow exact dependencies or destination groups per service.
- Open only required ports.
- Deny arbitrary private network access from pods/containers.
- Govern exceptions with owners, reasons, and expiration dates.

Default deny must be rolled out with testing so legitimate dependencies and DNS/time/identity services are not disrupted.

### 11.2. Network segmentation

Segment networks by workload and trust level:

- Public API ingress.
- Application services.
- Data tier.
- Management/control plane.
- Egress gateway.
- Third-party integration workers.

A service that only calls a payment provider should have no route to database admin subnets or metadata services. Segmentation shrinks the blast radius when application validation has bugs.

### 11.3. Egress proxies and firewalls

An egress proxy can enforce:

- Destination hostname policies.
- DNS resolution and IP classification.
- Port/scheme restrictions.
- Connection logging.
- TLS policies or CONNECT controls.
- Per-workload identity/quotas.
- Denying metadata/private networks.
- Centralized incident blocking.

Firewalls/security groups/network policies enforce IP/port rules and block direct egress. Combining both layers is stronger than relying on a proxy alone.

### 11.4. DNS policies do not replace egress firewalls

Blocking DNS queries for internal hostnames does not stop callers from using IP literals, DNS-over-HTTPS, or alternative resolvers. Conversely, IP-only firewalls are hard to manage for dependencies with rotating IPs.

Use DNS policies, egress proxies, and network layers together, and verify there are no bypass paths.

### 11.5. FQDN allowlists and cloud IP ranges

Some cloud providers rotate IP ranges. Do not permanently hardcode IPs when providers publish dynamic ranges. Use egress proxies/domain policies, provider-managed prefix lists, or automated updates from verified ranges.

Never allow an entire cloud provider's CIDR when only one specific service is needed.

## 12. Protecting known dependencies

Not every outbound request takes a user-supplied URL. Fixed dependencies still require protection because DNS, TLS, credentials, responses, and supply chains can be compromised.

### 12.1. TLS verification

- Maintain certificate chain validation.
- Verify hostnames.
- Never disable hostname verification to "fix certificate errors".
- Use managed trust stores.
- Rotate CAs/certificates on schedule.
- For mTLS, issue separate certificates per workload and scope.
- Reject protocol/cipher downgrades outside policy.

### 12.2. Dependency identity

Use separate credentials per dependency; never share one broad API key across multiple providers. Prefer workload identity or short-lived credentials where supported.

Every outbound credential needs:

- An owner.
- Exact audience/destination.
- Least-privilege scopes.
- Expiry and rotation.
- A revocation mechanism.
- Usage monitoring.

### 12.3. Never send inbound identities to third parties

Do not forward inbound `Authorization` headers, session cookies, or user tokens to third parties out of convenience. When delegation is required, use token exchange or credentials issued for the exact target audience/scope.

Send only the user data required for the operation. Never include tenant secrets or internal headers in outbound requests.

### 12.4. Cookie jars and connection pools

Do not share cookie jars across users/tenants or across different dependencies. Isolate connection pools across trust boundaries whenever credentials or TLS identities differ. Prevent cookies or `Authorization` headers from one request from leaking into another.

## 13. Timeouts, retries, circuit breakers, and resource limits

Dependencies can be slow, error out, or return huge responses. Outbound calls need explicit resource budgets.

### 13.1. Layered timeouts

Configure separately:

- Connection pool acquisition timeout.
- DNS resolution timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Response/header timeout.
- Read/idle timeout.
- Total request deadline.
- Parser/processing deadline.

A read timeout does not always cap total request duration. An attacker can trickle one byte at a time to stall an operation; a total deadline is required.

### 13.2. Controlled retries

Retries can worsen outages or duplicate side effects:

- Retry only appropriate transient failures.
- Use exponential backoff and jitter.
- Enforce a retry budget/maximum attempts.
- Never retry 401/403/invalid destination errors.
- Never automatically retry side-effecting requests without an idempotency key.
- Never retry indefinitely while a dependency is down.
- Respect `Retry-After` when required by contract.

### 13.3. Circuit breakers and bulkheads

Circuit breakers prevent a service from hammering a failing dependency. Bulkheads cap concurrent calls so one dependency cannot exhaust all threads or connection pools.

Separate pools by dependency and trust boundary. Never let user-controlled URL fetchers share a pool with token introspection or payment authorization.

### 13.4. Response limits

Enforce limits on:

- Maximum actual response bytes read.
- Maximum decompressed bytes.
- Maximum header count/size.
- Maximum redirect hops.
- Maximum declared content length, while still counting actual bytes.
- Maximum JSON depth/array length/string length.
- Maximum XML entities/expansion (disable external entities).
- Maximum archive entries/expansion ratio.
- Maximum image pixels/document pages.
- Maximum parser CPU/memory/time.

Never buffer an entire response into a byte array before checking its size.

### 13.5. Content-Type is not trustworthy alone

`Content-Type` returned by an external server can lie. Use media-type allowlists, inspect magic bytes/signatures when appropriate, and parse within strict limits. Never render HTML/SVG/Office/PDF content directly in privileged contexts or sensitive origins without sandboxing.

## 14. Outbound webhooks and SSRF

Webhooks typically let tenants configure callback URLs. This is a classic SSRF vector because the server sends requests to customer-supplied destinations.

### 14.1. Separate the webhook dispatcher

Design a dedicated dispatcher:

- Receives verified internal webhook events.
- Looks up registered, verified tenant endpoints.
- Applies destination policy/egress gateway.
- Uses dedicated webhook signing secrets.
- Never sends application bearer tokens or cloud credentials.
- Bounds retries, timeouts, and payloads.
- Records delivery attempts with status and request ID.

Do not let arbitrary services POST to URLs stored on business objects.

### 14.2. Verify endpoint ownership

Require an endpoint verification challenge proving the tenant controls the destination. However, the challenge itself is an outbound request and must pass through SSRF validation. Never treat tenant ownership of a hostname as proof that the hostname is network-safe.

### 14.3. DNS and redirects for webhooks

Destinations can change DNS after verification or redirect to other hosts. Every delivery must enforce policy at connection time. Disable redirects by default; if permitted, re-validate every hop.

### 14.4. Webhook responses

Only minimal status/response metadata is needed to confirm delivery. Do not download or parse arbitrary response bodies. Bound response bytes and never treat response bodies as commands or subsequent URLs.

## 15. URL fetchers, image previews, and document conversion

Preview features carry elevated SSRF risk because they accept arbitrary URLs and invoke complex libraries.

### 15.1. Image fetching

- Fetch only permitted HTTPS destinations.
- Block private/link-local/loopback and metadata addresses.
- Bound bytes, dimensions, frame counts, and decode time.
- Reject SVGs or process them in a sandbox, as SVGs can reference external resources.
- Prevent image decoders from fetching subresources outside egress policy.
- Strip unnecessary metadata when re-encoding.

### 15.2. Document/PDF conversion

Renderers may load external images, fonts, stylesheets, or embedded URLs inside documents. A single file can trigger indirect SSRF inside the converter.

- Run converters in isolated workers/containers.
- Disable networking if unnecessary.
- If network access is required, route through a dedicated policy-enforcing egress proxy.
- Bound CPU, memory, page counts, and execution time.
- Disable external entity/remote resource loading in the library.
- Never mount unnecessary cloud credentials or service account tokens in converter workers.

### 15.3. URL previews and HTML parsing

Prevent HTML parsers, browser automation, or headless renderers from accessing arbitrary subresource URLs. Disable JavaScript and external resource loading if unnecessary; if needed, route all subresource requests through egress policy as well.

## 16. OAuth, JWKS, and callback destinations

Discovery endpoints such as issuer metadata, JWKS URIs, token endpoints, and webhook callbacks are trust configurations.

### 16.1. Never accept arbitrary issuers from tokens

JWT `iss` is a claim to compare against trusted issuers; never take `iss` from an untrusted token to dynamically fetch metadata/JWKS. Doing so lets attackers force the server to call their URL or internal services.

### 16.2. Allowlist identity providers

- Configure issuers from the control plane or a governed allowlist.
- Bind issuers to audiences and tenants.
- Fetch discovery/JWKS via an HTTP client governed by egress policy.
- Validate TLS and issuer metadata.
- Bound response size and refresh rate.
- Key caches by canonicalized issuer.
- Fail safely on unknown issuers.

### 16.3. Redirects and key rotation

JWKS or metadata endpoints might redirect. Disable redirects or re-validate every hop under the issuer policy. Unknown `kid` values can trigger JWKS refreshes; guard against refresh storms and never allow `kid` to control URLs/paths.

## 17. Protecting responses and preventing data exfiltration

SSRF can turn responses from internal services into an exfiltration channel.

Controls needed:

- Return only data required for the business operation.
- Never reflect raw upstream bodies in public responses.
- Never return internal IPs, hostnames, stack traces, or sensitive headers.
- Avoid persisting raw upstream responses unnecessarily.
- Mask credentials and sensitive query parameters in logs.
- Never follow redirects to out-of-policy destinations.
- Never let responses dictate subsequent fetch URLs without re-validating against policy.
- Run schema validation before upstream data enters domain logic.

### 17.1. Error mapping

Distinguish destination policy errors, DNS failures, connect timeouts, TLS failures, upstream 4xx/5xx responses, oversized bodies, and parser errors. Public responses should carry stable error codes without exposing network topology.

### 17.2. DNS exfiltration and blind channels

Even when responses are never returned to clients, requests to attacker-controlled DNS/domains create side channels. Disallow arbitrary user-controlled hostnames in features that do not require Internet fetching. Monitor workload DNS queries and anomalous egress destinations.

## 18. Spring Boot HTTP client hardening

Spring offers `RestClient`, `WebClient`, and various request factories/connectors. Security policies must be enforced in the actual transport layer in use, not merely in a wrapper service.

### 18.1. Use dedicated clients per dependency

Separate clients for:

- Fixed first-party dependencies.
- Third-party providers.
- User-supplied URL fetching.
- Webhook dispatching.
- Identity/JWKS endpoints.

Each client gets its own destination policy, timeouts, credentials, pool, retries, and logging. User-controlled URL fetchers must never share a client configured with default internal-service `Authorization` headers.

### 18.2. RestClient example disabling redirects and setting timeouts

Example using Apache HttpClient 5 as transport:

```java
CloseableHttpClient httpClient = HttpClients.custom()
    .disableRedirectHandling()
    .disableCookieManagement()
    .evictExpiredConnections()
    .build();

HttpComponentsClientHttpRequestFactory requestFactory =
    new HttpComponentsClientHttpRequestFactory(httpClient);

requestFactory.setConnectTimeout(Duration.ofSeconds(2));
requestFactory.setConnectionRequestTimeout(Duration.ofSeconds(1));

RestClient restClient = RestClient.builder()
    .requestFactory(requestFactory)
    .build();
```

This example shows redirect/cookie behavior and select timeouts. Configure response/read/total deadlines, response byte limits, and TLS policies for the exact Apache HttpClient/Spring versions in use. Do not assume connect timeout bounds the entire request.

### 18.3. WebClient example bounding timeouts and redirects

With Reactor Netty, redirects can be disabled and connect/response timeouts configured:

```java
HttpClient httpClient = HttpClient.create()
    .followRedirect(false)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
    .responseTimeout(Duration.ofSeconds(5));

WebClient webClient = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(httpClient))
    .build();
```

This is not yet a complete SSRF-safe fetcher. Add destination validation, DNS/IP policy at the connection layer or egress proxy, total deadlines, bounded body handling, and parser limits.

### 18.4. Bound response bodies by actual bytes received

With `WebClient`, avoid `bodyToMono(byte[].class)` on untrusted responses without a bounded reader. Stream `DataBuffer` chunks and count total bytes; upon exceeding the limit, cancel the subscription and release buffers properly to prevent memory leaks.

Never rely solely on `Content-Length`, as responses may omit it or misreport it; compressed bodies can also expand far beyond their wire size.

### 18.5. DNS resolvers and connection pinning

Default HTTP client configurations resolve hostnames themselves. If the application resolves and checks IPs while the transport re-resolves independently, DNS rebinding can still occur.

Move DNS validation into the resolver/connector that opens sockets, or delegate it to an egress proxy. Keep the original hostname for TLS hostname verification/SNI. Never replace the host with an IP in the URL and disable certificate validation.

### 18.6. Proxy configuration

Configure proxies explicitly in the application/connector. Do not rely on uncontrolled environment variables without knowing `NO_PROXY` or bypass behavior. Egress network policies must block direct routes so every outbound request is forced through the enforcement point.

## 19. Destination policy service in the application

Build a centralized component so outbound features share one policy:

- `DestinationPolicy`: scheme, host, port, allowed path prefixes, tenant/client, purpose.
- `UrlCanonicalizer`: parses and canonicalizes URLs.
- `DnsPolicyResolver`: resolves and classifies IPs.
- `OutboundRequestExecutor`: calls through a pinned connector/egress proxy.
- `ResponseLimiter`: enforces byte/header/decompression limits.
- `AuditPublisher`: records decisions and request references.

Do not let individual controllers write separate URL validation logic.

### 19.1. Policy by purpose

The same hostname may be permitted for webhooks yet forbidden for identity discovery. Bind policies to purpose and credentials, not just hostnames.

Examples:

| Purpose | Destination | Credential | Response |
|---|---|---|---|
| Payment API | Exact provider host | Provider-specific token | Small JSON schema |
| JWKS | Trusted issuer JWKS | Never send user tokens | Bounded JWK set |
| Webhook | Verified tenant endpoint | Dedicated webhook signature | Status metadata |
| Link preview | Public HTTPS hosts per policy | No credentials | Bounded HTML/image |
| Internal service | Exact service identity/route | Workload identity | Internal contract |

### 19.2. Tenant isolation

One tenant must never alter another tenant's destination policy. Cache keys must include tenant/purpose whenever policies differ. Never use a single broad global allowlist if tenants can register arbitrary endpoints.

### 19.3. Fail closed

If URL, DNS, policy version, or egress identity cannot be verified, reject the outbound call. Never fall back to "skip validation" to boost availability. For fixed dependencies, a degraded mode reading only verified cached data may be used.

## 20. Logging, metrics, and alerting for egress

Telemetry must support investigations without turning logs into a store of secrets or sensitive URLs.

### 20.1. Log egress decisions

Record:

- Request/trace ID.
- Service and workload identity.
- Purpose and destination policy ID.
- Canonical hostname or destination reference masked per policy.
- Scheme/port.
- DNS/IP policy result.
- Redirect count.
- Upstream status class.
- Bytes received.
- Duration and timeout category.
- Policy decision allow/deny.
- Egress proxy/region.

Never log `Authorization` headers, cookies, API keys, full signed URLs, secret query parameters, or raw response bodies. URL paths/queries can contain PII and tokens; redact per schema.

### 20.2. Metrics

Monitor:

- Outbound request counts by dependency/purpose.
- Denied destinations.
- DNS answers containing blocked IPs.
- Rejected redirects.
- Unknown hosts/ports/schemes.
- Connect/TLS/response timeouts.
- Oversized responses/parser limits hit.
- Egress proxy denies and direct-egress attempts.
- Bytes and duration by dependency.
- Circuit breaker opens/retry counts.
- Metadata endpoint access attempts.
- JWKS/discovery refresh failures.

Use low-cardinality labels such as service, purpose, dependency ID, decision, and status class. Never use raw URLs, tenant IDs, or arbitrary IPs as metric labels.

### 20.3. Alerts

High-priority alerts when:

- Workloads attempt to connect to metadata/private/loopback destinations.
- The egress proxy observes spikes in denied destinations.
- A service unexpectedly initiates outbound calls to a new hostname.
- A URL-fetching endpoint shows rising deny/redirect rates.
- DNS answers for an allowlisted hostname change into special-purpose ranges.
- Direct egress appears outside baseline.
- Outbound credentials are used toward unauthorized hosts.

## 21. Testing SSRF and egress policies

Tests must verify that requests are actually blocked before connecting, not merely check response codes.

### 21.1. URL parser/canonicalization

- Non-HTTPS schemes.
- Userinfo containing username/password.
- Empty or malformed hosts.
- Disallowed ports.
- IPv4/IPv6 literals.
- Unicode/IDN domains and trailing dots.
- Host suffix confusion like `trusted.example.attacker.test`.
- Encoded separators, backslashes, and authority ambiguity.
- IPv6 zone identifiers.
- URLs with fragments or unsupported syntax.
- Parser differentials between validator and HTTP client.

### 21.2. DNS/IP validation

- Host resolving to loopback.
- Host resolving to private IPv4.
- Host resolving to link-local/metadata IP.
- Host resolving to unique-local IPv6.
- Mixed public/private A/AAAA answers.
- CNAME chain resolving to a private destination.
- IPv4-mapped IPv6.
- DNS response changing between check and connect.
- DNS TTL expiring mid-request.
- Happy Eyeballs picking a different address.
- DNS timeouts or unavailable resolvers.

### 21.3. Redirects and proxies

- Public URL redirecting to loopback/private IP.
- Redirecting to metadata endpoints.
- Multi-hop redirects or redirect loops.
- Relative redirects and scheme downgrades.
- Cross-origin redirects stripping credentials.
- Proxy resolving hostnames to different IPs.
- `NO_PROXY` bypassing the egress proxy.
- Direct egress bypassing the proxy.
- Proxy authentication not leaking.

### 21.4. Cloud/internal destinations

- Environment-specific AWS/Azure/GCP metadata addresses/hostnames.
- Kubernetes API/kubelet/internal DNS.
- Loopback services and private management ports.
- Internal services with public-looking DNS names.
- Containers lacking permission to read cloud metadata or service account tokens when unnecessary.
- Network firewall blocking egress even when application validation is intentionally bypassed in tests.

### 21.5. Response/resource limits

- Responses lacking `Content-Length`.
- `Content-Length` smaller than actual bytes.
- Large compressed response expansion.
- Oversized or excessive headers.
- Slow-drip responses sending one byte at a time.
- Large redirect response bodies.
- Excessively deep JSON/XML nesting.
- HTML/SVG external resources.
- Images with massive pixel dimensions.
- Archives with high entry counts or expansion ratios.
- Parser timeouts and cancellation cleanup.

### 21.6. Dependency identity and credentials

- `Authorization` headers never sent to URL fetchers.
- Provider A credentials never sent to provider B.
- Cookies never shared across tenants.
- TLS certificate hostname mismatches rejected.
- Only correct workload mTLS certificates used.
- Credential revocation/rotation reflected in outbound clients.
- Logs exclude signed URLs and secret query parameters.

### 21.7. Testing over real networks

Unit testing a URL parser does not prove the egress firewall works. Run integration tests inside the same network policy/container runtime or a production-like staging environment. Verify gateway, sidecar, proxy, DNS resolver, and direct socket paths.

## 22. Common design mistakes

1. **Using regex to validate URLs.** Different parsers can interpret authorities differently.
2. **Allowlisting hostnames only.** DNS can still resolve to private IPs.
3. **Checking only IPv4.** IPv6 or mapped IPv6 can bypass checks.
4. **Checking only the first DNS record.** HTTP clients can pick another record.
5. **Resolving to check and re-resolving to connect.** Creates DNS rebinding/TOCTOU.
6. **Automatically following redirects.** Public URLs can redirect to metadata/internal targets.
7. **Forwarding Authorization across redirects.** Credentials can leak to other hosts.
8. **Trusting `NO_PROXY` or default environment proxies.** Can bypass the egress gateway.
9. **Using IP denylists alone.** Misses aliases, special ranges, or new destinations.
10. **Using an egress proxy while permitting direct egress.** Attackers retain a bypass path.
11. **Using network firewall IP allowlists alone.** Hard to maintain dynamic hostnames/provider ranges without automation.
12. **Disabling TLS verification.** Enables dependency impersonation and MITM.
13. **Sharing one HTTP client across all dependencies.** Mixes cookies, credentials, pools, and policies.
14. **Not bounding response bytes.** Upstreams can exhaust memory/disk.
15. **Trusting `Content-Length` alone.** Chunked or compressed responses can exceed limits.
16. **Parsing HTML/PDF/SVG in the main process.** External resources or parser abuse can impact the service.
17. **Letting tenant webhooks call arbitrary URLs.** Turns the server into an SSRF proxy.
18. **Fetching JWKS URIs from token claims/headers.** Untrusted tokens steer outbound requests.
19. **Logging raw URLs and queries.** Can expose signed URLs, PII, or credentials.
20. **Testing only application validation.** Fails to prove DNS pinning or network egress actually blocks connections.

## 23. Dependency protection implementation checklist

Before taking an outbound integration to production, confirm:

- [ ] Inventory exists covering dependencies, purposes, owners, and destinations.
- [ ] Callers are authenticated and authorized before initiating outbound requests.
- [ ] Destination IDs/configurations are preferred over raw user URLs.
- [ ] Only required schemes are allowed, typically HTTPS.
- [ ] URLs are parsed/canonicalized using one consistent parser policy.
- [ ] Userinfo, malformed authorities, and non-allowlisted ports are rejected.
- [ ] Host allowlists use exact matches or proper suffix boundaries.
- [ ] DNS checks all A/AAAA records and CNAME chains.
- [ ] Special-purpose/private/loopback/link-local/mapped IPs are blocked per policy.
- [ ] DNS validation is bound to the socket connection or enforced at connect time by an egress proxy.
- [ ] TLS SNI and hostname verification still use the original hostname.
- [ ] Auto-redirect is disabled; every redirect hop is re-validated if supported.
- [ ] Credentials/cookies are never forwarded to other destinations.
- [ ] Cloud metadata and internal control planes are blocked at the network layer.
- [ ] Egress default deny or per-workload allowlists are enforced.
- [ ] Direct egress cannot bypass the egress proxy.
- [ ] HTTP clients configure appropriate timeouts, pools, retries, and circuit breakers.
- [ ] Response bytes/headers/decompression/parsers are bounded.
- [ ] Dependency credentials are isolated, least-privilege, expiring, and rotated.
- [ ] Webhooks, previews, and document conversions use isolated workers/dispatchers.
- [ ] JWKS/issuer destinations come from trusted configuration.
- [ ] Logs redact URL queries, `Authorization`, cookies, API keys, and response bodies.
- [ ] Metrics/alerts track destination denies, metadata attempts, and direct-egress signals.
- [ ] Tests cover parsers, DNS rebinding, IPv4/IPv6, redirects, proxies, and cloud metadata.
- [ ] Real network policies are tested, including direct sockets and service mesh paths.
- [ ] Incident runbooks include steps to revoke credentials, block destinations, and preserve evidence.

## 24. Conclusion

Dependency protection begins by treating every outbound destination and response as a trust boundary. SSRF cannot be stopped with URL regexes or hostname checks alone: the application must canonicalize destinations, verify scheme/host/port, validate DNS/IPs, and ensure the checked address is the exact address the socket connects to. Redirects, proxies, IPv6, CNAMEs, and DNS rebinding must all be in the threat model.

Egress proxies, network firewalls, and workload segmentation provide independent defenses when applications have bugs. Cloud metadata, loopback, private networks, and control planes must be blocked by default; legitimate dependencies receive only minimum outbound access. HTTP clients must bound redirects, timeouts, retries, response bytes, and parsers; credentials/cookies must never be shared carelessly across destinations.

A strong reference architecture combines purpose-bound destination policies, DNS/connect-time enforcement, egress control, credential isolation, bounded response handling, and telemetry. Testing must exercise real network paths to prove the server cannot be turned into a proxy for internal resources. When these layers operate together, APIs can safely integrate required dependencies while keeping destinations, data, and blast radius under control.
