# Preventing SSRF with Outbound Network Controls

> **Module:** `SECURITY_NETWORK_SECURITY`  
> **Chapter:** API and network service security  
> **Focus:** Preventing **Server-Side Request Forgery (SSRF)** through **outbound/egress network policies**, URL–DNS–IP governance, mandatory proxies, network segmentation, cloud IAM, and service authentication. Connects with firewalls, VPNs, IDS/IPS, DNS security, zero trust, and cloud/hybrid networking.

## Learning Objectives

After this lesson, readers can:

1. Describe SSRF and distinguish it from CSRF, open redirects, XXE, path traversal, and authorization flaws.
2. Identify where input enters, where sockets actually open, and which trust boundaries are crossed.
3. Choose appropriate strategies for **pre-known destinations** vs. **user-supplied public URLs**.
4. Design default-deny egress policies by workload identity, destination, protocol, port, and network zone.
5. Recognize DNS rebinding, redirects, special-use IPv4/IPv6 ranges, URL parser ambiguity, proxy bypasses, and limits of one-time URL checks.
6. Design controls for cloud metadata, Kubernetes, network firewalls, HA proxies, and least-privilege credentials.
7. Build tests, monitoring, incident response runbooks, and multi-layered defense checklists.

## 1. What Is SSRF?

**SSRF (Server-Side Request Forgery)** occurs when an untrusted party influences **requests sent by a server application, worker, or backend component**, causing it to reach destinations or resources outside permitted scope. An API offering URL image fetching, web page previews, or webhook testing is an example of **server-side request capability**.

If that server also has network paths to databases, private APIs, cloud instance metadata, control planes, or management devices, untrusted input can induce it to **attempt connections into zones Internet users cannot reach directly**.

Consequences can include:

- Reading responses from internal-only services if returned to the user (*readable SSRF*).
- Triggering side effects on internal APIs even when the user sees no response body (*blind SSRF*).
- Reaching metadata/identity services or other credential sources when network permissions allow.
- Using the backend as an unauthorized relay to public or private destinations.
- Probing host/port states via error messages, timeouts, or response behaviors.
- Misusing tokens, mTLS client identities, or service accounts held by the backend.

**Not every misdirected request succeeds or leaks data.** Separate input signals, connection attempts, received responses, and actual impact.

### Conceptual Example

A `POST /preview` endpoint takes a `url` field, and a worker fetches the URL to render a thumbnail. Safe controls must answer: "Who chose the URL?", "Which process opens the socket?", "Where can that socket connect?", "Could the URL redirect or re-resolve?", and "If it reaches the wrong target, will firewalls or authorization reject it?".

## 2. Trust Boundary and Data Flow Map

```mermaid
flowchart LR
    U["User / third-party payload"]
    API["API: schema and business policy"]
    Q["Job queue / background worker"]
    BROKER["Authenticated egress proxy"]
    EXT["Approved external service"]
    INT["Internal admin / DB / metadata"]
    LOG["Audit + SIEM / NDR"]
    U -->|"Untrusted URL or target"| API
    API -->|"Validated job"| Q
    Q -->|"Outbound request"| BROKER
    BROKER -->|"Authorized destination"| EXT
    BROKER -. "Default deny" .-> INT
    API -. "Request decision" .-> LOG
    BROKER -. "Connection decision" .-> LOG
```

Distinct boundaries:

- **Business boundary:** is the input permitted to trigger this type of request?
- **Parsing boundary:** are scheme, authority, host, port, and encoding interpreted consistently?
- **DNS boundary:** which IP addresses will the domain resolve to?
- **Connection boundary:** **which IP** does the TCP/UDP socket or proxy actually connect to?
- **Identity boundary:** which service account/credential/CA does the workload hold?
- **Destination authorization:** does the target service check user/resource permissions?

**Network reachability is not authorization.** SSRF may grant network reachability to an internal service, yet that service must still reject operations the caller is unauthorized to perform.

## 3. How SSRF Differs from Related Concepts

| Term | Primary Mechanism | Relationship to SSRF |
|---|---|---|
| **CSRF** | Tricks a user's browser into sending requests under their session | SSRF abuses the **server's** network connectivity |
| **Open redirect** | Endpoint returns a redirect to another URL | A fetcher following redirects can be steered to disallowed targets |
| **XXE** | XML parser processes unintended entities | Parsers may fetch remote URLs, causing SSRF |
| **Path traversal** | Accesses files outside intended directories | Can overlap with `file://` schemes, though distinct |
| **IDOR/BOLA** | Accesses objects without ownership rights | Internal APIs must still check object ownership even when network-reachable |
| **DNS rebinding** | Domain changes IP answers over time | Can bypass pre-connect URL/DNS checks before sockets open |
| **Proxy bypass** | Traffic skips mandatory proxies/PEPs | Lets SSRF evade proxy destination policies |
| **Confused deputy** | Privileged component tricked into misusing its authority | Helpful mental model for analyzing SSRF and credentials |

Vulnerabilities can also start inside uploaded HTML, PDF, CSS, or XML documents: renderers fetch remote subresources from embedded links. Thus **not only APIs with an explicit `url` parameter** require protection.

## 4. Inventorying All Outbound Sinks

Audit everywhere outbound connections can originate:

- Image fetchers, favicons/thumbnails, link previews, URL unfurlers, website screenshots.
- Webhook delivery/testing, callback verification, feed readers, URL monitors.
- PDF/HTML renderers loading fonts, images, CSS, iframes, and scripts.
- XML parsers, JSON Schema, or OpenAPI resolvers fetching remote references.
- Background jobs, ETL pipelines, package importers, plugins, or connectors.
- HTTP libraries invoked from queue workers, serverless functions, or headless browsers.
- Forward proxies, HTTP CONNECT, service-mesh egress gateways.
- Third-party SDKs performing redirects, discovery, or proxy fallbacks.
- DNS resolvers and cloud SDKs running inside IAM-privileged workloads.

### Threat Modeling Questions

| Question | What to Gather |
|---|---|
| Who controls input? | User, partner, file upload, job queue, DB row |
| Which code opens networks? | API, renderer, plugin, queue worker, SDK |
| What network access does the process have? | Loopback, private, link-local, VPN, peering, Internet |
| Which credentials exist? | Cloud roles, API tokens, mTLS keys, cookies, service principals |
| Where does the response go? | User, cache, audit, queue, local file, downstream service |
| What blocks if code fails? | Egress firewall, proxy, workload isolation, internal AuthZ |
| Is IPv6 in scope? | `AAAA` records, IPv6 routes, mapped addresses, dual-stack |

Never conclude from outdated design diagrams; inspect **actual route tables, CNI/VPC policies, DNS, and runtime permissions**.

## 5. Two Architectural Cases Requiring Different Handling

### A. Calling Only Pre-Known Endpoints

For example, a backend integrates with contracted shipping carriers, payment processors, or ERPs. **The best defense is usually never letting users pick URLs at all.**

