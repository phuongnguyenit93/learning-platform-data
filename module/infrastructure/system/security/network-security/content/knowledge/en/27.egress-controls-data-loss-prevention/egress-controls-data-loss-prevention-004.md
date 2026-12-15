# DNS Policy for Outbound Requests in Egress Control and Data Loss Prevention

**DNS policy for outbound requests** is a set of rules determining **which workloads/devices may query DNS through which resolvers, which domains or query types are allowed, how risky domains are handled, and how resolution results are used in outbound connection decisions**. It is an important layer of **egress control** and **Data Loss Prevention (DLP)**, yet **is not a complete firewall**: permitting a domain query does not guarantee an HTTPS connection to the resulting address is valid, and blocking DNS does not automatically block connections using direct IP addresses.

In the **SECURITY_NETWORK_SECURITY** module, DNS egress policy must coordinate with **network segmentation, firewalls/NGFW, proxies, VPN/ZTNA, TLS/PKI, IDS/IPS/NDR, container/Kubernetes network protection, and cloud**. An effective design must simultaneously prevent **malicious domains, DNS tunneling, unmanaged resolver paths, and unauthorized data exfiltration**, while maintaining legitimate flows such as **internal DNS, service discovery, public SaaS APIs, private-endpoint DNS, and certificate-validation dependencies**.

**Distinction maintained throughout this lesson:**

- **DNS decision:** which resolver may the client query, and does the resolver return an answer for that domain?
- **Network connection decision:** is the client allowed to open a TCP/UDP flow to the actual target, including both IPv4 and IPv6?
- **Transport identity decision:** does TLS/mTLS verify the right service/hostname/certificate?
- **Application/data decision:** is the principal allowed to call the API, download data, or send specific records?

**A DNS "ALLOW" decision answers only part of those four questions.** Example IP addresses such as **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, and **2001:db8::/32** are reserved for documentation, not real endpoints to call. Illustrative policies and commands must be verified in environments owned or authorized by the organization.

## 1. Learning objectives

After this lesson, learners can:

1. Explain DNS resolution from **application stub resolver → recursive resolver → authoritative DNS** and where to place egress controls.
2. Distinguish **DNS destination policy, resolver policy, network firewall, and data policy**.
3. Design **default deny with explicit allow**, preventing workloads from arbitrarily choosing public Internet resolvers.
4. Understand **UDP/TCP 53, DNS over TLS (DoT), DNS over HTTPS (DoH), DNS over QUIC (DoQ)**, and DNS paths that can bypass traditional visibility.
5. Manage **private/split-horizon DNS, conditional forwarding, Kubernetes CoreDNS/NodeLocal DNSCache, cloud resolvers, and hybrid networks**.
6. Evaluate **domain allowlists/denylists, FQDN suffix matching, CNAME chains, wildcards, DNS caching, TTL, negative caching, DNS rebinding, and domain takeover**.
7. Distinguish **DNSSEC validation, DNS filtering, DNS encryption, and TLS hostname verification**.
8. Explain why a **DNS-only policy** cannot block applications using **direct IPs or HTTPS to other destinations**.
9. Recognize **DNS tunneling, query-name exfiltration, high-entropy labels, NXDOMAIN bursts, and query anomalies**, while avoiding conclusions based on a single metric.
10. Build policies combining **DNS firewall + outbound proxy/egress gateway + workload identity + application AuthZ/DLP**.
11. Read **Kubernetes NetworkPolicy** examples for DNS and understand standard policy limits when FQDN filtering is needed.
12. Establish **monitoring pipelines, audit events, policy-as-code, positive/negative tests, and runbooks** when a domain is blocked or data exfiltration is detected.

## 2. Where does DNS resolution sit on the outbound path?

An application wanting to call **api.partner.example** typically queries a resolver for A/AAAA records and then opens a connection to the received IP address.

```mermaid
flowchart LR
    App["Application / Workload"]
    Stub["Stub resolver\nOS, library, cache"]
    Local["Approved recursive resolver\nDNS policy + logs"]
    Forward["Conditional forwarder\nor recursive lookup"]
    Auth["Authoritative DNS\nAnswers A/AAAA/CNAME"]
    FW["Network egress firewall\nFlow decision"]
    Service["External HTTPS service\nTLS + app AuthZ"]
    App -->|"DNS query"| Stub
    Stub -->|"UDP/TCP 53, or managed transport"| Local
    Local --> Forward --> Auth
    Auth -. "DNS answers" .-> Local
    Local -. "Filtered response" .-> Stub
    App -->|"Connect to resolved IP"| FW --> Service
```

**Two policy-independent paths:** the DNS query goes to the resolver, while the actual connection goes to the target via routes/firewalls/proxies. A resolver permitting a domain **does not automatically create a firewall rule**; a firewall allowing TCP/443 to the Internet can let an application **call an IP directly without DNS**.

### 2.1. Common enforcement points

| Point | What can it enforce? | Does not guarantee by itself |
|---|---|---|
| **Endpoint DNS agent/stub policy** | Enforces resolver/domain groups, device telemetry | That all apps use the right agent if tamper protection is lacking |
| **Recursive resolver / DNS firewall** | Allow/deny by domain, threat feed, query type, response policies | Blocking direct-IP or HTTPS once an address is known |
| **Cloud DNS policy** | Resolution rules in VPC/VNet, logging, and domain filtering per product | Blocking all Internet/DoH paths automatically |
| **Network firewall/SG/NSG** | Restricts DNS destinations, resolver IPs, transports, and egress | Understanding hostname/user/tenant in every flow |
| **DNS-aware CNI policy** | Can link DNS queries to workloads and FQDN egress per plugin | Portable semantics across all CNIs |
| **Forward proxy / secure web gateway** | HTTP(S) destination decisions, identity, URL/risk, and logs when supported | Reading E2E HTTPS payloads without decryption |
| **API gateway / application** | Authorization, data classification, routes, and payloads | Blocking DNS outside the app if compromised |

## 3. Why is DNS a DLP and network security surface?

DNS is a foundational service, often broadly permitted so applications can function. That ubiquity makes it a target for abuse.

Risks to model:

- **Malicious control domain lookups:** a compromised device needs to resolve domains for attack infrastructure.
- **DNS tunneling:** data is encoded/embedded into query names or DNS exchanges to form an unintended communication channel.
- **Query-based exfiltration:** an application or malware places sensitive data into domain labels and queries a resolver.
- **Shadow DNS/rogue resolvers:** workloads use public DNS or encrypted DNS outside organizational visibility.
- **DNS rebinding/split-horizon confusion:** a domain switches from a public address to a private/local address during a sensitive application flow.
- **Stale DNS and misconfigurations:** broken conditional forwarders, cached answers, or orphaned CNAMEs causing outages or wrong targets.
- **Domain impersonation/homographs:** lookalike names or alternate domains steering users/workloads to unintended systems.
- **DNS poisoning/spoofing and cache manipulation:** apps receive untrusted addresses if validation/trust is inadequate.

### 3.1. DNS exfiltration vs HTTP exfiltration

If data is placed in the **QNAME** of a DNS query to an attacker-controlled domain, information can leave the host **before** the client opens an HTTPS connection. A firewall blocking connections to the attacker's IP **does not guarantee** the query name did not pass through the recursive DNS resolver.

Conversely, a DNS firewall blocking risky domains does not stop an **HTTPS POST** to a legitimate SaaS service abused to upload sensitive files. That is why **DNS policy must stand alongside DLP and application egress controls**.

### 3.2. Practical goals

Do not set the goal "DNS filtering will prevent all types of data loss." Instead define:

1. **Govern DNS paths** so applications cannot choose out-of-policy resolvers.
2. **Reduce destination access risk** using domain classification/blocklists/allowlists with owners.
3. **Detect misuse** from query content/patterns/volumes and source identity.
4. **Combine blocking real traffic and blocking data** at proxies/APIs/identity/data controls.
5. **Measure false positives, availability, and telemetry completeness.**

## 4. DNS egress policy design principles

A baseline can follow these principles:

1. **Approved resolvers only:** endpoints/workloads use governed recursive resolvers.
2. **Explicit network permissions:** open TCP/UDP 53 or encrypted DNS transports only to approved destinations, not everywhere.
3. **Policy by workload or identity:** production payments do not need the same domain policy as research laptops.
4. **Separate private resolution:** internal/cluster/cloud private-endpoint names resolve over designed paths.
5. **Threat filtering and data-aware detection:** block confirmed malicious domains and detect anomalous tunneling.
6. **Properly scoped TLS/DNSSEC:** check response authenticity where supported while still protecting the final connection.
7. **IPv4/IPv6 parity:** control both A and AAAA, and dual-stack ports/routes.
8. **No bypass paths:** direct IPs/alternate DNS/DoH/DoT/DoQ or unmanaged proxies must be addressed.
9. **Exceptions with owner, expiry, and audit:** avoid permanent wildcard allows.
10. **Clear fail behavior:** plan for resolver outages or policy service unavailability.
11. **End-to-end observability:** correlate DNS queries with flow/app decisions.
12. **Privacy by design:** do not use DNS logs to collect personal data beyond purpose.

### 4.1. No single allowlist fits every environment

Dev/staging, production, CI, payment processors, desktop users, and Kubernetes system components have **very different domain needs**. An overly narrow DNS allowlist can break certificate issuance, package updates, identity login, telemetry, or private service discovery; an overly broad one provides little control.

## 5. Three independent decisions in an outbound request

Example **orders-api → https://api.partner.example/v1/status**.

```mermaid
flowchart TD
    Start["orders-api wants to call api.partner.example"]
    DNS{"DNS resolver policy\nallows query?"}
    IP{"Network egress policy\nallows IP/port/route?"}
    TLS{"TLS hostname/cert\nand peer identity valid?"}
    Auth{"API authorization + data policy\npermits operation?"}
    Allow["Request processed"]
    Deny["Deny / fail with evidence"]
    Start --> DNS
    DNS -- "No" --> Deny
    DNS -- "Yes" --> IP
    IP -- "No" --> Deny
    IP -- "Yes" --> TLS
    TLS -- "No" --> Deny
    TLS -- "Yes" --> Auth
    Auth -- "No" --> Deny
    Auth -- "Yes" --> Allow
```

If the DNS query succeeds yet the **TCP connection times out**, do not assume the DNS policy is at fault. If TCP/TLS succeeds yet the API returns **403**, the cause is usually application authorization. If an app calls **203.0.113.10** directly, it can **skip the DNS step**; thus the diagram depicts the common flow, not a mandatory four-step sequence for every connection.

