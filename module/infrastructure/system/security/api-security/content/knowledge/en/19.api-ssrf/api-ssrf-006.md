# Egress Network Policies and Timeouts

## 1. Why Does SSRF Require Outbound Connection Controls?

Server-Side Request Forgery (SSRF) occurs when an API accepts caller-controlled data and uses it to initiate server-side network connections. For example, an endpoint accepts a URL to download an image, test a webhook, fetch document content, or call an integration service. If the server can connect to arbitrary destinations, an attacker can cause it to access internal systems, administrative ports, cloud metadata services, or resources reachable only from the server network.

Application-layer URL validation is necessary, yet insufficient on its own. Between the moment the application checks a hostname and the moment the socket actually connects, DNS rebinding, redirects, or proxy routing changes can occur. An HTTP library might also automatically follow redirects, re-resolve DNS, or pick up an unintended proxy configuration.

Therefore, SSRF defense requires multiple layers:

- The application accepts only permitted schemes, hosts, ports, and business purposes.
- DNS and destination IP addresses are validated against policy.
- Egress proxies, firewalls, or network policies restrict where workloads can connect.
- Actual connections are controlled, including after redirects and DNS re-resolution.
- Timeouts and resource limits prevent a single request from holding connections, threads, or memory indefinitely.
- Logging and monitoring help detect anomalous outbound requests.

Within **SECURITY_API_SECURITY**, outbound controls and timeouts are essential defenses for endpoints capable of fetching URLs, calling webhooks, importing data, or integrating with external services. HTTPS only encrypts the connection; it does not stop the server from connecting to an internal address or an unauthorized endpoint.

After this lesson, learners can:

1. Design egress policies following the default-deny principle.
2. Build allowlists by hostname, protocol, port, and business purpose.
3. Validate DNS A/AAAA records and prevent DNS rebinding.
4. Block redirects, proxy bypasses, and access to internal networks/metadata.
5. Apply per-phase timeouts and overall deadlines.
6. Configure network policies, egress gateways, and connection pool limits.
7. Test, monitor, and operate safe outbound policies.

## 2. Distinguishing URL Validation from Egress Controls

URL validation is an application-layer decision: does the URL match expected formatting and belong to the permitted business destination list? Egress control is a network-layer decision: is the workload actually permitted to open a connection to that IP/port/protocol?

Both layers complement each other:

| Layer | Question | Example Control |
|---|---|---|
| URL validation | Does the URL have an approved scheme, hostname, and port? | Allow only HTTPS to api.partner.example |
| DNS validation | Which addresses does the hostname resolve to? | Reject loopback, private, link-local, or reserved addresses |
| Connection enforcement | Which IP does the socket actually connect to? | Egress proxy/firewall inspects destination IP |
| Network segmentation | Which networks can the workload reach? | Default-deny outbound; open only required destinations |
| Timeout/resource control | How long can a connection hold resources? | Connect timeout, read timeout, total deadline |
| Authorization | Is the caller allowed to request this integration? | Only services with webhook:deliver permission may send |

A syntactically valid URL can still point to a dangerous address. An allowlisted hostname can still resolve to an internal IP. A public IP can still belong to a service outside business scope. Never substitute a single check for the entire policy.

### 2.1. Why Blocking Private IPs Alone Is Insufficient

Blocking private IPs reduces exposure to RFC1918 or loopback, but does not fully solve SSRF:

- An internal service may be exposed on a public IP.
- DNS can change after the application validates it.
- Redirects can point to another host or IP.
- A proxy may resolve hostnames differently from the application.
- A public endpoint can still trigger sensitive actions or incur high costs.
- Special-purpose ranges, IPv6, and metadata addresses can be missed.

Business-scoped destination allowlists and network-layer enforcement are more reliable than a standalone IP denylist.

## 3. Default-Deny Principle for Outbound Traffic

By default, a workload should connect only to destinations required for its job. Not every pod or application server should be allowed to open connections to arbitrary IPs and ports on the internet or internal networks.

A sound egress policy clearly answers:

- Which workload is allowed to connect?
- Which destinations are permitted: hostnames, IPs/CIDRs, service identities, or destination groups?
- Which protocols and ports are permitted?
- What business function does the connection serve?
- Must traffic pass through an egress proxy/gateway?
- Who owns the policy and who approves changes?
- How are policy denials logged and alerted?

### 3.1. Segmenting Workloads by Outbound Need

Never apply one broad outbound policy across the whole system. For example:

| Workload | Needed Destinations | Reference Outbound Permissions |
|---|---|---|
| order-api | Database, message broker, internal inventory service | Only specified internal CIDRs/services and ports |
| image-fetcher | Approved CDNs or image providers | HTTPS via egress proxy, hostname allowlist |
| webhook-delivery | Customer webhook endpoints | HTTPS via proxy with SSRF enforcement |
| report-worker | Object storage and reporting service | HTTPS to specific storage/service endpoints |
| admin-api | Identity provider and audit service | Only required administrative services |

A workload that does not need public internet egress should have internet access blocked. If a service needs to call one partner API, open only that destination rather than opening port 443 to all addresses.

### 3.2. Environment Separation

Development, staging, and production require separate policies. Never let production workloads share broad outbound rules created for test environments.

- Production connects only to approved production endpoints.
- Staging uses dedicated credentials and destinations.
- Development must not have default access to production internal networks.
- Test runners need isolated network sandboxes.
- Policy changes require review and auditing.

### 3.3. Do Not Use Self-Declared DNS Names as Network Identity

A service name or hostname in a request does not prove the actual network target. Network policies usually need enforcement by IP/CIDR, service identity, or platform FQDN capabilities. The application must validate the hostname; the egress layer must enforce the IP address the connection actually reaches.

## 4. Building Destination Allowlists

For features needing external service calls, allowlists should express concrete business targets.

Example:

| Field | Policy |
|---|---|
| Scheme | HTTPS only |
| Host | api.partner.example |
| Port | 443 |
| Path | Only required endpoint groups if application-controlled |
| Redirect | Disabled by default or revalidated per hop |
| DNS result | Only policy-approved addresses |
| TLS | Certificate and hostname verification |
| Timeout | Overall deadline and per-phase timeouts |
| Response | Size and content-type limits |

### 4.1. Prefer Exact Hostnames

Allowlists should use full hostnames like api.partner.example. When multiple subdomains must be permitted, suffix rules must check domain boundaries—for instance, allowing only hostnames ending in .partner.example after proper canonicalization.

Do not use naive string checks like `host.endsWith("partner.example")` without boundary checks; `evilpartner.example` would be mistakenly accepted. Avoid broad wildcards like `*.example.com` unless you control every subdomain and who can create DNS records.

### 4.2. Canonicalize Hostnames Before Comparison

Hostnames must be parsed with a standard URL/URI parser and normalized per IDNA/DNS rules before allowlist matching. Define handling for:

- Letter casing.
- Trailing dots on hostnames.
- Internationalized domain names and punycode.
- IPv4/IPv6 literals.
- User information in URLs.
- Default ports vs. explicit ports.
- Percent-encoded characters or unusual notations.

Reject URLs with userinfo unless required by business logic. Never let callers override the Host header or TLS SNI to differ from the validated hostname.

### 4.3. Restrict Schemes and Ports

Support only necessary schemes, usually HTTPS for external integrations. Never let URL parsers or HTTP clients automatically handle `file:`, `ftp:`, `gopher:`, `jar:`, `data:`, or out-of-contract protocols.

Ports must also be allowlisted. Allow only port 443 if the partner service uses standard HTTPS; if a partner uses a custom port, document and approve that exact port in policy. Never let callers pick arbitrary ports, as this enables scanning admin or internal services.

### 4.4. Bind Allowlists to Features

Avoid a single global allowlist shared across all endpoints. For instance, an avatar loader might only need image CDNs; a webhook tester needs tenant-registered endpoints; an importer might read only from object storage.

Scoping policies per operation minimizes each flow's outbound privileges and makes investigating abuse easier.

## 5. DNS Resolution and IP Address Validation

A hostname can resolve to one or more addresses. DNS validation is essential whenever callers provide URLs or destination policies rely on hostnames.

### 5.1. Inspect All A and AAAA Records

A hostname can return multiple IPv4 (A) and IPv6 (AAAA) addresses. Do not check only the first address and permit the connection. Inspect every address returned by the resolver and define the policy when any disallowed address appears.

For example, if a hostname returns one public IP and one private IP, the client could select the private address depending on ordering or fallback strategy. Strict policies reject hostnames containing any disallowed result, or use a proxy capable of safely checking and selecting destinations.

### 5.2. Block Inappropriate Address Ranges

For public URL-fetching endpoints, typically reject at least:

- IPv4 loopback, e.g., 127.0.0.0/8.
- IPv4 private RFC1918: 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16.
- IPv4 link-local, e.g., 169.254.0.0/16.
- IPv4 unspecified, multicast, broadcast, and disallowed special-purpose/reserved ranges.
- IPv6 loopback ::1/128, unspecified ::/128.
- IPv6 link-local fe80::/10, unique-local fc00::/7, multicast ff00::/8.
- IPv4-mapped IPv6 and notations that can mask IPv4 addresses.
- Cloud metadata addresses and internal destinations defined by deployment architecture.

