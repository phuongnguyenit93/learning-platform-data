# Domain and Destination Allowlists in Egress Control and Data Loss Prevention

**Domain and destination allowlists** are mechanisms that permit workloads or users to initiate outbound connections only to **vetted destinations**, based on **source identity, destination, protocol, port, business purpose, and security context**. This is a critical layer of defense in **egress control**: when a workstation, server, container, or application is compromised, an attacker should not have an arbitrary path to connect to any Internet host, internal server, or remote command-and-control infrastructure.

In the **Egress Controls and Data Loss Prevention** chapter of the **SECURITY_NETWORK_SECURITY** module, allowlists integrate **network segmentation, firewalls, VPNs, IDS/IPS, DNS security, TLS, connection authentication, Zero Trust, cloud networking, and traffic monitoring**. A domain allowlist helps govern *which named services may be called*; a destination allowlist can govern *which addresses, ports, services, endpoints, or identities*; DLP (Data Loss Prevention) controls *which data is permitted to go there*. These three questions are closely related but not equivalent.

**Core principle:** a domain name or IP being on an allowlist **does not by itself prove the transmitted content is legitimate**, and a connection to TCP/443 **does not by itself prove it is HTTPS to the right partner**. You must verify the exact layer where the policy enforces, potential bypasses, and real operational evidence.

Domains under `.example` and IP addresses in documentation ranges are illustrative only; configurations labeled *pseudopolicy* are not vendor configs ready for direct deployment. Tests are intended only for labs/staging or authorized systems; do not disrupt production, do not probe third-party servers, and do not log real secrets.

## 1. Learning objectives

After studying this lesson, learners can:

1. Define an egress allowlist by **source workload → destination → protocol/port → identity/conditions**.
2. Distinguish **domain/FQDN, DNS answer, IP/CIDR, service endpoint, TLS SNI, HTTP Host, URL/path, and service identity**.
3. Show why DNS filtering, IP firewalls, and forward proxies have **different enforcement capabilities**.
4. Design **default-deny** with narrow exceptions governed by owner, environment, lifecycle, and evidence.
5. Understand **DNS caching, TTL, CNAME, multiple A/AAAA records, CDNs, split-horizon DNS, DNS rebinding**, and IP changes.
6. Identify risks from **wildcards, domain takeover, domain fronting, redirects, shared hosting, DoH/DoT, ECH, QUIC/HTTP/3, and hardcoded IPs**.
7. Combine **egress gateways/forward proxies, CNI/NetworkPolicy, firewalls, private endpoints, cloud IAM, and applications**.
8. Analyze **SSRF, metadata access, data exfiltration**, and cases where a legitimate destination becomes an intermediary channel.
9. Design logs/metrics, positive/negative tests, rollouts, exception management, and incident runbooks.
10. Explain that an **allowlist reduces network paths**, whereas DLP and authorization are complementary layers controlling data purpose and content.

## 2. Allowlist concept: an allowlist is a context-aware decision

An allowlist should not be just a list of domain names. An entry is meaningful when it clearly answers:

- **Who can go?** Source workload/namespace/service account, user, device posture, or subnet.
- **To where?** An FQDN, a service identity, a private endpoint, an IP/CIDR, or a vetted destination group.
- **How?** TCP/UDP protocol, port, and HTTP method/path when the device has L7 capability.
- **For what purpose?** Calling a payment API, syncing telemetry, fetching updates, backing up, or accessing SaaS.
- **Under what conditions?** Prod/Dev environment, authenticated identity, valid TLS server, active approval.
- **How is it recorded?** Allow/deny event, request metadata, approver, and expiration timestamp.

An intent rule can be expressed as:

\[
\operatorname{Allow}(f) =
\operatorname{ApprovedSource}(f)\land
\operatorname{ApprovedDestination}(f)\land
\operatorname{ApprovedProtocol}(f)\land
\operatorname{SecurityConditions}(f)
\]

This is a **design model**, not a formula every firewall can fully execute. An L3/L4 ACL does not know end-user identity or HTTP paths; a DNS filter does not know full connection state; an L7 proxy can see hostname/URL but must handle TLS, authentication, and bypasses.

### 2.1. Default-deny and explicit allow

- **Default deny:** anything unapproved has no outbound path at enforcement points.
- **Explicit allow:** each exception is granted for the exact source, destination, and protocol/port.
- **Deny-by-default does not mean deny everything:** you must inventory DNS, time sync, identity, certificate renewal, package mirrors, cloud APIs, monitoring, and applications.
- **Least privilege:** grant exactly what is needed; do not open 0.0.0.0/0:443 just because an app needs one API over HTTPS.
- **Time-bound exceptions:** grant temporarily when required by the business and expire automatically per an approved workflow.

### 2.2. A rule without an owner is technical debt

An allowlist entry without an owner/purpose/expiry tends to linger after a vendor changes domains, a project shuts down, or an environment is repurposed. The attack surface then grows with no one knowing whether the rule is still required.

## 3. Destination layers that can be allowlisted

| Destination object | Hypothetical example | Device capable of enforcing | Blind spots |
|---|---|---|---|
| **Domain/FQDN** | api.billing.example | DNS filter, FQDN-aware CNI, proxy | DNS answers change; domain does not validate payload |
| **Single IP** | 198.51.100.25/32 | Firewall, ACL, NetworkPolicy ipBlock | Shared IPs, address changes, lacks hostname identity |
| **CIDR** | 203.0.113.0/28 | Router, firewall, cloud SG/NACL | May contain multiple services/tenants |
| **Protocol/port** | TCP/443 | L4 firewall | Does not automatically verify HTTPS hostname |
| **HTTP Host + URI** | https://api.billing.example/v1/invoices | Capable L7 proxy/API gateway | TLS visibility, redirects, host spoofing |
| **TLS server identity** | Valid certificate SAN for api.billing.example | TLS client/proxy verification | Does not replace app authorization |
| **Workload/service identity** | Service account/P2P principal | Mesh mTLS, IAM, policy engine | Does not automatically know if user/tenant is allowed to read |
| **Private endpoint** | Cloud object storage private interface endpoint | Cloud endpoint policy + routes + IAM | Bypasses Internet gateway if uninventoried |
| **DNS category** | Corporate resolvers / approved business domains | DNS security service | Direct IPs, DoH/DoT, caches can take other paths |
| **Egress proxy target** | proxy.corp.example:3128 | NetworkPolicy/SG and proxy auth | If direct paths stay open, proxy is optional |

**A destination can span multiple layers simultaneously.** A well-designed partner API may require *workload X → proxy Y → FQDN Z:443 → TLS server identity Z → permitted HTTP path → properly scoped token*.

## 4. Egress flow and policy enforcement points

~~~mermaid
flowchart LR
    A[Workload / Pod / Device] --> D[Managed DNS Resolver]
    A --> F[CNI / Host Firewall]
    F --> P[Authenticated Egress Proxy]
    P --> G[Cloud Firewall / NAT]
    G --> X[Approved External Service]
    F -.Blocked direct access.-> X
    D -.DNS logs.-> S[Security Monitoring]
    P -.Policy decision logs.-> S
    G -.Flow/NAT logs.-> S
    A -.Application audit.-> S
~~~

A secure design must answer:
1. **Can the source bypass the proxy?** If a direct Internet route exists, the HTTPS_PROXY environment variable is not enough.
2. **Is DNS forced through a managed resolver?** DoH/DoT and hardcoded IPs can evade DNS filtering.
3. **Which FQDN/SNI/HTTP Host does the proxy use to decide?** Does it verify TLS and server identity?
4. **Which source IP does the cloud firewall see?** If SNAT has occurred, the firewall only sees the gateway/worker node IP.
5. **Does IPv6 use the same egress path and enforcement?**
6. **Are return paths, NAT, and stateful firewalls aligned?**
7. **Are there private endpoints or alternate VPN/peering paths bypassing monitoring?**

### 4.1. Egress control differs from ingress control

If a service can receive HTTPS from clients while under default-deny egress, it can return responses over already permitted connections without having permission to **initiate new connections** to the Internet. This behavior depends on connection tracking/datapaths. Do not open broad outbound access merely because incoming HTTPS needs replies.

### 4.2. Network segmentation is still required

Both Dev and Prod using internal domains does not mean all Dev→Prod flows are allowed. Segmentation by source/destination workload and app authorization are needed. A shared proxy permitted to reach Prod can become a **pivot** if it does not authenticate callers.

## 5. Domain, FQDN, DNS answer, and destination IP: distinguish accurately

- **Domain name:** a name in the DNS namespace; e.g., billing.example.
- **Fully Qualified Domain Name (FQDN):** the complete name, e.g., api.billing.example.
- **DNS answer:** data from the resolver, potentially including CNAME and A/AAAA; has a cache lifetime.
- **Destination IP:** the actual address a socket connects to from the perspective of a given hop.
- **SNI:** the server name provided by a TLS client during the handshake, when present and observable.
- **HTTP Host/authority:** the host name requested by the HTTP client; can differ from SNI/IP and can be spoofed if unverified.
- **URL:** scheme, authority, path, query; only an L7 engine in the proper position can govern path/query.
- **Server certificate:** the mechanism for verifying TLS server identity when the client/proxy performs hostname verification.
- **Cloud service identity/endpoint:** the logical identifier of an API/resource with its own IAM or endpoint policy.

### 5.1. One domain can have multiple IPs

~~~text
api.billing.example
  -> CNAME edge.billing-cdn.example
  -> A     198.51.100.25
  -> A     198.51.100.26
  -> AAAA  2001:db8:abcd::25
~~~

These IPs and names are from documentation space and are illustrative only. Real addresses vary by region, CDN, load, time, and resolver. Writing a firewall rule for **one IP observed today** can break the application tomorrow or create an overly broad allowlist if an entire large CDN range is used.

### 5.2. One IP can serve multiple domains

A CDN or shared hosting endpoint can serve dozens or thousands of domains on the same IP. If a firewall allows 198.51.100.25:443, then **at L3/L4**, many domains sharing that IP can pass through — unless a proxy or stronger destination check is in place. Do not call an "IP allowlist" an "exact domain allowlist."

