# Assessing SSRF Surface

## Practice Objectives

After this hands-on practice, learners can:

- Explain Server-Side Request Forgery (SSRF) and why server-initiated requests expand the attack surface.
- Locate URL inputs or parameters capable of controlling connection targets in applications and background services.
- Map sources, sinks, trust boundaries, network egress, and reachable resources.
- Assess risks from redirects, DNS resolution, IPv4/IPv6, parser differentials, protocols, and response handling.
- Safely verify SSRF using mock endpoints and authorized test environments.
- Propose controls across application, network, cloud metadata, identity, and monitoring layers.

## 1. Practice Scenario

An e-commerce platform lets users enter a product image URL for the backend to download, resize, and store in object storage. Another feature generates PDFs from URLs, while the support service provides link previews. The development team assumes these features fetch only public web content.

During an architecture review, the security team discovers the backend runs in a private subnet with access to databases, object storage, the secret manager, and the cloud metadata endpoint. The URL fetcher automatically follows redirects, accepts multiple schemes, and places no limits on destination addresses. The preview service is also reachable from internal workers.

The team needs to identify which features introduce SSRF surface, which resources the URL-fetching process can reach, and which controls require verification. This practice focuses on mapping and defensive assessment using mock endpoints and a test environment.

## 2. What Is SSRF?

Server-Side Request Forgery (SSRF) occurs when an application is induced to send a server-side request toward a destination influenced or chosen by the caller. The request traverses the network, identity, and privileges of the server executing it.

SSRF arises when an application accepts a URL, hostname, IP address, or routing parameter from an untrusted source and uses it to connect without adequately constraining the destination. An attacker can leverage the server's network position to reach services that external clients cannot connect to directly.

SSRF is not limited to reading URLs. A request can:

- Transmit data to an external endpoint.
- Invoke internal services or management APIs.
- Reach cloud metadata services.
- Trigger actions via webhooks or APIs carrying the workload's privileges.
- Craft requests to another service with application-controlled methods, headers, or bodies.
- Leak status, response contents, timing signals, or connection outcomes.

Impact depends on how much of the URL is caller-controlled, the server's network connectivity, the identity the server uses, the target service's privileges, and what data is returned or sent out.

## 3. SSRF Surface: Finding Sources and Sinks

To assess SSRF, identify **sources** (inputs able to influence request destinations) and **sinks** (components executing outbound connections). Then trace the data through parsers, queues, workers, proxies, and HTTP libraries.

### 3.1. Common Sources

- User-supplied image, avatar, logo, or document URLs.
- Import-from-URL features or external file ingestion.
- PDF generators, screenshotters, thumbnailers, video previews, or document renderers.
- Link unfurlers, rich previews, metadata extractors, or crawlers.
- Webhook testers, URL health checks, integration setups, or callback validators.
- Proxy, fetch, mirror, translation, or download services.
- Redirect parameters, callback URLs, image URLs, or feed URLs.
- URLs embedded in config files, manifests, message queues, or user-triggered jobs.
- Previously stored content processed later by workers (second-order SSRF).

### 3.2. Common Sinks

- HTTP clients, URL fetchers, browser automation, or headless browsers.
- Image/PDF/media processing libraries capable of fetching remote resources.
- XML parsers, document converters, or package managers able to load external entities/resources.
- Webhook dispatchers, health checkers, integration connectors, or proxy services.
- Workers, scheduled jobs, or serverless functions making outbound requests.
- Cloud or third-party SDKs whose endpoints are influenced by configuration inputs.

### 3.3. Data Flows to Diagram

Example image-fetching flow:

```mermaid
flowchart LR
    U[User] -->|imageUrl| API[Image Ingestion API]
    API --> V[URL and Policy Validation]
    V --> Q[Image Processing Queue]
    Q --> W[Image Fetch Worker]
    W --> E[DNS / Network Egress]
    E --> D[HTTP/HTTPS Target]
    W --> P[Image Processor]
    P --> S[(Object Storage)]
    W --> L[Audit Log]
```

Real-world diagrams must add DNS resolvers, proxies, firewalls, routes, workload identities, secrets, redirect handlers, response storage locations, and observability systems. If URLs pass through queues, source and sink may reside in separate services; trace correlation IDs to avoid missing links.

## 4. Which Features Need Inventorying?