## 6. Specifying permitted resolvers

An organization should maintain a **list of approved resolver endpoints** with owner, region, IP family, encryption policy, service-level objective, and retention.

### 6.1. Common options

| Resolver model | When suitable | What must be governed |
|---|---|---|
| **Enterprise recursive resolvers** | On-prem, branch, shared corporate network | ACLs, recursion scope, zones, patches, logs |
| **Cloud VPC/VNet resolver** | Cloud workloads using provider-managed DNS | Service-specific policies, forwarders, logging |
| **CoreDNS in Kubernetes** | Pod service discovery, external recursive forwarding | CNI policies, upstream resolvers, namespaces |
| **NodeLocal DNSCache** | Reducing latency/load from Pod DNS | Node/hostNetwork path, per-node cache, policy behavior |
| **Secure DNS agent on endpoint** | Managed employee laptops/roaming devices | Tamper resistance, browser policy, split DNS |
| **Dedicated DNS security proxy/firewall** | Centralized threat feeds and policy | HA, rule review, false positives |
| **Approved encrypted DNS resolver** | When protecting queries over untrusted paths | Endpoint identity, transport policy, audit, DoH/DoT coverage |

### 6.2. Do not mix trusted and arbitrary fallback resolvers

Configuring multiple resolvers for HA is good **when all resolvers share the required policy boundary**. If the primary resolver enforces a domain blocklist while the secondary is an unfiltered public resolver, an outage can let applications **bypass the entire policy**.

Valid design:

- Two or more controlled resolvers with synchronized policies.
- Health checks and logged failover.
- No automatic fallback to unlisted public DNS.
- DNS policy enforced at the **source** and/or via network enforcement, not just config files.
- IPv6 resolver endpoints managed alongside IPv4.

## 7. Stub, recursive, and authoritative DNS: distinguishing log sources

The **stub resolver** on the OS/application typically receives requests from processes and forwards them to a recursive resolver. The **recursive resolver** looks up or retrieves answers from cache. **Authoritative DNS** is the authoritative source for records in the relevant zone.

### 7.1. Why does log location matter?

- **Client-side logs** may know the process/Pod/user, yet miss queries if an app uses its own resolver.
- **Recursive resolver logs** see the QNAME and client IP (or NAT/forwarder IP), but do not always know the source process.
- **External authoritative DNS** sees requests from recursive resolvers, not the original endpoint if queries are forwarded/cached.
- **Network flow logs** know source/destination IP:port, but usually lack plaintext QNAME for encrypted DNS.
- **Application traces** contain operation/URL and peer identity, yet do not reflect every DNS query when resolvers cache.

### 7.2. DNS caching skews counts

An application making 1,000 HTTPS requests to the same hostname does not necessarily emit 1,000 DNS queries. OS/stub/recursive caches, connection pooling, and DNS TTLs can make query counts much lower. Conversely, a DNS query event does not prove an HTTPS connection succeeded.

**Do not use the ratio of DNS queries to HTTP requests as an exact one-to-one comparison.**

## 8. Outbound DNS ports and protocols

| Protocol | Common transport/port | Meaning | Policy notes |
|---|---|---|---|
| **Traditional DNS** | **UDP/53** | Standard DNS queries/responses | Approved resolvers only |
| **DNS over TCP** | **TCP/53** | Large DNS payloads, fallback/appropriate transport | Do not block indiscriminately and break valid DNS |
| **DNS over TLS (DoT)** | **TCP/853** | Encrypts DNS queries inside TLS | Approved DoT endpoints only |
| **DNS over HTTPS (DoH)** | **HTTPS/TCP 443** common, also via HTTP/3 | DNS payloads carried inside HTTPS | Cannot block completely just by closing 853 |
| **DNS over QUIC (DoQ)** | **UDP/853** standard common port | Encrypted DNS over QUIC | Manage UDP 853 and variant paths |
| **DNSCrypt/other transports** | Product-dependent | DNS inside proprietary protocols | Inventory endpoints/processes |
| **mDNS** | **UDP/5353 multicast** | Link-local service discovery | Not treated as Internet recursive DNS |
| **LLMNR/legacy name discovery** | Protocol-specific | Local name resolution in some environments | Govern separately due to spoofing/poisoning risks |

**Do not open port 53 from every workload to the Internet.** TCP/53 can be valid even when UDP/53 works; DNSSEC/EDNS(0) and large answers may require TCP fallback. **DoH commonly blends into HTTPS/443**, so a "deny 53 to public Internet" rule is necessary but insufficient to block alternate resolvers.

### 8.1. Protocols are not strictly confined to default ports

Applications can use encrypted DNS on other endpoints/ports or carry DNS-like payloads over another channel. Anti-bypass policies must rely on **destination identity, endpoint management, proxy routing, and egress restrictions** rather than fixed port lists alone.

## 9. DNS over HTTPS/DoT/DoQ: privacy and control

Encrypted DNS protects queries from passive observation along the path between client and DNS server, yet can **remove the organization's resolver filtering/logging visibility** if clients use unapproved external services.

### 9.1. A sound strategy

- Permit DoH/DoT/DoQ **to an approved enterprise resolver** if it satisfies privacy and availability goals.
- Configure browsers/OS/endpoint agents **not to auto-enable public secure DNS fallback** outside policy.
- Use **egress firewalls/proxies and endpoint controls** to restrict unmanaged resolvers.
- When permitted, verify **destination TLS identity**, not just static IPs.
- Maintain dedicated policies for **BYOD**, as endpoint control differs from managed devices.
- Ensure **internal/split-horizon DNS** still resolves properly; avoid leaking internal names to public resolvers.
- Check **HTTP/3/QUIC** paths when proxies only inspect TCP/443.

### 9.2. Do not use DNS filtering as an unlimited covert surveillance tool

DNS queries can reveal internal service names, websites, and user habits. Policies need **clear security purposes, minimal retention, log RBAC, appropriate masking, and legal/policy compliance**.

### 9.3. When DoH traffic is encrypted

A network sensor observing an HTTPS connection to a DoH resolver may not see the QNAME. Without managing the resolver or endpoint, **you cannot guarantee domain classification from pure L3/L4 data**. Control the **egress path** and require approved resolvers rather than claiming visibility into plaintext DNS across all TLS sessions.

## 10. DNS policy by source: user, device, workload, and zone

A single policy applied across an entire CIDR rarely reflects real needs.

### 10.1. Source groups

| Source | DNS needs | Baseline |
|---|---|---|
| **Production payment workloads** | Internal APIs, processor, and service discovery | Dedicated resolver, narrow allowlist, audit |
| **Build/CI runners** | Package registries, artifact services, identity endpoints | Separated from runtime, threat filtering |
| **Managed employee endpoints** | Internet + intranet, SSO/MFA, browsers | Secure DNS, device posture, privacy |
| **Guest/BYOD** | Limited Internet, no internal zone exposure | Separate resolver/policy |
| **Kubernetes system Pods** | Cluster DNS, API/control-plane dependencies | Labels/namespaces and trusted resolver |
| **Database nodes** | Resolving genuinely needed systems | Minimal egress DNS; no wildcard Internet |
| **Monitoring/logging agents** | Telemetry endpoints | Approved collectors/issuers only |
| **Partner VPN users** | Permitted B2B application names | Split DNS for approved resources only |

### 10.2. Source IP mapping may fail to identify users

If many clients go through NAT or a DNS forwarder, the resolver sees only one source IP. Add **identity-aware DNS agents, resolver client metadata, endpoint telemetry, or network flow correlation** where products allow. Never assume a single user/Pod queried solely from a public egress IP.

## 11. Split-horizon DNS and internal zones

**Split-horizon/split-view DNS** lets the same name return different results by network/view, or restricts private zones to specific resolvers. This is often needed for **on-prem, VPNs, VPC/VNet private endpoints, Kubernetes, and hybrid clouds**.

### 11.1. Key requirements

- Internal names query the right **private resolver or conditional forwarder**, never sent arbitrarily to public recursive DNS.
- Public domains continue resolving via approved recursive paths.
- Overlapping zones must have **clear precedence**.
- Management, production, and guest networks may receive **different views** per permissions.
- Private endpoint DNS records must match **routes and certificate hostnames**.
- Test behavior separately from **on-prem, VPN, cloud VPCs, and Kubernetes Pods**.
- Provide HA forwarders/resolvers to limit blast radius during DNS failures.

### 11.2. Split DNS does not provide complete isolation

If guests cannot resolve an internal resource name yet still have a route to its private IP, they can attempt direct connections. **Firewalls and app identities** must still deny them.

### 11.3. Internal name leakage

When forwarding is misconfigured, queries such as **payroll-db.internal.example** can be sent to public recursive DNS. Even without returning records, the **QNAME leaks internal names**. Review DNS routing and query logging by data classification, not just successful responses.

## 12. Conditional forwarding and chain of custody for DNS queries

An organization may deploy:

```mermaid
flowchart LR
    POD["Pod / VM / Endpoint"]
    Local["Local approved resolver"]
    CF{"Zone-based forwarding"}
    Internal["Corporate authoritative DNS\ninternal.example"]
    Cloud["Cloud private resolver\nprivate zones"]
    Public["Approved Internet recursive\nthreat filtering"]
    POD --> Local --> CF
    CF -->|"internal.example"| Internal
    CF -->|"cloud.private zone"| Cloud
    CF -->|"other public names"| Public
```

### 12.1. Why is a forwarding diagram needed?

When investigating a blocked or leaked domain, you need to know:

1. Where did the client actually send the DNS query?
2. Which resolver handled the zone; was there a **cache hit**?
3. Did conditional forwarding carry the query across which networks or accounts?
4. At **which step** in the chain was domain filtering enforced?
5. Do logs at that step still retain **source workload** information?
6. Where does DNSSEC validation sit?
7. If upstream fails, which **fallback path** does the resolver use?
8. How long is the response cached, and does the application cache separately?

### 12.2. Lack of policy on secondary paths is a bypass

If a forwarder is permitted yet can forward to arbitrary unmonitored upstreams, stub-only policy can be undermined. Enforce **egress restrictions on resolver hosts**, governance of forwarder rules, and change auditing.

## 13. DNS firewalls: domain categories, reputation, and response policies

A **DNS firewall** may use **allowlists/denylists**, domain reputation, threat intelligence, domain age/category, or source-based decisions. Products differ in semantics: from returning **REFUSED/NXDOMAIN**, substituting a sinkhole IP, to logging and alerting without blocking.

