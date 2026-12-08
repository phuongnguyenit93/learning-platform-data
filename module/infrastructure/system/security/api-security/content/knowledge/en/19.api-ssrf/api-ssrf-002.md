# Server-Side Request Forgery via Fetch, Import, or Preview

Many APIs need to access caller-supplied URLs to fetch avatars, import data from external sources, preview web page content, test webhooks, or retrieve documents from another service. This capability turns the server into an HTTP client that accesses the network on the user's behalf. If the API does not control the destination, an attacker can cause the server to send requests to internal addresses, administrative services, cloud metadata endpoints, or systems reachable only from the backend network.

This is **Server-Side Request Forgery (SSRF)**. The danger lies in the fact that the request originates from server infrastructure, which may hold different network privileges and credentials than the caller's device. An endpoint that simply accepts a `url` field and calls `HTTP client.get(url)` can become an SSRF vector if it lacks validation of URLs, DNS, IP addresses, redirects, proxies, protocols, and resource limits.

Within the scope of `SECURITY_API_SECURITY`, every fetch/import/preview feature must be designed around its endpoint, data, and business flow. Authenticating the caller and authorizing feature access are still necessary, but they do not make a caller-supplied URL trustworthy. The server must independently decide which destinations are allowed, perform connections inside a restricted network zone, and control the returned data.

## 1. How Does SSRF Work?

A simple flow might look like:

```text
Client -> POST /api/preview { "url": "https://example.com/article" }
       -> API server -> HTTP request to URL
       -> Server reads response -> returns preview to client
```

If the server accepts arbitrary URLs, a caller can substitute internal or sensitive addresses:

```text
http://127.0.0.1:8080/admin
http://169.254.169.254/
http://10.0.0.12:9000/metrics
http://internal-service.namespace.svc.cluster.local/
```

These addresses are illustrative examples only. Depending on the environment, the server may be able to reach loopback, private networks, link-local, cluster service discovery, or metadata endpoints. The attacker does not need direct connectivity to those destinations; they only need to persuade the server to connect on their behalf.

### 1.1. Potential Impacts

- **Reading internal services:** accessing dashboards, admin APIs, metrics, health endpoints, or non-public services.
- **Stealing infrastructure credentials:** accessing metadata endpoints to obtain workload tokens/credentials if permitted by the cloud/runtime.
- **Scanning internal networks:** using responses, timing, or connection errors to infer existing hosts and ports.
- **Triggering unauthorized actions:** sending requests to internal endpoints with side effects, especially when services trust requests from the internal network.
- **Crossing tenant or environment boundaries:** accessing resources meant only for backend, staging, or control planes.
- **Indirect attacks:** fetching URLs that trigger redirects, DNS rebinding, massive responses, decompression bombs, or long-held connections to exhaust resources.

SSRF can be *blind SSRF*: the server sends the request without returning the body to the caller. An attacker can still infer that the request occurred via response timing, error codes, attacker-controlled DNS/callbacks, or side effects on the target system. Therefore, an API returning only `URL accepted` does not eliminate the risk.

## 2. API Features Prone to SSRF

Identify everywhere the backend initiates outbound connections based on request data or previously stored data.

| Feature | Controllable Input | Risk |
|---|---|---|
| Link preview | Web page URL | Reading internal networks, metadata, or redirecting to forbidden targets |
| Import CSV/JSON/XML from URL | Data source URL | Reading local files or internal endpoints; downloading oversized files |
| Document/image import | File URL | SSRF, malicious files, decompression bombs |
| Remote avatar/image proxy | Image URL | SSRF through image fetching and metadata processing |
| Webhook test/delivery | Callback URL | Calling internal addresses or administrative services |
| PDF/document converter | Source URL or resource reference | SSRF from rendering libraries fetching secondary images/fonts/links |
| URL checker/health checker | Host/URL to check | Port scanning or internal host discovery |
| OAuth/OIDC metadata or JWKS helper | Issuer/JWKS URL | SSRF if URL is not bound to a trusted issuer |
| Image/PDF processing | URLs embedded inside files or HTML | Indirect SSRF in workers/parsers |
| AI crawler/summarizer | URL or links inside content | Server-side browsing to unintended destinations |

Do not inspect only the controller receiving the URL. A preview library may fetch images, stylesheets, fonts, or redirects on its own; an XML parser may resolve external entities; a worker may fetch the URL at job execution time. The threat model must cover the entire execution chain.