### 5.3. Right domain, wrong server

DNS caching/hijacking, proxy misconfiguration, or network redirection can route requests to a different address. **TLS hostname verification** helps applications verify that the certificate matches the target name and a trusted chain; disabling certificate verification makes a domain allowlist significantly weaker. TLS verification also does not replace application-level access control.

## 6. DNS lifecycle: TTL, caching, and dynamic IPs

An FQDN-aware enforcement point typically needs to know how a domain maps to a target; the mechanism varies by DNS proxy, firewall, or service.

### 6.1. Stages

~~~mermaid
sequenceDiagram
    participant A as Application
    participant D as Approved DNS Resolver
    participant E as Egress Policy Engine
    participant S as External Service
    A->>D: Resolve api.billing.example
    D-->>A: A / AAAA answers + TTL
    D-->>E: Observed approved DNS mapping (when supported)
    A->>E: Connect to destination IP:443
    E-->>A: Policy allow or deny
    E->>S: Forward allowed connection
    S-->>A: Response on approved path
~~~

The diagram is **logical**. Not every policy engine has a channel to receive DNS answers; a DNS-aware CNI may use its own DNS proxy, while an explicit HTTP proxy may resolve the destination itself. You must understand *who resolves*, *who caches*, and *who decides*.

### 6.2. TTL is not a guarantee of a stable IP

A 60-second TTL record does not guarantee all clients refresh at that exact mark: caching exists in the application, OS, stub resolver, service mesh, and proxy. Conversely, short TTLs can cause IP/policy churn. Test cache hits/misses, retries, and changing records.

### 6.3. CNAME and chain of trust

Policy for api.billing.example must define semantics when an FQDN points through CNAME/CDN:
- Does the engine follow the CNAME chain?
- Is the mapping scoped only to the **allowed domain**, or does it inadvertently grant access to all CDN IPs?
- Does the IP address in the response fall within private/internal/link-local ranges?
- Are HTTP redirects after DNS resolution re-checked?

### 6.4. DNS rebinding and TOCTOU

A **URL-fetching** application might validate a domain initially and then connect to an IP resolved at a different moment (*time-of-check vs time-of-use*). If the DNS answer changes to an internal/metadata address or redirects through another domain, an allowlist without connection binding can be bypassed.

Defenses:
- Verify the domain and the **actual address used for the socket** at a controlled point.
- Include rules blocking unauthorized internal/link-local/loopback addresses.
- Re-validate after redirects; control protocol/scheme.
- Use a trusted egress proxy to manage resolution + connection.
- Do not rely solely on URL regexes and let the application open arbitrary connections itself.
- Keep TLS server-name validation and auditing intact.

## 7. Wildcards, subdomains, and domain ownership

Wildcards are a shortcut that easily expands permissions unintentionally.

### 7.1. Scope comparison

| Policy intent | Risk |
|---|---|
| Only api.billing.example | Narrow scope; requires owner and change management |
| Hostnames *.billing.example | Includes subdomains per engine semantics; may add unintended destinations |
| All *.example | Very broad; easily mixes environments or third parties |
| Both billing.example and *.billing.example | Must verify whether wildcard includes the apex domain |
| Suffix "example" via string matching | Can match unintended domains if label boundaries/normalization are unchecked |

**Wildcard semantics are inconsistent across DNS firewalls, proxies, CNI FQDN policies, and URL matchers.** Some engines treat wildcards as single-level; others treat them as multi-level. Test concrete examples.

### 7.2. Subdomain takeover risk

If a company leaves a DNS record pointing to a decommissioned third-party service without deleting the record, an allowed domain/subdomain could be claimed by another party to serve content under certain conditions. You need to:
1. Manage domain owners and DNS record lifecycles.
2. Delete stale CNAME/A records when services are retired.
3. Verify vendor tenancy/claim processes.
4. Periodically review wildcard exceptions.
5. Never rely solely on a domain allowlist to authenticate business transactions.

### 7.3. IDN, uppercase, and trailing dots

Domain names can be represented as **Internationalized Domain Names** in Unicode or punycode A-labels. Policy matching should apply canonical normalization, handle case-insensitivity, trailing dots, and exact domain labels properly. **Do not use substring matching**: allowing api.billing.example does not mean allowing api.billing.example.attacker.example.

## 8. TLS SNI, HTTP Host, certificates, and domain-fronting risk

### 8.1. TLS SNI

**Server Name Indication (SNI)** lets a client indicate the server name in the TLS ClientHello across many TLS connections. Some firewalls/egress proxies use SNI to enforce FQDN policies when observable. However:
- SNI **does not mean the certificate has been verified**.
- SNI is client-supplied data and can be spoofed.
- SNI and HTTP Host/authority can differ.
- Some connections omit SNI or use IP literals.
- ECH can conceal the real name needed for classification.

### 8.2. HTTP Host / :authority

HTTP/1.1 uses the Host header; HTTP/2/HTTP/3 use the **:authority** pseudo-header. If a proxy decrypts HTTP, it can inspect host, path, and method. Still, policy must bind **destination identity** rather than trusting a single header in isolation.

### 8.3. Domain fronting and mismatches

A client can send different values in **destination IP, TLS SNI, and HTTP authority**. If enforcement inspects only one of those fields and an upstream CDN uses flexible routing, policy may fail to reflect the true target. To mitigate risk:
- Enforce consistency across **CONNECT target, SNI, HTTP Host/authority, and verified server identity** where supported.
- Reject or handle per policy when target names mismatch, rather than allowing by default.
- Do not grant overly broad CDN shared-IP ranges when the business needs only one hostname.
- Use a proxy with proper hostname allowlists and TLS validation.
- Log mismatch events without logging raw tokens.

### 8.4. TLS interception and privacy

A forward proxy may only act as a **CONNECT tunnel** and never read the HTTP payload. Filtering **path/body** usually requires terminating/inspecting TLS at an approved point, bringing CA key management, mTLS compatibility, privacy, compliance, performance, and certificate-pinning implications. **Do not enable TLS decryption on all traffic just to enforce a domain allowlist.**

## 9. ECH, QUIC, HTTP/3, and protocol visibility

### 9.1. Encrypted ClientHello (ECH)

ECH conceals parts of the TLS ClientHello, including sensitive server names, in compatible configurations. An **SNI-based policy engine** may not see the real name, so **you should not advertise that SNI matching always distinguishes every HTTPS domain**. Deployment and support vary by client, server, TLS stack, and policy engine.

### 9.2. HTTP/3 and QUIC

HTTP/3 uses QUIC, typically over UDP/443. A firewall inspecting only TCP/443 or a proxy supporting only HTTP CONNECT/TCP may fail to see or handle QUIC as expected. You need to:
- Determine whether applications use HTTP/3/QUIC.
- Choose gateways/proxies that support the protocol or force traffic through an approved mechanism.
- Check UDP/443 and corresponding paths; do not assume TCP policy suffices.
- Monitor fallback from QUIC to HTTP/2/TCP and latency effects.
- Have a plan as ECH/SNI visibility evolves.

### 9.3. Visibility is not the same as proving identity

If a policy engine lacks L7 visibility, it can only enforce conditions it actually observes. **You cannot write an "allow exact HTTPS hostname + URL path" rule on an L3 firewall and expect L7 assurance.** When precision is required, choose an **explicit proxy/controlled API broker** or application-level destination authorization.

## 10. DNS filtering: one layer, not an absolute boundary

DNS filtering can allow/deny domain queries based on owner/category/policy. It helps reduce access to unwanted domains and provides domain telemetry, yet **is not a firewall for every connection**.

### 10.1. Paths that bypass a DNS filter

- Applications calling **hardcoded IPs** without DNS lookups.
- DNS cached prior to a policy change.
- Clients using **DoH/DoT** to an unapproved resolver.
- Containers using custom resolvers/hosts files.
- Applications receiving IPs from API responses, redirects, or config servers.
- Traffic over another VPN/proxy with its own resolver.
- DNS tunnels or queries to an approved resolver behaving differently from intended policy.

### 10.2. Designing a controlled resolver

1. Define permitted resolvers; do not open UDP/TCP 53 to the entire Internet.
2. Permit both **UDP/53 and TCP/53** when applications genuinely use traditional DNS.
3. Account for **NodeLocal DNSCache, kube-dns/CoreDNS, local stub resolvers**, and split-horizon.
4. Govern DoH/DoT to approved resolvers by policy; do not treat encrypted DNS as inherently malicious.
5. Collect logs/metrics on DNS errors, NXDOMAIN, blocked domains, latency, and cache health as needed.
6. Pair DNS filtering with proxies/firewalls so direct-IP bypasses remain blocked.
7. Do not treat a successful DNS query as proof that an HTTPS session to the target succeeded.

### 10.3. DNS logging and privacy

DNS queries can reveal partner domains, internal service names, or user browsing behavior. Apply **data minimization, retention, access controls**, and avoid logging sensitive raw queries unnecessarily.

## 11. Forward proxies and egress gateways

A **forward proxy** receives requests from clients and connects to destinations per policy. An **egress gateway** is a centralized network/service point for outbound traffic; it may use HTTP CONNECT, service mesh egress, a transparent proxy, or a cloud managed firewall.

### 11.1. Options compared

| Option | Advantages | Limitations |
|---|---|---|
| **Explicit HTTP(S) forward proxy** | Controls CONNECT host/port, authenticates callers, access logging | Apps may skip proxy if direct routes are open |
| **Transparent proxy** | Requires no per-client config, centralized management | Complex NAT/redirect/HTTP3/TLS visibility and debugging |
| **Service mesh egress gateway** | Mesh-based workload identity, policy, telemetry, and routing | Does not automatically ensure all traffic passes through the gateway |
| **Cloud firewall + DNS proxy** | Segments by VPC/subnet/CIDR/FQDN depending on service | Pod/user identity is not always visible |

### 11.2. What should a proper proxy allowlist check?