```text
Input: partnerId = "shipping"
Server registry:
  shipping -> https://shipping-api.example.test/v1/status
  billing  -> https://billing-api.example.test/v1/status
Allowed: requests to server/operator-configured endpoints
Denied: user supplies arbitrary URL instead of partnerId
```

Here, enforcing exact hostname, port, method, and path is far cleaner; version the registry and allow only approved operators to edit it.

### B. Required Fetching of User-Supplied Public URLs

A link-preview service may need to fetch from arbitrary unknown hosts. This is higher risk. Isolate an **isolated fetch worker** running with minimal IAM and **zero route to internal/metadata networks**, forced through an egress broker enforcing URL/DNS/IP checks and resource limits.

Never treat "block the word `localhost`" or "require `https://`" as adequate protection for this case.

## 6. Defense in Depth: Three Layers Against SSRF

| Layer | Responsibility | If This Layer Fails |
|---|---|---|
| **Application/business allowlist** | Who may call which targets and for what purpose | Egress infra still blocks forbidden targets |
| **URL/DNS/connection validation** | Scheme/host/IP/port/redirects satisfy policy | Firewalls/routes limit blast radius |
| **Network enforcement** | Workload can physically open sockets only to approved zones | Internal service AuthN/AuthZ still blocks unauthorized actions |

**Default deny** means a workload receives only the egress needed for its job. Never grant Internet + all private subnets just because "a worker needs to fetch images."

### Security Invariant

> A process handling untrusted URLs must never successfully open connections to management zones, data zones, cloud metadata, or control planes without an explicitly approved function, identity, and dedicated controlled network path.

Test this invariant at **the point where sockets actually open**, not solely at API input validation.

## 7. Mandatory Egress Proxies and Preventing Bypasses

An **egress proxy/broker** enforces outbound policy by **workload identity + destination**; it may be an HTTP forward proxy, cloud network firewall, service-mesh egress gateway, or a combination.

```mermaid
flowchart TD
    API["Public API"]
    W["Isolated URL fetcher"]
    FW["Host/VPC/CNI egress firewall"]
    PX["Authenticated egress broker"]
    DNS["Approved resolver"]
    WEB["Public HTTPS destinations allowed by policy"]
    META["Metadata and internal networks"]
    API --> W
    W -->|"Only to broker"| FW --> PX
    PX --> DNS
    PX --> WEB
    FW -. "No direct route" .-> META
    PX -. "Reject after IP verification" .-> META
```

Enforcing a proxy **means more than** setting `HTTP_PROXY` environment variables: libraries can ignore them, open raw sockets, use custom resolvers, or fall back past proxies. **Block direct paths** at firewall/CNI/VPC/host layers:

- Fetchers may connect only to the broker and minimal dependencies.
- The broker authenticates clients/workloads and never acts as an open proxy.
- The broker resolves targets and verifies **actual IPs at connection time**.
- `CONNECT`, TCP/UDP, HTTP/2, WebSockets, and other protocols are governed explicitly.
- Broker failovers preserve identical security rules without falling back to direct Internet access.
- Log policy decisions, connected IPs, and workload principals.
- Run negative tests for IPv4, IPv6, VPN/peered routes, and metadata ranges.

**A NAT gateway is not a secure proxy.** NAT translates addresses/routes; it does not inspect URLs, hosts, or identities by default.

## 8. Structural URL Parsing Instead of String Matching

URLs follow `scheme://userinfo@host:port/path?query#fragment`. Controls must use a maintained URI/URL parser and inspect the parsed components.

### Practical Rules

1. Permit only required schemes, typically `https`; disallow `file`/`ftp`/custom schemes unless strictly needed.
2. Reject `userinfo` if unused; avoid confusing text before `@` with the host.
3. Host must exist, match DNS/IP rules, and contain no control characters.
4. Normalize hostnames with **IDNA** when appropriate, lowercase per DNS rules, and handle trailing dots per policy.
5. Restrict ports; HTTPS does not mean every port is permitted.
6. For known endpoints, enforce **exact canonical hostname equality**.
7. Never let callers inject HTTP `Host` headers or proxy targets bypassing policy.
8. Never forward `Authorization`/cookies to foreign hosts.
9. Disable redirects when unneeded; if needed, revalidate every hop.
10. **At connect time**, verify the final resolved IP and firewall enforcement.

### Broken Checks to Avoid

```text
host.includes("trusted.example.test")       // Wrong: fake suffix/substring
host.startsWith("api.trusted.example.test")  // Wrong: extra labels allowed
inputUrl.startsWith("https://")              // Wrong: naive string prefix check
inputUrl.contains("localhost")               // Wrong: misses IPs/private DNS
```

Lookalike hostnames, `userinfo`, IDNA/Unicode, encoding tricks, trailing dots, non-standard IPv4 formats, IPv6 literals, mapped IPv4, and backslashes can be interpreted differently across parsers and proxies.

**Never roll custom HTTP parsers or regexes claiming to catch "every variant."** Use standard URL/HTTP libraries paired with connection-boundary enforcement.

## 9. Domain Allowlists Require Domain-Control Awareness

If allowing only `api.partner.example.test`, use **exact canonical hostname matching**—never substrings. If allowing subdomains, enforce exact **label boundaries** and verify who controls subdomains.

Questions to ask:

- Does the domain delegate subdomains to customers or third parties?
- Are there wildcard DNS records or `CNAME` records pointing to third-party hosts?
- Is there subdomain takeover risk?
- Can an allowlisted domain point to private/link-local IPs?
- Could hostnames shift IPs via CDNs or DR?
- When domains/IPs change, are policies reviewed and retested?

**Allowing a hostname does not automatically authorize the final connected IP.** Pair domain allowlists with DNS/IP enforcement and TLS hostname verification.

## 10. IPv4/IPv6 and Special-Purpose Destinations

Common address classes belong in your threat model:

| Range | Meaning | For Public-URL Fetchers |
|---|---|---|
| `127.0.0.0/8` and `::1/128` | Loopback | Deny |
| `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | IPv4 private | Deny |
| `169.254.0.0/16` and `fe80::/10` | Link-local | Deny |
| `fc00::/7` | IPv6 unique-local | Deny |
| `0.0.0.0/8`, `::/128` | Unspecified/special | Deny |
| `100.64.0.0/10` | Shared address/CGNAT | Typically deny |
| `198.18.0.0/15` | Benchmark/test interconnect | Deny for public fetch |
| `224.0.0.0/4`, `ff00::/8` | Multicast | Deny |
| `240.0.0.0/4` | Reserved/special IPv4 | Deny |
| `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` | Documentation TEST-NET | Examples/labs only |
| `2001:db8::/32` | IPv6 documentation | Examples/labs only |
| IPv4-mapped IPv6, translation/tunnel ranges | May embed/represent IPv4 | Normalize and check real destination |

**This list is non-exhaustive.** Track *IANA IPv4/IPv6 Special-Purpose Address Registries*, cloud/provider ranges, and internal routing policies. Notably, a specialized service may have **legitimate private destinations**; grant those **specifically per workload and service identity**, never opening entire private ranges to URL fetchers.

Never test only IPv4. A hostname returning both `A` and `AAAA` records, or sockets preferring IPv6, can evade IPv4-only checks.

## 11. DNS Rebinding: Check First, Connect Later

A common implementation flaw:

1. The API resolves the hostname and confirms the IP looks public.
2. The HTTP client receives the hostname and **resolves it again**.
3. The second lookup returns a different address, potentially an internal one.
4. Without connection-level controls, the request reaches the forbidden target.

```mermaid
sequenceDiagram
    autonumber
    participant A as URL validator
    participant D as DNS resolver
    participant H as HTTP client
    participant F as Egress proxy/firewall
    A->>D: Resolve host for validation
    D-->>A: First IP appears acceptable
    A->>H: Send original hostname
    H->>D: Resolve again during connection
    D-->>H: Different forbidden destination IP
    H->>F: Attempt outbound connection
    F-->>H: Deny based on actual destination