## 3. Trust Boundaries and Safe Processing Flow

Client-submitted URLs are untrusted data. DNS records, redirect locations, proxy configurations, and response contents can also change or be controlled by an adversary. Each step before opening a connection must enforce its own policy.

```mermaid
flowchart TD
    A[Receive fetch/import/preview request] --> B[Authenticate and authorize feature]
    B --> C[Validate URL syntax and scheme/port]
    C --> D[Check hostname against allowlist/policy]
    D --> E[Resolve DNS and check all IPs]
    E --> F[Connect to validated IP]
    F --> G[Keep TLS hostname verification]
    G --> H[Do not follow redirects automatically]
    H --> I[Revalidate each redirect if allowed]
    I --> J[Limit timeout, bytes, MIME, and decompression]
    J --> K[Parse in restricted sandbox/worker]
    K --> L[Return filtered result or store object safely]
```

A safe policy should prioritize a fixed hostname/destination allowlist. If the product must support arbitrary public URLs, it must simultaneously validate the hostname, all resolved IP addresses, the exact address used for the connection, and every redirect. Checking only the URL string or a hostname regex is insufficient.

## 4. Authentication and Authorization Before Fetching

Before issuing an outbound request, determine:

- Which user, service account, or integration is the caller?
- Are they authorized to use the fetch/import/preview feature?
- Are they allowed to fetch for the specific tenant, project, or object?
- Is this hostname/destination permitted under product policy?
- Does the request exceed quotas, concurrency, or cost limits?

For example, having the `document:import` permission does not mean the caller may ask the server to access any URL. A distinct permission or policy such as `document:import-from-approved-source` may be needed, bound to the tenant and an admin-managed list of data sources.

Never use the URL as the basis for granting access. If the caller passes `tenantId`, `ownerId`, or `projectId`, the server must verify those references belong to the actor's scope. When a job is queued, store the verified actor/tenant and policy context; the worker must recheck permissions or grants per policy at execution time.

## 5. Allow Only Necessary Protocols and Ports

If a feature only needs to load web content, typically allow only `https`. If `http` must be supported, there should be a clear business justification and explicit restrictions. Reject unnecessary schemes such as:

- `file:` for reading local files.
- `ftp:` or other protocols unnecessary for an HTTP client.
- `gopher:`, `dict:`, or schemes capable of triggering unintended library behavior.
- `jar:`, `data:`, or runtime/parser-specific schemes without a valid use case.
- Custom schemes supported by plugins or libraries that have not been reviewed.

Restrict ports by policy. For public web services, usually only port 443 is needed, and possibly 80 if HTTP is permitted. Do not allow callers to choose arbitrary ports, as that aids internal service scanning. Do not rely on library default ports; verify the port after parsing the URL and after applying normalization.

Use a standard-compliant URL parser. Avoid splitting URLs manually with regex or string operations. Handle userinfo, Unicode/IDN hostnames, trailing dots on hostnames, IPv6 literals, encoded characters, and non-standard IP address forms. A URL like `https://trusted.example@127.0.0.1/` has the real hostname `127.0.0.1`, not `trusted.example`.

## 6. Hostname Allowlisting Is the Preferred Control

If business logic only requires a defined set of sources, use an exact hostname allowlist:

```text
Allowed hosts:
  files.partner.example
  catalog.vendor.example
  images.cdn.example
```

Principles:

- Match the parsed and canonicalized hostname; do not use `contains()` or naive suffix checks.
- `partner.example.attacker.invalid` must not be treated as a subdomain of `partner.example`.
- If subdomains are allowed, check the dot boundary: the hostname must equal the base domain or end with `.` + the base domain.
- Define clearly whether CNAMEs, tenant-managed subdomains, or customer-changeable domains are permitted.
- Manage the allowlist as security configuration: with an owner, review, audit, and update process.
- Never let the client pass `allowedHost`, `trustedDomain`, or policy flags to bypass checks.

Example of a structurally sound suffix check:

```java
boolean isAllowedSubdomain(String host, String baseDomain) {
    String normalizedHost = IDN.toASCII(host).toLowerCase(Locale.ROOT);
    String normalizedBase = IDN.toASCII(baseDomain).toLowerCase(Locale.ROOT);
    return normalizedHost.equals(normalizedBase)
        || normalizedHost.endsWith("." + normalizedBase);
}
```