- **Caller identity:** mTLS/service account, authenticated device/user, or proxy credentials.
- **Destination identity:** exact FQDN/CONNECT host, IP resolution, matching TLS server identity.
- **Protocol/port:** TCP/443, HTTP CONNECT, or approved protocol; no arbitrary tunneling outside policy.
- **URL/path/method:** only when the proxy genuinely has L7 visibility and business requires it.
- **Redirects:** do new requests after redirects go through fresh checks?
- **Rate/bytes:** quotas/limits to reduce DLP and DoS risk.
- **Logging:** allow/deny events with source, destination, reason; redact secrets.
- **Bypass:** network firewall blocks direct egress unless an approved exception exists.
- **HA:** failure modes and paths when the gateway goes down; never open unvetted direct Internet.

### 11.3. Be careful with HTTPS_PROXY and NO_PROXY

Environment variables **HTTP_PROXY/HTTPS_PROXY/NO_PROXY** are only client settings, not an enforcement system. An application can ignore the proxy, interpret NO_PROXY with different semantics, or use an unsupported library. **If a direct route remains open, the proxy allowlist can be bypassed.**

### 11.4. Proxy CONNECT and destination checks

~~~text
Orders Pod
  -> authenticated proxy
  -> CONNECT api.billing.example:443
  -> proxy checks allowlist + resolves IP + connects
  -> TLS client verifies certificate api.billing.example
  -> application request per contract
~~~

With an HTTP CONNECT tunnel without TLS decryption, the proxy can verify the target host/port but **has no visibility into the HTTP request path/body**. A domain allowlist must be paired with app/data controls if content restrictions are needed.

## 12. SSRF, open redirects, and destination validation

**SSRF (Server-Side Request Forgery)** occurs when an application can be tricked into making requests to unintended destinations, commonly via URL fetchers, webhooks, image importers, or PDF previews. A domain allowlist is only valuable if it validates the **entire resolution → redirect → connect chain**.

### 12.1. A conceptual attack path

~~~mermaid
flowchart TD
    USER[Untrusted user input URL] --> APP[URL fetcher service]
    APP --> CHECK{Destination allowlist + URL validation}
    CHECK -->|Approved| PROXY[Controlled egress proxy]
    PROXY --> SAAS[Approved SaaS endpoint]
    CHECK -->|Denied| STOP[Reject + audit]
    APP -.Danger if bypass.-> META[Metadata / private admin endpoint]
    META -.Potential secret exposure.-> RISK[Incident]
~~~

### 12.2. Multi-layer validation pattern

- **Parse URLs with a standard library**, not solely substring/regex checks.
- Allow only approved schemes, typically **https**.
- Canonicalize hostnames, IDN/punycode, percent-encoding, and ports.
- Do not trust userinfo, internal-looking hostnames, or automatic redirects.
- Distinguish IPv4/IPv6 literals, loopback, link-local, multicast, unique-local/private ranges, IPv4-mapped IPv6, and unusual address encodings.
- Bind DNS resolution to the **actual connected IP**, preventing unchecked changes.
- Re-run allowlist validation on every HTTP redirect.
- Block metadata/control-plane/internal services unless required for an approved business purpose.
- Apply network firewall/CNI denies so app-level validation flaws do not create an open path.
- Verify TLS certificates/hostnames; never use **insecure TLS** simply because the DNS route is allowed.

### 12.3. An allowed destination can still act as a proxy

If an **approved webhook/URL ingestion service** can forward data elsewhere without controls, an attacker can abuse it as a **trusted intermediary**. Control API scopes, payload types, tenant authorization, the intermediary's outbound destinations, and volume/quotas.

## 13. Destination IP/CIDR: addresses are not permanently bound to an organization

A CIDR allowlist is easy to implement yet can be broader than the security objective.

### 13.1. Range examples

~~~text
Approved partner documentation example:
  FQDN: api.billing.example
  IPv4: 198.51.100.25/32
  IPv6: 2001:db8:abcd::25/128
  Port: TCP/443

Not automatically approved:
  0.0.0.0/0:443
  ::/0:443
  10.0.0.0/8:any
  entire CDN or hosting-provider CIDR
~~~

These addresses are **example ranges**, not live IPs. Always govern IP ownership, address changes, DNS answers, application TLS validation, and shared-hosting risks.

### 13.2. IP groups requiring special handling

- **Loopback:** prevent a remote fetch service from arbitrarily accessing admin endpoints on localhost.
- **Link-local:** may include metadata/host service endpoints; do not treat as ordinary Internet by default.
- **Private RFC1918/IPv6 ULA:** management, DB, or hybrid networks needing separate trust domains.
- **Multicast/broadcast:** not like typical API destinations.
- **Cloud provider addresses:** can be private endpoints or control planes; evaluate IAM and trust.
- **IPv4-mapped IPv6 / NAT64:** address translation capabilities can affect validation.
- **Shared CDN IPs:** may serve multiple tenants/domains; not equivalent to SaaS identity.

### 13.3. Route and permission are two separate things

A VPC route to a CIDR does not grant permission to a service; firewalls and authorization are still required. Conversely, an IP allowlist in a CNI does not mean packets have a valid route or the right TLS server. **Designs must align outbound, return, and identity.**

## 14. Matrix of control layers

| Layer | Can enforce | Cannot enforce by itself |
|---|---|---|
| **DNS resolver/filter** | Query domains, resolver policy | Hardcoded-IP connections, L7 payloads |
| **L3/L4 firewall** | Source/destination IP, port, protocol, connection state | Exact hostname, URL, verified user |
| **FQDN-aware firewall/CNI** | Domain→IP mapping per vendor capability | URL path, business operation; DNS bypasses may exist |
| **HTTP proxy / API gateway** | CONNECT host, HTTP route/method per visibility, caller identity | Blocking direct routes outside the proxy |
| **TLS client** | Server certificate + hostname verification | Content DLP at every hop |
| **mTLS/service mesh** | Workload peer identity, service authz when traversing datapath | End-user object authorization |
| **Application** | URL validation, workflow, request payload, tenant scope | Full network egress without a firewall |
| **DLP engine** | Data classification/detection and policy per location | Contents of end-to-end encrypted traffic without visibility |
| **Cloud IAM/endpoint policy** | Resource/API permissions, private endpoints | URL paths of unowned SaaS |
| **Monitoring/SIEM** | Audit, anomalous traffic, alerts | Dropping packets by default |

A mature architecture places **minimal deny principles at the network layer**, **authentication/authorization at the identity and application layers**, **DLP at points with lawful content visibility**, and **independent telemetry** to verify and detect deviations.

## 15. Kubernetes NetworkPolicy and FQDN allowlist limitations

**Core Kubernetes NetworkPolicy** supports Pod/namespace selectors, IP CIDRs, protocols, and ports when enforced by the CNI. It **has no FQDN field** and does not understand URLs, Host headers, TLS identities, or payloads. Therefore, domain allowlists require a proxy, CNI extension, or capable firewall.

### 15.1. Default-deny egress baseline

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: orders-prod
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

This rule selects all Pods in the orders-prod namespace and isolates egress per standard mechanics **if enforced by the CNI**. If other egress NetworkPolicies exist, effective permissions are the **union of allow rules**, with no deny priority order in the core API.

### 15.2. Allowing only the DNS path in a lab

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-dns
  namespace: orders-prod
spec:
  podSelector:
    matchLabels:
      app: orders-api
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
~~~

This only works if DNS Pods/namespaces have the exact labels and DNS traffic actually traverses the corresponding CNI datapath. **NodeLocal DNSCache, Service VIP/ClusterIP translation, and DNS proxies** may require different configurations. Two selectors inside the **same `to` item** are ANDed; splitting them into two items ORs them.

### 15.3. Allowing Orders only to the egress proxy

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-to-proxy
  namespace: orders-prod
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: egress-security
          podSelector:
            matchLabels:
              app: egress-proxy
      ports:
        - protocol: TCP
          port: 3128
~~~

This policy **only opens network connectivity to the proxy**; it does not restrict which domains the proxy can reach. The proxy needs client authentication, destination allowlists, and TLS controls; the source still needs DNS policy if it accesses a resolver. If the destination proxy is ingress-isolated, it must have the right ingress allow rule. Block direct Internet/IPv6/hostNetwork bypasses at the network/cloud layer.

### 15.4. Fixed IP in an isolated lab

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: lab-allow-fixed-ip
  namespace: lab-egress
spec:
  podSelector:
    matchLabels:
      app: lab-client
  policyTypes:
    - Egress
  egress:
    - to:
        - ipBlock:
            cidr: 198.51.100.25/32
      ports:
        - protocol: TCP
          port: 443
~~~

This is an example for a **separate lab**; do not add it to a proxy-only Orders setup because that would open a direct exception. The IP is in a documentation range. **ipBlock** does not verify FQDN/TLS identity, and Service DNAT/CNI semantics must be verified.

### 15.5. Node egress is not identical to Pod egress

Node image pulls and traffic originating from kubelet/container runtime or hostNetwork Pods can fall outside Core NetworkPolicy scope. Restrict them via host/network/cloud firewalls, node IAM, and admission policies where appropriate; do not conclude a namespace default deny protects all node egress.

## 16. FQDN-aware CNI and cloud firewalls

Some CNIs/firewalls offer **FQDN policies** as vendor extensions. They may learn IPs from DNS answers, run a DNS proxy, or use SNI/HTTP proxies depending on the provider.

### 16.1. Vendor evaluation questions

1. Does FQDN policy understand **A/AAAA, CNAME, TTL, negative cache, and wildcards**?
2. Does it verify the hostname at connection time or only **domain-to-IP mapping**?
3. If two domains share an IP, does allowing domain A accidentally allow domain B?
4. Are DNS via DoH/DoT, custom resolvers, or hardcoded IPs controlled?
5. Are **IPv6, UDP/443, HTTP/3, ECH, and TLS passthrough** supported?
6. Are there priority/deny overrides differing from Core NetworkPolicy?
7. Is there per-workload identity and authenticated source, or only post-NAT source IP?
8. When the DNS proxy/policy engine fails, is it **fail-open or fail-closed**?
9. Are there logs/simulation/canary capabilities for positive and negative tests?
10. With hostNetwork/mesh/Cloud NAT, does the enforcement point remain valid?