This list covers critical groups, not the entire special-purpose address registry. Use a trusted IP/CIDR library and maintained policies; never write regexes to classify IPs.

### 5.3. Block Cloud Metadata Endpoints at the Network Layer

Metadata services typically reside at link-local addresses or special cloud-provider addresses. If SSRF reaches metadata, attackers can try to extract workload credentials or configuration data.

Do not rely solely on the application blocking a known metadata URL. You should:

- Block routes to metadata endpoints from workloads that do not need access.
- Enable metadata hardening configurations recommended by the cloud provider.
- Limit permissions on workload identities/instance roles.
- Never grant overly broad cloud credentials.
- Monitor requests targeting link-local or metadata ranges.

### 5.4. Handle IPv4 and IPv6 Uniformly

If only private IPv4 is blocked while IPv6 is ignored, attackers can use IPv6 literals or DNS AAAA records to reach internal networks. Validate both address families, IPv4-mapped IPv6, and how the system selects addresses at connect time.

Never assume environments route IPv6 identically to IPv4. Verify actual routing, firewalls, and cluster/VPC network policies.

## 6. DNS Rebinding and Connect-Time Address Validation

DNS rebinding exploits the fact that a hostname can resolve to one IP at check time and another IP at connect time. For instance, an application checks a hostname and sees a public IP; the HTTP client then re-resolves the hostname and receives an internal IP.

This is a time-of-check/time-of-use (TOCTOU) flaw: the security decision relied on one DNS result while the socket used a different result.

### 6.1. Do Not Just Validate and Let the HTTP Client Re-Resolve

An unsafe flow:

1. Application resolves the hostname.
2. Confirms the returned IP is public.
3. Application passes the original URL to the HTTP client.
4. HTTP client resolves the hostname again.
5. DNS returns an internal IP and the client connects to it.

The initial check fails to bind the final socket.

### 6.2. Enforce Destinations at an Egress Proxy

A dedicated egress proxy can:

1. Receive connection requests by hostname/port.
2. Canonicalize and verify the hostname against an allowlist.
3. Perform A/AAAA resolution itself.
4. Validate IP addresses against policy.
5. Connect directly to the validated IP.
6. Retain the logical hostname for TLS SNI and certificate verification.
7. Apply timeouts, connection limits, and destination logging.
8. Reject redirects or new destinations that have not passed policy.

Critically, the proxy must control the actual IP used to open the socket. If it checks only the hostname and lets another component re-resolve, DNS rebinding remains possible.

### 6.3. Pin Connection Addresses Properly

If implementing pinning in the application, ensure the HTTP client connects to the exact validated IP while still verifying the TLS certificate against the original hostname. Never disable hostname verification or replace SNI with an IP just to pin the address.

Writing custom DNS resolvers/socket factories or rewriting URLs to swap hostnames for IPs easily introduces TLS, proxy, and connection-pooling bugs. For critical systems, using an egress proxy or a library explicitly designed to bind DNS results to connections is easier to govern.

### 6.4. Bound DNS Caching

Overly long DNS caching can retain stale destinations after policies or DNS records change. Overly short caching increases resolver load. Balance TTL, re-resolution, and revocation; regardless of where caching occurs, policy must still be enforced when opening new connections.

## 7. Redirects and Multiple Hops

HTTP redirects can steer a request to a different host than the initial URL. An allowlisted endpoint can return a `302 Location` pointing to `127.0.0.1`, a metadata address, or a disallowed hostname.

### 7.1. Disable Redirects by Default

For caller-controlled URL fetching, disable automatic redirects unless required by business logic. When redirects are needed, the application must process each hop:

1. Parse the new URL.
2. Validate scheme, hostname, port, and path against policy.
3. Resolve DNS and check all addresses.
4. Check the destination at the egress layer.
5. Decrement remaining redirect allowance.
6. Never forward credentials or sensitive headers to a different origin.
7. Enforce the overall deadline across the entire chain.

### 7.2. Limit Hop Counts

If redirects are allowed, set a small, fixed hop cap. Reject loops, overly long redirect chains, HTTPS-to-HTTP downgrades, or unapproved scheme/port changes.

Never reset the total timeout on every redirect. A redirect chain can hold resources far past the expected deadline if each hop gets its own timeout without an overall deadline.

### 7.3. Never Forward Credentials Across Origins