| Feature | Destination-Controlling Input | Components to Inspect |
|---|---|---|
| Fetch image from URL | Image URL, hostname, port | HTTP client, image decoder, redirect handler |
| Generate PDF from URL | Page URL or embedded resources | Headless browser, renderer, CSS/image/font fetcher |
| Link preview | Article or webpage URL | Link unfurl service, metadata extractor |
| Import from URL | File, feed, or manifest URL | Downloader, archive processor, parser |
| Webhooks | Callback URL or partner endpoint | Dispatcher, retry worker, signing/authentication |
| Health checks | Target hostname/URL | Scheduler, probe service, monitoring agent |
| Proxy/fetch API | URL and selected headers/methods | Proxy handler, URL parser, network policy |
| Document conversion | External resources inside documents | XML/HTML parser, converter, font/image loader |
| Integration setup | Custom base URL or endpoint | Connector, OAuth callback, service SDK |
| Scheduled jobs | URL stored in config or database record | Job scheduler, worker, secrets, and egress policy |

Do not inspect only public endpoints. Outbound requests can originate from background tasks, event consumers, plugins, or administrative actions. Locate everywhere the server actively connects to an address influenced by users, partners, or external inputs.

## 5. Identifying Reachable Resources

SSRF becomes severe when the URL-fetching process can reach high-privilege network zones or services. List reachable destinations per environment:

- Public Internet and partner domains.
- Private subnets, internal services, databases, caches, and message brokers.
- VPNs, peering, transit gateways, service meshes, and Kubernetes service networks.
- Loopback, localhost, link-local, and host/container-bound addresses.
- Cloud metadata services and resource control-plane APIs.
- Management planes such as Kubernetes APIs, CI/CD, secret managers, and ops dashboards.
- Internal services reachable only from specific workloads or security groups.

Map paths from the worker to each zone, documenting DNS resolvers, routes, proxies, egress firewalls, security groups, NetworkPolicies, and identities used. A private IP is not necessarily reachable from every worker; conversely, an overprivileged worker can cross multiple trust boundaries.

### 5.1. Cloud Metadata and Workload Identities

Some cloud platforms expose metadata endpoints allowing workloads to fetch environment info or instance-bound credentials. If an SSRF can invoke the metadata endpoint and read responses, impact depends on metadata config, token mechanisms, IAM permissions, and issued credential scopes.

Assessment must verify:

- Does the workload actually need access to the metadata service?
- Can metadata access be disabled or restricted for workloads that do not need it?
- Are mandatory metadata token or session mechanisms enabled?
- Do issued credentials have minimal scopes, audiences, and lifetimes?
- Are hop limits, network namespaces, or container access paths restricted?
- Do audit logs record subsequent identity usage and cloud API calls?

Never test by reading real credentials from the metadata service. Use mock metadata endpoints or test environments with non-sensitive identities; verify configs using approved cloud policies and logs.

### 5.2. IPv4, IPv6, and Special-Purpose Addresses

Destination policies must evaluate both IPv4 and IPv6. Filters checking only IPv4 can miss IPv6, IPv4-mapped IPv6, or non-standard address representations. Use standard IP libraries to parse and classify addresses; avoid writing custom regexes to detect private addresses.

Evaluate address groups that should not be reachable from user-controlled URLs, depending on architecture:

- Loopback and localhost.
- Private IPv4 ranges.
- Link-local IPv4/IPv6.
- Unique local IPv6 and equivalent internal addresses.
- Multicast, unspecified, reserved, and broadcast.
- IPv4-mapped IPv6 and equivalent address notations.
- Platform-specific metadata or control-plane ranges.

Address blocklists must be maintained through libraries and updated policies. Never rely on static lists omitting IPv6 or platform-specific ranges.

## 6. SSRF Variants and Common Bypasses

### 6.1. Direct SSRF and Blind SSRF

**Direct SSRF** occurs when the application returns response contents or target details to the caller. **Blind SSRF** occurs when the application sends the request without returning the response body directly; signals may surface only via timing, logs, callbacks, or side effects.

Lack of a response body does not mean no SSRF exists. For blind SSRF, inspect outbound logs, DNS queries, callbacks to organization-controlled test endpoints, and worker processing states.

### 6.2. Redirects

A public URL may return a redirect to a different address. If the application validates only the initial URL and automatically follows redirects, subsequent requests can bypass policy.

Controls to examine:

- Disable automatic redirect following when unneeded.
- If redirects are permitted, re-validate every destination at each hop.
- Cap redirect counts and scheme/host/port changes.
- Never forward `Authorization`, `Cookie`, or sensitive headers to another host.
- Re-verify DNS and IPs for every new target.

### 6.3. DNS Rebinding and Resolution Shifts

A hostname may resolve to one IP during validation and return another IP when the client connects. If the application checks DNS once while the HTTP library re-resolves separately, policies can be bypassed.

