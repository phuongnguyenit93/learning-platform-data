# Allowlisting Schemes, Hosts, Ports, and Destinations

Server-side request forgery (SSRF) occurs when an API takes a URL or destination information from client-controlled data and initiates a network connection itself. Common examples include APIs that fetch images by URL, import data from a web address, generate document previews, test webhooks, or invoke callbacks. If the server can access internal networks, cloud metadata, control planes, or administrative services, an attacker can leverage the API as a bridge to destinations they cannot reach directly.

A critical defense layer is destination allowlisting: permitting connections only to approved schemes, hostnames, ports, and destination scopes. Allowlisting must be applied after parsing and normalizing the URL, checking DNS/IPs, and controlling redirects; simultaneously, the network layer must restrict egress so requests cannot reach internal networks unnecessarily. Validating URLs with regex or blocking only a few private IPs is not enough.

## 1. Identifying the SSRF Surface in APIs

SSRF can appear in any feature where the backend actively connects to an address chosen or influenced by the caller:

- Downloading images/avatars, videos, PDFs, or documents from a URL.
- Generating thumbnails, previews, screenshots, or extracting metadata from web pages.
- Importing data from URLs, RSS feeds, CSVs, or remote documents.
- Testing callback URLs, webhook endpoints, or partner integrations.
- Sending requests to third-party services based on client-supplied parameters.
- Processing URLs inside HTML, SVG, CSS, XML, or documents with external resource references.
- Calling conversion, rendering, scanning, or content-analysis services capable of fetching nested URLs.

An endpoint may not return the outbound request's response to the client and still suffer from blind SSRF. Outcomes can be observed through response timing, logs, DNS lookups, callbacks to an attacker-controlled server, or side effects on internal services.

### Example of a Vulnerable Flow

~~~http
POST /api/image-preview
Content-Type: application/json

{
  "imageUrl": "https://images.example.test/avatar.png"
}
~~~

If the server takes imageUrl directly and invokes an HTTP client, a user can replace it with an internal address or metadata endpoint. The risk is not whether the client is authenticated; it lies in the backend's network access privileges and whether the server validates the destination before connecting.

## 2. Allowlists Must Cover the Entire Destination

A URL is more than just a hostname. Policy should treat a destination as a combination of components:

| Component | What to Control | Policy Example |
|---|---|---|
| Scheme | Permitted protocols | Allow https only |
| Host | Target domain or IP | Only registered exact hosts |
| Port | Permitted TCP ports | Only 443 or explicitly approved ports |
| DNS/IP | Addresses the hostname resolves to | Only permitted global unicast addresses |
| Redirect | Destination after each redirect | Disable auto-redirects or reverify every hop |
| Path/method | Permitted endpoints and actions | Only POST to the registered callback path |
| Egress route | Outbound network path | Route only through managed egress proxies/firewalls |

Host-based allowlisting is necessary but may be insufficient on its own. An allowed host might expose an open redirect, a proxy endpoint, or content that causes another service to fetch unintended URLs. For high-risk integrations, restrict path, HTTP method, and request type as well.

Prefer destinations pre-registered in server configuration or verified integration records. If business logic allows users to input URLs themselves, apply stricter verification and controls; never treat a user-supplied URL as trustworthy simply because the user is logged in.

## 3. Allow Only Necessary Schemes

The scheme dictates how the client handles the destination and can expand the attack surface beyond HTTP.

For general internet-fetching APIs, prefer allowing only:

~~~text
https
~~~

Support http only if there is a clear business need and risks of downgrade, eavesdropping, or in-transit tampering have been evaluated. Reject unnecessary schemes such as:

- file: can access local files if supported by the client.
- ftp: introduces additional protocols and authentication/transfer behaviors.
- gopher: historically used to craft requests to internal services with custom syntax.
- jar:, data:, javascript:, or library-supported special schemes: can trigger unexpected processing mechanisms.
- Custom schemes or protocol handlers registered in the runtime.

Do not check only that the URL starts with the string "https://". Parse the URL with a reliable URI/URL library, extract the parsed scheme, normalize casing per protocol rules, and match strictly against the allowlist. Reject relative URLs, URLs missing a scheme, or cases where the URI parser cannot unambiguously determine the host.

Do not guess and prepend https to URLs missing a scheme. Silently mutating input can cause different parsers to interpret the destination differently.

## 4. Hostname Normalization and Allowlisting

### 4.1. Exact Hostname Matching

If only an image service at images.example.test is allowed, the allowlist should contain that exact hostname. Do not use substring matching such as:

~~~text
host.contains("example.test")
~~~