If an outbound request carries an authorization header, cookie, or integration API key, redirecting to another origin can leak credentials. Never forward credentials across origin changes unless explicitly defined by protocol and policy. For webhook deliveries, signing secrets must belong to the specific endpoint/tenant and never be sent to other hosts.

## 8. Proxies and Preventing Egress Control Bypasses

Many HTTP clients honor proxies configured via app settings, environment variables, or system properties. If the application uses a proxy while the workload retains direct network paths, an attacker might bypass the proxy via another client, protocol, or unproxied setting.

### 8.1. Proxies Must Be Real Trust Boundaries

An egress proxy must:

- Authenticate calling workloads.
- Enforce hostname, port, and IP policies.
- Resolve DNS and inspect actual destinations.
- Restrict CONNECT targets for HTTPS.
- Reject disallowed ports and protocols.
- Enforce connection limits and timeouts.
- Log destinations, calling workloads, and policy outcomes.
- Avoid logging credentials or sensitive payloads.

### 8.2. Block Direct Paths

If policy mandates routing all outbound traffic through a proxy, firewalls or network policies must block direct connections from workloads to the internet and disallowed networks. Allow workloads to connect only to the proxy and designated internal services.

Do not treat setting `HTTPS_PROXY` or configuring a proxy in code as enforcement. Callers or libraries might bypass environment variables if the network still permits direct connections.

### 8.3. Handle Proxy Chains Clearly

Do not let a proxy trust arbitrary upstream proxies or client-supplied forwarding headers. Specify which proxies may connect, how workload identity is passed, and how destination IPs/hostnames are determined. Across multi-hop setups, ensure policy executes at a hop capable of observing the real destination.

## 9. Kubernetes NetworkPolicy for Outbound Traffic

Kubernetes NetworkPolicy can restrict L3/L4 egress if the CNI plugin supports NetworkPolicy. A default-deny egress policy prevents workloads from freely opening outbound connections.

Illustrative example: default-deny egress for pods in a namespace, then allow only DNS and one approved service address:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: payments
spec:
  podSelector: {}
  policyTypes:
    - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-and-partner
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: webhook-worker
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - ipBlock:
            cidr: 203.0.113.10/32
      ports:
        - protocol: TCP
          port: 443