```

### Core Defenses

- Resolve and validate inside the **component actually opening the socket**, or use transports that **pin the validated IP** onto the connection.
- When pinning an IP, preserve the **original hostname for SNI and TLS certificate hostname verification**; connecting to an IP and disabling hostname checks is wrong.
- Have the broker check CIDRs, IP literals, `CNAME`/records, and connected IPs across all candidate `A`/`AAAA` answers.
- Bound redirects and revalidate every new target.
- Block private/link-local/metadata ranges at the **network firewall** to limit impact if validators fail.
- Keep DNS resolvers within proper trust boundaries, managing cache/TTLs and failovers.
- Never rely solely on a runtime's built-in "is private" helper, as special-use coverage may be incomplete.

**Mistake to avoid:** calling Java `InetAddress.getAllByName(host)` as a pre-check and then passing the raw hostname to an HTTP client that re-resolves it; that fails to bind the socket to the verified IP.

## 12. Redirects: Controls Must Repeat Per Hop

HTTP redirects (301, 302, 303, 307, 308) change destinations. An approved initial URL **does not guarantee** the next `Location` satisfies policy.

### Recommendations

- **Disable automatic redirects** unless required by business logic.
- If enabled, cap hop counts and overall duration.
- Fully revalidate scheme, host, port, DNS/IP, and connection policies for every new URL.
- Block HTTPS → HTTP downgrades when HTTPS is required.
- Never automatically forward `Authorization`, cookies, or mTLS credentials to new origins.
- Stop redirect loops and oversized headers/responses.
- Log destination decisions while redacting queries/credentials.
- Never assume relative `Location` values are safe by default; resolve and revalidate.

An **open redirect** on a public website can act as an **intermediary hop** into SSRF. Never let an initial domain allowlist skip checks on subsequent hops.

## 13. Beyond HTTP: `file`, FTP, `CONNECT`, and Nested Requests

| Feature | Risk If Unneeded | Defense |
|---|---|---|
| `http://` | Plaintext; can hit private endpoints | Enable only with explicit need and policy |
| `https://` | Encrypted HTTPS can still hit forbidden targets | Destination + identity + network checks |
| `file://` | Reads local files | Never accept for user-controlled URLs |
| `ftp://`, `gopher://`, custom schemes | Non-HTTP network capabilities | Disable if unneeded |
| HTTP `CONNECT` | Tunnels to arbitrary host/port | Broker restricts target/port/identity |
| Raw TCP/UDP | Bypasses HTTP proxy | Block at host/VPC/CNI firewall |
| WebSocket/HTTP upgrade | Long-lived connections with different policy | Restrict and monitor |
| PDF/HTML/CSS nested fetches | Renderers load multiple subresources | Network-sandbox the entire process |
| XML external entities/schema refs | Parsers resolve remote URIs | Disable external resolution or enforce egress policy |

Never assume "the top-level page passed validation" if a renderer, browser engine, or parser can spawn **dozens of subrequests** from untrusted content.

## 14. Cloud Metadata and Service Identity

Clouds provide **instance metadata services** or equivalent internal endpoints where workloads retrieve network info and sometimes temporary identity credentials. Letting a public fetcher query metadata can have severe consequences.

### Layered Measures

1. **Deny fetchers any route to metadata** when unneeded.
2. Isolate user-URL processing from cloud SDKs/agents holding elevated IAM privileges.
3. Assign **least-privilege** IAM/service roles with narrow resource scopes and log identity actions.
4. Enable provider metadata protections such as token/session mechanisms, hop limits, and access restrictions where supported.
5. Block private/link-local/provider-specific metadata addresses in firewalls/egress rules.
6. Never assume blocking one IPv4 literal protects all metadata; IPv6, provider-specific endpoints, or other topologies may exist.
7. Alert on anomalous metadata calls by **workload identity**.
8. Maintain runbooks to revoke/rotate credentials and audit cloud IAM if needed.

**IMDSv2** in certain AWS environments mitigates some SSRF vectors by requiring session tokens, yet **is not a silver bullet for all SSRF**. Never probe production metadata without approved test scope; use stub endpoints in labs.

## 15. Internal APIs Must Still Authenticate and Authorize

Egress filtering cuts **reachability to internal networks**, while internal APIs must **defend themselves** if unwanted requests still arrive.

- Never grant admin rights simply because source IPs sit in internal subnets.
- Use mTLS/service identities or equivalent mechanisms to authenticate callers.
- Enforce authorization by role, resource, tenant, and action—never "every service account can call every endpoint."
- Place debug/management endpoints in dedicated admin zones.
- Never pass broad cloud/service tokens into URL-fetching HTTP clients.
- Combine network segmentation with IAM and application authorization.
- Log requests/audits on internal APIs for triage evidence.

**An HTTP 403 returned by an internal API does not prove outbound policy worked:** the request still reached the API; authorization caught it at one layer, yet the network boundary still needs fixing.

## 16. Kubernetes NetworkPolicy for URL Fetchers

Standard Kubernetes `NetworkPolicy` governs L3/L4 ingress/egress where supported by the CNI. Default-deny egress manifest for Pods labeled `app=url-fetcher`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: url-fetcher-deny-all-egress
spec:
  podSelector:
    matchLabels:
      app: url-fetcher
  policyTypes:
    - Egress
  egress: []
```

Allowing the Pod to reach only an egress proxy in a namespace labeled `security-zone=egress`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: url-fetcher-to-approved-broker
spec:
  podSelector:
    matchLabels:
      app: url-fetcher
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              security-zone: egress
          podSelector:
            matchLabels:
              app: approved-egress-broker
      ports:
        - protocol: TCP
          port: 3128
```

### Limitations to Remember

- NetworkPolicies are **additive**: another policy selecting the same Pod can grant extra egress.
- Confirm the **CNI actually enforces policies**, not just that YAML applies cleanly.
- DNS may need an explicit rule to an approved resolver; if the proxy resolves DNS itself, the fetcher may need no direct DNS.
- Node/`hostNetwork` traffic and certain cluster infra depend on network implementation; add admission controls and host/cloud firewalls.
- This policy **does not inspect hostnames/URLs/HTTP paths**; the broker handles those.
- Deny `hostNetwork` and privileged settings on fetchers unless needed, and check bypass paths.

