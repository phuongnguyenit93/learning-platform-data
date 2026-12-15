# SSRF: Server-Side Request Forgery and server-side network access risks

**Server-Side Request Forgery (SSRF)** is a vulnerability that allows a user or untrusted data to cause a server to send a request to an attacker-influenced destination. Instead of connecting directly from the attacker's machine, the request originates from a server, worker, renderer, webhook processor, or other backend component with network access. Because servers typically reside in trusted network zones and hold their own credentials, SSRF can turn an apparently benign feature into a bridge to internal resources, control planes, or metadata services.

SSRF commonly appears in features that fetch images from URLs, generate PDFs from web pages, import data, preview links, send webhooks, fetch avatars, check URLs, proxy requests, crawl pages, integrate third parties, and process files. The flaw occurs when the backend accepts a URL or hostname from a client and invokes an HTTP client without controlling the destination, protocol, DNS, redirects, and network egress.

In attack surface management, SSRF must be treated as a risk at the boundary between untrusted input data and a workload's network connectivity. Impact depends on where the request executes, the service identity's permissions, reachable resources, supported protocols, and the ability to read or observe responses. Effective defenses combine destination allowlisting, URL/IP checks after DNS resolution, DNS rebinding protection, redirect controls, egress restrictions, metadata service hardening, reduced workload privileges, and outbound request monitoring.

## How does SSRF work?

An application receives a URL from a user to fetch content. The backend uses an HTTP client to retrieve that URL. If the application fails to verify the destination, an attacker can direct the request to a system the user cannot reach directly, yet the server can.

~~~mermaid
flowchart LR
    U[Untrusted user input] --> API[Application endpoint]
    API --> FETCH[Server-side URL fetcher]
    FETCH --> DNS[DNS resolution]
    DNS --> DEST{Resolved destination}
    DEST -->|Allowed public service| WEB[Approved external service]
    DEST -->|Internal or link-local| INTERNAL[Internal service / metadata]
    DEST -->|Unexpected protocol or port| OTHER[Unexpected network target]
    FETCH --> RESP[Response handling]
    INTERNAL --> RESP
    OTHER --> RESP
    RESP --> APP[Application processing]
    APP --> OUT[Response or stored result]
~~~

The risk lies in the server making requests using its own network position and identity. A URL-fetching endpoint may run in a container, worker, or cloud function with routes to databases, service discovery, metadata endpoints, or control planes. Therefore, whether a URL is reachable from a user's browser does not reflect what the server can reach.

### Typically required conditions

- The application accepts a URL, hostname, IP, redirect target, or data influencing the request destination.
- The backend initiates a connection on the user's behalf.
- The destination is not adequately restricted.
- The workload has routes or permissions to sensitive resources.
- Responses or side effects can be observed directly or indirectly by the attacker.

Not every URL-fetching feature is vulnerable to SSRF. If the target is fixed in configuration, requests only reach a controlled endpoint, and network egress is restricted, the risk drops substantially.

## Forms of SSRF

### SSRF with readable responses

The backend fetches a resource and returns its contents or part of the response to the caller. Attackers may observe response bodies, status codes, headers, sizes, or processing times. Impacts can include reading internal content or extracting data from services reachable by the server.

### Blind SSRF

The backend sends a request without returning the response body to the caller. Attackers may only observe indirect signals such as processing time, job status, viewable logs, or callbacks to an endpoint they control. Blind SSRF still creates risk because requests can trigger actions, alter state, or cause unintended network access.

### Stored or second-order SSRF

The URL is not fetched immediately on input. The application stores the URL in a database, message, or configuration; another worker consumes it later. For instance, a profile stores an avatar URL and an image worker fetches it on a schedule. Input and outbound request points sit in different components, making tracing harder.

### SSRF via redirects

The application validates the initial URL, yet the HTTP client automatically follows redirects to another target. Without re-verifying every redirect, a public URL can steer the request to a private, loopback, or link-local address.

### SSRF via parser discrepancies or DNS