```

The address `203.0.113.10/32` belongs to a documentation range for illustration; replace it with an actual approved CIDR. DNS pod and namespace labels must also match the actual cluster.

### 9.1. Limitations of Kubernetes NetworkPolicy

Standard NetworkPolicy primarily governs pods, IPs/CIDRs, protocols, and ports. It does not offer a universal FQDN allowlist in the standard API. When a destination's IP changes via DNS, choose among these approaches:

- A CNI supporting FQDN policies with proper DNS-aware enforcement.
- An egress gateway/proxy enforcing hostname allowlists and IP validation.
- Using managed endpoints with stable IPs.
- Using a service mesh/egress gateway with destination policies.

Avoid automatically updating CIDRs from DNS without validation, auditing, and race-condition handling.

### 9.2. Controlled DNS Access

Pods need DNS to resolve service names. Open UDP/TCP 53 only to designated resolvers. If DNS routes through a node-local DNS cache or another address, the policy must match actual cluster topology.

DNS queries are also outbound traffic and can be abused to exfiltrate data via domain names. For high-risk workloads, consider DNS logging, resolver restrictions, and monitoring anomalous queries.

### 9.3. Policies Are Additive

In Kubernetes, multiple NetworkPolicies selecting the same pod generally combine additively for egress permissions. One default-deny policy cannot override another policy granting broad outbound access. Audit all policies matching a pod and verify with real traffic tests.

NetworkPolicy enforcement also depends on the CNI; applying YAML successfully does not by itself prove the dataplane enforces rules properly.

## 10. Egress Gateways, Firewalls, and Network Segmentation

For workloads calling multiple external services, an egress gateway centralizes policy and logging. Cloud firewalls/VPC security controls add perimeter restrictions.

### 10.1. Egress Gateways

An egress gateway can provide:

- FQDN/IP destination allowlists.
- DNS resolution and IP validation.
- TLS or CONNECT policies.
- Per-workload identities and quotas.
- Timeouts and connection limits.
- Centralized auditing and metrics.

Applications should be allowed to connect only to the gateway. Deploy the gateway with redundancy and adequate capacity so it does not become a bottleneck or single point of failure.

### 10.2. Firewalls and Security Groups

In cloud/VPC setups, use outbound firewall rules or security group egress rules to constrain CIDRs and ports. Some default security groups permit all egress; inspect and narrow them to match actual needs.

IP/port firewalls do not replace hostname validation. When partner IPs change, policies need a controlled update workflow. Never open `0.0.0.0/0:443` to workloads accepting arbitrary URLs if the goal is mitigating SSRF.

### 10.3. Separating Application and Management Networks

Internet-facing workloads must not have default network paths to control planes, management subnets, database admin ports, or metadata services. Segment networks and identities so compromising an application does not automatically expose sensitive zones.

## 11. Protecting Metadata and Internal Services

SSRF is often critical because servers can access resources unreachable by public callers.

Destinations to consider:

- Cloud instance/workload metadata.
- Kubernetes API server and control-plane endpoints.
- Internal admin dashboards.
- Databases, caches, message brokers, and management ports.
- Service discovery, metrics, and debug endpoints.
- Loopback listeners and Unix/socket bridges exposed over proxies.
- Internal DNS names or service VIPs.

### 11.1. Metadata Protection

Do not let arbitrary URL-fetching workloads reach metadata. Block network paths to metadata endpoints via firewalls/network policies; enable cloud-provider metadata protections; limit role/identity scopes and credential privileges.

If the platform supports requiring special tokens/sessions for metadata access, enable it per provider guidance. This is a supplemental layer, not a reason to permit SSRF toward metadata.

### 11.2. Internal Services Are Not Public Destinations

If an integration legitimately needs an internal service, grant explicit permissions for that specific service identity, operation, and port. Do not let a URL-fetching endpoint access the entire private network just because a few valid integrations are internal.

Separate the functions: internet-fetching APIs use public egress policies; internal flows use dedicated clients/services with distinct authorization. Avoid sharing a broadly privileged proxy across both unless policies distinguish them strictly.

### 11.3. Limiting Workload Privileges

Even if SSRF bypasses one network control layer, workload identities should carry least privilege. Metadata roles, service accounts, and credentials must never possess cloud-wide or cluster-wide admin rights.

Defense in depth reduces impact if a destination is reached unexpectedly.

## 12. Per-Phase Connection Timeouts

A single timeout is rarely enough. An outbound request spans multiple phases, each capable of stalling or holding resources.

| Phase | What to Limit | Example |
|---|---|---|
| DNS resolution | Time for resolver to respond | DNS deadline |
| Connection pool acquisition | Wait time for an idle connection | Pool acquire timeout |
| TCP connect | Socket establishment time | Connect timeout |
| TLS handshake | TLS negotiation time | Handshake timeout |
| Request write | Time to transmit request body | Write timeout |
| Response headers | Wait time for first response headers | Response/header timeout |
| Response read | Gap between reads or total body read time | Read/idle timeout |
| Total operation | End-to-end flow from start to finish | End-to-end deadline |

### 12.1. DNS Timeout

Resolvers can be slow or unresponsive. If DNS lookups lack a deadline, requests can tie up threads or event loops longer than expected.

Some HTTP clients use the OS resolver and expose no dedicated DNS timeout in high-level APIs. When strict control is required, use a deadline-aware resolver or delegate DNS to a policy-enforcing egress proxy. Never assume connect timeout covers DNS lookup time across all clients.

### 12.2. Connect Timeout

Connect timeout bounds TCP connection setup. It prevents holding requests too long when destinations fail to respond or routes blackhole packets.

Do not set it overly high for synchronous endpoints. Base thresholds on normal network latency and dependency SLAs. For public internet targets, account for internet latency while still enforcing a hard cap.

### 12.3. TLS Handshake Timeout

Completing TCP does not guarantee the TLS handshake finishes. Peers can stall or hang mid-handshake. Enforce a dedicated limit or ensure the total deadline covers the handshake.

Never disable certificate validation or hostname verification when timeouts occur. A timeout is a connectivity failure, not a reason to downgrade TLS security.

### 12.4. Response and Read Timeouts

Response timeout bounds waiting for a response; read timeout can bound intervals between reads. A server can drip one byte periodically to evade idle timeouts, so an overall operation deadline is still required.

Distinguish waiting for response headers from reading the body. Some libraries complete the future once headers arrive and hand back a separate body stream; request timeouts may not automatically cover every stream read. Verify the semantics of your client library.

### 12.5. Total Deadline

The total deadline caps the entire operation, spanning DNS, pool wait, connect, TLS, request/response, and permitted redirects. Compute deadlines with a monotonic clock and propagate remaining budgets to downstream steps.

If a request has 500 ms remaining in its deadline, a downstream call should not set its own 5-second timeout. Each dependency receives the remaining time budget rather than resetting the clock at each hop.

## 13. Combining Timeouts with Connection Pools and Concurrency

HTTP clients typically pool connections to reuse TCP/TLS sockets. Unbounded pools can hold too many sockets; overly small pools or unbounded queues can stall requests.

Configure:

- Maximum total connections.
- Maximum connections per destination/route.
- Maximum pending acquisition requests.
- Pool acquire timeout.
- Idle connection timeout.
- Maximum connection lifetime.
- Connection eviction and DNS refresh behavior.
- Response body size and maximum concurrent requests.

### 13.1. Bounding Pending Queues

When a pool is full, requests must not queue indefinitely. Capping queue size and wait times propagates backpressure to callers. Reject early with an appropriate error when queues fill up instead of letting memory grow unchecked.

### 13.2. Connection Reuse and DNS Policy

An already open connection can remain reusable after DNS records change. Define policies for when allowlists or DNS mappings are revoked: must the pool close old connections, what is the maximum connection lifetime, and does the egress gateway enforce policy per connection or only on new opens?

### 13.3. Response Body Limits

A valid destination can still return a huge body or infinite stream. Enforce byte limits while reading, time limits, decompression limits, and accept only required media types.

Do not rely solely on `Content-Length`; responses can stream or omit the header. Byte counters must track actual bytes received.

## 14. Retries, Redirects, and Timeout Budgets

Retries help overcome transient network glitches, yet they can also amplify load or cause duplicate business execution.

### 14.1. Retry Only When Semantics Are Safe

- GET/HEAD can usually be retried if the operation is genuinely safe and idempotent.
- PUT/DELETE require reviewing actual semantics and implementation.
- POST must not be blindly retried without an idempotency key or deduplication mechanism.
- Never retry policy errors such as denied destinations, invalid hostnames, or invalid TLS certificates.
- Never retry continuously when DNS/egress policies reject a destination.

### 14.2. Exponential Backoff and Jitter

When retries are allowed, use capped exponential backoff with jitter so workers do not retry in lockstep. Set a maximum retry count and keep the total retry budget inside the overall deadline.

For instance, delays might escalate as 100 ms, 200 ms, 400 ms plus jitter; exact numbers depend on SLAs. Never reset the total deadline on each retry.

### 14.3. Retries Must Not Bypass Policy

Every new connection attempt must continue passing through egress enforcement. Never keep a direct-connection fallback when the proxy fails. If the policy store is unavailable, behavior must follow the defined fail-closed or degraded mode.

### 14.4. Redirects Are Not Retries

A redirect instructs moving to another resource; a retry repeats the same operation. Never share one automatic mechanism for both. Every redirect must undergo destination validation; every retry must respect deadlines and idempotency semantics.

## 15. Example Timeout Configuration in Java

`java.net.http.HttpClient` supports setting connect timeout, redirect policy, and per-request timeouts. Basic configuration example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

public final class OutboundClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public HttpRequest buildRequest(URI approvedUri) {
        return HttpRequest.newBuilder(approvedUri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();
    }
}
```