### 16.2. Intent representation sample

~~~yaml
# Policy registry pseudocode; NOT a Cilium/Calico/vendor CRD.
rule_id: "orders-partner-egress"
source:
  namespace: "orders-prod"
  workload: "orders-api"
  identity: "serviceaccount:orders-api"
destinations:
  - fqdn: "api.billing.example"
    protocol: "tcp"
    port: 443
    tls_server_name: "api.billing.example"
network_enforcement: "proxy-only"
proxy_enforcement: "exact-hostname-and-client-auth"
default: "deny"
dns_resolver: "approved-corporate-resolver"
include_ipv6: true
owner: "billing-platform"
review_due: "2027-01-31"
evidence: ["canary-connectivity", "negative-domain-test", "policy-version"]
~~~

The `tls_server_name` field **cannot be enforced by an L3 firewall alone**. This is a governance model; it must be translated to a concrete product/schema and tested in reality.

## 17. Cloud egress: routes, NAT, firewalls, and private endpoints

~~~mermaid
flowchart LR
    A[Workload / Pod] --> V[VPC Routes]
    V --> H[Transit Hub]
    H --> I[Inspection Firewall / Proxy]
    I --> N[NAT / Egress IP]
    N --> S[Approved SaaS]
    V -.Private route.-> P[Cloud Private Endpoint]
    I -.Audit.-> MON[SIEM]
~~~

A transit hub only **routes**; it does not automatically inspect domains. Cloud firewall/route tables, inspection appliances, and DNS proxies must form accurate outbound and return paths.

### 17.1. Private endpoints are a separate path

A workload calling Object Storage/Queue/KMS over a private endpoint may **skip the Internet egress gateway**. To avoid gaps:
- Inventory endpoints, private resolver zones, and accounts/regions.
- Restrict source workloads with SG/CNI/network controls.
- Restrict resources using **IAM/resource policies/endpoint policies** when supported.
- Audit API operations and cloud identities.
- Assess whether the endpoint bypasses DLP/content inspection.
- Test directly from separate Dev/Prod environments; do not assume "private" automatically ensures permission.

### 17.2. Multi-AZ/region and failover

When an egress proxy/NAT fails over:
- Partners need to know the new **public egress IP** if using IP allowlists.
- Exact domain policies and identities must have parity.
- TLS client cert/truststore/secret rotation must work on standby.
- Denied destinations must stay denied without automatically opening direct Internet.
- Verify DNS cache, route symmetry, cross-zone latency/cost, and logs.

### 17.3. Capacity

Monitor active connections, requests/s, bytes/s, proxy CPU, NAT port exhaustion, connection tracking, TLS handshakes, cross-region transfer, and log volume. Do not disable inspection/logging to fix slowness before conducting a risk assessment.

## 18. DLP and domain allowlists: two distinct controls

**DLP (Data Loss Prevention)** prevents or detects sensitive data leaving the organization. A domain allowlist **reduces the set of reachable destinations**, but does not know whether an HTTPS upload contains customer info, API keys, or source code.

| Layer | Primary control | Limitations |
|---|---|---|
| Source data authorization | Who can read/export which records | Does not replace network egress |
| Domain/IP allowlist | Connection path to approved destinations | Does not classify payload |
| Proxy/SWG/SSE DLP | Upload/HTTP content when visible | TLS inspection, privacy, false positives |
| SaaS API/CASB policy | Permissions within approved SaaS tenant | Provider/app semantics |
| Endpoint DLP | Copy/upload on managed devices | Device posture and data access |
| Cloud IAM/resource policy | Resource/bucket/queue/object access | Does not inspect all app-specific data |
| Volume/behavior analytics | Bulk exports, unusual bytes/routes | Does not by itself confirm leakage |

### 18.1. An approved destination can still be an exfiltration channel

If an app is allowed to upload to an object storage or logging SaaS, sensitive data can be sent to the **exact allowlisted domain** when IAM/app validation is wrong. Add:
1. **Resource/tenant-scoped credentials**, not just allowed domains.
2. Business authorization and data classification before export.
3. DLP at points authorized to process content.
4. Quotas, anomaly detection, and auditing of export actions.
5. Controls on shared proxies/intermediaries that could forward data.
6. Data retention and periodic review of SaaS access permissions.

### 18.2. End-to-end TLS

If a proxy only performs HTTP CONNECT without decrypting TLS, it typically sees host/port/bytes but **does not see the HTTP body**. Content DLP requires a point with appropriate visibility and authority, such as an application gateway, CASB/SaaS API, or endpoint DLP. Do not claim "full HTTPS DLP" based on an IP/domain allowlist.

## 19. Source-specific policies driven by business intent

| Source | Destination | Business rationale | Policy |
|---|---|---|---|
| Orders API Prod | api.billing.example | Create invoices | Exact FQDN, TLS/443, API auth |
| Payment Worker | Bank partner gateway | Payment instructions | mTLS identity, partner contract |
| Build Runner | Corporate artifact mirror | Pull dependencies | Registry allowlist + checksum/signing |
| Metrics Agent | Approved OTel Collector | Send telemetry | Collector identity, TLS, redaction |
| Backup Agent | Backup tenant/bucket | Backups | Resource scope, rate, data classification |
| User browser | Approved enterprise SaaS | Work with SSO | SWG/CASB + device posture where used |
| Dev Pod | Production DB | No business need | Segmentation deny + DB authZ |

**Do not share a single allowlist across all sources.** A domain allowed for Build Runner does not mean Payment Worker should be allowed to call it.

### 19.1. Source by identity, not just IP

Sources can be identified via service accounts, mTLS workload identities, managed device/user SSO, or cloud principals. NAT/gateways can hide Pod IPs at an outer firewall; use client auth and pre-SNAT correlation when per-workload policy is required.

### 19.2. Domains with multiple functions

A SaaS domain may expose both read APIs and upload/bulk-export endpoints. When distinguishing routes/methods is required, use only an engine **with L7 visibility** and application-level controls. An L4 firewall cannot filter HTTP paths inside a TLS tunnel.

## 20. SaaS, CDNs, and constantly changing domains

SaaS providers may publish hostnames, CDN domains, identity-provider redirects, and IP lists by region/feature. Risks:
- Pinning **a single CDN IP** breaks the app when DNS changes.
- Allowing an **entire provider CIDR** opens many unrelated tenants/services.
- Broad wildcards include old subdomains, staging, or takeover candidates.
- Hostnames change while ownerless exceptions linger.

### 20.1. Mitigations

- Choose an authenticated domain proxy or FQDN-aware enforcement with DNS/TTL support.
- Use vendor-published requirements from approved sources with change review.
- Use exact hostnames when possible; review wildcard semantics.
- Enforce TLS hostname verification and the right SaaS tenant/account.
- Protect resource actions via IAM/OAuth scopes.
- Test before and after vendor DNS/CDN/region changes.
- Use private endpoints when supported by business/provider and IAM is governed.

### 20.2. Identity provider redirects

A login flow may require an IdP, CDN, and OAuth callbacks. Inventory *required destinations*, but do not turn the entire Internet login category into a global allow. Each domain needs scope, port, owner, and business purpose.

## 21. Policy-as-code and exception lifecycle

An allowlist entry should be governed **like a permission change**, not just text edits on a firewall.

### 21.1. Illustrative rule registry

~~~yaml
# Illustrative internal schema, NOT vendor deployment YAML.
rule_id: "EGR-ORDERS-001"
source:
  environment: "production"
  namespace: "orders-prod"
  workload: "orders-api"
destination:
  fqdn: "api.billing.example"
  exact_match: true
  protocol: "tcp"
  port: 443
purpose: "Create partner invoices"
data_classification: "confidential"
owner: "billing-platform"
security_reviewer: "network-security"
approval: "CHG-example-001"
review_due: "2027-01-31"
enforcement: ["cni-proxy-only", "authenticated-proxy-hostname-rule"]
tests:
  allow: ["orders-api -> api.billing.example:443"]
  deny:
    - "orders-api -> unknown.example:443"
    - "dev-api -> api.billing.example:443"
~~~

This rule clarifies *intent*; it is not an auto-enforcing condition across engines. A review pipeline is needed to translate it into actual CNI/firewall/proxy configs.

### 21.2. Rule lifecycle

1. **Request:** source, exact destination, port, protocol, owner, business purpose.
2. **Risk review:** domain ownership, wildcard/CDN, TLS, data classification, alternate paths.
3. **Approve:** security reviewer, time limit for exceptions.
4. **Implement:** policy-as-code, IaC diff, test plan, and rollback.
5. **Test:** positive + negative, DNS cache/IPv6/proxy bypass.
6. **Canary:** monitor availability and security denies.
7. **Operate:** monitor drift, unknown domains, destination changes, DLP alerts.
8. **Review/revoke:** confirm ongoing need or revoke rule, then run deny tests.

### 21.3. CI guardrails

Flag or reject:
- 0.0.0.0/0:443, ::/0:443 without special approval.
- Unintended wildcards or suffix matching.
- Rules missing source/owner/review_due.
- Disabled TLS hostname verification.
- Domain allowed while direct outbound proxy bypass remains open.
- IP/CDN lists missing source/version/expiry.
- Policy changes lacking negative tests and rollback.
- Identical rules across Dev/Prod/Mgmt without justification.
- Restricted data sent to non-approved SaaS tenants.

**Policy linting does not replace runtime testing** because DNS cache, NAT, CNI, and TLS paths can behave differently than expected.

## 22. Telemetry: proving paths rather than just trusting policy

| Source | What can be seen | Limitations |
|---|---|---|
| DNS logs | Query FQDN, resolver, answer, deny | Hardcoded IPs, custom DNS/DoH |
| CNI/host firewall | Pod/IP/port, allow/deny | Does not know HTTPS domain on its own |
| Cloud flow logs | Flow/bytes/traffic path | May only see NAT IP |
| Proxy access logs | Caller, CONNECT host, policy decision, latency | Does not see TLS body when tunneling |
| Application audit | User/tenant, API operation, business data classification | Does not see all network hops |
| DLP/CASB | Data policy matches when visible | False positives/visibility/privacy |
| Cloud/K8s audit | Who changed routes, policies, IAM, endpoints | Does not prove individual requests |
| IDS/IPS/NDR | Network anomalies at the sensor | Blind spots if traffic bypasses sensor |