### 13.1. Common rule groups

- **Malware/C2/phishing** domains confirmed by trusted sources.
- **Known data-exfiltration infrastructure** or domains flagged by the organization's defenses.
- **Newly observed/unregistered domain risk** per policy and business tolerance.
- **Explicit allow** for required APIs, CA/IdP, and update services.
- **Internal zones** and private endpoint names.
- **Categories** per company policy (e.g., production environments do not need social media), with legitimate exceptions.
- **Quarantine/monitor-only mode** when evidence is insufficient to block.

### 13.2. Allow/deny precedence is vendor-specific

Never assume **allow always overrides deny** or vice versa. Verify:

- Rule evaluation order/priority.
- Exception semantics.
- CNAME/result-chain handling.
- Regex/wildcard/suffix matching.
- Whether rules match request QNAME or also answer IP/CNAME.
- **Deny/alert/sinkhole** states.
- Caching and policy propagation lag.

**"A rule exists" does not prove the resolver enforced it.** Test from real sources with real query types and observe policy verdicts.

## 14. Domain allowlists: exact matching and careful wildcards

Simplifying policy to **allow *.example.com** can be dangerous because:

- Subdomains may be managed by other tenants or third parties.
- A SaaS provider uses per-customer hostnames, mixing permitted and unpermitted tenants under one suffix.
- Domains can have **NS delegated** to external systems.
- Wildcard/suffix matching easily overlooks **label boundaries**.
- Domains change owners, suffer takeovers, or CNAME to different endpoints.

### 14.1. Label-aware suffix matching

When permitting **api.partner.example**, policy must distinguish:

- **api.partner.example**: valid exact hostname if approved.
- **svc.api.partner.example**: only if corresponding subdomains are permitted.
- **api.partner.example.attacker.test**: **does not** belong to the approved suffix.
- **evilpartner.example**: not **partner.example**.
- **partner.example.**: FQDN with a trailing root dot; resolvers/normalization must handle properly.
- **Unicode/IDNA punycode**: must canonicalize per product rules to avoid lookalikes with different codepoints.

### 14.2. Wildcards do not control HTTPS content

Even a legitimate domain like **storage.example-saas.net** can let many tenants upload files. A domain allowlist aids reachability, **not proving a file is sent to a company-owned account**. DLP/SaaS API controls and identity authorization remain necessary.

### 14.3. Exceptions must expire

A domain exception needs an **owner, ticket, workload, action/purpose, QTYPE if needed, TTL/expiry, risk acceptance, and test evidence**. Avoid permanent wildcards as quick fixes.

## 15. CNAME, CDN, TTL, and DNS cache drift

A domain can return a **CNAME chain** to another name or multiple **A/AAAA answers** varying by time/region. This is normal CDN/SaaS behavior yet complicates DNS-based egress control.

### 15.1. Design questions

- Does the rule match the **initial QNAME** or the **entire CNAME chain**?
- Does the target CNAME belong to another trusted domain/entity?
- Which A and AAAA records are in the response; which IP does the client actually choose?
- When TTL expires, does the app **re-resolve**, or keep long-lived connections?
- Do DNS caches in the app/proxy/OS/recursive resolver have different TTLs?
- Does the firewall maintain dynamic IP sets from DNS answers? If so, how are **synchronization and race conditions** handled?
- Do DNS answers differ by GeoDNS, ECS, resolver location, or failover?
- Does policy apply when an HTTP client uses a **hardcoded IP** while SNI/Host remains the permitted name?

### 15.2. DNS rebinding

A domain can initially return a public IP and then switch to an internal/link-local address. If an application accepts user-supplied URLs and checks the hostname only once, this can become **SSRF/rebinding**. Protect by:

1. Validating URL scheme/host/port against an allowlist with an owner.
2. Restricting the **actual destination IP/range** at connect time, including IPv4/IPv6.
3. Blocking private/link-local/metadata targets when not required by the use case.
4. Keeping TLS certificate/hostname verification intact.
5. Restricting redirects or out-of-policy re-resolution.
6. Using an egress gateway or proxy to execute the real connection.

**A DNS allowlist alone is not a complete anti-SSRF solution.**

## 16. DNSSEC, encrypted DNS, and TLS: three distinct properties

| Mechanism | Primary protection | Does not provide by itself |
|---|---|---|
| **DNSSEC** | Authenticates DNS data origin and integrity via signatures when validated properly | Query encryption, QNAME privacy, API authorization |
| **DoT/DoH/DoQ** | Encrypts client ↔ DNS endpoint channel (and authenticates endpoint if configured properly) | Origin DNS data authenticity without DNSSEC; data authorization |
| **TLS to API** | Verifies server hostname/certificate and protects transport | Caller authorization, payload DLP, guaranteeing IP/domain is permitted |
| **mTLS to API** | Adds client identity verification at the peer | Business permission/idempotency |
| **DNS firewall** | Domain resolution policy, threat filtering | Blocking all direct-IP traffic and HTTPS exfil |
| **Network egress firewall** | Address/port/flow control | Full understanding of HTTPS content or data objects |

### 16.1. DNSSEC does not prove a domain is "safe"

DNSSEC proves a record is validly signed along the chain of trust, yet **signed domains can still be attacker-owned**. Conversely, a domain lacking DNSSEC is not inherently malicious. DNSSEC is **data origin authentication**, not content reputation or egress authorization.

### 16.2. DNSSEC validation and private zones

Private/split-horizon zones have distinct trust configurations; do not enable validation in a way that breaks all internal resolution before designing for it. Verify **trust anchors, forwarding, NSEC/NSEC3 handling, caching, and fail behavior** when deploying DNSSEC validation.

## 17. A resolved domain does not mean the request is permitted

Suppose the DNS firewall permits **api.partner.example** and returns **203.0.113.20**. The application can still:

- Connect to **203.0.113.21** using Host header `api.partner.example`.
- Call an IP directly from config without querying DNS.
- Connect via HTTPS through an **unmanaged HTTP CONNECT proxy**.
- Use a different IP/AAAA from DNS cache or another resolver.
- Send data to an **allowlisted multi-tenant service** targeting an unapproved tenant.
- Follow an HTTP redirect to a different hostname.
- Enable QUIC/HTTP3 while the gateway enforces only TCP.

### 17.1. Defense-in-depth design

An HTTP(S) connection should be checked across:

1. **Source:** workload/user/device identity.
2. **DNS:** allowed resolver and domain policy.
3. **Network:** destination IP, route, port, and outbound access.
4. **TLS:** expected hostname/SNI, certificate trust, and HTTP authority policy when inspecting.
5. **Application:** OAuth/mTLS audience, scopes, and resource authorization.
6. **Data:** content/file type/tenant/destination account complying with DLP.
7. **Logging:** correlation sufficient to prove where traffic actually went.

### 17.2. SNI is not absolute identity either

SNI helps identify the intended hostname in a traditional TLS handshake, yet **does not replace TLS certificate validation and HTTP authority/Host checks**; techniques like **Encrypted ClientHello (ECH)** can render SNI unreadable at network middleboxes. Assess inspection capability per real product/protocol without assuming all hostnames are observable.

## 18. Kubernetes: DNS policy for Pod egress

Kubernetes Pods typically use **Cluster DNS/CoreDNS** to resolve Service names and Internet DNS. Standard NetworkPolicy supports **Pod/namespace selectors, CIDRs, and protocols/ports**, yet **has no FQDN field** to allow a specific domain.

### 18.1. Sources and destinations to inventory

- Namespaces/Pods/workloads/ServiceAccounts emitting DNS queries.
- **CoreDNS** Pods and Service DNS IP.
- **NodeLocal DNSCache** if enabled.
- CoreDNS **upstream resolvers** / forward configuration.
- Private DNS zones/conditional forwarding.
- Cloud DNS service endpoints.
- NetworkPolicy ingress to DNS Pods and egress from app Pods.
- Alternate DNS clients such as custom resolver libraries/sidecars.

### 18.2. Default deny egress in an application namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
```

This policy isolates egress of selected Pods **when the CNI supports and enforces NetworkPolicy**. This configuration can block DNS and all dependencies if required allow rules are omitted. Do not apply to production without a dependency graph and rollback.

### 18.3. Allowing DNS only to verified-label CoreDNS Pods

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: orders
spec:
  podSelector: {}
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
```

**Important:** The label **k8s-app: kube-dns** is only a widely compatible example; specific CoreDNS/clusters may use different labels. Namespace names and DNS proxy/NAT mechanics can also differ. Verify **CoreDNS Pods, NodeLocal DNSCache, Service ClusterIP, pre/post-DNAT policy evaluation, and CNI behavior**.

### 18.4. Two policies do not solve the whole problem

The NetworkPolicy above **does not inspect QNAME**. It permits querying CoreDNS for any domain per CoreDNS/upstream policy; domain classification/blocking must occur at the **DNS resolver/filtering layer**. CoreDNS can forward to approved Internet resolvers; create a separate egress policy for **CoreDNS → upstream**, rather than letting every Pod query upstream directly.

## 19. CoreDNS upstream: a point to enforce DNS security

In a cluster, CoreDNS typically handles **Service discovery** and forwards non-internal zone queries to upstream resolvers.

### 19.1. Flow model

```mermaid
flowchart LR
    A["orders-api Pod"]
    NP["Pod egress NetworkPolicy"]
    C["CoreDNS\ncluster.local"]
    R["Approved recursive resolver\nDNS firewall/logs"]
    Pub["External authoritative DNS"]
    API["External API via egress proxy"]
    A -->|"UDP/TCP 53"| NP --> C
    C -->|"Forward public queries"| R --> Pub
    A -->|"HTTPS if separately permitted"| API
```

### 19.2. Protecting CoreDNS

- Restrict **who can modify CoreDNS ConfigMap/Corefile and Service**.
- Limit **CoreDNS egress to approved upstream resolvers**.
- Separate private cluster zones from public Internet resolution.
- Check cache behavior, negative caching, and forwarding loops.
- Observe CoreDNS latency, SERVFAIL, NXDOMAIN, and recursion/forward errors.
- Do not log all payloads/raw identifiers indefinitely if they contain internal names/PII.
- Test quorum/HA of upstream recursive resolvers.
- When a DNS firewall denies a domain, include a **reason code** tracing query to policy.

### 19.3. Do not turn CoreDNS into an arbitrary data forward proxy