This snippet illustrates configuring connect timeout, request timeout, and disabling automatic redirects. It does not implement destination allowlisting, block private IPs, or replace an egress firewall/proxy.

### 15.1. Bounding Response Bodies

When reading responses from external destinations, use streaming or a `BodySubscriber` with a byte counter to abort upon exceeding the cap. Never read an unbounded body into memory before checking size.

With `BodyHandlers.ofInputStream()`, the response may complete once headers arrive and return the body stream to the application. Do not assume `HttpClient` request timeout automatically bounds the entire stream consumption duration. Enforce a separate read deadline/idle timeout and an overall deadline covering body consumption.

### 15.2. DNS and Destination Enforcement

High-level `HttpClient` does not offer a simple built-in API to bind every checked DNS result to the final socket across all environments. Where SSRF risk is high, enforcing destination policies at the egress proxy/network layer is essential. The application must still validate URIs and keep redirects disabled.

### 15.3. TLS Must Always Verify the Peer

Never disable certificate validation or hostname verification to work around connection errors. Use proper trust stores, verify the allowlisted endpoint's hostname, and manage certificates systematically. Never replace hostnames with IPs in URLs if doing so breaks SNI/hostname verification.

## 16. Policy Governance and Configuration Changes

Egress allowlists are security configuration and must be managed as code.

A change workflow can include:

1. The API owner defines the outbound need and exact destination.
2. Specify hostname/IP, port, protocol, environment, and purpose.
3. Verify the destination belongs to an approved partner/service.
4. Assess risks if the destination is compromised or DNS changes.
5. Review the policy and workload privileges.
6. Deploy per environment.
7. Test both allow and deny paths.
8. Monitor logs/metrics post-deployment.
9. Periodically prune unused rules.