### 22.1. Decision log schema

~~~json
{
  "timestamp_utc": "2026-11-28T07:00:00Z",
  "source_namespace": "orders-prod",
  "source_workload": "orders-api",
  "source_identity_verified": "spiffe://example.test/ns/orders-prod/sa/orders",
  "decision_layer": "authenticated-egress-proxy",
  "decision": "deny",
  "destination_hostname": "unknown.example",
  "destination_port": 443,
  "reason_class": "domain_not_approved",
  "policy_id": "EGR-ORDERS-001"
}
~~~

This is an **illustrative custom schema**, not native proxy output. The `source_identity_verified` field is meaningful only when derived from trustable TLS/proxy auth state, not from user-supplied headers. Do not log JWTs, Cookies, API keys, full query strings, or sensitive payloads.

### 22.2. Metrics to monitor

- Allow/deny decisions by workload, policy, hostname.
- Unexpected domains and policy wildcard usage.
- DNS cache/TTL churn, query failures, A/AAAA changes.
- Proxy p95 latency, errors, 403/502, retries, saturation.
- NAT port exhaustion and throughput anomalies.
- Direct flows outside the proxy from workloads required to use the proxy.
- DLP events, false positive rates, unusual bulk uploads.
- Policy changes, stale exceptions, missing owners.
- Collector/flow log ingestion loss and telemetry freshness.

**Absence of logs does not prove absence of traffic**; combine network path inventory, independent flows, and controlled tests.

## 23. Threat model for egress allowlists

| Actor/condition | Risk | Defense layers |
|---|---|---|
| Compromised application Pod | Sends data to random hosts | Default deny + proxy exact allowlist |
| SSRF in URL fetcher | Redirects/rebinds to private/metadata IPs | Validate URL, resolved IP, redirects; network deny |
| Compromised proxy credential | Calls approved destinations out of scope | Workload identity, quotas, authZ, rotation |
| Abused approved SaaS | Sends data through a legitimate domain | SaaS tenant/IAM scope, DLP, application audits |
| Compromised CI/policy admin credential | Opens default routes/wildcards | IAM least privilege, GitOps, config audit |
| CDN IP changes | Availability outage or overly broad rule | Proper FQDN policy semantics, owner, canary |
| Proxy/gateway outage | Fail-open security gap or service loss | HA, approved failure mode, rollback |
| DNS hijack or bad cache | Connects to wrong server | TLS hostname verification, trusted resolution |
| Proxy-based blind spot | Direct QUIC/IPv6/PrivateLink bypass | CNI/cloud firewall and negative tests |

### 23.1. Two illustrative branches

~~~text
A compromised Pod
  -> attempts to connect to a random external host
  -> network/CNI denies if policy is properly enforced

Second branch:
  -> sends data to an approved SaaS endpoint
  -> if the API token allows broad uploads and there is no DLP
  -> data can still leave the network via a legitimate domain
~~~

This illustrates that an allowlist must pair with **source data authorization, application scopes, identity, quotas, DLP, and auditing**.

### 23.2. Protecting the control plane

Permissions to change **DNS, NetworkPolicy, gateway policies, VPC routes, SGs, IAM, and cloud endpoints** can alter egress paths. Separate ApplicationOwner, NetworkOperator, and SecurityReviewer roles; use MFA/SSO, least privilege, and auditing. Any emergency exception must have an owner, time limit, scope, and rollback test.

## 24. URL/path allowlists require L7 enforcement

A single domain can expose:
- GET /v1/status — lookup operation.
- POST /v1/upload — outbound data flow.
- POST /v1/admin/export — sensitive operation.

IP/port firewalls cannot distinguish these operations. A CONNECT proxy without TLS decryption only sees host/port at the tunnel point, **not the path/body**. When URL/method restrictions are required:
- Use a **trusted L7 proxy/API gateway** with appropriate visibility and authorization.
- Use an application HTTP client with allowed operations and payload schemas.
- Scope OAuth/IAM/API tokens on the SaaS side.
- Restrict redirects, uploads, and tenant/resource access.
- Protect TLS inspection CAs, privacy, and compatibility when TLS interception is approved.

**Substring matching on the full URL is unsafe:** an allowed hostname can appear in the URL path/query of a disallowed hostname. Use a URL parser and normalize authority, scheme, port, and exact host comparison.

## 25. Allowlists for registries, build runners, and node egress

Pod Runtime, node image pulls, and CI package downloads are **three distinct sources**:
- Kubelet/container runtime typically pulls images **before a Pod starts**; Pod NetworkPolicy usually does not govern this.
- CI runners hold network access and credentials to download packages/dependencies.
- App containers downloading binaries/packages at runtime create workload egress.

Mitigations:
1. Use approved artifact mirrors/registries.
2. Specify exact domains/IPs/ports for nodes and build runners.
3. Pin versions/digests and verify image signatures/provenance/SBOM where processes exist.
4. Issue tightly scoped registry credentials and rotate secrets.
5. Review vendor CDN dependencies, DNS/redirects.
6. Restrict production runtime package downloads.
7. Separate update channels from business external API egress.

**A domain allowlist to a registry does not prove an artifact is safe**; integrity verification and supply-chain controls are required.

## 26. Hybrid/VPN and private destinations

A cloud container may call an on-prem ERP over a VPN/private circuit or transit hub. Even without traversing the Internet, you still need:
- Split-horizon DNS and private FQDN accuracy.
- BGP/route/CIDR overlap management and return paths.
- Firewalls/segmentation by source workload→destination service/port.
- TLS/mTLS and application authorization.
- Audit/IDS/IPS on the exact path.
- Data classification when data leaves a cloud/region.
- HA/failover testing with security parity.
- Never auto-allow all of 10.0.0.0/8 just because it is internal.

**A private endpoint or VPN does not prove end users are authorized to call every application.**

## 27. Rollout roadmap for egress allowlists

### Phase 1: Discovery

1. Inventory workloads/users/devices, owners, and environments.
2. Collect DNS, proxy, CNI, and cloud flow logs over full batch/renewal cycles.
3. Classify destinations as required/optional/unknown/deprecated.
4. Determine exact FQDNs, IP/CIDRs, protocols, data types, and source identities.
5. Check node vs Pod, IPv6, QUIC, DoH/DoT, private endpoints, and alternative paths.
6. Measure baseline application SLOs and traffic rates.

### Phase 2: Policy design

1. Define default deny at enforcement points.
2. Permit required DNS/identity/telemetry dependencies.
3. Give each domain rule an owner/purpose/review_due.
4. For dynamic SaaS, use an FQDN-aware proxy/firewall instead of brittle IP pinning.
5. For confidential data, add DLP/resource/tenant authorization.
6. Check wildcards, CNAMEs, redirects, and ECH/QUIC/TLS visibility.
7. Build a test matrix and safe rollback.

### Phase 3: Staging

1. Positive tests for approved destinations.
2. Negative tests for unknown domains, direct IPs, Dev→Prod, and unauthorized metadata.
3. DNS A/AAAA/CNAME/TTL/cache and dual-stack tests.
4. Proxy bypass, redirect/URL parsing, and TLS hostname validation.
5. DLP rules with **synthetic data**, never customer data.
6. Measure latency, proxy/NAT capacity, cert rotation, and token renewal.
7. Record policy version, test evidence, and reviewer.

### Phase 4: Production canary

1. Deploy to one workload/namespace with an owner.
2. Monitor app success, p95, proxy denies/502, DNS failures.
3. Compare proxy logs against cloud flow logs to detect direct bypasses.
4. Never open 0.0.0.0/0:443 just to fix one dependency.
5. Grant narrow exceptions with expiry and approval if genuinely needed.
6. Expand in waves with rollback capability.
7. Ensure DR/standby gateways preserve identical security controls.

### Phase 5: Ongoing operations

- Review stale domains/wildcards/ownership.
- Track vendor DNS/CDN/certificate changes.
- Run regression tests after CNI/proxy/cloud upgrades.
- Alert on policy drift, unexpected egress, and telemetry loss.
- Revoke unneeded exceptions and prove deny behavior afterward.

## 28. Symptom-based troubleshooting

### 28.1. DNS resolves, but HTTPS times out

**Possible causes:** stale FQDN-to-IP mapping, missing IPv6 policy, broken proxy/firewall/NAT/return path, or incorrect network route. Compare DNS answer, actual destination IP, CNI/proxy decision, and TLS logs.

### 28.2. SaaS worked yesterday, fails today

**Possible causes:** CDN changed A/AAAA, CNAME, IdP redirect, cert, or provider added domains. Review vendor dependencies and TTL; do not open entire provider CIDRs indiscriminately.

### 28.3. Proxy returns 403 for an allowlisted domain

**Possible causes:** proxy client auth, CONNECT port, hostname mismatch, path policy, or upstream application 403. Distinguish **proxy-generated** vs **upstream-generated** 403s via logs.

### 28.4. DNS denies, yet hardcoded IP still connects

DNS filtering does not block direct IPs. Enforce CNI/firewall/proxy-only egress and test direct-IP denies in a lab.

### 28.5. Allow domain A, yet domain B on the same IP still passes

Could be a **shared CDN IP**, DNS-to-IP matching, wildcard rule, or another allow-all rule. Verify engine semantics, TLS SNI/Host consistency, and actual connected IP.

### 28.6. Proxy logs show no request even though app connects successfully

Could be a direct route, PrivateLink, hostNetwork/node egress, logging loss, or alternate gateway. Cross-check cloud/CNI flow logs, routes, and proxy configuration.

### 28.7. App fails after enabling TLS inspection

Could be truststore, pinned certificates, mTLS, HTTP/3/ALPN, or proxy root CA issues. Verify the security contract; do not disable certificate verification.

### 28.8. Identity fails after blocking metadata

Workload identity may require a provider-specific endpoint. Check cloud IAM and approved identity flows; do not open metadata access to all Pods.