This could accept attacker-example.test or example.test.attacker.invalid.

If subdomains truly must be allowed, match on DNS label boundaries:

~~~text
host == "example.test"
OR host.endsWith(".example.test")
~~~

Suffix rules are valid only after the hostname is parsed and canonicalized. Never apply them directly to raw URLs. Wildcard subdomains increase risk if others can create subdomains, claim abandoned subdomains, or control DNS. Prefer specific hosts per partner.

### 4.2. Normalize Hostnames Before Matching

Domain names can be written with mixed case, trailing dots, Unicode/IDN, or varying representations. Before comparing:

1. Parse the URI using a standard parser; never extract the host via string slicing.
2. Extract the parsed hostname, rejecting userinfo and ambiguous authorities.
3. Normalize the hostname per DNS rules: lowercase, consistent trailing-dot handling.
4. For internationalized domain names, convert to ASCII A-labels using IDNA with an appropriate profile and apply the exact same normalization at both registration and validation time.
5. Compare against the stored canonical allowlist.
6. Reject control characters, unusual whitespace, backslashes, or authority forms that the parser does not handle cleanly.

Never write a custom URL parser with regex. Never use one parser to validate and a different parser to connect if the two can interpret a URL differently.

### 4.3. Reject Userinfo and Ambiguous URLs

URLs can contain username/password credentials before an @ sign:

~~~text
https://trusted.example.test@attacker.invalid/path
~~~

The real hostname is attacker.invalid. A naive string check might mistake trusted.example.test for the host. Reject URLs containing userinfo if business logic does not require this authentication style.

Also reject or explicitly handle:

- Multiple @ signs or abnormal authorities.
- Hostnames with percent-encoding or non-standard delimiters.
- Backslashes treated as slashes by one parser but as host characters by another.
- IPv4 written as integers, octal, hexadecimal, or non-standard shorthand.
- IPv6 literals with zone identifiers such as %eth0 unless clearly needed.
- Unnecessary fragments; fragments are normally not sent to servers but can cause client-side processing differences.

Do not attempt to repair ambiguous URLs into "valid-looking" URLs. Rejecting them prevents parser differentials and allowlist bypasses.

### 4.4. Be Careful with Wildcards and Customer-Managed Domains

If the allowlist is *.customer.example, know who has permission to create and delete subdomains. Abandoned subdomains, CNAMEs pointing to third-party services, or re-registrable domains can be taken over. Do not grant broad outbound access to an entire domain solely because the root domain belongs to a partner.

For webhooks, store endpoint URLs after a registration process involving domain control verification and integration approval. When a domain or endpoint changes, revalidate and record an audit event.

## 5. Port Restrictions

The port determines which service on the host receives the request. Allowlisting a hostname while permitting all ports can turn the API into a scanning tool or grant access to administrative services.

For example, for standard internet HTTPS:

~~~text
443
~~~

Policy can reject all other ports, even when the hostname is valid. If a partner requires a custom port, record that specific port in the integration configuration and apply it only to that host.

Rules to clarify:

- Handle default scheme ports consistently; for HTTPS, typically 443.
- If the URL specifies an explicit port, match it against the port allowlist.
- Reject port 0, out-of-range ports, and unapproved ports.
- Do not let clients choose ports dynamically per request.
- Do not use one broad global port allowlist for all hostnames if partners have distinct requirements.

Do not assume only low ports or high ports are dangerous. Internal services can run on any port; policy should be an allowlist of required ports, not a denylist of a few well-known ports.

## 6. Validating DNS and Destination IP Addresses

Hostname allowlisting does not guarantee the hostname always points to a safe address. DNS can return internal IPs, change between lookups, or be controlled by a third party.

### 6.1. Block Disallowed Addresses

After normalizing the hostname and confirming the host is on the allowlist, resolve all needed A and AAAA records. Reject the destination if any target address falls into a disallowed range under policy.

Categories to block for general internet fetches include:

- Private IPv4 (RFC 1918).
- Loopback, link-local, unspecified, and multicast.
- Shared address space and non-publicly-routable special-purpose ranges.
- IPv6 loopback, link-local, unique-local, and multicast.
- IPv4-mapped IPv6 capable of representing forbidden IPv4 addresses.
- Cloud metadata addresses and special infrastructure/management addresses.
- Internal organizational IPs, VPNs, service networks, or unapproved egress ranges.

Use a library/classification source maintained against IANA special-purpose registries and organizational network policies. Do not check only the three RFC 1918 ranges and assume all other IPs are safe. Validate both IPv4 and IPv6; never skip AAAA solely because the environment typically uses IPv4.