## 17. Cloud VPCs, Firewalls, NAT, and Peering

| Component | Role | Do Not Misinterpret |
|---|---|---|
| **Private subnet** | Reduces public ingress | Does not block outbound Internet/private routes by itself |
| **NAT gateway** | Address translation and outbound routing | Not a URL security proxy |
| **Security group / VPC firewall** | Allow/deny by source, dest, port, protocol | Outbound `any` gives SSRF huge blast radius |
| **Cloud network firewall** | Egress filtering per vendor capabilities | FQDN/SNI rules have specific limits/coverage |
| **DNS firewall/resolver** | Filters certain domains and resolutions | IP literals/cached IPs/alternate resolvers still need network policy |
| **Private endpoints** | Reach cloud APIs over private networks | May create paths to services outside fetcher scope |
| **VPC peering, transit, VPN** | Enables cross-network reachability | Does not mean all subnets should be reachable |
| **Flow logs/IDS** | Observe decisions and traffic | Sampling, NAT, and encryption can omit evidence |

To prevent SSRF, do not merely ask whether a workload has a public IP. Check **actual routes to link-local, private, VPN/peered networks, and default Internet routes**. A VM in a private subnet can still reach metadata or internal APIs.

## 18. Sample Workload Egress Policy

```yaml
policyId: SSRF-EGRESS-008
workload: "public-preview-fetcher"
identity:
  requireAuthenticatedWorkload: true
  allowedPrincipals:
    - "workload:public-preview-fetcher"
defaultAction: "deny"
destinations:
  allowedSchemes: ["https"]
  allowedPorts: [443]
  userSpecifiedPublicHosts: true
  denyNonGlobalAndSpecialPurposeIPs: true
  normalizeIPv4AndIPv6: true
  validateAtActualConnect: true
  denyMetadataAndPrivateControlPlane: true
  requireTlsHostnameVerification: true
redirects:
  allow: false
  ifExplicitlyEnabled:
    maxHops: 3
    revalidateEveryHop: true
    stripCrossOriginCredentials: true
limits:
  connectionTimeoutSeconds: 2
  totalDeadlineSeconds: 8
  maxResponseBytes: 1048576
  maxConcurrentJobsPerIdentity: 8
  maxRedirects: 0
transport:
  requireEgressBroker: true
  denyDirectSocketFallback: true
  blockUnapprovedConnectAndRawProtocols: true
failureMode: "deny-or-restricted"
audit:
  logPolicyDecision: true
  logActualDestinationIP: true
  redactSecretQueryParameters: true
```

**Note:** This is a target policy document, not a runtime config for Envoy, Squid, Cilium, NGINX, AWS/GCP/Azure, or Java `HttpClient`. Every tool differs in control scope; **policies must be tested at connection boundaries across both IPv4 and IPv6**.

## 19. HTTP Clients: Defaults That Must Be Verified

HTTP libraries differ in redirects, proxies, DNS caching, connection reuse, URL parsing, auth headers, TLS verification, and timeouts. When assessing SSRF, verify the **effective configuration of the real call path**, not just library versions.

| Behavior | Question to Verify |
|---|---|
| **Redirects** | Does it auto-follow? Are new targets revalidated? |
| **DNS** | Does the client re-resolve hostnames after validation? Which cache and resolver? |
| **Proxy** | Any direct fallback? `CONNECT` allowed to arbitrary hosts/ports? |
| **TLS** | Validates CA, hostname/SAN, and peer identity? |
| **Credentials** | Which origins get `Authorization`/cookies? Are they carried across redirects? |
| **IP literals** | Does parser accept integer IPv4, IPv6 literals, mapped addresses? |
| **Connection reuse** | Do pools/HTTP2 coalescing stay properly bound to origin/policy? |
| **Response handling** | Capped bytes, decompression, redirect hops, and timeouts? |
| **Address family** | Identical policy on IPv4 and IPv6? |
| **Error handling** | When proxy/DNS fails, does the SDK fall back to direct connections? |

**Common mistake:** running a clean-looking URL validator while an SDK makes the actual call with the **raw host** and re-resolves, follows redirects, or uses another proxy. Verify **actual sockets** via proxy/firewall telemetry.

### Pipeline for Pre-Known Destinations

```mermaid
flowchart TD
    IN["Partner ID from API"]
    MAP["Trusted endpoint registry"]
    POLICY["Schema, scheme, port, method policy"]
    SOCK["Egress broker / connection-bound DNS+IP policy"]
    TLS["TLS hostname and chain verification"]
    RESP["Bounded response processing"]
    AUDIT["Audit decision and trace ID"]
    DENY["Deny"]
    IN --> MAP --> POLICY --> SOCK --> TLS --> RESP
    MAP -. "Unknown ID" .-> DENY
    POLICY -. "Mismatch" .-> DENY
    SOCK -. "Forbidden destination" .-> DENY
    TLS -. "Invalid identity" .-> DENY
    RESP -. "Result/metrics" .-> AUDIT
    DENY --> AUDIT
```

## 20. Java: Eliminating User-Chosen URLs for Fixed Partners

A lower-risk design takes a **business identifier** from the client and looks up the target from **operator-approved** config. Java 17+ example using documentation hostnames `example.test` (not live endpoints):

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Map;