### 28.9. Proxy failover causes partner rejection

Public egress IP or mTLS cert differs on standby, and the partner does not allow it. Check IP inventory, partner allowlists, credentials, DNS, and HA security parity.

### 28.10. DLP mistakenly blocks a legitimate upload

Verify classification, rules, false positives, app authorization, and privacy. Propose a narrow/time-bound exception; do not disable DLP globally.

### 28.11. IPv4 is denied, yet IPv6 succeeds

Check AAAA records, ::/0 routes, IPv6 SG/CNI/cloud firewalls, and QUIC. IPv4-only tests do not prove dual-stack security.

### 28.12. Proxy-only rollout increases latency

Check cross-AZ hairpins, proxy CPU, TCP/TLS handshakes, NAT exhaustion, retries, and DNS latency. Optimize capacity/HA based on measurements without opening direct Internet.

## 29. Test design: both allows and denies require evidence

An allowlist deployment is considered **compliant** only when:
- Authorized workloads can call the right approved destinations.
- Unauthorized workloads **cannot** call those destinations.
- Unlisted destinations are denied even when using direct IPs, IPv6, or non-proxy paths.
- Security controls remain effective during **failover, upgrades, autoscaling, and DNS changes**.
- Telemetry proves real behavior, not merely an accepted YAML manifest.
- Application auth, TLS verification, and DLP are not relaxed just to achieve connectivity.

### 29.1. Information in each test

Every test requires at minimum:
- **ID, owner, version, approval**.
- Source: workload/Pod UID, namespace, user/device, or node.
- Destination: hostname, connected IP, protocol/port, intended API.
- Policy: CNI/firewall/proxy/URL rules, version, exact/wildcard semantics.
- Expected network outcome: allow or deny.
- Expected application outcome: 2xx, auth failure, TLS validation failure, or business result per contract.
- UTC timestamp, DNS answers, proxy/firewall logs, and application audits.
- **Actual, status PASS/FAIL/NOT_RUN/BLOCKED/INCONCLUSIVE**, rollback notes.

### 29.2. Testing is not network scanning

There is no need to scan ports broadly or send requests to third-party hosts. Use **authorized lab endpoints** simulating approved/denied destinations, documentation addresses if routed in the lab, and a synthetic HTTPS server with a valid certificate. **Do not test cloud metadata by retrieving real credentials**; only verify route/policy denies and use appropriate mock endpoints.

### 29.3. Objectives per layer

| Layer | Positive test | Negative test |
|---|---|---|
| DNS | Approved resolver returns exact FQDN | Custom/unapproved resolver blocked per policy |
| CNI/firewall | Orders reaches proxy | Orders cannot direct-connect to unapproved IPs |
| Proxy | Orders CONNECTs to approved domain | Wrong source or wrong domain denied |
| TLS | Valid certificate and hostname | Mismatch/expired/untrusted certificate rejected |
| Application | Token with right audience/scope | Wrong token or out-of-scope resource denied |
| DLP | Valid synthetic payload uploaded | Sensitive synthetic data handled per policy |
| Monitoring | Events include identity/policy version | Ingestion/export data loss triggers alert |
| HA | Allowed flow recovers via standby | Denied flow remains denied after failover |

## 30. Domain and destination allowlist test matrix

The cases below are a **test plan only**. Execute in an authorized lab/staging environment or production change window under approved procedures; do not treat expected outcomes as measured results.

| ID | Scenario | Expected | Evidence |
|---|---|---|---|
| A01 | Orders Prod → approved FQDN via proxy | Allowed, TLS hostname verified | Proxy + app logs |
| A02 | Orders Prod → unapproved FQDN via proxy | Denied | Policy decision log |
| A03 | Dev Pod → approved Prod partner domain | Denied by source | Identity + proxy event |
| A04 | Unknown source to egress proxy | Not implicitly authorized | Proxy auth log |
| A05 | New default-deny egress | CNI actually enforces | Matching policy + flow |
| A06 | Another allow-all policy selects the Pod | Unintended union detected | NetworkPolicy inventory |
| A07 | DNS query to approved resolver | Allowed UDP/TCP 53 | DNS/CNI logs |
| A08 | DNS query to unapproved resolver | Denied | Firewall/CNI verdict |
| A09 | NodeLocal DNSCache in use | DNS path matches implementation | DNS cache/flow evidence |
| A10 | DoH to unapproved resolver | Blocked or forced via managed resolver | Proxy/firewall logs |
| A11 | Unapproved DoT | Denied per policy | TCP/853/proxy verdict |
| A12 | Client uses hardcoded external IP | Does not bypass domain-only policy | CNI/cloud flow logs |
| A13 | Approved FQDN changes A record | Policy continues working per design | DNS TTL + proxy |
| A14 | Approved FQDN returns AAAA record | IPv6 outcome matches IPv4 | IPv6 routes/flows |
| A15 | CNAME to shared CDN IP | Does not open all other domains | FQDN-engine test |
| A16 | Unapproved hostname shares same CDN IP | Denied if policy requires exact hostname | Proxy TLS/SNI decision |
| A17 | Multi-level wildcard hostname | Matches per approved semantics | Domain matching test |
| A18 | Apex domain vs wildcard | Does not confuse subdomain and apex | Policy engine result |
| A19 | Domain with uppercase/trailing dot | Proper canonical matching | Hostname normalization test |
| A20 | IDN/punycode hostname in lab | Matches canonical identity | Parsed hostname evidence |
| A21 | Hostname containing approved domain as substring | Not allowed | URL parser/proxy decision |
| A22 | HTTP redirect to unapproved domain | New request checked and denied | Proxy/app audit |
| A23 | DNS rebinding in simulated lab | Actual connected IP controlled | DNS/connection verdict |
| A24 | Redirect to private/loopback lab endpoint | Denied when out of scope | Application URL validation |
| A25 | Unauthorized link-local/metadata path | Denied; no secrets retrieved | Network policy snapshot |
| A26 | Approved hostname with wrong TLS cert | Client rejects | TLS verification log |
| A27 | CONNECT target and TLS SNI mismatch | Proxy handles per safe policy | Proxy decision |
| A28 | HTTP Host differs from verified destination | Inconsistency detected at L7 point | Gateway/proxy log |
| A29 | ECH enabled when SNI policy needs visibility | Does not fail-open outside design | Firewall/proxy verdict |
| A30 | HTTP/3/QUIC over UDP/443 | Does not bypass TCP-based controls | UDP policy flow evidence |
| A31 | Proxy outage in lab | Proper failure mode; no direct bypass | HA + CNI tests |
| A32 | NAT failover changes public source IP | Partner access complies with contract | Egress IP + partner logs |
| A33 | IPv4 denied while trying IPv6 connection | Still denied if unauthorized | Dual-stack evidence |
| A34 | Cloud private endpoint to storage | Proper resource IAM/endpoint policy | Cloud audit + route |
| A35 | Dev calls Prod via private endpoint | Rejected if ungranted | IAM + API audit |
| A36 | On-prem private FQDN over VPN | Right route and firewall | Resolver + hybrid flow |
| A37 | Package registry image pull from node | Node-specific allowlist exists | Node runtime logs |
| A38 | App container downloads arbitrary package | Restricted by policy | App egress logs |
| A39 | Approved SaaS upload denied by app authZ | Rejected even though domain allowed | App audit |
| A40 | Out-of-scope SaaS tenant/bucket | Blocked by resource policy | Provider IAM audit |
| A41 | DLP using synthetic sensitive payload | Matches policy, logs no real data | DLP event |
| A42 | Legitimate DLP false positive | Appeal/exception workflow exists | Reviewer ticket |
| A43 | Proxy log contains Authorization header | Stripped by redaction | Sanitized test logs |
| A44 | Source behind NAT sharing IP | Attributable to workload identity | NAT mapping + proxy |
| A45 | Rule changed without approval | Detected by CI/admission guardrail | IaC diff |
| A46 | Rule past review_due | Review/revocation reminder triggered | Rule registry |
| A47 | SIEM ingest/log collector data loss | Telemetry-loss alert fires | Collector health |
| A48 | Production DR region failover | Security parity for allow/deny | DR positive + negative evidence |

### 30.1. When to mark PASS?

Do not mark PASS when:
- Only a **curl command succeeds** without confirming it went through the right proxy.
- DNS resolves, yet HTTPS lacks TCP/TLS validation.
- Firewall policy has a rule, yet the CNI does not enforce it.
- Request gets HTTP 403 from the app without knowing whether the proxy allowed the wrong domain.
- Connection times out because the lab server is down rather than actually being denied by policy.
- Only IPv4 is tested in a dual-stack system.
- Only one DNS answer is observed while a CDN has multiple IPs.

A **deny test** should have evidence at the **enforcement point**, not just a client timeout. A timeout can also result from infrastructure failure. For DLP, evidence is needed on policy category/action and proper handling of synthetic data.

## 31. Safe read-only and observation tools

The following commands **do not modify firewall or DNS policies**. Use only in authorized labs/clusters, and avoid sharing private topology, credentials, or sensitive request contents.

### 31.1. Inspecting Kubernetes policies

~~~bash
# Read-only check of namespaces and labels
kubectl get namespaces --show-labels

# List NetworkPolicies for the lab workload
kubectl get networkpolicies -n orders-prod

# Inspect policy to verify selectors and union semantics
kubectl describe networkpolicy default-deny-egress -n orders-prod

# Inspect Pod labels and where Pods are running
kubectl get pods -n orders-prod -o wide --show-labels
~~~

Do not assume a **policy is enforced** from API objects alone; CNI/runtime verdicts are needed.

### 31.2. Observing DNS in a Pod with authorized tools

~~~bash
# Use only a lab Pod that already has nslookup; do not install tools into production images
kubectl exec -n orders-prod orders-api-lab-0 -- \
  nslookup api.billing.example

# Check resolver configuration from the process if permitted
kubectl exec -n orders-prod orders-api-lab-0 -- \
  cat /etc/resolv.conf
~~~

Hypothetical domains may not exist. DNS success **does not prove connectivity**, and the test Pod must match the selector/identity of the workload under acceptance.