For use cases needing only a fixed set of destinations, it is safer to allowlist exact approved IPs/hosts and control egress. Do not allow arbitrary IP literals unless explicitly registered.

### 6.2. Check All DNS Results

If a hostname returns multiple A/AAAA records, evaluate every address the client might select. Do not inspect only the first address and let the HTTP client pick another.

CNAME chains must also be considered. An allowlisted host may be an alias pointing to another hostname; ultimately, evaluate the IP that the connection will use. Limit CNAME depth and handle DNS errors/loops in a fail-closed manner.

If any usable address fails policy, reject the request or connect only to the verified address set via a safe pinning mechanism. Never let the client silently choose an address outside the validated set.

### 6.3. Prevent DNS Rebinding and TOCTOU

DNS rebinding occurs when a hostname initially resolves to a public IP to pass validation, then returns an internal IP on the subsequent resolution when the HTTP client actually connects. This is a time-of-check/time-of-use (TOCTOU) issue.

Unsafe flow:

1. Application resolves hostname.
2. Checks that the returned IP is public.
3. Application invokes HTTP client using the hostname.
4. HTTP client re-resolves and connects to an internal IP.

To mitigate risk:

- Use a resolver/HTTP transport capable of connecting to the exact verified IP while retaining the original hostname for TLS SNI, certificate verification, and HTTP Host.
- Or route outbound traffic through an egress proxy that performs DNS and IP validation right when opening the connection.
- Do not let the HTTP client re-resolve the hostname through an uncontrolled path after the application has validated it.
- Revalidate addresses when creating new connections; never let a connection pool reuse a connection that fell out of policy or ambiguously changed targets.
- Use a trusted DNS resolver and bound caching by policy; long caching does not replace connect-time validation.

IP pinning must preserve TLS validation against the requested hostname. Never disable hostname verification or skip certificate checks to "make IP pinning work".

## 7. Safe Redirect Handling

An initially allowlisted URL can return a redirect to a different destination:

~~~http
HTTP/1.1 302 Found
Location: http://169.254.169.254/
~~~

If the HTTP client follows redirects automatically, initial checks no longer protect subsequent requests.

Two options exist:

1. **Disable automatic redirects:** best suited when business logic does not need redirects.
2. **Allow controlled redirects:** read Location, re-parse the URL, validate scheme/host/port/DNS/IP, and check path/method policies for every hop before connecting further.

If allowing redirects:

- Enforce a small maximum hop count.
- Disallow downgrading from HTTPS to HTTP.
- Do not retain Authorization, Cookie, Proxy-Authorization, or credentials from the previous request when moving to a different host.
- Do not forward sensitive request bodies to a new destination.
- Resolve relative redirects against the base URI and apply the full allowlist.
- Block loops and redirects to disallowed schemes.
- Apply DNS/IP validation and connection pinning on every hop.

Do not assume redirects between two hostnames in the same domain are safe if subdomains may be controlled by another party.

## 8. Egress Controls at the Network Layer

Application allowlists define which business requests are permitted, while network egress policies constrain where workloads can connect. Both layers must work together.

- Run fetcher services in a dedicated network segment with no direct access to databases or management planes unless needed.
- Block outbound traffic to private, loopback, link-local, metadata, control-plane, and service networks.
- Open egress only to required proxies or destinations.
- Egress proxies should inspect host, port, DNS resolution, and IP immediately before connecting.
- Do not let client-controlled requests pick proxies via queries/headers.
- Control HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, and NO_PROXY environment variables; do not allow external input to alter routing.
- Block UDP or other protocols if the fetcher only needs HTTPS/TCP.
- Separate workloads processing URLs from workloads holding sensitive credentials or privileged access.

Network policies can block an entire class of SSRF even if an endpoint forgets to validate a URL. However, the egress proxy itself must also be properly configured; if it permits CONNECT to any host/port, it can become a bypass path.

## 9. Request and Response Limits

A valid destination does not mean its response is safe or cheap to process. An allowlisted host can return huge files, slow responses, long redirect chains, or CPU-intensive parser payloads.

For every outbound fetch, enforce limits on:

- Connect timeout, TLS handshake timeout, and overall request deadline.
- Read timeout and idle time with no data.
- Total response bytes, including after decompression.
- Redirect count and retry count.
- Accepted Content-Type and actual file format to process.
- Element count, parser depth, and parsing time.
- Permitted HTTP methods and headers.
- Concurrent requests per user, tenant, and global capacity.

Do not forward all inbound request headers. In particular, never send Authorization, Cookie, session IDs, API keys, or internal service tokens to a user-selected destination. When authenticating to partners, use credentials bound to the specific integration record and registered audience/host.