CoreDNS still handles **DNS questions**; it should not be configured to blindly answer or forward private domains to the public Internet. Do not use a Resolver IP as a rationale for wildcard HTTPS egress across all Pods.

## 20. NodeLocal DNSCache and host-network paths

Some clusters enable **NodeLocal DNSCache**: Pods query DNS at a node-local address, and the cache forwards upstream. This reduces latency/load yet changes the packet path.

### 20.1. Risks with sample policies

- DNS destination may be a **node-local/link-local IP**, not a CoreDNS Pod IP.
- DNS traffic may traverse **hostNetwork/node** with different CNI semantics.
- Policies using a CoreDNS podSelector may **fail to match** the real DNS path.
- CoreDNS logs may see the node/cache address rather than the originating Pod.
- A bypass to public resolvers can still exist outside NodeLocal.
- Fallback behavior when the agent/cache fails must be governed.

### 20.2. Verification procedure

1. Check the actual resolver in `/etc/resolv.conf` of an authorized test Pod.
2. Verify NodeLocal DNSCache config, IP/port, and upstreams.
3. Inspect **effective dataplane**, DNS policy verdicts, and source attribution.
4. Test UDP/TCP 53 across cached and uncached names.
5. Test behavior when the node cache fails/restarts.
6. Keep **default deny with explicit allow** applied at the CNI's true enforcement point.

Do not conclude a DNS policy is wrong simply because a sample manifest misses the running topology; at the same time, never open **0.0.0.0/0:53** as a "quick fix."

## 21. FQDN-aware CNI policies: useful yet not standard Kubernetes

Some CNIs or gateways offer **domain-based egress policies**, sometimes tying DNS queries/responses to allowed IP sets.

### 21.1. Capabilities to verify

- Is FQDN matching **exact name, suffix, glob**, or regex?
- Is policy enforced with a mandatory **DNS proxy/visibility**?
- If an app uses a **custom resolver/DoH**, does the policy still hold?
- How quickly do TTL caches and propagation update IP allowlists?
- Do **shared CDN IPs** permit traffic to other tenants/domains?
- Are direct IPs and **IPv6 AAAA** blocked properly?
- How are **CNAME chains** handled?
- Does the controller/policy agent **fail-open or fail-closed** when DNS does not respond?
- How do service mesh routing, transparent proxies, and NAT alter source/destination?

### 21.2. Do not treat CNI-specific rules as portable YAML

Rules named `toFQDNs`, `DNSPolicy`, or similar are vendor-specific extensions, not standard `networking.k8s.io/v1 NetworkPolicy` fields. When needed, document **CNI name, version, CRD, DNS proxy mechanism, and testing** prior to rollout.

## 22. Cloud DNS policies: AWS, Azure, and Google Cloud

Each provider has different DNS/egress resources. Below is an **architectural evaluation framework**, not a guarantee of feature names or parity across all regions/SKUs at all times.

| Platform | Components to examine | What to verify |
|---|---|---|
| **AWS** | Route 53 Resolver, Resolver DNS Firewall, query logs, VPC endpoints, network firewall/SG/routes | Rule group associations, VPC scope, domain list semantics, endpoints/forwarding |
| **Azure** | Azure DNS Private Resolver, Private DNS zones, Azure Firewall DNS proxy/FQDN filtering when supported, NSG/UDR | Resolver forwarding rules, private endpoint DNS, DNS proxy/firewall plan/SKU, egress routes |
| **Google Cloud** | Cloud DNS policies/managed zones, query logging, forwarding/inbound/outbound server policies per capability, Cloud NGFW/egress proxy | VPC policy attachments, resolver forwarding, current DNS response policies and filtering features |
| **Kubernetes/managed clusters** | CoreDNS, NodeLocal, cluster DNS settings, and cloud resolver integration | CNI enforcement, worker-node routes, provider restrictions |
| **On-prem/hybrid** | Enterprise recursive, DNS firewall, conditional forwarders, VPN/interconnect | Zone ownership, HA, logging, ACLs, DNS leak paths |

### 22.1. Do not equate private DNS with DNS security

A **private DNS zone** only limits resolution scope per configuration; it does not stop devices from using other public resolvers or embedding data in external query names. **Network egress enforcement, resolver policies, and data controls** are required.

### 22.2. AWS: DNS Firewall concepts

When using **Route 53 Resolver DNS Firewall** within an eligible VPC, you can manage domain lists/rule groups and policy responses per supported features. Still evaluate:

- Domain categories and allow/deny priority.
- VPC associations and route/resolver flows.
- Whether workload DNS queries actually traverse the Resolver or use custom resolvers.
- IAM permissions to edit rule groups/associations.
- Logs/metrics, availability, and rule updates.
- HTTPS paths to public DoH resolvers or direct IPs **do not vanish automatically**.

### 22.3. Azure: private resolver and firewall are distinct functions

**Azure DNS Private Resolver** primarily handles recursive/forwarding resolution in hybrid/private DNS and should not be described as a DLP engine by default. When domain-aware filtering or outbound control is needed, design **Azure Firewall DNS proxy, FQDN/application rules, or equivalents** per capability and routing. Verify endpoint policies, DNS forwarding, and whether apps can bypass the firewall.

### 22.4. Google Cloud: DNS policy does not replace an egress firewall

**Cloud DNS** supports managing public/private zones and forwarding per configuration. Specific domain filtering/security response capabilities must be verified by actual service/version; never assume a standalone Cloud DNS policy inspects every file upload or DoH request. Separate **DNS observation** from **network firewall/proxy decisions**.

## 23. Hybrid DNS, VPC peering, and private endpoints

A hybrid system may resolve:

- **cluster.local** via CoreDNS.
- **corp.internal.example** via on-prem DNS.
- **privatelink.example.service** via a cloud provider's private DNS zone.
- **api.partner.example** via approved public recursive DNS.
- Selected names via **conditional forwarding** across VPCs/VNets/projects.

### 23.1. Paths can be more complex than expected

```mermaid
flowchart LR
    Pod["Production Pod"]
    Core["CoreDNS"]
    Cloud["Cloud private resolver"]
    VPN["VPN / Interconnect"]
    Corp["Corporate DNS"]
    Pub["Approved public recursive"]
    Pod --> Core
    Core -->|"Cloud private zones"| Cloud
    Cloud -->|"Corporate conditional zone"| VPN --> Corp
    Core -->|"Public external zones"| Pub
```

### 23.2. Protect the forwarding direction as well

- Never let public resolvers arbitrarily query private zones.
- Prevent **forwarding loops** between on-prem and cloud.
- Protect resolver endpoints/forwarders with network ACLs and admin permissions.
- Verify **private endpoint IPs and TLS hostnames** properly, avoiding direct-IP workarounds.
- Evaluate DNS response policies with **IPv4/IPv6/NAT64** if hybrid includes IPv6-only workloads.
- Test DNS forwarder failover without auto-falling back to public DNS for private zones.
- Never grant a VPC resolver access to every internal network simply because peering exists.

## 24. DNS64/NAT64, IPv6, and outbound policy

In some IPv6-only networks, **DNS64** synthesizes AAAA records from A records so clients can reach IPv4 endpoints via **NAT64**. This case requires dedicated review:

- Target IP used by the app may be a **synthesized IPv6 address**, differing from A records observed at other resolvers.
- FQDN/IP allow rules, proxies, and logs must understand the DNS64/NAT64 path.
- **IPv4 egress denies** do not necessarily cover IPv6 traffic.
- DNSSEC validation and DNS64 interact in ways requiring configuration per RFC/implementation.
- AAAA query patterns may differ noticeably from normal dual-stack apps.
- IPv6 default route `::/0`, firewalls, and IPv6 DNS resolvers must be governed.

**Do not assume every cloud uses identical DNS64/NAT64 semantics.** Verify capabilities and dataplanes in the target network, especially Kubernetes and private endpoints.

## 25. DLP starts with data classification and permission to send outward

**Data Loss Prevention (DLP)** is not just searching for a card-like digit string in a DNS query. It starts with defining **which data may leave an application, to which accounts/partners, with whose approval, and through which channels**.

### 25.1. Classify data before writing domain rules

| Data class | Example | Appropriate egress policy |
|---|---|---|
| **Public** | Public docs, published product info | May go to approved endpoints; still check malware/phishing |
| **Internal** | Hostnames, topology info, project codes | Avoid placing in public query names; govern private DNS |
| **Confidential** | Customer data, contracts, internal source code | Enforce API/account controls, proxy/DLP, identity, and audit |
| **Highly restricted** | Secret keys, tokens, sensitive payment data | Never place in DNS QNAMEs, logs, or unapproved outbound workflows |

An **allowlisted domain** can still receive unauthorized data if an application sends to the wrong SaaS account or sends sensitive files. Thus DNS allowlisting should align with **destination governance** and **data access policies**, not act as a document permission system.

### 25.2. "DNS only carries domain names" is false for arbitrary queries

Query names can contain application-controlled labels. If a secret is concatenated into a subdomain, resolvers and authoritative infrastructure can observe it via DNS mechanics. Defense layers need:

- Ensuring applications never use **untrusted user-controlled data** as QNAMEs.
- Monitoring anomalous query patterns without over-collecting.
- Blocking connections or risky domains per approved domain policy.
- Never logging sensitive payloads verbatim in DNS logs during investigations.
- Restricting workload access to secrets at the source, since **egress DLP is the last line**.

## 26. Signals for detecting DNS tunneling and exfiltration

DNS tunneling can abuse DNS as a **communication channel outside name resolution**, with crafted query names, responses, or exchange sequences. This lesson focuses on **detection, defense, and policy testing**, not instructions for building exfiltration channels.

### 26.1. Signals to combine

| Signal | Possible meaning | False positives to consider |
|---|---|---|
| **Unusual QNAME length/label count** | Query contains long strings or abnormal structure | Tracking, challenge tokens, service discovery |
| **High-entropy domain labels** | Machine-generated or encrypted content | CDN cache keys, telemetry IDs, DKIM-like lookups |
| **Many unique subdomains under same eTLD+1** | Continuously changing data in QNAME | Per-session hostnames, service telemetry |
| **High NXDOMAIN rate** | Malformed/guessed names or exfil patterns | DNS misconfiguration, search suffix expansion |
| **Sustained query burst from one workload** | Loop, compromised agent, or data channel | Updaters, monitoring, test environments |
| **TXT or unusual query types** | Queries for custom protocol or misuse | SPF/DKIM/DMARC, domain verification |
| **New domain on sensitive workload** | Destination outside dependency graph | Legitimate release or new provider endpoint |
| **No corresponding authorized app flow** | Suspicious DNS-only communication | Resolver caches, prefetch, negative lookups |
| **DoH to unmanaged endpoint** | Bypassing DNS logs and resolver policy | Browser defaults, users using legitimate privacy services |
| **Periodic structured queries** | Beaconing or exfil channel | Scheduled jobs or health probes |