Never add `0.0.0.0/0` or entire private CIDRs just to fix a connectivity error. If a dependency changes IPs, prefer an FQDN-aware proxy or manage CIDR lists with an owner, authoritative source, and update schedule.

### 16.1. Fail Closed vs. Degraded Mode

Define behavior when the egress proxy, DNS policy service, or policy store is unavailable:

- **Fail closed:** reject new outbound traffic when destinations cannot be verified. Appropriate for high-SSRF-risk flows.
- **Degraded mode:** permit only cached, still-valid destinations within strict boundaries.
- **Fail open:** skip enforcement when the policy service fails; high risk and generally inappropriate for caller-controlled URLs.

Never fall back automatically to direct internet access when a proxy fails. Fallback paths can nullify all SSRF controls.

## 17. Logging, Monitoring, and Detecting Anomalous Outbound Traffic

Outbound logs should clarify which workload connected where and which policy made the decision, without exposing credentials or sensitive payloads.

Useful fields:

- Verified workload/service identity.
- Operation or endpoint initiating outbound traffic.
- Canonicalized destination hostname.
- Actual destination IP and port at an appropriate granularity.
- Protocol/scheme.
- Egress policy ID and allow/deny outcome.
- DNS result category without necessarily retaining raw sensitive data.
- Redirect count and destination changes, if any.
- Connect/TLS/response/read durations.
- Timeout phase and error category.
- Response byte count.
- Correlation/trace ID.

Do not log URLs with query strings containing tokens, signed URLs, API keys, Authorization headers, cookies, or sensitive response bodies. Log redacted hosts/paths and policy outcomes instead.

### 17.1. Metrics and Alerts

Track:

- Allowed/denied outbound connections by workload and policy.
- Requests attempting to reach loopback, private, link-local, or metadata ranges.
- DNS resolution failures and hostnames returning forbidden addresses.
- Blocked redirects.
- Proxy bypass attempts or direct egress denials.
- Per-phase timeouts: DNS, pool, connect, TLS, response, read, total.
- Connection pool saturation and pending queue depth.
- Outbound request rate, response bytes, and p95/p99 latency.
- Retry rates and dependency errors.

Alert when a workload suddenly connects to many new hostnames, unusual ports, internal IPs, or metadata ranges, or when timeouts/retries spike rapidly.

### 17.2. Distinguishing Policy Denials from Dependency Failures

`EgressDenied` means policy disallowed the destination. `ConnectTimeout` means the connection did not complete in time. `TLSValidationFailed` indicates the peer failed TLS verification. Classify these errors separately so operations teams do not widen allowlists merely to mask a DNS or certificate issue.

## 18. Testing Egress Policies and Timeouts

Tests must traverse the real network path from the workload through proxies/firewalls to destinations. Unit-testing a URL validator does not prove egress policies are enforced.

### 18.1. Destination Allowlist Tests

- Permitted hostname and correct port connect successfully.
- Disallowed hostname is rejected.
- Lookalike hostname on a different domain is rejected.
- Unsupported scheme is rejected.
- Disallowed port is rejected.
- URL with userinfo or ambiguous authority is rejected.
- Out-of-policy IP literal is rejected.
- IDN/trailing-dot hostnames canonicalize consistently.
- DNS with both A and AAAA records is fully checked.

### 18.2. SSRF and DNS Tests

In a controlled test environment:

- Hostnames resolving to loopback/private/link-local are rejected.
- DNS returning public initially and private subsequently fails to bypass enforcement.
- IPv6 loopback, ULA, and IPv4-mapped IPv6 are handled accurately.
- Metadata endpoints are unreachable from unauthorized workloads.
- Redirects from allowed hosts to forbidden hosts/IPs are blocked.
- Overly long redirect chains or HTTPS downgrades are rejected.
- Proxies cannot be bypassed with direct connections.
- No out-of-policy outbound routes exist.

Never test against production metadata or real internal systems without explicit scope and authorization. Use mock resolvers, test servers, and network sandboxes.

### 18.3. Timeout Tests

- Slow or unresponsive DNS resolver.
- Blackholed TCP connect.
- TCP connects successfully, but TLS handshake hangs.
- Server returns no response headers.
- Server drips response body byte by byte.
- Server holds connection open without sending further data.
- Response body exceeds byte limit.
- Pool exhausted and pending queue full.
- Redirect chain consumes nearly the entire deadline.
- Retries stay within total deadline.
- Proxy failure does not trigger direct egress fallback.

### 18.4. Network Policy Tests