Do not return raw response bodies from destinations to clients if bodies may include internal data, sensitive headers, or technical details. Extract only needed fields, validate schemas, and apply output filtering.

## 10. Designing a Destination Registry Instead of Accepting Free-Form URLs

For long-term integrations, store approved destinations in a server-side registry:

~~~json
{
  "integrationId": "partner-image-service",
  "scheme": "https",
  "host": "images.partner.example",
  "port": 443,
  "allowedPaths": ["/v1/assets/"],
  "allowedMethods": ["GET"],
  "enabled": true
}
~~~

Clients send only the integration ID and the resource to fetch:

~~~http
POST /api/integrations/partner-image-service/fetch
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "assetPath": "/v1/assets/avatar-42.png"
}
~~~

The server looks up the trusted configuration, checks that the principal is authorized to use the integration, builds the path safely, and executes the request. Avoid accepting arbitrary URLs and attempting per-request validation when business logic can use a destination registry.

If full URLs must be accepted, validate them against the specific integration/tenant policy. Do not let one tenant modify a shared allowlist or register hosts capable of reaching internal targets. Adding destinations must verify domain control, owner, purpose, port, path, and approval expiration.

### 10.1. Constructing URLs from Validated Paths

Avoid arbitrary string concatenation:

~~~java
String target = baseUrl + request.path();
~~~

If the path contains //attacker.invalid, encoded separators, or path traversal, the outcome can differ from expectations. Use a URI builder, validate path segments, reject absolute URIs inside the path field, and confirm the final result stays within the registered origin.

If the destination requires query parameters, allowlist parameter names and validate values; do not let clients override host, port, or scheme through nested URL structures.

## 11. Design Example in Java/Spring

The snippet below illustrates creating an HTTP client that does not automatically follow redirects and enforces a timeout:

~~~java
HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

This configuration handles only redirects and connect timeout. It **does not provide SSRF protection on its own**: the application still must parse the URL, verify scheme/host/port, validate DNS/IPs, and ensure the transport connects to the validated address.

Policy can be separated into distinct components:

~~~java
public interface DestinationPolicy {
    ValidatedDestination validate(
            URI requestedUri,
            IntegrationPolicy integrationPolicy);
}

public interface SafeOutboundClient {
    OutboundResponse get(ValidatedDestination destination);
}
~~~

ValidatedDestination should be a type constructible only by the policy after successful validation. Do not expose public constructors to controllers or deserialize it directly from JSON. The HTTP client should accept only the verified object, never arbitrary URL strings.

A general processing flow:

~~~java
public PreviewResponse createPreview(
        UUID integrationId,
        PreviewRequest request,
        AuthenticatedPrincipal principal) {

    IntegrationPolicy policy =
            integrationService.requireUsableIntegration(
                    principal, integrationId);

    URI uri = uriBuilder.buildFromApprovedBaseAndPath(
            policy.baseUri(), request.assetPath());

    ValidatedDestination destination =
            destinationPolicy.validate(uri, policy);

    OutboundResponse response =
            safeOutboundClient.get(destination);

    return previewParser.parseWithLimits(response);
}
~~~

The components must ensure:

- requireUsableIntegration checks feature permission, tenant, and integration status.
- buildFromApprovedBaseAndPath prevents the path from changing the authority.
- DestinationPolicy normalizes and validates the entire destination, DNS/IP, and port.
- SafeOutboundClient uses the verified IP or a policy-enforcing egress proxy, preserves TLS hostname verification, and does not follow redirects automatically.
- parseWithLimits caps response bytes, content type, parser depth, and processing time.

This is an illustrative structure, not a production-ready implementation to copy verbatim. Details of DNS pinning, IP range classification, and connection pooling depend on the HTTP transport and infrastructure; use maintained libraries or a dedicated egress proxy rather than writing custom socket resolvers.

## 12. Logging, Auditing, and Error Handling

Record enough information for investigation without exposing credentials or sensitive data:

- Verified principal/client/tenant ID.
- Integration ID and destination policy ID.
- Scheme, canonical hostname, port, and allowlist outcome.
- Verified IP at a granularity appropriate for logging policies.
- Blocked redirects, rejected DNS results, and policy reasons.
- Request ID, connection duration, bytes received, timeouts, and outbound status.
- Who created/modified the destination registry, when, why, and approvals.

Do not log raw Authorization headers, cookies, API keys, URLs containing userinfo, query tokens, or signed URLs. Query strings can contain personal data or secrets; redact them before logging.