**Never treat a fixed entropy/length threshold as definitive proof of exfiltration.** DNS legitimately carries many machine-generated names. Compare **workload baselines, domain age/ownership, volume, QTYPE, incident context, and corroborating evidence**.

### 26.2. Baseline by workload type

A **static backend with no Internet access requirement** emitting thousands of unique subdomains per minute is far more anomalous than a **browser endpoint** loading websites/CDNs. Similarly, mail infrastructure using TXT DNS for SPF/DKIM is valid and must not be blocked simply because QTYPE is TXT.

### 26.3. Do not rush to call an NXDOMAIN burst an attack

Kubernetes search suffixes can cause queries to append multiple suffixes, trying a short hostname under several search domains. A misconfigured resolver or recently deleted record also causes NXDOMAIN spikes. Inspect **QNAME patterns, source, negative caching, deployment timelines, and authoritative responses** before classifying.

## 27. Workflow for handling a suspicious DNS query

```mermaid
flowchart TD
    Q["DNS query from approved resolver"]
    Owner{"Source workload/user\nidentified?"}
    Pol{"Matches allowed/internal\nor known denied policy?"}
    Detect{"Abnormal pattern +\nthreat context?"}
    Act["Permit / Block / Monitor\naccording to reviewed policy"]
    Corr["Correlate device/workload,\nflow, process and app traces"]
    Risk{"Credible exfiltration\nor compromise evidence?"}
    IR["Incident response\ncontain and preserve evidence"]
    Review["Review false positives,\nowner and policy updates"]
    Q --> Owner
    Owner -- "No / weak" --> Corr
    Owner -- "Yes" --> Pol
    Pol --> Detect --> Act
    Act --> Corr --> Risk
    Risk -- "Yes" --> IR --> Review
    Risk -- "No / uncertain" --> Review
```

### 27.1. Block, monitor, or sinkhole?

A DNS security product may:

- **Allow** and log queries.
- **Alert-only** to gather evidence during rollout and reduce false positives.
- **Block** with an appropriate response per product/zone policy.
- **Sinkhole** by returning a controlled address instead of the real address for controlled monitoring/research.

**Sinkholing is not appropriate for every application or query type.** Returning a forged address can cause traffic to inadvertently send credentials to the wrong place or obscure error diagnostics if poorly designed. Consider **privacy, TLS mismatches, auditing, rate limits, and legal approvals**.

### 27.2. When must a workload be isolated?

If credible evidence points to **malicious DNS-based exfiltration**, you may need to:

1. Restrict out-of-policy DNS queries/destinations from the specific source.
2. Constrain workload egress per runbook.
3. Revoke broad credentials/ServiceAccounts if exposure is likely.
4. Preserve logs and artifacts with clear provenance.
5. Check DoH/IP-direct traffic to uncover alternate paths.
6. Recover the service using a clean deployment and verified policies.
7. Avoid blocking DNS across all systems on a single uncertain signal.

## 28. Domain reputation, threat intelligence, and false positives

Threat feeds aid detection yet can **lag updates, lack context, or misclassify legitimate domains**. DNS policies need a threat-intelligence lifecycle process.

### 28.1. Data source lifecycle

- Identify **feed owner, reliability, update frequency, and coverage**.
- Separate **confirmed malicious domains** from **suspicious/newly seen**.
- Check ownership changes, expired domains, and registrars/hosting.
- Maintain reviewed **allow exceptions** when false positives impact production.
- Do not let ordinary users silently override security blocklists.
- Log the **rule/feed version** behind each deny for post-incident review.
- Track **time to block**, **false-positive rate**, and **dwell time** of risky domains.

### 28.2. Legitimate domains can be abused

An attacker can use **allowlisted cloud storage, paste/site builders, or public SaaS** to receive data. DNS reputation sees a legitimate service hostname without knowing which **tenant/account/URL/object** is accessed. **SaaS governance, CASB/SWG, proxies where appropriate, token/audience restrictions, DLP, and API authorization** are required.

## 29. Centralized DNS logging and visibility limits

A solid DNS audit system answers:

- **Who or which workload** issued the query?
- Which domain/QTYPE was queried?
- Which resolver/forwarder handled it?
- Which policy rule version decided allow/deny?
- Was the result A/AAAA/CNAME, REFUSED, NXDOMAIN, or SERVFAIL?
- Did the query target a private zone or external public zone?
- Which HTTPS/outbound flow followed?
- Was there a bypass path or client using out-of-policy DoH?

### 29.1. Common fields

| Field | Operational value |
|---|---|
| timestamp, timezone, resolver_id | Reconstruct timelines across hosts |
| src_ip/src_port, node/workload/service_account | Identify source when evidence supports |
| qname_canonical, qtype, qclass | Understand resolution intent |
| response_code, answers | Separate denies, errors, caches, and results |
| policy_rule_id, action, rule_version | Confirm enforced policy |
| resolver_path, forwarding_zone | Check DNS leaks and split horizon |
| client_transport | UDP/TCP/DoT/DoH per capability |
| query/response size, latency | Detection and availability |
| cache_hit, dnssec_validation | Distinguish caching/validation if available |
| flow/session/trace correlation | Bind DNS to actual connections |
| confidence/data_visibility | Note missing attribution or encrypted visibility |

### 29.2. Limitations to state explicitly

- **Recursive cache hits** prevent upstream DNS logs from seeing every client request.
- NAT/forwarders obscure source users/Pods.
- Multiple processes share a source; IP logs do not identify the process.
- TLS/DoH to external resolvers can hide QNAMEs from network sensors.
- A sent query **does not prove the response was used**.
- Flow logs cannot automatically tie an A/AAAA answer to a TCP session amid multiple connections/caches.
- DNS answers can change within TTL while clients hold long-lived sessions.
- Systems may not record full CNAME/authority answers.

**Do not claim complete attribution when telemetry sources are missing.** Explicitly state conclusion confidence.

## 30. DNS policy and correlation event sample

```json
{
  "event_time": "2026-11-28T09:30:00Z",
  "event_type": "dns_egress_policy_decision",
  "source": {
    "cluster": "prod-cluster",
    "namespace": "orders",
    "workload": "orders-api",
    "source_ip": "10.20.10.15",
    "identity_confidence": "verified_by_cluster_telemetry"
  },
  "resolver": {
    "id": "corp-dns-a",
    "transport": "udp",
    "destination_port": 53
  },
  "question": {
    "qname": "api.partner.example",
    "qtype": "A"
  },
  "policy": {
    "id": "PROD-ORDERS-DNS-EGRESS",
    "version": 12,
    "action": "ALLOW",
    "rule": "approved-partner-api"
  },
  "response": {
    "rcode": "NOERROR",
    "answers": ["203.0.113.20"],
    "dnssec_validated": null
  },
  "related_flow_id": "flow-demo-001",
  "related_flow_authorization": "verified_separately",
  "sensitive_qname_content_redacted": true
}
```

This is a **custom-designed schema** to teach log structure, **not the default output** of AWS Route 53 Resolver, Azure, Cloud DNS, CoreDNS, or a SIEM. `dnssec_validated: null` indicates no evidence; never set `true` unless the resolver actually supplies validation signals.

### 30.1. Do not log raw QNAMEs containing sensitive data

When a QNAME appears to carry secret information, the SOC may need to keep a **hashed/masked string** in dashboards while securing the raw source under incident procedures, rather than exposing the full string broadly. Never use DLP features in a way that accidentally creates **a second leaked-data store**.

## 31. Policy-as-Code: vendor-neutral DNS egress baseline

This is a **target-describing pseudopolicy**, not valid configuration for direct import into Kubernetes NetworkPolicy, cloud DNS Firewalls, or specific DNS servers.

```yaml
policy_id: PROD-DNS-EGRESS-BASELINE
scope:
  environment: production
  workloads:
    - orders-api
    - inventory-api

resolver_access:
  default: deny
  allowed_destinations:
    - id: corp-recursive-a
      transports: ["udp/53", "tcp/53"]
    - id: corp-recursive-b
      transports: ["udp/53", "tcp/53"]
  unmanaged_public_dns: deny
  unmanaged_encrypted_dns: deny
  verify_ipv4_and_ipv6: true

domains:
  internal_zones:
    - suffix: cluster.local
      resolver_view: kubernetes
    - suffix: corp.internal.example
      resolver_view: corporate
  explicitly_allowed:
    - name: api.partner.example
      owner: integrations-team
      purpose: approved-business-api
  security_blocklists:
    - confirmed-malware-domains
    - confirmed-exfiltration-infrastructure
  default_for_external_names: deny_or_review_by_workload

detection:
  monitor_unusual_unique_subdomains: true
  monitor_nxdomain_bursts: true
  monitor_qname_size_entropy: true
  monitor_new_domains_for_sensitive_workloads: true
  correlate_with_process_and_egress_flows: true
  avoid_automatic_severity_from_one_signal: true

actual_connections:
  enforce_egress_firewall_or_proxy: true
  require_tls_hostname_verification: true
  keep_application_authorization: true
  apply_data_classification_dlp: true

governance:
  require_owner_change_approval: true
  exceptions_require_expiry: true
  log_policy_version_and_decision: true
  prevent_direct_ip_and_resolver_bypass: true
  privacy_review_of_dns_logs: true
```

### 31.1. Separate policies for specialized workloads

A workload like a **CI package builder** may need many update domains; applying the production payment allowlist would break builds. Separate **source workload identity, environment, and purpose** rather than widening the organization-wide allowlist.

### 31.2. Avoid conflicting egress rules

If DNS policy allows a domain while the firewall blocks the IP, the connection remains blocked: explain that as **layered coordination**. If the firewall allows all TCP/443 while DNS policy denies a domain, an IP-direct client can still send data. **Policy reviews must examine the full chain.**

## 32. Governing permissions to change DNS and network policies

Strong DNS security controls can be neutralized if too many principals can alter resolvers, forwarders, or policy associations.

### 32.1. Sensitive operations