- Pods cannot connect to destinations outside the allowlist.
- DNS traffic reaches only permitted resolvers.
- Only workloads with matching labels/identities receive egress rules.
- Another NetworkPolicy does not accidentally open broad egress.
- CNI actually enforces rules on the dataplane.
- Gateway or policy-store failures follow the designed fail mode.

## 19. Common Design Mistakes

1. **Validating URLs only in the application.** Final sockets can still connect to different IPs after DNS re-resolution.
2. **Blocking only RFC1918 IPv4.** Misses IPv6, link-local, loopback, special-purpose, and metadata ranges.
3. **Allowlisting hostnames without checking DNS results.** Hostnames can point to disallowed addresses.
4. **Checking DNS once and letting the client re-resolve.** Opens a DNS rebinding window.
5. **Allowing automatic redirects.** Redirects can steer requests to other hosts/IPs.
6. **Trusting proxy config in environment variables.** Workloads can bypass proxies if direct egress remains open.
7. **Default-allow outbound.** A single SSRF can reach nearly any service visible to the workload.
8. **Restricting only to port 443.** HTTPS does not guarantee the destination is safe.
9. **Failing to block metadata at the network layer.** SSRF can reach workload credentials.
10. **Not segmenting workloads.** Overly broad network access enlarges blast radius.
11. **Setting only a connect timeout.** DNS, TLS, response bodies, or pool waits can still hold resources.
12. **Lacking a total deadline.** Cumulative phases/redirects/retries drag requests out.
13. **Unbounded retries.** Causes retry storms and load amplification.
14. **Unbounded pools or pending queues.** Outbound traffic exhausts sockets and memory.
15. **Unbounded response bodies.** Even valid destinations can return massive payloads.
16. **Disabling TLS hostname verification.** Turns misconfigurations into MITM vulnerabilities.
17. **Creating NetworkPolicies without testing the CNI.** YAML exists, yet the dataplane may not enforce as expected.
18. **Widening allowlists when timeouts occur.** Timeouts warrant investigating DNS, routes, proxies, or dependencies before granting broader access.

## 20. Design and Implementation Checklist

Before promoting an outbound feature to production, verify:

- [ ] Workload has a clear outbound need and an accountable owner.
- [ ] Egress is default-deny; only required destinations are opened.
- [ ] URLs permit only allowlisted schemes, hostnames, and ports.
- [ ] Hostnames are canonicalized prior to comparison.
- [ ] DNS A and AAAA records are checked; secondary addresses are not skipped.
- [ ] Loopback, private, link-local, multicast, reserved, and metadata targets are blocked per policy.
- [ ] Actual socket destination IPs are enforced at the proxy/firewall/network layer.
- [ ] DNS rebinding and re-resolution are mitigated.
- [ ] Redirects are disabled by default or every hop is revalidated.
- [ ] Credentials are never forwarded to different origins.
- [ ] Proxies cannot be bypassed via direct egress.
- [ ] Kubernetes NetworkPolicy/CNI/firewalls are tested on the dataplane.
- [ ] Workloads lack unnecessary network access to databases/admin/control planes.
- [ ] DNS, pool acquire, connect, TLS, response, read, and total timeouts are configured.
- [ ] Total deadline propagates across dependencies, redirects, and retries.
- [ ] Connection pools, pending queues, concurrency, and response sizes are bounded.
- [ ] Retries enforce idempotency, backoff, jitter, and retry budgets.
- [ ] TLS certificate and hostname verification remain enabled.
- [ ] Logs capture workload, destination, policy result, and timeout phase without leaking secrets.
- [ ] Alerts exist for metadata/private IP attempts, proxy bypasses, timeouts, and anomalous outbound spikes.
- [ ] End-to-end tests traverse the real egress path, not just URL-parser unit tests.

## 21. Conclusion

Egress network policies and timeouts form essential complementary defense layers alongside URL validation for SSRF prevention. Applications must constrain schemes, hostnames, ports, and redirects; DNS/IP policies must validate both A and AAAA records and block disallowed addresses; network layers or egress proxies must control the actual destination IP each socket connects to.

Default-deny principles, workload segmentation, metadata blocking, and preventing proxy bypasses shrink the network surface reachable via SSRF. Per-phase timeouts, total deadlines, connection pool caps, response size caps, and retry budgets ensure outbound connections cannot consume unbounded resources.

A reliable design must be tested through the actual gateways, proxies, firewalls, and workload runtimes. When URL validation, DNS enforcement, network policies, timeouts, authorization, and monitoring work together, APIs sharply reduce the risk of turning servers into proxies reaching out-of-scope systems.