Designs must inspect resolution results immediately before connecting and ensure the actual connection goes to the validated address. When multiple A/AAAA records exist, evaluate all against policy; reject if any address is disallowed. Preserve the proper hostname for TLS certificate validation and SNI while pinning the connection address, using mechanisms supported by the HTTP library.

### 6.4. Parser and Canonicalization Differentials

Libraries can interpret URLs differently regarding userinfo, ports, trailing dots, encoding, IPv6 literals, schemes, or delimiters. Validation layers and HTTP clients using different parsers produce inconsistent outcomes.

Mitigations:

- Use a single standard URL parser and unified policy module.
- Accept only required schemes, typically HTTP/HTTPS.
- Normalize hostnames with proper libraries and compare strictly against policy.
- Parse ports explicitly; allow only necessary ports.
- Reject userinfo, control characters, ambiguous hostnames, and unsupported formats.
- Never decode/encode repeatedly or rely on simple regexes to determine hosts.

### 6.5. Non-HTTP Schemes and Protocols

Some libraries support schemes or protocol handlers beyond HTTP/HTTPS. If a feature only needs to fetch web pages, disallow unnecessary schemes such as `file`, `FTP`, `gopher`, or custom handlers. Disable unused protocols in libraries and runtimes.

### 6.6. Second-Order SSRF

A URL may be saved in a database, message, ticket, or configuration and fetched later by a worker. The initial ingestion endpoint may not make outbound requests, making API-layer checks alone insufficient.

Track URL provenance across queues and storage. Workers must re-apply destination policy prior to connecting, even when data was written by another feature or an administrator.

## 7. Evaluating URL Validation and Allowlists

### 7.1. Prioritize Destination Allowlists

If a feature only needs to fetch from specific partner hosts, enforce an exact hostname and port allowlist. Bind allowlists to specific tenants or integrations when each customer uses dedicated endpoints.

Never use substring checks such as "URL contains `trusted.example`" because unrelated hostnames can embed that string. Avoid broad wildcards unless required by business logic. For permitted subdomains, enforce domain boundaries using parsers and explicit DNS rules.

### 7.2. Pre-Connection Validation Steps

A destination policy check should execute:

1. Parse the URL using a standard library.
2. Confirm the scheme is on the allowlist.
3. Confirm the hostname is valid with no userinfo or ambiguous parts.
4. Confirm the port is on the permitted list.
5. Check the hostname against the allowlist or domain policy.
6. Resolve all A/AAAA records and classify every IP.
7. Reject loopback, private, link-local, metadata, multicast, reserved, or policy-blocked ranges.
8. Connect to a verified address; verify actual peer address if supported by the library.
9. Enforce TLS certificate validation and hostname verification.
10. Re-validate every redirect and cap redirect counts.

These are logical steps. Implementation details depend on the HTTP client and network stack. Never decouple validation from connection establishment unless guaranteed that the checked target is the exact target connected to.

### 7.3. Control Pseudocode

```text
function fetchExternalResource(rawUrl, actor):
    parsed = strictUrlParser(rawUrl)
    require(parsed.scheme in ["https"])
    require(parsed.userInfo is empty)
    require(parsed.port in approvedPorts)
    require(hostAllowedForFeature(parsed.host, actor))

    addresses = resolveAllAAndAAAA(parsed.host)
    require(addresses is not empty)
    require(all(addresses, isAllowedPublicDestination))

    response = httpClient.request(
        url = parsed,
        connectTo = validatedAddresses(addresses),
        redirects = disabled,
        timeout = boundedTimeout,
        maxBytes = responseSizeLimit,
        forwardCredentials = false
    )

    require(response.peerAddress in addresses)
    require(response.contentType in allowedContentTypes)
    return storeValidatedContent(response.body)
```

This pseudocode illustrates principles only. `validatedAddresses`, peer verification, TLS hostname verification, and redirect handling must use APIs supported by the chosen library. If connections cannot be pinned to validated addresses, route traffic through a policy-enforcing egress proxy rather than relying solely on in-app validation.

### 7.4. Response Controls

Even when destinations are permitted, responses can pose risks. Constrain:

- Response size and decompressed size.
- Connection timeout, read timeout, and total processing time.
- Redirect counts, retries, and concurrent requests.
- Content type and actual file format.
- Pixel counts, page counts, archive depth, and secondary resources fetched by renderers.
- Retained headers and cookies; never forward credentials from the incoming request to external targets.
- Content returned to users; never expose internal responses or infrastructure headers.

## 8. Network and Cloud Controls