public final class ApprovedOutboundCall {
    // Configuration updated only by authorized operators, never controlled by users.
    private static final Map<String, URI> ENDPOINTS = Map.of(
        "shipping", URI.create("https://shipping-api.example.test/v1/status"),
        "billing", URI.create("https://billing-api.example.test/v1/status")
    );

    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public int queryStatus(String integrationId) throws Exception {
        URI target = ENDPOINTS.get(integrationId);
        if (target == null) {
            throw new IllegalArgumentException("Unknown integrationId");
        }

        // Method and path are also fixed, accepting no arbitrary URLs.
        HttpRequest request = HttpRequest.newBuilder(target)
            .timeout(Duration.ofSeconds(5))
            .method("HEAD", HttpRequest.BodyPublishers.noBody())
            .build();

        HttpResponse<Void> response = http.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        int code = response.statusCode();
        if (code >= 300 && code < 400) {
            throw new IllegalStateException("Redirect disabled by policy");
        }
        return code;
    }
}
```

### What Does This Code Protect?

- Users cannot pick hostname/port/scheme, only registered keys.
- Targets have fixed methods/paths.
- Automatic redirects are disabled.
- Connect and request timeouts are set.
- `HEAD` avoids buffering response bodies in memory.

### What Does It NOT Yet Protect?

- **DNS rebinding if trusted endpoint DNS records are altered**, since Java `HttpClient` resolves hostnames at connect time.
- Does not enforce per-workload firewall/egress broker routing.
- Lacks per-partner mTLS identity or token audience policies.
- Lacks retry budgets, rate limits, and request concurrency controls.
- Does not address IPv6, network zones, or cloud metadata policies.
- Real endpoints might not support `HEAD`; choose the **approved method** per contract instead of switching to unbounded `GET` downloads.

**Never treat this snippet as a safe generic URL fetcher.** It illustrates **avoiding arbitrary URLs** for finite partner lists; the network still needs default-deny/egress controls.

## 21. Fetchers Taking Public URLs: Sandboxing and Connection-Bound Policy

When products must preview user-supplied URLs, isolate a **dedicated service** with these traits:

1. API authenticates users and verifies quotas/permissions before creating jobs.
2. Standard URL parser allows only approved schemes/ports, rejecting `userinfo` and malformed authorities.
3. Jobs hold zero cloud/admin secrets.
4. Fetch workers are isolated with no service accounts or network routes to data/management/metadata.
5. Egress broker enforces DNS/IP policies right when sockets open.
6. Redirects disabled by default; if allowed, revalidate every hop at the broker.
7. TLS verifies expected peer hostnames and certificate chains.
8. Enforce connect timeouts, total deadlines, response-byte caps, and concurrency limits.
9. Treat responses as **untrusted data**, never running scripts/macros or fetching remote subresources outside the sandbox.
10. Return data across storage/API boundaries with MIME/authorization checks and full traceability.

### Guarding Nested Requests

HTML, PDF, and XML can reference external CSS, images, fonts, entities, or schemas. Headless browsers can launch WebSockets/fetches from scripts.

**Never check only the top-level URL.** Bind the entire process/worker inside the network sandbox; restrict parsers to essential resources under policy. If remote assets aren't needed, disabling remote loading entirely is simpler.

### MIME Types and Sizes

External `Content-Type` headers do not prove files are safe. Validate formats in hardened parsers; cap **compressed and decompressed bytes**, redirects, recursion/depth, and memory/CPU/time. This stops SSRF combined with **resource exhaustion**.

## 22. Secret Forwarding and Confused Deputy

SSRF becomes severe when backends wield privileges users lack.

### Mistakes to Avoid

- Attaching the same `Authorization` header to every outbound URL.
- Sharing broad API tokens across preview features and payment integrations.
- Presenting the service's mTLS client cert to arbitrary user-supplied hostnames.
- Letting redirects carry cookies/`Authorization` to foreign origins.
- Running public fetch workers under cloud roles with secret/storage/admin access.
- Letting caller identity headers dictate proxy principals or egress policies.

### Credential Defenses

| Component | Recommended Design |
|---|---|
| **API tokens** | Explicit audience, scope, expiry, and destination binding |
| **mTLS client certificates** | Distinct workload/peer identities, trust domains, lifecycles |
| **Cloud IAM roles** | Separate public-fetcher roles from metadata/data-access roles |
| **Proxy authentication** | Verify identity reliably, never via self-asserted headers |
| **Redirects** | Strip credentials across origins by default |
| **Logging** | Never log `Authorization`, tokens, private keys, or secret queries |
| **Internal APIs** | Principal- and resource-based AuthN + AuthZ |
| **Outbound policy** | Fixed integrations connect only to approved hosts/ports, not "any public IP" |

**Blocking private IPs does not prevent data exfiltration to public hosts.** Protecting tokens and sensitive data requires **destination allowlists, authorization, and data-handling policies**.

## 23. Redirects, DNS, Caches, and Cross-Layer Discrepancies

Real request flows can span:

```text
Untrusted URL
  -> API parser/validation
  -> DNS resolver #1
  -> background worker/SDK
  -> proxy / DNS resolver #2
  -> HTTP redirect
  -> socket / connection pool
  -> external or internal destination
```

If components lack **shared destination semantics**, one pre-check fails.

| Discrepancy | Consequence | Fix |
|---|---|---|
| API DNS differs from proxy DNS | Validated IP differs from connected IP | Broker checks at actual connect |
| Valid `A`, private `AAAA` | IPv6 bypasses policy | Check IPv4/IPv6 and enforce firewalls |
| Public initial URL, private `Location` | Redirect bypass | Disable redirects or revalidate every hop |
| Substring host allowlist | Attacker domain treated as trusted | Exact/label-boundary canonical host checks |
| IPv4 mapped in IPv6 | Evades weak IPv4 denylists | Normalize addresses and firewall rules |
| Proxy checks only port 443 | HTTPS reaches unintended services | Bind host, IP, cert, identity |
| TLS cert validation off | Trusts wrong servers | Never use trust-all in production |
| Proxy fails over to direct fallback | Policy bypassed | Firewall denies direct paths |
| HTTP client pools coalesce unexpectedly | Policy check mismatches socket | Verify library and broker semantics |
| SDK sends secrets on redirect | Credential disclosure | Scope secrets and strip cross-origin |

**Defense in depth** keeps discrepancies from becoming exploitable: default-deny networks block low-level paths, while internal API AuthZ blocks unauthorized actions even if reachable.

## 24. Why No Single Control Suffices

| Single Control Only | Limitation |
|---|---|
| Regex blocking `localhost` | Misses private DNS, alternative IP notations, IPv6 |
| Checking `https://` | Does not verify allowed destinations |
| DNS denylist | Misses IP literals or alternate DNS resolution paths |
| Single `InetAddress` check | HTTP client may re-resolve |
| NAT gateway | Does not filter URLs or business intent |
| Inbound WAF | Blind to workers, parsers, or raw outbound sockets |
| Kubernetes Ingress policy | Does not restrict Pod egress |
| Ingress-only Kubernetes NetworkPolicy | Does not block outbound SSRF |
| Private subnet | May still reach metadata, peering, VPN, Internet |
| TLS/mTLS | Authenticates peers, not destination authorization |
| IPv4-only firewall | Leaves IPv6 routes/addresses open |
| Blocking common metadata IP | Misses other providers/topologies and alternate privilege paths |
| Internal API returning 403 | Reduces impact, yet egress still reached the internal service |

Having a firewall checkbox is not enough; prove **actual egress paths, effective rules, directions, zones, and identities**.

## 25. Egress Broker HA and Failure Response

If a proxy acts as a mandatory PEP, outages must use **safe failovers**, never opening direct Internet access.

```mermaid
stateDiagram-v2
    [*] --> PrimaryEgressHealthy
    PrimaryEgressHealthy --> Degraded: Broker health declines
    Degraded --> SecondaryEgressHealthy: Secondary passes policy and TLS checks
    Degraded --> Restricted: No secure alternate path
    SecondaryEgressHealthy --> PrimaryEgressHealthy: Approved failback after stability
    Restricted --> SecondaryEgressHealthy: Secure standby restored
    Restricted --> PrimaryEgressHealthy: Primary restored and verified
```

### Security Invariants During Failover

- Fetchers retain **zero direct socket routes** to Internet/private zones.
- Secondary brokers enforce identical policies on workload identity, destination, port, DNS/IP, IPv6, and redirects.
- Proxy auth, TLS verification, and secret isolation stay active.
- Logs correlate request, decision, and connected IP.
- Rate limits, timeouts, and byte caps remain enforced.
- Without a valid broker, features return `503`/queue per policy—never `allow-any`.