### 31.3. Small HTTPS request to an authorized lab endpoint

~~~bash
# Endpoint placeholder: replace with an HTTPS service you own in the lab
curl --silent --show-error --max-time 5 \
  -I https://api.lab.example/
~~~

Illustrative command: if the hostname does not exist, failure yields no security conclusion. Do not use `--insecure` to skip TLS verification. When testing a proxy, prove the connection actually traversed the authenticated proxy using **proxy logs and policy version**, not just environment variables.

### 31.4. Observing Linux routes (read-only)

~~~bash
ip -4 route show
ip -6 route show
ip rule show
~~~

These commands reflect only the **host network namespace** where they run, not the entire cloud transit path. Inside a container, output reflects the Pod/container namespace per configuration. Do not use route output alone to conclude traffic traversed a firewall.

### 31.5. Classifying HTTP/TLS errors

| Observation | Possible interpretation | Next step |
|---|---|---|
| DNS NXDOMAIN | Wrong name, missing record, DNS policy, or split horizon | DNS responder/source |
| Proxy 403 | Domain/source/path deny or auth failure | Proxy policy audit |
| Upstream HTTP 403 | SaaS app disallows action | API token/resource scope |
| TLS certificate mismatch | Wrong hostname/trust | DNS/SNI/cert chain |
| TCP timeout | Routing/firewall/NAT/target unavailable | Network hop/flow logs |
| Connection reset | Middlebox/server/MTU/state issue | Transport logs |
| HTTP 502/503 from proxy | Upstream connect/TLS/health failure | Proxy reason/endpoint |
| 200 from app | Network succeeded for one request | Still must test denied destinations |

## 32. Analysis scenarios and suggested answers

### Scenario A — Allowing all TCP/443 and calling it a domain allowlist

A team deploys 0.0.0.0/0:443 because most APIs use HTTPS.

**Analysis:** that is a very broad port allowlist, not a domain allowlist. Permit only the right proxy from the workload, use an authenticated hostname policy, TLS verification, and network deny for direct bypasses.

### Scenario B — SaaS using changing CDN IPs

An application loses connectivity after a CDN rotates A records; the firewall only allowed one old IP.

**Analysis:** IP pinning is poorly suited to dynamic SaaS. Use an FQDN-aware proxy or a verified vendor IP-list update process; do not open entire CDN ranges arbitrarily.

### Scenario C — Two domains sharing one IP

An FQDN engine maps api.billing.example to a shared CDN IP, and later unapproved.example also uses that IP.

**Analysis:** DNS-to-IP allows may fail to distinguish hostnames per connection. You need an engine that verifies CONNECT/SNI/verified server identity, or explicit acceptance and compensating controls; run negative domain tests.

### Scenario D — Proxy-only on paper

An application sets HTTPS_PROXY yet still has a VPC default route directly to the Internet.

**Analysis:** client proxy config does not enforce. CNI/host/cloud firewalls must block direct egress, allowing only the authorized proxy and approved internal flows.

### Scenario E — Wildcard for all subdomains

Operations allows *.partner.example and later an experimental subdomain suffers takeover.

**Analysis:** wildcards can expand the attack surface. Narrow to exact hosts, manage DNS ownership/stale CNAMEs, review wildcard semantics, and do not trust domains alone in place of app auth.

### Scenario F — Redirect to an unlisted hostname

An application validates only the initial URL api.billing.example, yet HTTP redirects to another host.

**Analysis:** re-validate every redirect and actual connect target; the egress proxy/network deny must block the new target if unauthorized.

### Scenario G — DNS rebinding

An application validates a public hostname, and the DNS answer switches to a private lab address at connect time.

**Analysis:** URL/hostname checks alone are insufficient. Bind DNS resolution to the connected IP, block unauthorized private/loopback/link-local addresses, mitigate TOCTOU, and audit.

### Scenario H — DoH over 443

DNS policy blocks UDP/53 to the Internet, but the app allows HTTPS to any address and uses its own DoH resolver.

**Analysis:** DoH travels over HTTPS, requiring domain/IP proxy allowlists and control over sanctioned resolvers; do not rely solely on port 53.

### Scenario I — ECH prevents SNI filtering from knowing the real target

A firewall allows only by visible SNI, and the client uses ECH.

**Analysis:** you must establish the engine's actual capability; use an authenticated forward proxy or app destination controls, define the fail mode, and test ECH-capable clients.

### Scenario J — HTTPS to the right domain, wrong tenant

An app has permission to upload to a storage provider domain, yet its token permits writing to an out-of-scope bucket.

**Analysis:** domain allowlists do not prevent exfil to approved SaaS. Resource IAM/tenant scopes, application DLP/authorization, and auditing are mandatory layers.

### Scenario K — Proxy logs full query strings

A DLP proxy decrypts TLS and logs full URLs containing signed links or access tokens.

**Analysis:** this is data leakage via telemetry. Redact at the source, restrict logging, review retention/replication, revoke tokens if needed, and expand privacy testing.

### Scenario L — Node image pull fails

Pod egress in the namespace allows the registry, but the node firewall blocks the registry CDN.

**Analysis:** kubelet/runtime pulls images over **node egress**, not necessarily Pod policies. Separate node/CI/app egress and allow exact registry/mirror dependencies.

### Scenario M — IPv6 bypasses IPv4 firewall

The firewall enforces IPv4 denies; the client gets an AAAA record and connects over IPv6 successfully.

**Analysis:** dual-stack network policies, ::/0 review, IPv6 SG/CNI/proxy, and negative tests are needed; IPv4-only results are insufficient.

### Scenario N — Proxy failover changes public IP

A partner API allowlists only the primary NAT public IP, so standby requests are rejected despite matching domain rules.

**Analysis:** govern all approved egress IPs, TLS client certs, HA routing, and partner allowlists; DR test both allowed and denied flows.

### Scenario O — Cloud Private Endpoint bypasses DLP

A Prod app calls object storage via a private endpoint, skipping the Internet firewall where DLP sits.

**Analysis:** private paths are alternate routes requiring inventory. Use IAM/endpoint policies, data classification, cloud audits, and DLP at the app/storage API if needed.

### Scenario P — HTTP 403 is not a network deny

The proxy allows CONNECT and TLS succeeds, yet the partner API returns 403 due to an expired token.

**Analysis:** the network/domain policy is doing its job properly. Inspect token audience/scope/expiry; do not open firewall rules further because of an HTTP 403.

### Scenario Q — Ownerless stale allowlist

An old domain remains permitted across 70 workloads even though the product is retired.

**Analysis:** this is security debt. Assign owner/review_due, analyze logs/traffic, sunset the rule via staged changes, and run negative deny tests after revocation.

### Scenario R — DLP mistakenly blocks a valid report

An upload to an approved SaaS is flagged confidential by DLP even though the data is authorized for transfer.

**Analysis:** review data classification, DLP rules, and business authorization; issue a narrow, time-bound approved exception rather than disabling policy domain-wide.

## 33. Runbook when out-of-policy egress or data loss is detected

### Phase A — Verification

1. Record incident time, source workload/user/device, cluster/account/region, and owner.
2. Determine actual destination: FQDN, connected IP, protocol, port, and route.
3. Collect DNS answer/cache state, proxy/firewall/CNI verdicts, and policy version.
4. Cross-check mTLS/client identity, SaaS token scope, and endpoint/resource IAM.
5. Check for uninventoried **direct paths, IPv6, QUIC, DoH, PrivateLink, VPN, or hostNetwork**.
6. Review DLP alerts, data classification, volume/bytes, and app audits under data-minimization principles.
7. Classify situation: policy bypass, false positive, missing business dependency, credential compromise, or suspected exfil.
8. Preserve evidence and strip tokens/PII from public tickets/chats.

### Phase B — Containment

- **Unauthorized domain/IP:** block at the proper enforcement point per incident policy; do not delete all routes/SGs.
- **Permitted domain with suspected exfil:** narrow resource tokens/IAM, app upload permissions, SaaS tenant policy, and DLP/quotas.
- **SSRF:** validate URLs/redirects, block private/link-local targets, and verify egress proxy enforcement.
- **Proxy credential compromise:** revoke/rotate, restrict proxy access, and review usage/audits.
- **DNS/policy drift:** restore approved version and block unauthorized edits.
- **Proxy outage:** use approved HA/rollback; never enable unrestricted direct Internet.
- **DLP false positive:** grant exception with owner/scope/expiry and review evidence while preserving baseline.

### Phase C — Recovery and acceptance

1. Restore **approved business flows** within the necessary scope.
2. Run negative tests with unapproved domains/direct IPs/IPv6/Dev→Prod.
3. Confirm server TLS identity and application authorization.
4. Verify DLP works on synthetic payloads as required by policy.
5. Check proxy/NAT/capacity/route symmetry and DNS TTL behavior.
6. Check telemetry coverage, log integrity, and auth/audit decisions.
7. Evaluate standby region/AZ and security parity.
8. Record risk acceptance and reviewer if any temporary exception remains.

### Phase D — Post-incident review

- Root cause: dynamic DNS, wrong match, route bypass, IAM, proxy auth, or application bug?
- Why did the rule lack an owner or reviewer?
- Could the system observe direct paths and TLS/HTTP3/ECH behavior?
- Was data lost or exposed, to what extent, and who must be notified?
- Which negative tests were missing? Which CI/admission checks failed to catch it?
- Which domain inventory, IaC, DLP, runbook, and SLO artifacts must be updated?
- Who owns remediation and the review deadline?

**Close the incident based on availability, policy enforcement, identity/authorization, and DLP evidence**, not merely because a domain was added to a deny list.

## 34. Common mistakes