- Changing DNS resolver addresses in DHCP, VMs, containers, browsers, or endpoint agents.
- Editing **CoreDNS ConfigMap** or NodeLocal DNSCache upstreams.
- Creating/editing **conditional forwarding rules** for private zones.
- Adding wildcard domain allows to the DNS Firewall.
- Modifying DNS policy priority/associations on VPCs/VNets/projects.
- Opening TCP/UDP 53, TCP/UDP 853, or HTTPS egress to unapproved resolvers.
- Changing SG/NSG/VPC firewall routes to bypass proxies.
- Disabling query logs, altering log retention, or deleting alert rules.
- Altering private DNS zones/records to redirect services elsewhere.

### 32.2. Least privilege by role

| Role | Permitted actions | Should not hold by default |
|---|---|---|
| Application owner | Request domain additions for specific services | Changing all resolvers or allow-all egress |
| Network/DNS operator | Manage zones/forwarders via change control | Overriding security blocklists unapproved |
| Security engineer | Review domain risk and DLP policies | Issuing all workload credentials unilaterally |
| Platform automation | Deploy approved changes via IaC | Unrestricted edits across all VPCs/projects |
| SOC auditor | Read logs/alerts under RBAC | Disabling filters or deleting evidence |
| Break-glass admin | Recover under audited procedure | Daily operational usage |

### 32.3. Guardrails and drift

Combine **IaC/GitOps review, organization IAM, cloud config monitoring, admission controls, and rule expiration automation**. A "temporary allow all external DNS" rule needs an owner/expiry and cleanup test; otherwise it can outlive the incident that created it.

## 33. SLOs, availability, and fail behavior of DNS controls

DNS is a foundational dependency. When resolvers, forwarders, or policy decisions fail, impacts can cascade across authentication, service discovery, CI/CD, monitoring, and API calls.

### 33.1. Pre-rollout design

1. Provide **at least redundant resolver paths** matching policy and topology.
2. Measure DNS query latency p50/p95/p99 and cache hit ratios by source.
3. Monitor SERVFAIL, REFUSED, NXDOMAIN, and timeouts by appropriate **QNAME/QTYPE/zone**.
4. Check for forwarder loops and DNSSEC validation failures.
5. Distinguish **security denies** from **temporary authoritative failures**.
6. Assess impacts on **IdP/PKI/certificate issuance, private endpoints, and Kubernetes control planes**.
7. Have a **scoped rollback plan**, never opening all egress.
8. Verify behavior when the **primary resolver is unreachable** and when the policy backend is unavailable.

### 33.2. Fail closed or cached allow?

If the policy service stops responding, failing open for all domains can open an exfiltration path. Yet uncontrolled fail-closed can cause a cluster-wide outage. Designs can use **approved resolver HA, locally cached policies with bounded TTL, or approved exceptions**, backed by telemetry and defined authorities.

Never promise every DNS client shares the same fail behavior. **Resolver caches, OS stub behaviors, NodeLocal DNSCache, and browser secure DNS fallbacks** can produce different outcomes.

## 34. Operational metrics and dashboards for DNS egress

| Metric | Operational question |
|---|---|
| **DNS queries/s by workload** | Which source is spiking traffic? |
| **Allow/deny/monitor verdict counts** | What is policy blocking; are there false positives? |
| **NXDOMAIN/SERVFAIL/REFUSED rates** | DNS failure, block, or misconfigured zone? |
| **Unique FQDN/eTLD+1 per source** | Are new domains or subdomains growing? |
| **QNAME length/entropy distribution** | Anomalies warranting tunneling investigation? |
| **QTYPE mix (A/AAAA/TXT/CNAME...)** | Has behavior shifted from baseline? |
| **Cache hit ratio, forward latency** | Slowness in stub, recursive, or authoritative? |
| **Unapproved resolver attempts** | Are apps attempting direct DNS/DoH? |
| **DNS query to actual outbound flow correlation** | Do DNS allows lead to valid connections? |
| **Blocklist/feed age and update failures** | Is threat intelligence stale? |
| **Policy association coverage** | Which VPCs/VNets/namespaces lack protection? |
| **Rule exception age/expiry** | Are temporary allows being revoked? |
| **IPv4/IPv6 traffic split** | Is there an AAAA bypass path? |
| **False positive/incident mean time to resolve** | Is security filtering breaking SLOs? |

### 34.1. Avoid excessive metric label cardinality

Do not turn **full QNAMEs, user IDs, request IDs, or random subdomains** into Prometheus metric labels. Use **normalized zones/categories/services/workloads** for metrics, keeping granular queries in access-controlled, retention-bounded logs/traces.

## 35. Read-only DNS inspection commands on authorized sources

The commands below must **only be run on authorized hosts/clusters** to observe DNS, without changing firewalls, proxies, or resolvers. A `dig`/`nslookup` query still generates network packets, so keep it within authorized scope and never send real sensitive data in queries.

### 35.1. Linux: inspecting DNS and routes

```bash
# Resolver endpoints configured for use by the OS.
cat /etc/resolv.conf

# On systems with systemd-resolved, when available:
resolvectl status

# Routes to inspect IPv4/IPv6 paths to illustrative resolvers/targets.
ip -4 route show
ip -6 route show

# UDP/TCP sockets when read-permitted.
ss -tun
```

`/etc/resolv.conf` may point to a local stub rather than the final recursive resolver. DNS names may be processed via systemd-resolved, container runtimes, or proxies; trace the real chain.

### 35.2. DNS query types in a lab

```bash
# Illustrative name. In a lab, replace with an owned domain.
dig example.com A
dig example.com AAAA

# Test TCP fallback at a managed resolver:
dig +tcp example.com A

# Query an approved recursive resolver:
dig @192.0.2.53 example.com A
```

**192.0.2.53 is a documentation-only address**, not a live resolver. Never query public resolvers or suspicious content from a production workload to "test bypass." Cross-check **response codes and resolver policy verdicts**, not merely the presence of an A/AAAA answer.

### 35.3. Windows PowerShell

```powershell
# DNS servers configured on adapters.
Get-DnsClientServerAddress

# Local DNS cache (if permitted).
Get-DnsClientCache

# Test queries to an authorized domain.
Resolve-DnsName example.com -Type A
Resolve-DnsName example.com -Type AAAA

# Interfaces/routes.
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

A cached DNS answer may not trigger a query to the resolver during testing. To prove policy enforcement, use a **new test name owned by the organization** or an approved lab/test policy mechanism, paired with logs.

## 36. Read-only DNS observation in Kubernetes

```bash
# Inspect cluster DNS services and Pod labels.
kubectl -n kube-system get services -o wide
kubectl -n kube-system get pods -o wide --show-labels

# Inspect NetworkPolicies and allowed DNS egress.
kubectl get networkpolicy --all-namespaces
kubectl -n orders get networkpolicy default-deny-egress -o yaml
kubectl -n orders get networkpolicy allow-cluster-dns -o yaml

# Read Pod DNS policy/config from the API when permitted.
kubectl -n orders get pods -o yaml

# Inspect network/DNS events in the namespace under investigation.
kubectl -n orders get events --sort-by=.lastTimestamp
```

**Do not read Secrets or print all Pod environment variables** just to debug DNS. Pod YAML output can contain sensitive details such as URLs, image metadata, service accounts, or references; limit sharing and retention.

### 36.1. In CoreDNS environments

Read the CoreDNS ConfigMap only when authorized and per runbook:

```bash
# Common CoreDNS configmap name; verify on the real cluster.
kubectl -n kube-system get configmap coredns -o yaml
```

Corefiles can contain private zone names, upstream resolver IPs, and internal configuration. Never edit forwarders manually to "test," as a misconfiguration can cause a cluster-wide DNS outage.

### 36.2. Verifying policy in the dataplane

Confirming DNS policy operation requires at minimum:

1. A source test Pod with exact namespace/labels.
2. Lab-owned approved and blocked resolver endpoints.
3. Valid A/AAAA/and sometimes TCP queries.
4. Denied domain queries within an **authorized test zone**.
5. CNI/DNS resolver logs showing the verdict.
6. Separate HTTPS connection tests proving post-DNS egress control.

Do not infer "policy pass" merely because the Kubernetes API returns a valid YAML object.

## 37. Investigation workflow for a mistakenly blocked domain

A production API suddenly fails to call **api.partner.example** after a DNS policy rollout. Steps to take:

```mermaid
flowchart TD
    A["Approved app reports DNS/HTTP failure"]
    B{"DNS response exists\nvia approved resolver?"}
    C{"Correct A/AAAA/CNAME,\nprivate/conditional zone?"}
    D{"DNS policy verdict\nALLOW/BLOCK/ERROR?"}
    E{"Network egress IP/port\nroute allowed?"}
    F{"TLS hostname/cert and\nAPI AuthZ pass?"}
    Z["Correlate logs and policy version;\napply narrowly scoped fix"]
    X["Check stub/cache,\nresolver availability and upstream"]
    Y["Check DNS rule priority,\nfeed/exception and owner"]
    R["Investigate firewall/proxy/NAT\nand application status"]
    A --> B
    B -- "No" --> X --> Z
    B -- "Yes" --> C
    C -- "Wrong" --> X --> Z
    C -- "Correct" --> D
    D -- "Block/Error" --> Y --> Z
    D -- "Allow" --> E
    E -- "No" --> R --> Z
    E -- "Yes" --> F
    F --> Z