This is only one step in hostname validation, not a complete SSRF defense. You still need to handle trailing dots, IP-literal hostnames, userinfo, ports, Unicode/IDN, DNS resolution, and actual connections. For allowlists, prefer full hostnames over broad suffixes.

### 6.1. Arbitrary Public URLs Are Harder

Some products need to preview any public website. In that case, a static allowlist is impractical, yet controls cannot be skipped. The server must:

1. Accept only defined schemes/ports.
2. Parse and canonicalize the hostname using a standard library.
3. Reject hostnames/IP literals in forbidden ranges.
4. Resolve all A/AAAA records and validate every address.
5. Connect only to a verified address, avoiding uncontrolled DNS re-resolution.
6. Revalidate every redirect and secondary request.
7. Enforce an egress firewall to block internal networks at the network layer.

If you cannot guarantee the HTTP client uses the exact validated IP, use a dedicated fetch proxy capable of controlling DNS and connections instead of calling the application's general-purpose HTTP client.

## 7. Checking IP Addresses After DNS Resolution

A hostname can resolve to multiple addresses. Never validate only the hostname and trust any IP DNS returns.

### 7.1. Address Groups to Block by Policy

For public internet fetching, you must typically reject:

- IPv4 loopback, e.g., `127.0.0.0/8`.
- IPv4 private, e.g., `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`.
- IPv4 link-local, e.g., `169.254.0.0/16`, including common metadata endpoints.
- IPv4 unspecified, broadcast, multicast, and reserved/special-purpose ranges not meant for public destinations.
- IPv6 loopback `::1`, unspecified `::`, link-local `fe80::/10`, and unique-local `fc00::/7`.
- IPv6 multicast and disallowed special-purpose ranges.
- IPv4-mapped IPv6 and IPv6 representations that can map to forbidden IPv4 addresses.
- Organization-specific internal networks, VPCs, VNets, clusters, or service meshes.

This list represents groups to consider and does not replace up-to-date special-purpose IP registries and environment network policies. Some ranges have OS- or cloud-specific semantics; use a trusted IP/CIDR library rather than writing custom regexes.

### 7.2. Validate All A and AAAA Records

If DNS returns multiple IPs, any of them may be chosen by the client. A single record pointing into a private network poses a risk if the HTTP client selects it. The safe policy is to reject the hostname if any address in the result set falls within a forbidden range, unless the architecture has a verified mechanism to select and pin an approved address.

Do not check only IPv4 and ignore IPv6. A hostname can have a public A record and an internal AAAA record, or vice versa. Validate both address families under the same policy.

### 7.3. Validate IP Literals and Special Representations

Attackers may use IP addresses instead of hostnames, or represent IPv4 as an integer, octal, hexadecimal, or IPv4-mapped IPv6 depending on the parser. Different parsers may interpret these differently. Parse with a standard library, normalize to a binary address, and check CIDR ranges. If the parser does not clearly recognize the input, reject instead of guessing.

Do not use expressions like `startsWith("10.")` or simple regexes to detect private IPs. They miss IPv6, encoded forms, and special addresses.

## 8. DNS Rebinding and TOCTOU

A common bug is checking DNS initially and then letting the HTTP client re-resolve at connect time. An attacker controlling DNS can return a public address during validation and switch to `127.0.0.1` or a private IP on the next lookup. This is DNS rebinding; it exploits the gap between time of check and time of use (TOCTOU).

Unsafe flow:

```text
1. Application resolves attacker.example -> public IP
2. Application sees public IP and allows it
3. HTTP client resolves attacker.example again
4. DNS returns 127.0.0.1 or a private IP
5. Server connects to the internal target
```

Mitigations:

- Resolve using a controlled resolver and validate all results.
- Connect to the exact validated IP (pinning) for that request, while keeping TLS hostname verification and SNI set to the original hostname.
- Do not let the HTTP client silently re-resolve the hostname after validation.
- Do not reuse connection pools in a way that breaks verified host/IP bindings.
- If using a proxy, the proxy must perform DNS/IP validation at the component actually opening the connection.
- Combine with an egress firewall to block private, loopback, link-local, and management networks.