Different URL parsers can interpret hostnames, user information, ports, encodings, or IP addresses differently. DNS can return multiple addresses or change answers over time. If the validator checks one address while the HTTP client connects to another, attackers can bypass controls.

### SSRF via non-HTTP protocols

Some libraries or wrappers support multiple schemes or protocol handlers. If an application permits arbitrary schemes, the backend may perform unintended actions such as reading local files or opening connections over other protocols. URL-fetching features should explicitly restrict schemes to what is needed and avoid inheriting unused handlers.

## Why does SSRF belong to the attack surface?

SSRF can expand an attacker's reach from a public application into networks and resources accessible to the server.

Potentially affected targets include:

- Internal APIs and service discovery.
- Cloud, container platform, or orchestration control planes.
- Metadata services providing workload identity details or credentials.
- Databases, caches, message brokers, and admin interfaces.
- Monitoring, backup, registry, or management endpoints.
- Internal services lacking authentication because they assume only trusted networks can reach them.
- External services that produce side effects upon receiving requests.

### Typical attack path

~~~mermaid
flowchart TD
    A[Attacker controls URL input] --> B[Public application accepts request]
    B --> C[Backend fetcher sends outbound request]
    C --> D[Destination is not adequately restricted]
    D --> E[Internal service or metadata endpoint]
    E --> F[Information or credential exposure]
    F --> G[Additional access using workload identity]
    G --> H[Data access or control-plane action]
    D --> I[Outbound egress policy]
    I --> J[Connection denied and logged]
~~~

This diagram illustrates a possible chain; it does not mean every SSRF leads to credential theft or full cloud account compromise. Verify destinations, responses, identities, and actual permissions before concluding impact.

## Input sources that commonly cause SSRF

Finding SSRF requires more than searching for a parameter named `url`. Any data influencing destinations or request options may be involved:

- URLs, hostnames, IP addresses, or ports.
- Image, avatar, document, video, or font URLs.
- Webhook endpoints and callback URLs.
- Link previews, unfurlers, crawlers, or page screenshots.
- Imports from remote files, feeds, XML, JSON, or CSV.
- PDF renderers, HTML-to-image converters, or document converters.
- Proxy endpoints, fetch APIs, or URL validators.
- OAuth discovery, metadata URLs, or JWKS endpoints if arbitrarily configurable.
- Integration endpoints entered by tenants/admins.
- Messages/jobs storing URLs processed later by workers.
- Redirect locations or URLs obtained from another system's response.

Inspect multi-layer paths closely: the frontend submits a URL, the API saves it, a queue forwards a message, a worker fetches the content, and storage writes a file. Validation at the API alone is insufficient if workers accept messages from other sources or process older data.

## Safe URL evaluation

Do not validate URL strings with regex alone. URLs must be parsed using a standard library, canonicalized under one consistent rule, and checked against the exact address the HTTP client will connect to.

### 1. Restrict schemes

Allow only schemes actually required, typically HTTPS and occasionally HTTP for explicitly justified use cases. Reject other schemes such as `file`, `ftp`, `gopher`, or custom protocols if unneeded. Do not let HTTP clients automatically choose handlers for unapproved schemes.

### 2. Verify hostname and port

- Prefer exact hostname allowlists or managed domain suffixes.
- Compare hostnames after parsing and canonicalizing under a single rule.
- Disallow userinfo in the authority section unless needed.
- Allow only approved ports.
- Reject empty hostnames, malformed formats, or control characters.
- Do not rely on substring matching such as checking whether a URL contains a trusted domain string.
- Do not trust caller-supplied `Host` headers.

If a use case requires accessing multiple external domains, manage the allowlist via configuration with owners, reviews, and versioning. Never allow clients to expand the allowlist.

### 3. Resolve DNS and check IPs

Hostnames can resolve to IPv4, IPv6, multiple addresses, or CNAME chains. Check all addresses that may be used:

- Loopback and unspecified addresses.
- Private IPv4 ranges.
- Link-local IPv4 and IPv6.
- IPv6 unique-local addresses.
- Multicast, reserved, and other inappropriate ranges.
- IPv4-mapped IPv6 and special address representations.
- Environment-specific metadata or management addresses.

If a hostname resolves to both public and private addresses, the safe policy is usually to reject the entire request rather than picking a convenient address. Evaluate final results after CNAME resolution and check both `A` and `AAAA` records.

### 4. Prevent DNS rebinding and time-of-check/time-of-use

A common flaw occurs when a validator resolves a hostname, checks that the IP is public, and then the HTTP client resolves the hostname again when connecting. DNS answers can change between the two steps, causing the client to connect to a different IP.

Measures:

- Resolve DNS once during the control check.
- Check all results against address policies.
- Connect to the verified IP or pin the resolution result using mechanisms supported by the HTTP client.
- Preserve TLS SNI and hostname verification against the approved hostname.
- Verify the actual peer IP after connecting if the stack allows.
- Prevent proxies or other resolvers from silently altering the target after validation.
- Re-run all checks on retries or re-resolution.

Never disable certificate validation just to connect directly to a pinned IP. TLS must still verify the certificate against the expected hostname.

### 5. Control redirects

Disable automatic redirects if unneeded. If the use case requires redirects:

1. Read `Location` from the response.
2. Parse the new URL with the same parser.
3. Verify scheme, hostname, and port.
4. Resolve DNS and check every IP.
5. Apply egress policy and enforce a hop limit.
6. Do not forward credentials or sensitive headers to different origins.
7. Stop if a redirect violates policy or forms a loop.

Do not assume a redirect to a public URL is safe without inspecting the final destination. Redirects can alter scheme, host, port, and network zone.

## Safe URL fetcher design pattern

The fetcher should be a shared, reviewed, and tested component rather than having each feature call an HTTP client independently. All URL-fetching features must enforce the same policy.

~~~text
function fetchApprovedResource(inputUrl, flowContext):
    parsed = strictParse(inputUrl)
    require(parsed.scheme in allowedSchemes)
    require(parsed.hostname is present)
    require(parsed.port in allowedPorts)
    require(parsed.userInfo is absent)
    require(hostMatchesApprovedPolicy(parsed.hostname, flowContext))

    addresses = resolveAllAAndAAAA(parsed.hostname)
    require(addresses is not empty)
    require(all(address is allowedPublicAddress(address) for address in addresses))

    connectionTarget = pinVerifiedAddress(addresses, policy)
    response = httpClient.request(
        url = parsed,
        connectTo = connectionTarget,
        followRedirects = false,
        timeout = boundedTimeout,
        maxResponseBytes = boundedSize,
        tlsHostnameVerification = parsed.hostname
    )

    require(peerAddress(response) matches connectionTarget)
    require(response.status is allowedStatus)
    return validateAndStoreResponse(response, flowContext)
~~~

This pseudocode describes required properties rather than a copy-paste implementation. How IP pinning, SNI preservation, peer verification, and proxy handling work depends on the HTTP client and runtime. Use libraries with explicit support and verify actual behavior.

### Additional controls inside the fetcher

- Separate timeouts for DNS, connect, TLS, headers, and body.
- Limits on response bytes, decompression ratios, and processing duration.
- Limits on redirect counts, retries, and concurrent fetches.
- Reject responses whose content type or file type falls outside the allowlist.
- Never forward cookies, bearer tokens, or client authorization headers.
- Do not automatically inherit proxy environment settings without policy review.
- Never let callers pick arbitrary HTTP methods when only `GET` is needed.
- Never let callers alter `Host`, `Authorization`, or proxy headers.
- Log logical destination names, resolved IPs, policy decisions, and outcomes.
- Safely handle error responses, compression bombs, and malicious parser inputs.

## Network egress as a critical defense layer

Application validation can have bugs or bypasses. Network egress controls establish an independent boundary restricting where workloads can connect.

Measures:

- Deny outbound traffic by default and open only required destinations.
- Use centralized policy-enforcing egress proxies or gateways.
- Block access from ordinary workloads to metadata, control planes, and management networks unless needed.
- Isolate network zones for URL-fetching workers from services holding sensitive data permissions.
- Use managed DNS resolvers with logging.
- Restrict destinations by FQDN/IP/port as supported by the platform.
- Monitor flow logs, DNS queries, proxy decisions, and TLS peers.
- Avoid sharing one broad egress allowlist across all workloads.

Egress policies must account for CNAMEs, CDNs, changing IPs, and availability needs. IP-only allowlists can break when vendors change infrastructure; domain-only allowlists can be insufficient if resolvers or proxies are uncontrolled. Combine application policies, DNS controls, and network enforcement.

## Protecting cloud metadata and workload identity

Cloud metadata services can expose instance details or workload credentials. If SSRF reaches a metadata endpoint, impact depends on provider, metadata service configuration, token type, and privileges bound to the workload.

Controls:

- Disable metadata access if the workload does not need it.
- Enforce metadata versions with session/token protection where supported by the platform.
- Deny metadata requests from workloads lacking need.
- Use network policies, host firewalls, or proxies to restrict link-local access.
- Scope instance/workload IAM permissions strictly to required resources and actions.
- Prefer short-lived, narrowly scoped, revocable workload identities.
- Avoid attaching broad administrative rights to instance profiles or shared service accounts.
- Monitor anomalous metadata access and API calls following credential issuance.
- Isolate workloads processing untrusted URLs from workloads with data or control-plane access.

Metadata token protection is not a standalone solution. If an attacker controls requests from a process authorized to fetch tokens, or if an application forwards required headers, the path still warrants investigation. Defense in depth combines SSRF-safe fetchers, egress isolation, metadata hardening, and least privilege.

## Blind SSRF and out-of-band evidence

Blind SSRF does not return direct responses, so verification requires other telemetry sources. Do not rely solely on response times because latency fluctuates due to DNS, retries, queues, or system load.

Evidence can include:

- Egress proxy logs and network flows.
- DNS resolver logs.
- Service mesh outbound telemetry.
- Job statuses, retry events, and worker traces.
- Test destination endpoints controlled by the testing team.
- Cloud audit events or metadata access events.

During testing, use organization-owned endpoints or sandbox environments. Attach distinct correlation IDs to test requests and observe only needed metadata. Never trigger callbacks to unapproved third-party systems or attempt to access production metadata.

## SSRF via files, documents, and parsers

Some features lack direct URL parameters yet still trigger outbound requests:

- HTML renderers loading external image, CSS, font, or script references.
- PDF generators fetching URLs embedded inside HTML.
- XML parsers resolving external entities or schemas.
- Image processors reading remote resources.
- Office/document converters processing external links.
- Markdown renderers loading remote images.
- Archive or package processors fetching external references.

Controls:

- Disable external resource loading by default.
- Disable XML external entities and remote schema resolution unless required.
- Run renderers/converters in dedicated sandboxes.
- Block network egress from parsers/workers.
- Cap file sizes, recursion, decompression, and execution time.
- Never execute untrusted plugins or scripts inside processes with network access.
- Inspect URLs hidden inside metadata, CSS, document relationships, and embedded content.

## Handling responses and side effects

SSRF is not only about reading data. Requests to internal services can trigger actions if those endpoints trust network location or accept unintended HTTP methods.

Measures:

- Use only required methods, typically `GET` for content fetching.
- Never let callers pick methods or sensitive headers.
- Never forward cookies, authorization headers, or client certificates.
- Disallow arbitrary request bodies when unneeded.
- Restrict response sizes, content types, and parsers.
- Never display raw internal responses to users.
- Never store responses in public or cross-tenant locations.
- Handle status codes and error messages without exposing internal topology.
- Apply idempotency and side-effect protections on retryable workflows.

An internal endpoint restricted to `GET` can still return sensitive data. Therefore, the primary defense remains preventing unneeded workloads from reaching that endpoint and reducing service identity privileges.