Application controls must be backed by network egress policies. Place URL-fetching workers in dedicated subnets or workload zones lacking direct paths to management planes, databases, or metadata when unneeded.

Measures to examine:

- Mandatory egress proxies enforcing host/port allowlists and logging.
- Firewalls/security groups permitting only required destinations.
- NetworkPolicies or service mesh egress policies for workloads.
- Blocking access to loopback, link-local, private networks, and metadata per architecture.
- Isolating URL-fetching workers from high-privilege workloads.
- Assigning least-privilege workload identities with no unnecessary secrets attached.
- Restricting metadata access and requiring platform token mechanisms.
- Separating production, staging, and sandbox environments.
- Ensuring DNS resolvers and proxies cannot be arbitrarily overridden by clients.

Do not assume blocking one metadata IP suffices. Multiple addresses, endpoints, IPv6 paths, or proxy routes may exist. Consult platform documentation and centralized policies to cover all metadata/control-plane paths.

## 9. Safe SSRF Testing

### 9.1. Preparing the Environment

Test in an authorized staging or lab environment equipped with:

- A team-controlled mock HTTP endpoint logging incoming requests.
- A mock endpoint representing forbidden zones without connecting to real internal services.
- A test DNS zone allowing controlled changes to A/AAAA records.
- Test accounts lacking production privileges.
- Application, DNS, proxy, and firewall logs.
- Time limits, request caps, and stop conditions.

Never use real cloud metadata endpoints, production databases, production Kubernetes APIs, or out-of-scope internal IPs to verify SSRF.

### 9.2. Test Matrix

| Test Case | Lab Input | Expected Outcome |
|---|---|---|
| Allowlisted host | URL to valid mock host | Request succeeds within limits |
| Non-allowlisted host | URL to mock host outside allowlist | Rejected prior to connection |
| Unsupported scheme | Scheme other than HTTP/HTTPS | Rejected during parsing |
| Disallowed port | Port outside policy | Rejected |
| Simulated private destination | Lab DNS returns forbidden-range IP inside isolated env | No connection to forbidden address |
| IPv6 | AAAA record in lab | Same policy enforced as IPv4 |
| Multiple DNS records | One allowed record, one forbidden record | Entire result rejected per policy |
| Redirect | Mock host redirects to forbidden mock target | Redirect blocked after re-validating target |
| DNS shift | Record changes between validation and connection in lab | Connection stays bound to validated IP or is rejected |
| Large response | Mock endpoint returns oversized body | Download aborted, resources freed, event logged |
| Timeout | Mock endpoint responds slowly | Times out per config without hanging worker |
| Second-order | URL stored in job and processed by worker | Worker enforces same policy before connecting |
| Headers/cookies | Request carries mock credentials | Credentials not forwarded to another host |

### 9.3. Evidence to Collect

- Request ID, actor, feature, and handling worker.
- Normalized URL with sensitive parameters redacted.
- Policy decision: allow/deny and high-level reason.
- Checked DNS answers, address classifications, and timestamps.
- Actual peer address or egress proxy logs.
- Redirect count, scheme, port, timeouts, and byte counts.
- Mock endpoint results and side-effect status.
- Never log tokens, cookies, secrets, or sensitive response bodies.

## 10. Monitoring and Detecting SSRF

Monitor outbound requests from workers and fetch-capable services. Alert when:

- A workload begins connecting to private, loopback, link-local, or metadata ranges.
- Egress hits ports or protocols outside baseline.
- New target hostnames appear or request rates spike abruptly.
- A worker generates abnormal DNS queries, redirects, or connection failures.
- URL-fetching services issue requests toward unrelated management or data planes.
- Response sizes, timeouts, retries, or concurrency spike abnormally.
- A tenant repeatedly requests fetches across numerous distinct hostnames.

Logs should include actor, tenant, feature, normalized destination hostname, classified resolved IP, policy decision, request ID, and timestamp. Minimize URL logging if query strings may contain tokens or PII.

Correlate application logs with DNS, proxy, firewall, cloud flow logs, and audit logs. Requests may be dropped at the network layer before reaching the app; HTTP errors alone may fail to reveal the root cause.

## 11. Risk Assessment and Prioritization

| Severity | Reference Conditions | Handling Direction |
|---|---|---|
| Critical | SSRF reaches metadata/management plane with evidence of credential theft or privileged action | Trigger incident response, isolate worker, revoke credentials, trace privileges/data |
| High | User-controlled URL reaches private services, databases, admin APIs, or endpoints holding sensitive data | Block egress paths, fix validation and network policy, retest all sources/sinks |
| Medium | Can call arbitrary public targets, follow redirects, or download unbounded responses | Enforce allowlists, restrict schemes/ports/redirects/size/timeouts, add monitoring |
| Low | Fetching is constrained, yet inventory, logging, or ownership is incomplete | Complete documentation, logging, ownership, and regression tests |