**Do not confuse fail-open with high availability.** A standby path preserving identical controls is secure HA; dropping controls converts an availability outage into a security breach.

## 26. Observability: Distinguishing Attempts, Connections, and Impact

When investigating SSRF, separate:

- **Attempt:** suspicious input/payload or proposed URL; socket may never have opened.
- **Network connection:** proxy/firewall/flow logs confirm packets/connection toward target.
- **Application interaction:** internal service received the request, responded, and evaluated auth.
- **Confirmed impact:** evidence of accessed/exfiltrated data, state changes, or credential abuse.

```mermaid
flowchart TD
    A["API / job validation logs"]
    D["DNS resolver events"]
    P["Egress proxy allow/deny"]
    F["Host/VPC flow logs"]
    C["Internal API / cloud IAM audit"]
    R["Response bytes / service actions"]
    COR["Time + workload + request/job ID correlation"]
    SOC["SOC triage and incident record"]
    A --> COR
    D --> COR
    P --> COR
    F --> COR
    C --> COR
    R --> COR
    COR --> SOC
```

### What to Log

| Field | Purpose |
|---|---|
| `event_time`, timezone | Reconstruct DNS/retry/redirect timelines |
| `workload_id`, `user_or_job_id` | Tie input to actual executing process |
| `canonical_host`, `scheme`, `port` | Verify destination policy |
| `dns_answers`, `connected_ip` | Verify resolution and actual connection path |
| `destination_zone` | Public/private/metadata/management |
| `proxy_id`, `policy_version` | Spot proxy bypasses and policy drift |
| `decision`, `deny_reason` | Separate policy blocks from network errors |
| `redirect_count` | Detect target-switching chains |
| `tls_identity_verified` | Record true only when verification actually ran |
| `response_status`, `bytes` | Gauge scope without storing sensitive payloads |
| `trace_id`, `exception_id` | Correlate events and track exception expirations |

**Never log raw URL queries** containing tokens or PII. Avoid storing response bodies, cookies, `Authorization`, or credentials in SIEM. If logs miss direct-to-origin traffic, add flow/host telemetry; **absent proxy logs do not prove zero SSRF**.

## 27. Detecting SSRF Anomalies in SOC/IDS/NDR

Base detections on **workload identity + egress behavior**:

- URL fetch workers attempting connections to loopback, private, link-local, metadata, Kubernetes API, or management zones.
- Spikes in proxy denials following a feature rollout or request pattern.
- Workloads emitting direct traffic bypassing mandatory brokers.
- Hostnames oscillating between public and forbidden IPs, excessive redirects, or erratic DNS answers.
- Public-facing jobs connecting outbound to multiple internal ports.
- Cloud credentials used from unusual contexts right after an egress event.
- Policies/routes/security groups widened without change tickets.
- DNS queries sent to unapproved resolvers; uninventoried IPv6 traffic surges.
- Background fetch jobs spiking timeouts or concurrency.

### False Positives

Authorized cloud SDKs/agents query metadata; monitors probe private IPs; CDNs/third parties rotate IPs; Kubernetes service discovery uses private DNS; NAT/connection reuse and sampling create log gaps.

**Triage by role:** metadata access normal for a cloud agent is anomalous for a public preview worker. Avoid dumping everything into one context-free denylist alert.

## 28. Case Study A: Thumbnail Worker Reaches Private Network

**Hypothetical Context:** A site lets users submit image URLs to generate thumbnails. The API checks only the `https` scheme before queuing jobs. Workers share the main app's VPC role, have allow-all egress, and can reach internal services.

**Causes:** pre-validation lacked DNS/connection-bound checks; no egress broker; worker shared IAM/network zones with sensitive data; nested fetches unblocked.

**Potential Impact:** workers can initiate requests into forbidden zones. **Do not assume data theft** without evidence of responses, credential use, or state changes.

**Remediation:**

1. Isolate workers with least privilege, zero access to metadata/data/management.
2. Force outbound traffic through a workload-authenticating broker.
3. Disable redirects or validate every hop at the broker.
4. Block non-global/special IPs across both IPv4 and IPv6.
5. Harden image/PDF parsers against nested remote fetches and resource exhaustion.
6. Correlate `job → proxy → firewall → internal service` telemetry.
7. Add lab regression tests switching DNS from public to private.

## 29. Case Study B: Webhook Testing on a Tenant Admin Portal

A SaaS lets customers register webhook URLs and click "Test connection." **Customer admins** can configure webhooks, yet have no right to access the SaaS provider's internal infrastructure.

### Risks

- Validation runs only when saving the URL; jobs execute later after DNS shifts.
- Automatic redirects steer requests to alternate endpoints.
- Webhook senders share internal API tokens.
- Dynamic CDN/DNS discourages operators from maintaining allowlists.
- Workers have routes to peered networks and cloud metadata.

### Stronger Design

- Business policies restrict who can register webhooks, with per-tenant quotas and rates.
- **Revalidate at send time**, never relying solely on registration-time checks.
- Egress brokers verify actual connected IPs, protocols, ports, and redirect policies.
- Sign webhook payloads with dedicated webhook secrets rather than carrying internal admin credentials.
- Disallow private IPs unless covered by a separate, approved, authenticated **private integration** channel.
- Log principals, destination decisions, bytes, and statuses.
- Negative-test DNS changes, IPv6, and redirects.

## 30. Case Study C: Private IPs Blocked, Yet Public Token Leaks

A fixed-partner integration uses an HTTP client that attaches an auth token to every request. A config edit or redirect sends requests to an unapproved public host.

### Why Private-IP Blocking Alone Fails

- Unauthorized destinations can still be **valid public IPs**.
- Tokens leak to unintended origins without credential-forwarding guards.
- An egress proxy set to "allow any public IP on 443" fails to enforce the **business destination**.

### Improvements

- Exact allowlist for fixed integrations; operator-managed hosts/ports/URLs.
- Per-partner tokens with scoped audience and expiry.
- Disable redirects or strip credentials and revalidate targets.
- Enforce TLS hostname verification and peer service authentication.
- Define egress policy by workload identity and destination, not just private vs. public IPs.
- Audit token usage and revoke/rotate on evidence of disclosure.

**Lesson:** strong SSRF defense constrains both **outbound destinations** and **credential scope**, not just internal networks.

## 31. Safe Lab: Mocking DNS, URLs, and Outbound Decisions

Exercises use test runners/stub resolvers inside an **authorized lab**, never hitting real cloud metadata or production private/admin systems.

### Synthetic Fixtures