## Logging, detection, and response

Fetchers should log enough to investigate destinations without capturing payloads or secrets.

Useful metadata:

- Actor/service identity initiating the fetch.
- Flow ID, request ID, job ID, and correlation ID.
- Canonicalized URL or logical destination reference.
- Hostname, resolved IP, and port after appropriate redaction.
- Scheme, redirect count, and policy version.
- DNS results, TLS peer identity, and connection outcome.
- Egress decision, HTTP status, response bytes, and duration.
- Retry attempts, timeouts, validation failures, and worker version.

Never log credentials inside URLs, sensitive query parameters, authorization headers, cookies, or bodies. For URLs with tokens in queries, redact before logging.

### Notable signals

- Workloads unexpectedly contacting loopback, private, link-local, or management ranges.
- New DNS queries from workers that normally contact only a fixed set of domains.
- Redirects pointing to hostnames or IPs outside allowlists.
- A service opening connections across unusual ports or schemes.
- Metadata service requests from workloads that do not need metadata.
- Large responses or repeated timeouts from internal destinations.
- Egress spikes immediately after an endpoint receives a new URL.
- Workers continuously retrying invalid destinations.
- A service identity calling sensitive APIs right after anomalous fetch activity.

### Incident handling

1. Identify affected endpoints, actors, workloads, timeframe, and flows.
2. Preserve application logs, DNS, proxy, network, and cloud audit evidence.
3. Determine destinations, resolved IPs, redirect chains, and peer identities.
4. Inspect metadata access, token issuance, and subsequent API calls.
5. Determine which data/credentials could have been read or actions triggered.
6. Block destinations or pause the fetcher per incident procedures.
7. Revoke credentials or reduce workload privileges if compromise is suspected.
8. Identify copies, job retries, and side effects that occurred.
9. Patch validation, egress boundaries, and workload isolation.
10. Re-test against sandbox destinations and save post-remediation evidence.

Do not delete logs or blindly rotate all secrets before scoping the incident; preserve evidence and coordinate with the incident owner to revoke the exact affected credentials.

## Designing an SSRF inventory

Every feature capable of making outbound requests from untrusted data must be documented.

| Field | Content |
|---|---|
| Fetcher ID | Feature/client identifier |
| Owner | Responsible team |
| Entry point | API, upload, webhook, queue, renderer, or job |
| Input source | URL, hostname, file reference, or redirect |
| Caller types | User, tenant admin, partner, or service |
| Allowed schemes | Permitted schemes |
| Allowed hosts | Exact host/domain allowlist and owner |
| Allowed ports | Approved ports |
| DNS policy | Resolver, A/AAAA/CNAME validation, and pinning |
| Redirect policy | Disabled or hop limit and revalidation |
| Network zone | Workload placement and egress path |
| Identity | Service account, role, and credential scope |
| Metadata protection | Metadata access policy and workload isolation |
| Response handling | Size, type, timeout, parser, and storage |
| Logging | Correlation, destination, policy decision, and redaction |
| Tests | Parser, DNS rebinding, redirect, IPv4/IPv6, and egress tests |
| Owner/review | Last verified, change triggers, and exceptions |

Do not store URLs containing literal tokens or secrets in the inventory. Use logical destination references and manage allowlists with versions, owners, approvals, and expirations.

## Process for discovering and assessing SSRF

### 1. Locate everywhere the backend initiates requests

List URL fetchers, webhooks, previews, crawlers, PDF/image renderers, imports, XML parsers, remote schemas, workers, and integrations. Also look for requests triggered from stored data or asynchronous processing.

### 2. Trace untrusted data sources

Identify which fields, files, messages, redirects, or configs can influence destination, scheme, port, method, headers, and body. Specify whether data can be modified by users, tenant admins, partners, or upstream services.

### 3. Verify URL parsers and destination policies

Inspect scheme, hostname, userinfo, port, canonicalization, IP literals, IPv4/IPv6, CNAME, A/AAAA, private/link-local, and metadata ranges. Verify that the validator's parser matches the client's parsing and connection behavior.