Assess based on actual reachability, worker privileges, target sensitivity, ability to read responses or trigger side effects, and evidence confidence. Never conclude impact solely because a URL was accepted without verifying connectivity and privileges.

## 12. Architecture Review Example

A team reviews three features:

| Feature | Current State | Findings | Remediation Direction |
|---|---|---|---|
| Fetch image | Accepts any URL, auto-follows redirects, worker shares subnet with API | Broad SSRF surface; redirects and egress unrestricted | Isolate worker, allowlist per need, validate DNS/IP/redirects, egress proxy, cap responses |
| Generate PDF | Headless browser loads CSS, fonts, and images from URLs inside HTML | Sub-resources can trigger requests beyond original URL | Run browser sandboxed, block network by default, policy-enforcing proxy, limit sub-resources |
| Link preview | Returns only title/description, omits body, yet worker has broad outbound access | Blind SSRF can still probe or reach internal zones | Egress deny-by-default, mock-based tests, log DNS/proxy, block private/metadata |

Post-fix, the team must test ingestion APIs, workers, browser renderers, retry jobs, and internal call paths. Adding validation solely in the controller while workers pull raw URLs from queues leaves second-order SSRF intact.

## 13. SSRF Surface Assessment Checklist

- [ ] Inventory all features accepting URLs, hostnames, IPs, or routing parameters.
- [ ] Locate synchronous sources, queues, scheduled jobs, and second-order inputs.
- [ ] Identify HTTP clients, browsers, parsers, converters, and workers initiating connections.
- [ ] Map network paths to Internet, private subnets, metadata, management plane, and data plane.
- [ ] Document workload identities, secrets, roles, and cloud privileges of processes.
- [ ] Use standard URL parsers; restrict schemes, hostnames, and ports.
- [ ] Prioritize exact hostname allowlists where business logic allows.
- [ ] Validate all A/AAAA records and actual peer addresses.
- [ ] Re-validate every redirect; never forward credentials to other hosts.
- [ ] Mitigate DNS rebinding and parser/canonicalization differentials.
- [ ] Cap response size, content type, timeouts, retries, and concurrency.
- [ ] Block egress to unnecessary internal/metadata zones via network policy.
- [ ] Isolate fetch workers from high-privilege workloads.
- [ ] Test using mock endpoints and lab identities lacking sensitive permissions.
- [ ] Collect application, DNS, proxy, firewall, and cloud flow logs.
- [ ] Retest sources, sinks, workers, redirects, and second-order paths.

## 14. Mistakes to Avoid

**Validating only the initial URL.** Redirects or DNS shifts can send requests elsewhere. Re-validate every hop and bind connections to verified IPs.

**Blocking a few IP strings via regex.** IPv6, alternative IP notations, and parser differentials create bypasses. Use standard parsers and address-classification libraries.

**Assuming blind SSRF is harmless.** Requests can still hit internal services or trigger side effects even without returning responses to callers.

**Guarding only the ingress API.** Workers, queues, browser renderers, or scheduled jobs may execute requests later. Enforce policy at the sink.

**Relying solely on application allowlists.** Broad network egress amplifies impact whenever validation fails. Combine application policies with egress controls.

**Running workers with broad cloud privileges.** SSRF can leverage workload privileges. Isolate workers and minimize IAM/secret permissions.

**Testing against real metadata or production targets.** This risks leaking credentials or impacting systems. Use mock endpoints, labs, and non-sensitive identities.

## 15. Self-Check

1. What are source and sink in an SSRF flow? Why must flows be traced through queues?
2. How can an internal service become the target of an Internet-originated request via SSRF?
3. How does blind SSRF differ from direct SSRF, and what evidence is needed to confirm it?
4. Why must both A and AAAA records as well as every redirect be validated?
5. How can DNS rebinding cause validation and actual connection targets to diverge?
6. Which controls must apply to URL-fetching workers beyond URL validation?
7. How do you test for SSRF without touching real metadata or production services?

## Conclusion

Assessing SSRF surface begins with locating every feature where servers initiate requests from controllable URLs or routing data. Trace sources to sinks, map worker networks and identities, and inspect redirects, DNS, IPv4/IPv6, parsers, responses, and async tasks. Allowlists, consistent validation, egress controls, least-privilege workers, response caps, and mock-endpoint testing reduce the risk of fetch features becoming entry paths into private networks or cloud management planes.