Client responses should be generic, such as 400 for invalid URLs or 403 when an integration is unauthorized. Never return internal IPs, DNS records, service names, network topology, stack traces, or firewall rule details. DNS/connection timeout errors can be recorded internally alongside the request ID for investigation.

## 13. Testing Allowlists and SSRF

Testing must verify the actual destination the server connects to, not only the validator's return value. Use mock DNS/test servers and simulated networks in a controlled test environment.

| Category | Input/Scenario | Expected Result |
|---|---|---|
| Scheme | Allowlisted https | Proceeds if other checks pass |
| Unsupported scheme | file, ftp, gopher, data, or custom scheme | Rejected before connecting |
| Exact host | Registered host | Allowed only under its corresponding policy |
| Spoofed suffix host | trusted.example.attacker.invalid | Rejected |
| Userinfo | trusted.example@attacker.invalid | Rejected or parsed to real host and rejected |
| Unicode/IDN host | Unicode form and corresponding A-label | Normalized consistently; matches only registered entry |
| Trailing dot/case host | EXAMPLE.TEST. | Canonicalized consistently and matched exactly |
| Ambiguous authority | Backslashes, percent-encoding, or multiple @ signs | Rejected |
| IP literal | Private/loopback/link-local IPv4 or IPv6 | Rejected |
| Alternative IPv4 forms | Integer, octal, hexadecimal, or shorthand | Rejected or normalized then checked against IP policy |
| Port | Approved port 443 | Allowed if host is also valid |
| Unapproved port | Port 22, 2375, 8080, or other unregistered port | Rejected |
| DNS A/AAAA | Host resolves to public IP | Connects only to verified IP |
| Mixed DNS answer | One public IP and one private IP | Fail closed or use only pinned IP set per policy |
| CNAME | Alias ending at internal IP | Rejected |
| DNS rebinding | IP changes between validation and connect | Transport/proxy blocks connection to unverified IP |
| Redirect | Allowlisted host redirects to another host | Redirects disabled or new destination fully checked |
| Redirect downgrade | HTTPS redirects to HTTP | Rejected |
| Proxy | Client sends headers/URL requesting another proxy | Does not alter egress route |
| Response size | Destination returns oversized body or gzip bomb | Stopped at limit |
| Timeout | Destination takes too long to connect/respond | Request times out; resources freed |
| Credential forwarding | Client-chosen destination | Does not receive inbound Authorization/cookie/internal token |
| Path manipulation | Path contains absolute URL, encoded slash, or traversal | Cannot change authority or escape path allowlist |

Beyond unit tests for parsers and policies, run integration tests across the actual HTTP client, DNS resolver, connection pool, and egress proxy in use. Verify that the validated address is the exact address receiving the connection. Perform negative tests with both IPv4 and IPv6.

## 14. Pre-Release Design Checklist

- [ ] Outbound endpoints are inventoried and have a clear business purpose.
- [ ] Destination registry is preferred; free-form URLs are accepted only when strictly necessary.
- [ ] Schemes are allowlisted, defaulting to HTTPS only.
- [ ] Hostnames are parsed, canonicalized, and matched exactly; no substring checks.
- [ ] IDN, trailing dots, userinfo, backslashes, percent-encoding, and ambiguous authorities are handled explicitly.
- [ ] Ports include only those required for the specific destination.
- [ ] DNS A/AAAA and CNAME chains are checked; private, loopback, link-local, metadata, and special-purpose IPs are blocked.
- [ ] DNS rebinding is mitigated via connect-time IP pinning or a validating egress proxy.
- [ ] TLS certificate and hostname verification are always preserved.
- [ ] Automatic redirects are disabled or every hop is fully revalidated.
- [ ] HTTP methods, paths, headers, request bodies, and credential forwarding are restricted.
- [ ] Response bytes, decompression, parser depth, timeouts, concurrency, and retries are bounded.
- [ ] Egress firewall/proxy blocks internal networks and opens only needed destinations.
- [ ] Destination registry has owners, verification procedures, approvals, audits, and revocation.
- [ ] Logs exclude raw tokens, cookies, API keys, or signed URLs.
- [ ] Tests cover IPv4/IPv6, mixed DNS, CNAME, redirects, DNS rebinding, and internal addresses.

SSRF allowlisting must clearly define permitted schemes, hosts, ports, and destinations, then ensure actual requests cannot reach other addresses via DNS, redirects, or proxies. Application controls determine which destinations fit business logic; egress controls constrain which networks workloads can reach; response and parser limits protect resources when valid destinations still return malicious content. Combining these layers establishes a reliable outbound boundary for APIs.