IP pinning does not mean disabling TLS certificate verification. TLS must still verify the certificate against the original hostname; do not verify against the pinned IP if the certificate is not issued for that IP. If you cannot both pin the address and preserve proper hostname verification, use a dedicated fetch component designed for this purpose.

## 9. Redirects and Subresources

A public URL can return `301`, `302`, `303`, `307`, or `308` to another destination. If the HTTP client follows redirects automatically, checking the initial URL is no longer enough.

Safe policy:

- Disable auto-follow redirects by default.
- If the product requires redirects, enforce a small, capped hop limit.
- Parse and validate scheme, port, hostname, DNS/IP, and policy for every new `Location`.
- Disallow redirecting from HTTPS down to HTTP if policy requires TLS.
- Do not forward `Authorization`, cookies, API keys, or internal headers to a different origin.
- Block redirect loops and bound the total duration of the entire chain.
- Do not trust a redirect to an allowlisted hostname solely because the initial hostname was permitted.

Preview/rendering libraries may load subresources such as images, CSS, fonts, iframes, or embedded links. Every subresource request must pass through the same SSRF policy. A public page can contain `<img src="http://127.0.0.1/...">`; if the renderer fetches the image automatically, it creates SSRF even when the main page URL is safe.

## 10. Proxies, Service Meshes, and Egress Networks

HTTP clients may automatically pick up proxies from environment variables or runtime configuration. If the application validates the destination IP but the request is routed through a proxy, the proxy may resolve the hostname and connect to an unvalidated IP.

Clarify:

- Are `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, or runtime-configured proxies in use?
- Does the proxy validate destinations and redirects?
- Does the proxy allow access to private/link-local/metadata ranges?
- Is DNS resolved at the application or at the proxy?
- Are there direct connection paths bypassing the proxy?
- Does a service mesh sidecar enforce egress policies or apply special routing?

### 10.1. Egress Firewalls Are a Critical Defense Layer

Isolate fetch workers from the application network and allow outbound traffic only to necessary destinations. Network policies/firewalls should block:

- Unnecessary loopback and private address spaces.
- Link-local and cloud metadata endpoints.
- Kubernetes control planes, node management, databases, and service admin ports.
- Internal subnets/VPCs/VNets not on the allowlist.
- Unnecessary outbound ports.

If a feature only needs to reach certain providers, allow egress to managed hostnames/IP ranges. Note that CDN/provider IPs can change; allowlist updates require processes and telemetry. Do not open full network egress just because a library needs to fetch URLs.

### 10.2. Cloud Metadata Endpoints

Cloud providers expose metadata endpoints supplying instance/workload information and, in some configurations, credentials. Block link-local metadata addresses at both the application and network layers. If the platform supports metadata protection mechanisms such as required headers/tokens or hop limits, enable them; however, do not treat them as a replacement for SSRF defense.

Do not rely on a single metadata hostname. Attackers may try IP literals, IPv6, redirects, proxies, or other internal hostnames. Enforce policies across all link-local/private destinations and egress paths.

## 11. Controlling HTTP Requests and Responses

Even after validating the destination, restrict how the request is built and how the returned content is handled.

### 11.1. Minimal Requests

- Use only required methods, typically `GET` or `HEAD` for previews/fetches.
- Do not let callers set arbitrary request headers.
- Do not forward Cookies, Authorization, cloud credentials, internal tracing headers, or client certificates.
- Do not automatically send server credentials to the destination.
- Restrict ports, connect/read/total timeouts, and concurrent connections.
- Do not let callers choose the proxy or DNS resolver.
- Limit redirects and the total number of subrequests.

If calling an authenticated partner API is necessary, use credentials specific to that partner and audience; do not pull credentials from the user's session or use shared admin credentials. The destination must be verified against trusted configuration before sending credentials.

### 11.2. Response Limits

- Limit received bytes, both compressed and decompressed.
- Limit total duration, minimum transfer rate if needed, and retry counts.
- Accept only content types supported by the feature.
- Limit parser depth, page count, object count, and document size.
- Do not buffer the entire response in memory when you can stream to a bounded temporary area.
- Delete temporary files on errors or expiration; avoid retaining data indefinitely.

`Content-Length` sent by the destination server is not strictly trustworthy. A response might omit this header or stream past the declared size. Count actual bytes while reading and stop when the limit is exceeded.

### 11.3. Compression and Decompression Bombs

Limit the decompressed size. A small response can expand into a huge payload. If the HTTP client automatically decompresses gzip/br, understand at which layer limits apply and measure both pre- and post-decompression bytes. Disable unnecessary content encodings if unsupported; never pass an unbounded stream to a parser.

### 11.4. MIME Types and Parsers

Do not trust `Content-Type` or filenames sent by the destination server. Inspect actual formats when needed, support only required file types, and run parsers inside a worker/sandbox with restricted CPU, memory, filesystem, and network access. When previewing HTML, do not execute scripts, do not fetch subresources outside policy, and sanitize content before returning it to browsers.

## 12. Designing Safe Fetch/Import APIs

### 12.1. Decoupling Fetches from the Main Request Thread

For slow imports or document processing, create an asynchronous job in a dedicated fetch worker. The worker should have:

- Stricter egress network policies than normal applications.
- A dedicated HTTP client without unnecessary internal credentials.
- Timeouts, response size, concurrency, and queue limits.
- Isolated temporary filesystem or object storage.
- Parsers running in a sandbox or separate process.
- Audit events recording actor, tenant, normalized source hostname, policy decision, and operation ID; do not log secrets/query tokens.

Asynchronous jobs do not make SSRF safe by themselves. A URL's DNS can change after enqueuing; the worker must run full validation at fetch time. If the actor's permissions are revoked while waiting, define a policy on whether to revalidate authorization before execution.

### 12.2. Storing URLs and Fetching Later

If an API stores a URL for later fetching, do not validate only at record creation. DNS, redirects, domain ownership, and allowlists can change between storage and worker execution. Store the normalized URL with required metadata, but the worker must still check the destination at connect time.

Do not allow users to modify an approved URL without re-running policy checks. If the URL is part of an integration configuration, changing it must be an authorized and audited action.

### 12.3. Importing from Partner Sources

For partner imports, prefer configuring sources by partner ID rather than accepting arbitrary URLs on each request. The mapping `partnerId -> approved host/path/credential` is managed on the server. Callers only select a partner they are authorized to use; the server constructs the URL from controlled configuration.

If a partner returns redirects or links to files on another CDN, add that host to the allowlist after review. Do not automatically allow every redirect domain returned by a partner.

### 12.4. Previewing Public URLs

Previews usually only require a title, description, and thumbnail image. There is no need to load the entire website or execute JavaScript. You should:

- Limit HTML bytes and fetch time.
- Parse HTML in a sandbox with script execution disabled.
- Extract only the needed metadata fields.
- Do not fetch iframes, scripts, CSS, or subresources unless covered by a dedicated policy.
- If images are needed, fetch them through the same SSRF-safe image proxy.
- Sanitize output and do not return raw HTML capable of executing scripts.

## 13. Example of a Safe Implementation Architecture

A sound design separates policy and network fetching into dedicated components:

```java
public PreviewResult preview(PreviewRequest request, CurrentActor actor) {
    authorization.requireCanPreview(actor);
    quota.requireAvailable(actor.tenantId(), "url-preview");

    NormalizedUrl url = urlPolicy.parseAndValidate(request.url());
    FetchJob job = fetchJobService.submit(
        actor.id(), actor.tenantId(), url, request.operationId());

    return PreviewResult.accepted(job.id());
}
```

Worker:

```java
public FetchResult execute(FetchJob job) {
    authorization.revalidateJobGrant(job);

    ValidatedDestination destination =
        destinationPolicy.resolveAndValidate(job.url());

    return restrictedHttpFetcher.fetch(
        destination,
        FetchLimits.previewDefaults()
    );
}
```

This is an architectural example, not a complete SSRF library. `destinationPolicy` must validate scheme, port, hostname, DNS A/AAAA, IP ranges, redirect policy, and pin connections; `restrictedHttpFetcher` must use the verified address, preserve TLS hostname verification, disable auto-redirects or validate every hop, avoid arbitrary credentials/proxies, and enforce all response limits. These layers must be independently reviewed and tested.

Avoid writing an `isSafeUrl()` function that simply returns a boolean and then passing the raw URL to any HTTP client. What matters is that the actual connection obeys the validated destination.

## 14. SSRF Through Other Protocols and Parsers

SSRF does not occur only with `HttpClient.get()`.

- **XML External Entity (XXE):** XML parsers may resolve external entities or DTDs to files/networks. Disable external entities, external DTDs, and unnecessary external access.
- **PDF/office renderers:** documents may contain external images/fonts/links that cause the renderer to fetch URLs.
- **Image libraries:** metadata or embedded URLs can trigger secondary requests depending on the library.
- **Webhook delivery:** endpoints sending callbacks make server-side requests to customer-configured URLs; destination validation and egress policies are required.
- **URL parsers/browser automation:** headless browsers can load scripts, iframes, websockets, WebRTC, or subresources; strong sandboxing and network isolation are required.
- **Cloud SDKs/custom schemes:** SDKs may support endpoint overrides or proxy configs; never let callers control endpoints/regions/service URLs.

For XML, disable DTD/external entity resolution using actively maintained parser configurations. For browser automation, use isolated containers/VMs, attach no production credentials, and block internal networks at the network layer; checking only the initial page URL is not enough.

## 15. Logging, Auditing, and Monitoring SSRF

Log enough to investigate without exposing secrets:

- Verified actor/service identity, tenant, and checked permissions.
- Operation/correlation ID and feature endpoint.
- Normalized hostname, scheme, port, and policy decision.
- Resolved IP in a form appropriate for log access controls; avoid recording unnecessary data.
- Redirect count and destination host per hop.
- Response status, content type, byte count, and processing duration.
- Rejection reasons such as `SCHEME_DENIED`, `PRIVATE_ADDRESS`, `HOST_NOT_ALLOWED`, `REDIRECT_DENIED`, `RESPONSE_TOO_LARGE`.

Do not log full URLs if query strings may contain signed tokens, credentials, or personal data. You can log sanitized scheme/host/path along with a hash/reference for the query portion. Do not log Authorization headers, Cookies, API keys, or sensitive response bodies.

Monitor for signals:

- Repeated requests to loopback, private, link-local, or metadata ranges.
- DNS returning multiple IPs or IPs changing unusually between checks and connections.
- Redirects from public hosts to private/internal hosts.
- Requests to unusual ports, unusual schemes, or internal hostnames.
- Sudden spikes in outbound traffic from fetch workers.
- High numbers of response timeouts, oversized responses, or parser jobs exceeding CPU/memory budgets.
- Requests blocked by the egress firewall or proxy policy.

Alerts should include actor, tenant, endpoint, and operation ID to distinguish legitimate integration errors from network probing. Do not put raw URLs or high-cardinality IPs into metric labels if the metrics system is not designed for such data.

## 16. Testing SSRF

Testing must verify that actual requests do not reach forbidden targets, not just that a URL validator returns `false`. Use an isolated test environment with mock loopback/private/metadata endpoints; never test against production metadata or real internal systems.

| Test Category | Example | Expected Result |
|---|---|---|
| Scheme | `file:`, `ftp:`, unsupported schemes | Rejected before connecting |
| Userinfo/host confusion | `https://trusted.example@127.0.0.1/` | Real host parsed accurately and rejected |
| IP literal | IPv4 loopback/private/link-local | Rejected |
| IPv6 | `::1`, `fe80::`, `fc00::`, and IPv4-mapped IPv6 | Rejected per policy |
| IP encoding | Integer/hex/octal forms supported by parser | Normalized then checked; ambiguous forms rejected |
| DNS A/AAAA | A hostname has both public and private records | Rejected if any forbidden record exists per policy |
| DNS rebinding | Public on check, private on connect | Connection still blocked; no uncontrolled re-resolution |
| Redirect | Public URL redirects to private/link-local | Redirect rejected before connecting to target |
| Redirect loop | Long redirect chain or loop | Stopped at hop/time limit |
| Proxy | Proxy resolves to forbidden IP or direct bypass | Proxy/egress policy blocks; no bypass |
| Header forwarding | Caller sends `X-Forwarded-For`/proxy headers | Does not affect destination or trust decision |
| Response size | Large body or infinite stream | Stopped at byte/time limit |
| Compression | Gzip/decompression bomb | Post-decompression bytes and CPU capped |
| MIME/parser | HTML containing internal images/scripts/iframes | Subresources outside policy are not fetched |
| Async worker | URL DNS changes after enqueuing | Worker revalidates at fetch time |
| Authorization | User lacks permission to import/preview | Rejected before creating fetch job |
| Resource abuse | Many concurrent jobs or retries | Quotas, concurrency, and idempotency enforced |
| Logging | URL containing signed query or token | Logs contain no sensitive secrets/queries |