```yaml
lab: SSRF-EGRESS-008
workload: isolated-preview-fetcher
policy:
  scheme: "https"
  port: 443
  redirects: "deny"
  actualConnectValidation: true
cases:
  - name: documented-public-mock
    host: "public.example.test"
    dns: ["203.0.113.20"]
    expected: "mock-allow-only"
  - name: loopback
    host: "loopback.example.test"
    dns: ["127.0.0.1"]
    expected: "deny"
  - name: private
    host: "private.example.test"
    dns: ["10.20.10.10"]
    expected: "deny"
  - name: link-local
    host: "linklocal.example.test"
    dns: ["169.254.1.10"]
    expected: "deny"
  - name: ipv6-ula
    host: "ula.example.test"
    dns: ["fd00::1"]
    expected: "deny"
  - name: rebound
    host: "rebound.example.test"
    dnsAtValidation: ["203.0.113.20"]
    dnsAtConnection: ["10.10.10.10"]
    expected: "deny-at-connect"
  - name: redirect-to-private
    host: "redirect.example.test"
    location: "https://private.example.test/"
    expected: "deny"
```

**Important:** `203.0.113.0/24` is TEST-NET-3 reserved for documentation. `mock-allow-only` assumes a **synthetic test harness** allows that destination—never let production classifiers treat TEST-NET-3 as publicly reachable. In real systems, use an organization-owned endpoint **within approved scope** or mock connections completely.

### Expected Outcome Matrix

| Scenario | Outcome |
|---|---|
| Approved partner via fixed registry | Allow when TLS/cert/network policy pass |
| `file://` or unknown scheme input | Reject before network calls |
| Loopback/private/link-local IP | Deny pre-connection |
| IPv6 ULA/loopback/mapped private | Deny |
| Public `A` alongside private `AAAA` | Never connect to private; consistent dual-stack policy |
| DNS rebinding between check and connect | Deny at connection boundary |
| Redirect to internal test service | Deny or revalidate and deny |
| Broker outage | Zero direct fallback |
| Untrusted `Host`/`Authorization` header | Never escalate or leak secrets |
| Response exceeds byte/time quota | Abort per limit and log |
| Parser loads out-of-scope CSS/font/iframe | Sandbox/block subrequests |
| Internal service still reached in mock | AuthN/AuthZ denies unauthorized action |

## 32. Gherkin Tests for SSRF Egress

```gherkin
Feature: Prevent SSRF using trusted destinations and mandatory egress policy

  Scenario: Approved integration uses a server-owned endpoint
    Given a partner registry is maintained by approved operators
    When a user selects an allowed partner identifier
    Then the application calls only the configured endpoint
    And an arbitrary URL cannot replace that endpoint

  Scenario: Private destination is blocked by egress policy
    Given the isolated worker receives an HTTPS URL
    And its hostname resolves to a private network address
    When the worker asks the broker to connect
    Then the connection is denied before reaching the internal destination
    And a policy decision is auditable

  Scenario: DNS rebinding cannot bypass the actual connection policy
    Given a hostname initially resolves to a test-approved address
    And its actual connect target later becomes a forbidden private IP
    When the socket connection is attempted
    Then the egress boundary rejects the forbidden IP
    And no request reaches the protected internal API

  Scenario: IPv6 is as restricted as IPv4
    Given the workload is denied access to internal destinations
    When a URL resolves to an IPv6 unique-local or link-local address
    Then outbound connection is denied
    And the decision is logged with the effective workload policy

  Scenario: Redirects cannot cross into another trust zone
    Given automatic redirects are disabled for the fetcher
    When a public test endpoint returns a redirect to a private target
    Then the worker does not open the redirected connection
    And no credentials are forwarded to the new origin

  Scenario: Broker failure never opens direct egress
    Given all fetcher sockets must go through an authenticated broker
    When the primary and secondary brokers are unavailable
    Then the fetch job is rejected or queued according to policy
    And no direct Internet or private-network connection is opened

  Scenario: Sensitive credentials remain bound to an approved partner
    Given the server holds a token scoped to a specific partner
    When an unapproved URL or redirect origin is requested
    Then the token is not attached to that request
    And the destination is rejected if outside the integration policy

  Scenario: Internal authorization remains effective
    Given an internal test API requires a service identity and resource scope
    And a simulated caller lacks that authorization
    When a request reaches that API in the controlled lab
    Then the protected operation is denied
    And network reachability does not grant authorization

  Scenario: Nested fetches are confined to the same sandbox
    Given a document renderer handles an untrusted HTML file
    When it attempts to fetch a remote font or image
    Then the subrequest follows the same outbound destination policy
    And resource limits prevent unbounded downloads

  Scenario: Upgrading a partner endpoint requires policy review
    Given an approved partner changes its API hostname
    When the owner proposes a new outbound destination
    Then its identity, DNS/IP behavior, TLS validation and business purpose are reviewed
    And positive and negative egress tests pass before production rollout
```

## 33. STRIDE for SSRF and Outbound Policies

| STRIDE | Scenario | Mitigations |
|---|---|---|
| **Spoofing** | Lookalike partner hostnames; proxy trusting client identity headers | Canonical exact allowlists, identity-aware proxies |
| **Tampering** | DNS rebinding, redirects to other IPs, loosened network rules | Connection-bound validation, redirect policies, IaC/auditing |
| **Repudiation** | Unknown who triggered jobs or edited allowlists | Job traces, workload principals, change tickets |
| **Information Disclosure** | Fetcher reads internal/metadata or sends tokens to unknown public hosts | Egress isolation, credential scoping, response/data controls |
| **Denial of Service** | Workers download huge bodies, retry storms, parser recursion | Timeouts, size/depth caps, quotas, circuit breakers |
| **Elevation of Privilege** | Exploiting backend cloud/admin roles beyond user rights | IAM least privilege, internal AuthZ, network segmentation |

### Sample Threat Statement

> A public URL preview feature accepts URLs from users while its background worker shares an IAM role and VPC network with application data services. If only the `https` scheme is checked without validating DNS/IP at connect time and blocking egress to metadata/private zones, untrusted input can cause the worker to send requests across trust boundaries beyond the caller's permissions. Mitigate via an isolated fetcher, default-deny egress, an authenticated broker, and internal API authorization.

**Never infer confirmed data theft solely from an SSRF vulnerability.** Network, app, identity, and data logs are needed to confirm impact.

## 34. Playbook for Suspected SSRF

### Step 1 — Classify Evidence

- **Attempt:** suspicious input/URL or alert.
- **Connection:** network/proxy logs confirm outbound connections to target.
- **Interaction:** internal API/metadata service received requests and responded.
- **Impact:** proven credential misuse, data exfiltration, or state changes.

These are four distinct tiers; assess severity by verified assets and impact.

### Step 2 — Map Trust Boundaries

Collect request/job IDs, users/tenants, workloads, canonical URLs, DNS records at relevant times, connected IPs, egress rules, route tables, proxy policy versions, redirect chains, and credential scopes. Check IPv6, VPN/peering, `hostNetwork`, and DR paths.

### Step 3 — Containment

- Restrict or temporarily disable untrusted fetching without disabling internal API controls.
- Block direct egress and private/metadata routes from affected workloads.
- Restore owner-verified proxy policies and security groups.
- Down-scope and rotate/revoke credentials proportionate to confirmed exposure.
- Audit internal services receiving requests and log state-changing actions.
- Preserve evidence, restrict viewer access, and redact secrets.