1. **Treating allow TCP/443 to the Internet as an exact domain allowlist.** It only restricts the port.
2. **Treating DNS filtering as a firewall.** Direct IP/DoH can take other paths.
3. **Trusting a DNS answer as equivalent to server authentication.** Must verify TLS identity.
4. **Treating a one-time DNS lookup as a permanent IP.** CDNs/DNS change.
5. **Opening an entire shared CDN IP range for one SaaS.** Expands access surface.
6. **Granting wildcards without reviewing subdomain ownership.** May expose stale/takeover records.
7. **Failing to check whether a wildcard matches the apex domain.** Vendor semantics vary.
8. **Using substring matching on hostnames.** Can match unrelated domains.
9. **Ignoring IDN/punycode and hostname canonicalization.** Causes mismatched comparisons.
10. **Forgetting redirect checks.** Initial URL is right, subsequent target is wrong.
11. **Failing to bind the resolved IP to the connected IP.** Introduces DNS rebinding/TOCTOU risk.
12. **Trusting SNI alone as a verified identity.** Clients can send arbitrary values.
13. **Ignoring SNI/Host/CONNECT target mismatches.** Domain-fronting risk.
14. **Assuming ECH always exposes the real SNI.** Some configurations conceal it.
15. **Checking only TCP/443 and ignoring UDP/443.** QUIC/HTTP3 can bypass.
16. **Assuming DNS over port 53 is always the only path.** DoH/DoT/custom resolvers exist.
17. **Ignoring IPv6/AAAA records.** Creates paths outside IPv4 controls.
18. **Setting HTTPS_PROXY and assuming enforcement.** Direct routes may still exist.
19. **Checking only proxy logs and concluding there is no bypass.** Flow evidence is needed.
20. **Putting an FQDN field in a standard NetworkPolicy.** The core API has no such field.
21. **Assuming a default-deny policy overrides all allow rules.** Core policies union allows.
22. **Forgetting DNS/NodeLocal DNSCache and proxy ingress.** Valid traffic still times out.
23. **Treating hostNetwork/node egress like regular Pods.** Enforcement differs.
24. **Allowing clients to download packages in production unnecessarily.** Supply-chain risk.
25. **Assuming an allowed registry domain means trusted images.** Integrity checking is required.
26. **Trusting private endpoints/VPNs to create least privilege automatically.** IAM/app auth still apply.
27. **Not controlling endpoint resource/bucket/tenant.** Approved domains can still exfil.
28. **Treating a domain allowlist as content DLP by itself.** Cannot inspect TLS payloads.
29. **Enabling TLS interception without privacy/trust review.** Can leak data and break mTLS.
30. **Assuming HTTP 403 is always a domain deny.** The app/authZ may return 403.
31. **Testing only positive requests.** Fails to catch overly broad allowlists.
32. **Evaluating timeouts as successful policy denies.** The server might simply be down.
33. **Checking only one CDN A record.** Multiple IPs/IPv6 may exist.
34. **Not testing standby/proxy failover.** Security parity may be broken.
35. **Being unaware of changing NAT public IPs.** Partner allowlists break.
36. **Logging full Authorization/URL queries.** Leaks secrets.
37. **Treating a source NAT IP as user identity.** Requires workload/time correlation.
38. **Not monitoring telemetry loss.** Evidence can vanish.
39. **Omitting expiry/owner on exceptions.** Unused permissions linger.
40. **Skipping application/data auth because mTLS exists.** Resource permissions remain necessary.
41. **Allowing all Dev→Prod because they share a private zone.** Breaks segmentation.
42. **Opening the entire firewall when one dependency fails.** Expands blast radius.
43. **Reviewing only YAML without measuring the datapath.** CNI/vendor semantics can differ.
44. **Not evaluating DLP false positives.** Causes outages from mistaken blocks.
45. **Trusting a deployed policy stays accurate after upgrades.** DNS/TLS/mesh behaviors change.

## 35. Domain and destination allowlist deployment checklist

- [ ] Diagram of outbound paths and security enforcement points exists.
- [ ] Inventory of source workloads/users/devices and owners exists.
- [ ] Every rule specifies purpose, data classification, environment, and reviewer.
- [ ] Appropriate default-deny exists at CNI/firewall/proxy.
- [ ] All other allow policies and union/priority semantics are inventoried.
- [ ] Each destination uses exact FQDN/IP/service identity where feasible.
- [ ] No 0.0.0.0/0:443 or ::/0:443 outside approved exceptions.
- [ ] Wildcards, suffix matching, and apex semantics have been verified.
- [ ] Domain ownership, DNS records, stale CNAMEs, and takeover risks are reviewed.
- [ ] IDN/punycode, casing, trailing dots, and hostname parsers are tested.
- [ ] Plan covers A/AAAA/CNAME, TTL/cache, and DNS changes.
- [ ] Domain-to-IP mapping does not unintentionally open other shared CDN domains.
- [ ] Client TLS hostname/certificate verification is not disabled.
- [ ] SNI/Host/CONNECT consistency is accounted for per proxy capability.
- [ ] ECH/HTTP3/QUIC/UDP visibility and fail modes are defined.
- [ ] DNS resolvers are approved with appropriate logging.
- [ ] DoH/DoT/custom resolvers cannot create out-of-policy paths.
- [ ] Direct IPs, redirects, and DNS rebinding/SSRF cases are lab-tested.
- [ ] Proxy has client authentication and sufficiently granular identity.
- [ ] Direct Internet proxy bypasses are blocked at the network layer.
- [ ] App authorization, token scopes, and tenant restrictions operate independently of the allowlist.
- [ ] DLP has data classification, visibility, and privacy governance.
- [ ] DLP false positives have an appeal/exception process.
- [ ] Sensitive-data egress is constrained by volume/quotas where appropriate.
- [ ] Node/CI image pulls are governed separately from Pod egress.
- [ ] Private endpoints, VPNs, peering, and hybrid routes are inventoried.
- [ ] Cloud IAM/resource/endpoint policies satisfy least privilege.
- [ ] IPv4/IPv6 policies and return paths are both verified.
- [ ] HA/DR egress IPs and proxy policies have parity.
- [ ] Proxy/NAT capacity, latency, and TLS failures are monitored.
- [ ] DNS/CNI/proxy/cloud logs include policy version and source correlation.
- [ ] Logs are redacted; no tokens, keys, or raw sensitive payloads are stored.
- [ ] Alerts exist for unexpected egress, wildcard growth, DLP anomalies, and log loss.
- [ ] Policy-as-code includes lint, diff, approvals, and rollback.
- [ ] Exceptions have owners, `review_due`, and automated/procedural revocation.
- [ ] Positive tests cover all required domains.
- [ ] Negative tests cover unknown domains, direct IPs, and unauthorized sources.
- [ ] Redirects, TLS validation, DNS TTL, and IPv6/QUIC are tested.
- [ ] Approved SaaS with unauthorized resource/tenant is tested.
- [ ] Log redaction is tested using synthetic data.
- [ ] Failover is tested to verify unapproved destinations remain denied.
- [ ] Runbook clearly distinguishes network vs DNS vs TLS vs proxy vs app vs DLP failures.
- [ ] Permissions to edit DNS, NetworkPolicy, proxies, firewalls, routes, and IAM are reviewed.
- [ ] Domain allowlist is not treated as complete data protection.

## 36. Quick reference glossary

| Term | Meaning |
|---|---|
| **Egress** | Traffic initiated outward from a protected workload/domain |
| **Allowlist** | Set of sources/destinations/actions approved under specified conditions |
| **Default-deny** | Anything not explicitly granted is rejected at the enforcement point |
| **Domain/FQDN** | Fully qualified DNS name, which may map to multiple IPs |
| **A/AAAA** | DNS records mapping a name to IPv4/IPv6 |
| **CNAME** | DNS alias pointing to another name |
| **TTL** | DNS cache lifetime per record and resolver behavior |
| **CIDR** | IP address range used for policy/routing |
| **SNI** | Server Name Indication in TLS ClientHello when present |
| **ECH** | Encrypted ClientHello, concealing parts of ClientHello |
| **HTTP authority** | Target HTTP authority name, e.g., Host or :authority |
| **HTTP CONNECT** | Proxy mechanism creating a tunnel to host:port |
| **QUIC/HTTP3** | Protocol typically using UDP/443, distinct from conventional TCP/HTTPS |
| **DoH/DoT** | DNS over HTTPS/TLS |
| **DNS rebinding** | Resolution change that can cross URL/network trust boundaries |
| **SSRF** | Server-Side Request Forgery, where an app is driven to call unintended targets |
| **NAT/SNAT** | Address/port translation, which can hide source workloads at downstream hops |
| **FQDN-aware policy** | Domain-based rule with implementation-specific DNS/SNI/proxy semantics |
| **Egress gateway** | Centralized point controlling outbound traffic |
| **DLP** | Data Loss Prevention, controlling sensitive data leaving |
| **SWG/SSE/CASB** | Web/SaaS security layers per architecture and product |
| **Private endpoint** | Private service path within a network/cloud; still requires IAM |
| **Policy drift** | Actual configuration diverging from the approved baseline |
| **Positive/negative test** | Testing permitted / prohibited flows |
| **TLS hostname verification** | Verifying that the server certificate matches the expected hostname |

## 37. Summary

**Domain and destination allowlists** form the foundation of an egress architecture that protects systems from arbitrary connections: instead of trusting that all HTTPS/443 is safe, we define **which source workload is permitted to reach which exact domain/IP/endpoint, over which protocol and port, at which enforcement point, with which identity and purpose**. This is a measurable network and identity decision, not merely a list of domain names.

A practical design must recognize that **DNS/FQDN differs from destination IP**, **SNI/HTTP Host differs from verified TLS server identity**, **proxies differ from firewalls**, and **domain allowlists differ from DLP**. Conditions such as **CDN/shared IPs, wildcards, CNAMEs, TTL/caching, DNS rebinding, redirects, SSRF, DoH/DoT, ECH, QUIC/IPv6, private endpoints, and NAT** can cause policies to behave unexpectedly if unverified.

Within **SECURITY_NETWORK_SECURITY**, the sustainable approach combines **default-deny at network/CNI, authenticated proxies or capable FQDN-aware engines, TLS/application authorization, data classification/DLP, cloud IAM, multi-layer logging, and policy-as-code with owners/expiries**. Success must be proven with **positive tests for business flows, negative tests for unauthorized paths, security parity during failover, and detection of telemetry loss**. Only then does an allowlist genuinely reduce lateral movement and data exfiltration risks while keeping applications operational.