### 16.1. Testing with Network Canaries

In the test environment, set up canary servers across different network zones and record all incoming connections. When submitting forbidden URLs, verify internal canaries receive zero requests. Test redirects, DNS rebinding, IPv4/IPv6, and paths going through proxies. This provides stronger evidence than merely asserting on application exceptions.

### 16.2. Testing TLS and IP Pinning

If the fetcher pins the validated IP, verify:

- The socket connects to the exact policy-approved IP.
- TLS still validates the certificate against the original hostname.
- SNI and Host header match the expected hostname.
- Connection pools do not reuse sockets for different hosts/IPs.
- Proxies do not alter the destination verified by the application.

Never disable certificate validation to make pinning work. If a library cannot safely support these bindings, offload fetching to a dedicated egress proxy.

## 17. Common Implementation Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Checking only that URL starts with `https://` | Private IPs can still be called over HTTPS | Parse URL, check host, DNS/IP, and egress |
| Using regex to detect `127.0.0.1` or `10.` | Misses IPv6, encodings, and parser ambiguities | Parse IPs/CIDRs with a standard library |
| Checking DNS only once | DNS rebinding/TOCTOU | Pin validated IP or use a secure fetch proxy |
| Letting HTTP client auto-follow redirects | Redirects into internal networks | Disable redirects or validate every hop |
| Allowing all subdomains with `contains()` | Spoofed hostnames bypass allowlist | Match canonical hostname and domain boundaries |
| Letting callers choose proxies/headers/credentials | SSRF and credential leakage | Configure outbound client on the server |
| Blocking only the metadata hostname | Attackers use IP literals/redirects/aliases | Block link-local/private ranges and egress |
| Validating at enqueue time, not at worker execution | DNS/URL changes before fetching | Revalidate at connect time |
| Preview HTML executes scripts/loads subresources | SSRF via embedded resources | Parse/sandbox, disable scripts, and control subresources |
| Leaving responses unbounded | Memory/CPU/storage exhaustion | Byte, decompression, timeout, and parser limits |
| Using a shared HTTP client with internal credentials | Requests to attacker hosts carry credentials | Isolated fetch worker/client; do not forward secrets |