### Step 4 — Recovery

- Fix root causes across URL validation, DNS/redirects/transport, dependencies, or egress policies.
- Verify connected IPs at boundaries and firewall denials.
- Add regression tests for DNS rebinding/redirects/IPv6/special-use ranges and proxy outages.
- Compare before/after telemetry and test legitimate integrations.
- Review IAM rights, exception expirations, network edits, and the incident report.

## 35. Common Misconceptions

**"The inbound WAF blocks SSRF inputs so we don't need an egress firewall."** False. Workers, redirects, parsers, and background jobs initiate network connections outside WAF visibility.

**"Blocking `localhost` is enough."** False. Private, link-local, IPv6, metadata, and many special-use ranges exist.

**"Allowing only HTTPS stops SSRF."** False. TLS secures transport/peers; it does not decide allowed business destinations.

**"Regex checking for `localhost` validates URLs."** False. Domains can resolve to loopback/private IPs, and URLs take many representations.

**"I resolved DNS once and passed the hostname to `HttpClient`, so DNS rebinding is impossible."** False if the socket performs a separate resolution. Enforce at connect time and in the network.

**"Allowlisted domains are always safe."** False. Subdomain delegation, DNS/`CNAME`s, takeovers, or misconfigurations can alter targets.

**"One Kubernetes NetworkPolicy default-deny file is sufficient."** Not guaranteed. CNI support, additive policies, `hostNetwork`, and cloud routes must be checked.

**"NAT gateways automatically filter SSRF."** False. NAT translates addresses/routes; it is not a destination-aware proxy.

**"Private subnets cannot call metadata."** False. Link-local/private routes often remain open.

**"Blocking private IPs prevents token leaks."** False. Unauthorized public hosts can still receive leaked credentials.

**"An internal API returning 403 proves egress blocked it."** False. The request still reached the API; authorization is a separate layer.

**"If the broker fails, fall back to direct Internet to keep uptime."** Not by default; that bypasses all mandatory controls.

**"No proxy logs means no SSRF occurred."** False. Direct sockets, log sampling, and alternate paths create blind spots.

**"All metadata calls are malicious."** False. Cloud agents/SDKs may require them; judge by principal and role.

**"The exact-allowlist Java snippet stops all SSRF attacks."** False. DNS, libraries, connection paths, and firewalls still require governance.

## 36. Outbound Network SSRF Protection Checklist

- [ ] Inventory URL/callback/webhook inputs, background fetchers, PDF/HTML renderers, and network-opening dependencies.
- [ ] Separate **known destinations** from **arbitrary public URLs**; prefer business IDs over full URLs wherever feasible.
- [ ] Standard URL parsing permitting only required schemes/ports, rejecting `userinfo` or unusual protocols.
- [ ] Known hosts use exact canonical allowlists—no substring regexes or overly broad wildcards.
- [ ] Verify domain ownership, `CNAME`s, DNS rebinding, re-resolution, and connected IPs.
- [ ] Classify IPv4/IPv6, mapped addresses, private/link-local/loopback, metadata, and IANA special-use ranges.
- [ ] Actual-connect enforcement rather than disconnected DNS pre-checks.
- [ ] Disable redirects or revalidate every hop completely without forwarding credentials cross-origin.
- [ ] Isolate fetch workers from management, data, metadata, Kubernetes API, and unneeded VPN/peered networks.
- [ ] Least-privilege workload identity/IAM; never share admin roles with public fetchers.
- [ ] Default-deny egress firewalls/CNI/VPC with zero direct fallback bypassing the broker.
- [ ] Egress broker authenticates workloads, restricts `CONNECT`/ports/hosts/IPv4/IPv6, and maintains policy parity in HA.
- [ ] CNI genuinely enforces NetworkPolicies; no additive allow-all or `hostNetwork` bypasses.
- [ ] Private endpoints, NAT, IPv6, DNS resolvers, and route tables audited together.
- [ ] Outbound HTTPS enforces TLS hostname/certificate validation; no trust-all.
- [ ] API tokens, cookies, and mTLS credentials sent only to exact matching audiences/scopes.
- [ ] Response sizes, decompression, timeouts, concurrency, and retries bounded.
- [ ] Parsers/renderers blocked from loading nested remote resources outside the egress sandbox.
- [ ] Internal APIs enforce principal- and resource-based authentication/authorization.
- [ ] Logs capture jobs/workloads/connected IPs/policy decisions without storing unneeded secrets/PII.
- [ ] SIEM/NDR alerts on private/link-local egress, proxy bypasses, DNS anomalies, and unusual metadata calls.
- [ ] Positive tests cover integrations; negative tests cover redirects, DNS rebinding, IPv6, mapped IPs, and proxy failures.
- [ ] Production metadata/admin endpoints never targeted in lab tests without explicit approval.
- [ ] Every exception tracks owner, purpose, CIDR/FQDN scope, expiry, review, and telemetry.
- [ ] Incident playbooks distinguish attempts, connections, interactions, and confirmed impact.
- [ ] Re-review policies whenever HTTP clients, DNS resolvers, cloud networking, proxies, CNIs, or VPNs change.

## Conclusion

**SSRF is a trust-boundary crossing driven by server-side requests.** Untrusted inputs can induce a backend holding broader network privileges than the caller to hit unintended targets. Filtering URL strings or blocking a handful of IPs is therefore insufficient; solutions require **destination governance and independent network egress enforcement**.

For fixed-partner integrations, **map business IDs to operator-managed endpoints**. For unavoidable public URL fetching, isolate an **isolated fetcher**, route through an authenticated egress broker, **enforce DNS/IP rules at the connection boundary**, deny private/link-local/metadata addresses, govern redirects, and bound resources. **Firewalls, segmentation, Kubernetes NetworkPolicy, cloud IAM, VPNs, and internal API authorization** limit blast radius if any layer fails.

Security holds only when operators can prove **where requests go, why they are allowed, which IP sockets actually hit, and what permissions the target enforced**—even during proxy, DNS, or cloud outages.

**Further Reading:** OWASP *Server Side Request Forgery Prevention Cheat Sheet*; OWASP *API Security Top 10*; CWE-918 (*Server-Side Request Forgery*); RFC 3986 (*URI: Generic Syntax*); RFC 9110 (*HTTP Semantics*); RFC 1918 (*Private Internets*); RFC 3927 (*IPv4 Link-Local Addresses*); RFC 4193 (*IPv6 Unique Local Addresses*); RFC 6890 (*Special-Purpose Address Registries*); IDNA RFC 5890 and related standards; RFC 8446 (*TLS 1.3*); NIST SP 800-207 (*Zero Trust Architecture*); Kubernetes NetworkPolicy documentation and cloud provider documentation for egress firewalls, instance metadata, and workload identity. In production deployments, verify DNS resolvers, HTTP client libraries, CNIs, proxies, TLS stacks, and dual-stack routing on your exact versions.