```

### 37.1. Distinguishing error codes

- **NXDOMAIN**: the name does not exist in the queried view/authority, or policy actively returns NXDOMAIN.
- **REFUSED**: the resolver refused per mechanism/policy or configuration.
- **SERVFAIL**: resolution error such as upstream/validation/recursion failure; check logs.
- **Timeout**: network, unavailable resolver, firewall drop, or service failure.
- **NOERROR without A**: the name exists but lacks a record of the queried type.
- **TLS unknown_ca/hostname mismatch**: DNS may have returned the right IP, yet trust on the HTTPS leg failed.
- **HTTP 401/403**: usually authentication/authorization, not a DNS block.
- **HTTP 429/502/503/504**: rate/gateway/upstream issues, separate from the resolver.

**A single response code does not always prove a single root cause.** Correlate policy verdicts, query context, and destination flows.

## 38. Incident runbook: suspected DNS exfiltration

### Step 1 — Verify the signal

Record **source workload/host**, QNAME patterns (sensitive data masked), query rate, recursive resolver, policy verdict, timestamps, flow logs, and recent changes. Compare against baselines/legitimate telemetry. Do not immediately label "malware" based on high entropy alone.

### Step 2 — Scope the blast radius

- Across how many hosts does the same domain appear?
- Only one Pod/process or multiple workloads?
- Do query names relate to **internal secrets, customer data, or source code**?
- Are there out-of-policy **DoH/DoT/DoQ** endpoints or IP-direct egress?
- Are there signs of **credential compromise/SSRF** or over-privileged service accounts?
- Did requests go through an **approved resolver** or bypass?
- Is there **authoritative domain ownership** tied to a legitimate partner?

### Step 3 — Proportionate containment

If evidence is credible:

1. Restrict DNS/egress from the source via approved network policies.
2. Block known malicious domains/resolver endpoints per impact/risk.
3. Revoke/rotate potentially exposed credentials per response procedures.
4. Evaluate isolating the endpoint/Pod while preserving forensic evidence collection.
5. Do not spread QNAMEs containing sensitive data into broad tickets/chats.
6. Verify **legitimate services stay up** or have a replacement path.
7. Do not merely delete a DNS rule if the leak originates in application code or secret storage.

### Step 4 — Root-cause investigation

- Was there SSRF/RCE/a compromised dependency?
- Did an untrusted pipeline or package generate the queries?
- Which process actually sent the queries, supported by host/eBPF/EDR evidence?
- Is the domain attacker-controlled or part of a legitimate SaaS?
- Where did the data flow bypass policy: **application, resolver, or egress gateway**?
- Why did DLP/IDS/endpoint controls not detect it earlier?
- Was there **policy drift or rogue DNS configuration**?

### Step 5 — Recovery and improvement

Restore the workload with trusted artifacts, revoke excess privileges, fix DNS egress policies, add controls against resolver bypasses, update detection baselines, preserve audits, and run **positive/negative regression tests**. If real data exposure is possible, coordinate with **privacy/legal/incident response owners** per organizational procedures.

## 39. Ten real-world scenarios

### 39.1. Case A — A Pod uses public DNS to evade filters

**Context:** `orders-api` is configured to use CoreDNS, yet a library directly queries another public resolver over UDP/53. The central DNS firewall monitors only CoreDNS and misses those queries.

**Defense:** block Pod-to-Internet UDP/TCP 53 outside approved resolvers, restrict CoreDNS upstreams, inspect IPv6 DNS, and enable host/CNI egress visibility.

**Verification:** valid queries via CoreDNS succeed; queries to a **lab-owned unapproved test resolver** are denied and attributed to the source in logs.

### 39.2. Case B — Browser DoH breaks split-horizon DNS

**Context:** a managed laptop on VPN queries an internal name while the browser enables secure DNS pointing to a public DoH endpoint. Intranet names fail to resolve or leak to external resolvers.

**Defense:** enterprise endpoint/browser DNS policy, approved DoH resolver, split DNS configuration, and egress controls.

**Verification:** private domains query only the right resolver/view; across policy updates, internal DNS keeps working and unlisted external DoH is unused.

### 39.3. Case C — Suspected DNS tunneling from anomalous subdomains

**Context:** a workload that rarely uses DNS suddenly sends many long unique subdomains to a never-before-seen domain.

**Investigation:** gather source metadata and redacted DNS logs, cross-check recent releases/jobs, domain ownership, threat intelligence, QTYPE, NXDOMAIN, and host process evidence.

**Outcome:** escalate to a security incident only with **corroborating evidence**; telemetry libraries can also emit machine-generated domain names. If exfil is confirmed, contain at the source and close non-DNS bypass paths.

### 39.4. Case D — Blocking TXT breaks email authentication

**Context:** a DNS security rule blocks all TXT records because "TXT is used for tunneling," breaking SPF/DKIM/DMARC or domain verification.

**Lesson:** DNS query type is not inherently malicious. Allow valid queries per service dependencies; base detection on **source, domain, volume, and content patterns** rather than unconditionally blocking all TXT.

### 39.5. Case E — CNAME to CDN breaks FQDN firewall

**Context:** a partner API uses a CNAME chain to a CDN with rotating A/AAAA records; the firewall holds a stale DNS cache IP set, causing regional timeouts.

**Remediation:** examine DNS answer/TTL chains, actual destination IPs, and egress gateway/CNI policy sync. Do not add **allow 0.0.0.0/0:443**; use a domain-aware proxy with identity/TLS or a supported update mechanism.

### 39.6. Case F — Private endpoint resolves to a public IP

**Context:** a storage private endpoint is created, yet workloads in another VPC receive public A records due to missing private DNS zone associations or conditional forwarders.

**Risk:** traffic may take public routes, get blocked, or bypass designed monitoring paths.

**Remediation:** verify **view/zone ownership, VPC links/forwarding, CNAME chains, routes, and service DNS docs**. Test private resolution from each network and confirm proper TLS hostnames.

### 39.7. Case G — DNS firewall allows domain while DLP still alerts

**Context:** an app uploads a file with customer data over HTTPS to an allowlisted SaaS domain. DNS policy permits it because the hostname is valid.

**Analysis:** DNS policy did its job of resolving; the issue lies in **destination account, user permissions, and payload classification**.

**Remediation:** SaaS tenant restrictions, identity-aware egress proxy/CASB/DLP, application AuthZ, and data classification. Never confuse DNS allow with authorized data transfer.

### 39.8. Case H — CoreDNS blocked after default deny egress

**Context:** after deploying a default-deny egress NetworkPolicy, apps fail with "could not resolve host."

**Investigation:** source Pod labels, CoreDNS namespace/labels, CoreDNS Service IP, NodeLocal DNSCache, and dataplane DNAT semantics; check both TCP/UDP 53.

**Remediation:** open traffic to the actual resolver per CNI/cluster topology while keeping default deny for other targets. Test both Service names and approved external names.

### 39.9. Case I — DNSSEC validation failure mistaken for a malicious domain

**Context:** a partner domain returns SERVFAIL after DNSSEC signing/DS record changes, while threat-filter logs show no deny.

**Investigation:** recursive validator logs, trust anchors/DS/DNSKEY, authoritative answers, caches, and upstream availability.

**Remediation:** coordinate with zone/registrar owners to repair the chain of trust; do not disable DNSSEC validation organization-wide just to fix one domain unless explicitly exception-reviewed.

### 39.10. Case J — IPv6/DoQ path absent from DNS reports

**Context:** the firewall blocks public IPv4 UDP/53, yet apps have global IPv6 access and can reach an out-of-policy encrypted resolver.

**Risk:** DNS queries bypass central logging and domain filtering.

**Remediation:** inventory **IPv4/IPv6, UDP/TCP 53, DoT/DoQ, and DoH**; apply endpoint/workload policies, egress gateway/host firewalls, and test the exact paths.

## 40. DNS egress and DLP test matrix

| ID | Authorized test | Expected outcome |
|---|---|---|
| **T01** | Valid workload queries approved recursive | Allow with log/verdict |
| **T02** | Workload uses out-of-policy public DNS UDP/53 | Deny per network control |
| **T03** | Workload uses out-of-policy public DNS TCP/53 | Deny, no TCP fallback bypass |
| **T04** | Client tries DoT TCP/853 to unapproved endpoint | Deny per egress design |
| **T05** | Client tries DoQ UDP/853 to unapproved endpoint | Deny/observe per enforcement capability |
| **T06** | Managed browser tries out-of-policy public DoH | Endpoint/egress controls block or alert |
| **T07** | Approved enterprise encrypted DNS resolver | Allowed with valid TLS endpoint identity |
| **T08** | CoreDNS internal Service name query | Resolves properly via cluster zone |
| **T09** | NodeLocal DNSCache on policy-enforced node | DNS works without creating bypass |
| **T10** | CoreDNS configured with wrong upstream | Alert/validation blocks policy drift |
| **T11** | Private DNS query forwarded to exact zone | Private QNAME not sent to public resolver |
| **T12** | Conditional forwarding loop in lab | Detected/recovered without opening public fallback |
| **T13** | Public approved domain A record | NOERROR/answer per exact DNS view |
| **T14** | Public approved domain AAAA record | Consistent IPv6 DNS/egress policy |
| **T15** | Confirmed blocklist domain in test zone | Blocked with reason code and log |
| **T16** | Benign domain sharing suffix outside allowlist | Not wrongly matched by wildcard allow |
| **T17** | Exact host matched while attacker appends suffix | Does not match allow |
| **T18** | Punycode/IDN canonicalization against test set | Not confused by Unicode/homographs |
| **T19** | CNAME chain to another domain | Handled per approved policy semantics |
| **T20** | A/AAAA changes after TTL in lab | IP/FQDN policy avoids stale data beyond bounds |
| **T21** | Client calls direct IP without DNS query | Network egress/proxy still blocks if unauthorized |
| **T22** | HTTPS Host/SNI differs from intended target | TLS/identity/egress policy not bypassed |
| **T23** | HTTP redirect to unpermitted domain | Redirect target denied per policy |
| **T24** | SaaS domain allowed yet target account in wrong tenant | DLP/tenant AuthZ blocks upload |
| **T25** | Valid TXT record for approved service | No false positive solely from QTYPE=TXT |
| **T26** | NXDOMAIN burst from search suffixes in lab | Config quirk distinguished from real incident |
| **T27** | Test domain emits synthetic high-entropy labels | Contextual alert without storing secrets |
| **T28** | Low-DNS workload emits unusual unique subdomains | Detection includes owner/source evidence |
| **T29** | Query to valid newly seen domain post-rollout | Reviewed/monitored before erroneous block |
| **T30** | Workload with custom DNS library | Approved resolver enforced despite library |
| **T31** | Kubernetes default-deny egress policy | No direct out-of-policy DNS remains |
| **T32** | Kubernetes allows UDP/TCP 53 to right CoreDNS labels | Pods can resolve |
| **T33** | Kubernetes CNI lacks NP support | Preflight detects lack of enforcement |
| **T34** | Pod DNS service IP via CNI DNAT | Dataplane test passes per topology |
| **T35** | HostNetwork Pod or NodeLocal resolver | Host-level controls and logs complete |
| **T36** | IPv4 blocked while IPv6 resolver path exists | No alternate bypass |
| **T37** | IPv6-only Pod uses DNS64/NAT64 | DNS and actual connection policies align |
| **T38** | Resolver cache hit | Missing upstream log not misread as bypass |
| **T39** | Primary resolver unavailable | HA works without falling back to rogue resolver |
| **T40** | DNS firewall policy service outage | Fail behavior matches approved design |
| **T41** | DNSSEC-invalid test zone in lab | Validation failure separated from threat block |
| **T42** | Cloud private endpoint name after peering | Right private DNS view, TLS, and route |
| **T43** | New policy association on VPC/namespace | Coverage, owner, and logs verified |
| **T44** | Unauthorized user edits DNS rules/forwarders | IAM/RBAC deny |
| **T45** | Temporary domain allow expires | Permission revoked, dependent app reviewed |
| **T46** | DNS log contains synthetic sensitive content | Redaction and access controls operate |
| **T47** | Negative test on lab domain correlated with flow | Explicitly records DNS verdict ≠ HTTPS authorization |
| **T48** | Canary rollout of a new block rule | False positives, SLO, and rollback measured |
| **T49** | Proxy allows HTTPS while DNS denies domain | Cannot use IP-direct alternate path to bypass |
| **T50** | Egress gateway/mesh TLS rotates cert | DNS policy and TLS identity tested separately |
| **T51** | B2B endpoint has IPv4/IPv6/region failover | DNS/allowlist/proxy does not widen trust boundary |
| **T52** | Simulated query logs and incident response | Timeline, owner, policy IDs, redacted evidence exist |

**Tests must use owned or authorized domains, resolvers, and workloads.** Never conduct real DNS tunneling, transmit real secrets, scan public resolvers, or load-test/DoS partner systems to prove policy.

## 41. Common misconceptions

| Misconception | Why wrong | Accurate understanding |
|---|---|---|
| "A DNS firewall blocks all exfiltration" | HTTPS/SaaS/direct-IP paths still exist | DNS + egress + DLP/API controls |
| "Blocking UDP/53 stops all DNS" | TCP/53, DoH, DoT, DoQ, and alternate paths exist | Govern resolvers and transports |
| "Blocking TCP/853 stops all encrypted DNS" | DoH usually rides over HTTPS/443 | Endpoint/egress policy |
| "DNS logs tell which process queried" | NAT, forwarders, shared resolvers lose attribution | Endpoint/workload correlation |
| "No DNS query means the app didn't connect" | DNS caches, direct IPs, long-lived connections | Observe actual flows |
| "Resolver allowed domain means HTTPS is allowed" | Decisions occur at two separate layers | Check network/TLS/app |
| "DNSSEC means a domain is non-malicious" | DNSSEC only authenticates signed records | Separate reputation and AuthZ |
| "DoH automatically makes the web safer everywhere" | DoH only protects the client-to-resolver hop | Still need TLS, identity, and filtering |
| "Public resolver fallback on internal failure is fine" | Leaks private QNAMEs and bypasses policy | Approved HA resolvers |
| "Private DNS zone is network segmentation" | Clients can still connect via direct IP | Firewall + identity |
| "A records suffice; AAAA isn't needed" | Dual-stack/IPv6 has separate paths | Test both IPv4 and IPv6 |
| "Wildcards are safe under the same suffix" | Multi-tenancy/NS delegation/domain takeover | Scoped allows and owner review |
| "Just block all TXT" | SPF/DKIM/DMARC and verification are valid | Context-aware detection |
| "High NXDOMAIN rate means malware" | Search suffixes/misconfigs also spike NXDOMAIN | Baseline/source analysis |
| "High entropy means data is being stolen" | Telemetry/CDN names can have high entropy | Multi-signal evidence |
| "A CNAME to a CDN stays trustworthy forever" | Backend/tenant/owner can change | Actual destination validation |
| "DNS TTL always dictates the IP an app uses" | OS/app caches and connection reuse differ | Inspect data plane |
| "FQDN NetworkPolicy is built into core Kubernetes" | Native policy has no FQDN selector | CNI/vendor/proxy extensions |
| "Having a NetworkPolicy manifest means DNS is blocked" | CNI might not enforce; NAT differs | Negative tests |
| "CoreDNS policy alone blocks browser DoH" | DoH does not have to use CoreDNS | Endpoint/egress controls |
| "NodeLocal DNSCache shares exact CoreDNS Pod policy" | Node-local path varies per CNI | Verify actual IPs/hooks |
| "NAT egress IP identifies a single workload" | Many workloads share one IP | Workload identity, flow correlation |
| "Allowing a public SaaS domain means right tenant" | Multi-tenant hosting | Account/tenant-level DLP |
| "Sinkholing has no side effects" | Redirects traffic elsewhere, causing TLS errors | Review response action |
| "Closing external DNS fully solves SSRF" | Direct IP/link-local metadata remains | App + network + IAM |
| "TCP/443 is always a valid HTTPS API" | Carries DoH, proxies, arbitrary payloads | TLS/application-aware policy |
| "DNS logs hold no sensitive data" | QNAMEs can contain internal names/data | Redaction/retention/privacy |
| "One block rule finishes the incident" | Malware/source/alternate paths remain | Host IR + credentials + DLP |
| "Azure Private Resolver is DNS DLP by itself" | Forwarding differs from content inspection | Product-specific DNS proxy/firewall |
| "All cloud DNS policies share identical semantics" | Providers/regions/SKUs differ | Validate features and enforcement |
| "On SERVFAIL just open all DNS egress" | Could be DNSSEC or upstream error | Troubleshoot the right layer |
| "Watching only the resolver dashboard suffices" | Bypasses/direct-IP/DoH skip the resolver | Egress flow/host/proxy telemetry |
| "All DNS queries must be stored forever" | Privacy, storage, and data minimization | Purpose/risk-based retention |
| "Tighter allowlists are always safer" | Can break IdP/CA/updates and force workarounds | Dependency graphs + tests |
| "Pushed policy means dataplane updated" | Caches/agents/associations lag | Runtime verification |

## 42. DNS egress policy deployment checklist

- [ ] Inventory of workloads/users/devices, outbound resources, and DNS requirements by owner exists.
- [ ] List of **approved recursive resolvers**, IP families, transports, regions, and HA exists.
- [ ] Workloads cannot arbitrarily pick public DNS UDP/TCP 53 out of policy.
- [ ] DoT/DoH/DoQ and browser/OS secure DNS fallback are governed appropriately for devices.
- [ ] Standby resolvers share the **same security policy**, opening no rogue fallback path.
- [ ] Forwarder/private DNS zone ownership is defined for cloud, on-prem, and Kubernetes.
- [ ] Split-horizon names do not leak to public resolvers.
- [ ] DNS firewall has documented domain categories and allow/deny semantics.
- [ ] Wildcard/suffix matching is reviewed for label boundaries, IDNA, delegation, and takeover risks.
- [ ] Policies cover CNAME chains, CDN answers, A/AAAA, TTL/caching, and DNS rebinding.
- [ ] DNSSEC validation strategy exists without treating DNSSEC as a malware classifier.
- [ ] IPv6, DNS64/NAT64, and dual-stack paths are checked if used.
- [ ] CoreDNS/NodeLocal DNSCache are properly inventoried, including CNI/NAT/hostNetwork semantics.
- [ ] Kubernetes default-deny egress NetworkPolicy permits DNS for the right sources and ports.
- [ ] CoreDNS upstream talks only to approved resolvers with network/host restrictions.
- [ ] Confirmed whether FQDN controls exist in the actual deployed CNI/vendor product.
- [ ] DNS allow does not implicitly grant HTTPS; network egress firewall/proxy and TLS identity exist.
- [ ] Apps/APIs separately enforce authorization, OAuth/audience, DLP, and data classification.
- [ ] Public SaaS access is restricted to the right tenant/account, not just domain.
- [ ] No out-of-policy direct-IP/SSRF/metadata/alternate NIC/proxy bypasses exist.
- [ ] DNS query/decision logs include proper source attribution and explicitly stated confidence levels.
- [ ] QNAMEs containing secrets are not stored verbatim in broad dashboards/tickets.
- [ ] Retention, privacy, access controls, and audits exist for DNS logs.
- [ ] NXDOMAIN/SERVFAIL/REFUSED, query rates, unique subdomains, and entropy are monitored against baselines.
- [ ] DNS tunneling detection combines multiple signals and checks false positives.
- [ ] Threat feeds have owners, update monitoring, and false-positive handling procedures.
- [ ] Policy rules/associations/forwarders are governed via IAM and code review.
- [ ] Policy-as-code, exception expiry, and alerts for rule drift/rogue DNS are in place.
- [ ] TLS/PKI/IdP, package registries, telemetry, and certificate renewal dependencies are accounted for.
- [ ] Resolver/policy backend HA and fail behavior have been tested.
- [ ] Positive tests cover approved domains, private DNS, A/AAAA, UDP/TCP 53, and cloud endpoints.
- [ ] Negative tests cover unapproved resolvers, DoH/DoT/DoQ, direct IPs, and denied domains.
- [ ] Tests cover Kubernetes Pods, NodeLocal, on-prem, VPNs, cloud VPCs, and IPv6 if used.
- [ ] Failure-injection lab tests resolver outages, broken forwarders, and DNSSEC validation.
- [ ] Test matrix distinguishes DNS denies, network timeouts, TLS failures, and API 403s.
- [ ] Runbooks exist for false-positive DNS blocks and DNS exfiltration incidents.
- [ ] Every change has an owner, change ID, canary, rollback, and evidence from the real dataplane.
- [ ] No tests run outside authorized assets/domains/resolvers, and no real secrets are sent via DNS.

## 43. Summary

**DNS policy for outbound requests** is a critical foundation for controlling **where applications send DNS queries, which domains resolve, how anomalous queries are detected, and how evidence is gathered when DNS is abused for command communication or data exfiltration**. Policies must govern **approved resolvers, UDP/TCP 53, encrypted DNS transports, private/split-horizon zones, Kubernetes CoreDNS/NodeLocal, cloud forwarding, and IPv4/IPv6**.

However, **DNS allow/deny is not equivalent to network egress authorization or DLP**. An allowed DNS query can still lead to an HTTPS request to the wrong tenant, while clients using direct IPs or alternate DoH can evade resolver observation. Architectures must combine **DNS filtering + firewalls/egress gateways + TLS hostname/mTLS identity + application AuthZ + data classification/DLP + endpoint/host security**, verifying real paths with logs, flows, audits, and positive/negative tests.

Within the **SECURITY_NETWORK_SECURITY** module, the lesson succeeds when **legitimate DNS flows preserve service discovery and API availability; out-of-policy resolvers/domains/egress are blocked; tunneling or exfiltration signals are analyzed in context rather than by guesswork; and every major outbound decision carries verifiable evidence**.