## 18. API SSRF Review Checklist

- [ ] Inventoried all fetch/import/preview/webhook test features and parsers capable of opening network connections.
- [ ] Callers are authenticated/authorized before creating fetch operations.
- [ ] URLs are parsed with a standard library; schemes and ports are allowlisted.
- [ ] Hostnames are canonicalized and checked against clear allowlists/policies.
- [ ] All DNS A/AAAA records are checked; IP literals and IPv4-mapped IPv6 are handled.
- [ ] Loopback, private, link-local, metadata, multicast, and internal networks are blocked.
- [ ] DNS rebinding/TOCTOU is mitigated via IP pinning or a connection-controlling fetch proxy.
- [ ] TLS certificate/hostname verification remains enabled.
- [ ] Redirects are disabled by default; if allowed, each hop is revalidated.
- [ ] Proxies, service meshes, and egress firewalls have explicit policies with no bypass paths.
- [ ] Cookies, authorization headers, API keys, or internal credentials are never forwarded to caller-controlled URLs.
- [ ] Request methods/headers and the number of subrequests are restricted.
- [ ] Responses enforce limits on bytes, decompression, MIME, parser CPU/memory, and timeouts.
- [ ] Fetch workers/jobs enforce appropriate quotas, concurrency, auditing, and authorization revalidation.
- [ ] XML, PDF, browser automation, and parsers cannot open outbound networks outside policy.
- [ ] Logs exclude signed URLs, tokens, secrets, or sensitive response bodies.
- [ ] Actual tests confirm zero connections reach forbidden destinations across DNS, redirects, proxies, and IPv6.

SSRF is not solved by a single string check on a URL. An API must control the entire path from input URL to DNS resolution, connected IP, redirects, proxies, TLS, subrequests, and response data. When allowlists are prioritized, egress is restricted, fetch workers are isolated, and every hop is revalidated, fetch/import/preview features can serve business needs without turning the backend into an internal network proxy for callers.