### 4. Inspect DNS, redirects, and proxies

Check resolvers, DNS pinning, peer IP verification, automatic redirects, proxy environment variables, and retries. Verify whether every redirect is revalidated and whether proxies can alter destinations.

### 5. Assess network and identity impact

Verify workload routes, egress rules, metadata access, service identities, IAM permissions, internal service reachability, and target endpoint permissions. Do not infer impact solely from the server's ability to open a TCP connection.

### 6. Assess responses and side effects

Inspect response visibility, parsers, file storage, request methods, header forwarding, bodies, timeouts, response sizes, and retries. Determine whether requests can trigger state changes at destinations.

### 7. Scoped testing

Use organization-controlled sandbox DNS/HTTP endpoints. Test disallowed schemes, unapproved hostnames, private/link-local addresses, IPv6, multiple DNS answers, DNS rebinding simulations, redirects, proxies, timeouts, large responses, and worker retries. Never access production metadata or out-of-scope services.

### 8. Document, remediate, and verify

Record fetcher, source, destination policy, DNS, redirects, egress, identity, evidence, and owner. Fix validation, network boundaries, and privileges; re-verify via tests and runtime telemetry. Review when adding hosts, partners, parsers, workers, or cloud identities.

## Example: URL preview feature

An application lets users paste a URL to generate a preview. The backend fetches HTML to extract the title and thumbnail image. Initially, the HTTP client automatically follows redirects and runs in a subnet with routes to multiple internal services.

Risks:

- URL is user-controlled.
- Automatic redirects can alter the destination.
- DNS can change between check time and connection time.
- The worker has routes to internal services.
- The HTTP client may honor unexpected proxy environment variables.
- The HTML parser may fetch additional images, CSS, or resources.

Remediation design:

1. Allow only HTTPS and destinations on an allowlist suited to the feature.
2. Parse URLs with a standard library, canonicalize hostnames, and reject userinfo.
3. Resolve A/AAAA/CNAME, inspect all IPs, and pin verified addresses.
4. Disable redirects or revalidate every hop under the same policy.
5. Isolate preview workers from subnets and identities holding data access.
6. Block egress to private, link-local, metadata, and management ranges.
7. Disable external resource loading in the HTML parser.
8. Cap timeouts, response sizes, content types, and concurrency.
9. Do not forward user cookies/tokens or headers.
10. Log logical destination, peer IP, policy decision, and correlation ID.

Test with sandbox domains and simulated redirect chains. Confirm DNS rebinding cannot force connections to unvalidated IPs while keeping TLS hostname verification enabled.

## SSRF risk prioritization

| Level | Indicators | Action |
|---|---|---|
| Critical | Evidence fetcher accesses metadata/internal admin or credentials leaked and usable | Isolate fetcher, block egress, investigate identities, and revoke related credentials |
| High | User-controlled URL, uncontrolled redirects/DNS, workload has broad permissions or routes | Restrict destinations, fix resolver/redirect policies, isolate workload, and reduce privileges |
| Medium | Allowlist exists, yet parsers, IPv6, proxies, or async workers remain unverified | Add tests, peer verification, and inventory updates |
| Low | Fixed destinations, narrow egress, safe parsers, and tested controls | Maintain reviews and monitor changes |

Priority also depends on data accessible to the workload, response observability, service identity permissions, and destination side effects. Blind SSRF can still be critical if it triggers side effects or hits sensitive endpoints.

## Post-remediation testing and verification

Testing must validate both application validation and network boundaries:

- Disallowed schemes are rejected.
- Disallowed hostnames are rejected.
- Userinfo and ambiguous URL formats are rejected.
- IPv4, IPv6, IPv4-mapped IPv6, and IP literals are handled consistently.
- DNS responses containing multiple addresses with one disallowed address are blocked.
- CNAME chains are checked down to final addresses.
- DNS rebinding cannot change peer IP after validation.
- Redirects are disabled or every hop is revalidated.
- TLS certificates remain verified against hostnames.
- Proxy environment settings cannot steer destinations outside policy.
- Metadata, loopback, private, link-local, and management ranges are unreachable from the fetcher.
- HTTP methods, headers, and bodies are restricted to feature needs.
- Response sizes, timeouts, redirect counts, and retries are bounded.
- Parsers do not fetch external resources automatically.
- Async workers enforce the same policy and narrow identities.
- Logs record destinations/policy decisions without secrets or sensitive payloads.
- Alerts fire on anomalous outbound requests.

Execute in sandboxes or approved test scopes. Never use test URLs to touch production metadata services, internal admin endpoints, or production data.

## Maintaining SSRF controls across the lifecycle

Re-review when:

- Adding URL preview, import, webhook, or remote fetch features.
- Adding hostnames, vendors, partners, or regions to allowlists.
- Changing HTTP clients, DNS resolvers, proxies, or TLS stacks.
- Changing redirect, retry, caching, or connection pooling behavior.
- Adding IPv6 or modifying network routing.
- Changing workers, containers, serverless functions, or subnets.
- Changing workload identities, IAM roles, or metadata policies.
- Adding HTML/XML/document/image parsers.
- Changing response storage, retention, or sharing.
- Receiving anomalous egress alerts or SSRF-related incidents.

Track fetchers with owners, allowlisted destination percentages, policy deny counts, DNS/redirect validation failures, metadata access attempts, egress anomalies, and finding remediation times. Never widen allowlists merely to silence alerts; verify business purpose and ownership.

## Common misconceptions

- **"Blocking well-known metadata addresses is enough."** SSRF can target internal services, IPv6, proxies, or other endpoints.
- **"URL regexes are sufficient."** Parser differences, encodings, and DNS can create gaps between validation and connection.
- **"The hostname belongs to a trusted domain, so every IP is safe."** DNS can return private/link-local addresses or change over time.
- **"Checking DNS once before letting the HTTP client resolve again is safe."** That creates a TOCTOU gap exploitable via DNS rebinding.
- **"If the initial URL is public, redirects are safe too."** Every redirect must be revalidated.
- **"HTTPS prevents SSRF."** TLS secures transport; it does not verify whether a destination is permitted.
- **"Blind SSRF has no impact."** Requests can still cause side effects or hit internal resources.
- **"Suppressing the response body is enough."** Timing, status codes, callbacks, and side effects can still disclose data or cause impact.
- **"MFA protects metadata services."** Workload identities and network paths require dedicated controls.
- **"WAFs fix underlying SSRF."** WAFs help filter requests but do not replace URL validation and egress controls.
- **"Domain allowlists are enough even with broad workload privileges."** Reduce network reachability and service privileges too.
- **"One validator at the API suffices for workers."** Every entry point and asynchronous consumer must enforce the same policy.

## Self-check

1. What is SSRF and why can server-side requests be more dangerous than browser requests?
2. Distinguish response-reading SSRF, blind SSRF, stored SSRF, and second-order SSRF.
3. Why check all A, AAAA, and CNAME records?
4. What gap does DNS rebinding exploit between validation and connection?
5. Why must every redirect be validated?
6. How should a URL fetcher constrain scheme, host, port, method, and response?
7. How do network egress controls and workload identity complement URL validation?
8. Why can blind SSRF still cause side effects?
9. Which evidence sources help verify an SSRF attempt?
10. How can SSRF be tested safely in a sandbox?

## Conclusion

SSRF occurs when untrusted data causes a backend to send requests to destinations outside expected boundaries. Impact depends on network reachability, workload identity, responses, and destination side effects. Protection requires parsing URLs strictly, allowlisting schemes/hosts/ports, verifying all DNS answers, pinning connection addresses, validating redirects, bounding HTTP behavior, and protecting responses. Combining deny-by-default egress, workload isolation, metadata hardening, least privilege, logging, and sandbox testing prevents URL-fetching features from becoming bridges into internal networks.
