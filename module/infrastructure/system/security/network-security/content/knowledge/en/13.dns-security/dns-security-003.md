# DNS Cache Poisoning

> **Chapter:** DNS security  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Scope:** Protecting domain name resolution and DNS caches within a defense-in-depth network architecture: segmentation, firewalls, VPNs, IDS/IPS, DNS, Wi-Fi, cloud, traffic analysis, and intrusion monitoring.

## 1. What Is DNS Cache Poisoning?

**DNS cache poisoning** occurs when **incorrect or improperly authenticated** DNS information is inserted into the cache of a name-resolution component, causing subsequent queries to receive false results until the cached entry is replaced, expires, or is remediated. The affected component may be a **recursive resolver**, DNS forwarder, DNS proxy, or an OS/application cache, depending on the path and contamination mechanism.

A hypothetical example: a user visits portal.example.com, which should resolve to 203.0.113.24 for the managed service. However, a poisoned cache returns 198.51.100.66. If the client trusts that answer, it will attempt to connect to the wrong destination. Consequences can include **traffic redirection**, **credential or data theft if other verification layers also fail**, service disruption, or steering users to infrastructure operated by an unauthorized party.

The names and IP addresses in this lesson are documentation-space examples, **not live DNS data**. Seeing DNS return an unexpected IP **is not enough to prove cache poisoning**: CDNs, geo-routing, split-horizon DNS, DNS failover, and recently updated records can all legitimately produce different results.

**Key takeaway:** DNS cache poisoning breaks the **integrity and trusted origin of resolution data**. It is not simply "slow DNS" or "a domain failing to resolve." Defending against it requires controlling **what data enters the cache, how responses are validated, which devices use which resolvers, and how anomalies are monitored**.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the recursive DNS lookup flow and which record types are cached.
2. Distinguish DNS cache poisoning from on-path DNS spoofing, DNS hijacking, and legitimate record changes.
3. Understand the roles of response matching, transaction IDs, source ports, bailiwick checking, and DNSSEC.
4. Design secure internal resolvers across segmented networks, VPNs, Wi-Fi, DNS egress policies, and cloud environments.
5. Use logs, TTLs, multi-vantage observations, and diagnostic queries to identify incidents.
6. Execute a controlled workflow for investigation, containment, root-cause remediation, targeted cache invalidation, and recovery verification.

## 2. How Does DNS Resolve Domain Names and Use Caching?

When an application needs an IP address for a hostname, it typically calls the OS or library **stub resolver**—which may consult a local cache—and sends a query to a configured **recursive resolver**. The recursive resolver checks its cache; if no suitable entry exists, it walks through root, TLD, and authoritative DNS servers or forwards via configured DNS forwarders.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Application / Stub resolver
    participant R as Recursive resolver + Cache
    participant Root as Root DNS
    participant TLD as TLD DNS
    participant Auth as Authoritative DNS
    U->>R: Query A/AAAA for portal.example.com
    alt Valid cache entry with remaining TTL
        R-->>U: Return RRset from cache
    else No suitable cached data
        R->>Root: Query to find resolution path
        Root-->>R: Appropriate delegation info
        R->>TLD: Query next level
        TLD-->>R: Authoritative info
        R->>Auth: Query target record
        Auth-->>R: DNS answer
        R->>R: Validate per policy and cache
        R-->>U: Return result
    end
~~~

This diagram shows a **conceptual model**. In practice, resolvers typically cache delegations already and may use forwarders, DNSSEC validation, aggressive negative caching, QNAME minimization, TCP connections, or encrypted DNS on certain hops. A query does not necessarily traverse all three levels (root/TLD/authoritative) every time.

### 2.1. What Is Caching Used For?

Caching reduces latency, cuts repetitive queries to authoritative servers, and increases resilience. When eligible data arrives, the resolver stores an **RRset (records sharing name, type, and class)** for a duration shaped by **TTL (Time to Live)** and resolver rules.

| DNS Element | Content | Relevance to Cache Poisoning |
|---|---|---|
| **QNAME/QTYPE/QCLASS** | Queried name, record type, and class | Answer data must match the actual query sent |
| **A/AAAA** | IPv4/IPv6 addresses of a hostname | False IPs can redirect clients |
| **CNAME** | Alias to another name | Poisoned cache can steer subsequent chain resolution |
| **NS and delegation** | Authoritative servers for a DNS zone | False delegation data can affect many queries |
| **MX/SRV** | Mail or named service targets | False data can affect mail and service discovery |
| **DNSKEY/DS/RRSIG** | Information used in DNSSEC | Supports verifying authenticity of signed data |
| **NXDOMAIN/NODATA** | Negative results with dedicated cache rules | Poisoned negative cache can make services appear non-existent |
| **TTL** | Allowed retention window | Helps gauge impact duration, but does not prove data accuracy |

### 2.2. Where Caches Can Live

- **Centralized recursive resolvers:** shared by many internal hosts.
- **DNS forwarders** on routers, firewalls, branch offices, or cloud services.
- **OS and applications:** Windows DNS Client, systemd-resolved, or DNS libraries; browsers and runtimes may also maintain separate caches.
- **Container/Kubernetes infrastructure:** CoreDNS, node-local DNS caches, sidecars, or proxy layers if deployed.
- **Private networks/VPNs:** clients may use VPN-assigned resolvers or alternate resolvers under split DNS rules.

**The same DNS discrepancy can exist across multiple caching layers.** Flushing a user workstation's cache will not fix a poisoned recursive resolver; conversely, flushing the recursive resolver while overlooking local caches can leave symptoms lingering on certain clients.

## 3. Cache Poisoning at the Defensive Modeling Level

A cache only becomes dangerous when a resolver **accepts and uses untrusted data as valid resolution data**. This can happen due to weak response verification, compromised upstream components, misconfigured forwarders, or an unauthenticated path permitting data modification.

~~~mermaid
flowchart TD
    A[Client requests name resolution] --> B[Resolver checks cache]
    B --> C{Valid cache with TTL?}
    C -- Yes --> D[Return cached data]
    C -- No --> E[Query configured DNS source]
    E --> F{Does returned data pass checks?}
    F -- No --> G[Discard or return error per resolver]
    F -- Yes --> H{Does DNSSEC / auth policy apply and succeed?}
    H -- Invalid for protected data --> G
    H -- Meets trust model requirements --> I[Cache RRset and respond to client]
    I --> D
~~~

This diagram shows only a **control model**: not every domain deploys DNSSEC, and the absence of signatures **does not automatically** cause resolvers to reject an unsigned zone. Security depends on the resolver properly applying policies to **secure**, **insecure**, and **bogus** data.

### 3.1. Where Can Bad Data Enter a Cache?

| Scenario | Affected Trust Boundary | Required Controls |
|---|---|---|
| Forged DNS responses from off-path | Resolver deciding which response truly belongs to a pending query | Transaction matching, entropy, bailiwick, DNSSEC validation |
| Modifying/forging responses on-path | Integrity of resolver–upstream or client–resolver path | DNSSEC, securing connections to trusted resolvers, network intrusion defenses |
| Compromised forwarder or resolver | Data source trusted by clients/resolvers | Hardening, IAM, config monitoring, patching |
| Client configured with malicious DNS | Endpoint's choice of resolver | DHCP/RA protection, endpoint security, NAC, VPN DNS policy |
| Unauthorized changes to authoritative zone | Authoritative source records altered | DNS provider/registrar permission governance, auditing, MFA, approved changes |
| Altered or wrong OS/app local cache | Data returned within endpoint scope | Endpoint protection, resolver path verification, cache flush after evidence capture |

Not every row in this table is **cache poisoning in the narrow sense**. For instance, an unauthorized yet valid-looking edit at the authoritative source is **DNS account/zone compromise**; switching an endpoint to a rogue resolver is **DNS hijacking**. Distinguishing these determines where to fix the root cause.

## 4. Validating DNS Responses: Why Matching Only the Domain Name Fails

In traditional DNS over UDP, a resolver needs to know whether a response truly belongs to an **outstanding query**. Factors can include:

1. **Transaction ID (DNS ID):** field linking query and response.
2. **Address and port tuple:** resolver IP, server IP, **source/destination UDP ports**, and direction.
3. **Question details:** QNAME, QTYPE, QCLASS, and query state.
4. **Timing/transaction state:** whether the response arrives while the query is still pending.
5. **Reasonableness of answer data:** authority, delegation, and bailiwick.
6. **Cryptographic verification where applicable:** DNSSEC validation of RRsets and trust chain.

Checking only a single field like transaction ID is **insufficient** as a defense. When multiple unpredictable query attributes are enforced consistently, forging an accepted response becomes harder; however, these attributes **do not provide cryptographic guarantees of data origin**.

### 4.1. Entropy of Transaction ID and Source Port

- **DNS transaction ID** has limited bit width in the DNS header and cannot serve as authentication proof.
- **Randomizing source ports** on outbound queries adds another unpredictable element. If NAT, middleboxes, or network appliances make source ports predictable, this protection weakens.
- **Never treat source ports or transaction IDs as cryptographic signatures.** They are probabilistic controls reducing the chance of accepting off-path responses.
- **DNS Cookies** and related techniques can help mitigate spoofing where supported by resolvers and authoritative servers, but do not replace DNSSEC when data authentication is required.

During configuration reviews, verify **resolver version, entropy mechanisms, NAT behavior, and middlebox constraints** against vendor documentation. There is no need to forge or inject spoofed packets on the network to confirm these conditions.

### 4.2. Bailiwick Checking

**Bailiwick** is how a resolver evaluates whether data included in a response falls within the responder's proper scope of authority and may be cached. For example, a response from an authoritative server for one zone should not be allowed to arbitrarily inject records for a **completely unrelated zone** into the cache.

The distinctions among **answer**, **authority**, and **additional sections**, delegation glue records, and zone boundaries make bailiwick handling far more involved than simple domain-string comparison. Resolver software must be kept patched and follow proper trust rules.

**Bailiwick checking reduces risk**, yet does not replace cryptographic verification of signed data where DNSSEC is available.

## 5. DNSSEC: The Most Important DNS Data Authentication Layer

**DNS Security Extensions (DNSSEC)** adds verification of **DNS data integrity and origin authenticity** using digital signatures and a chain of trust. Resolvers performing DNSSEC validation can detect forged data for properly protected zones instead of relying solely on a packet appearing to match a query.

### 5.1. DNSSEC Components

| Component | Role |
|---|---|
| **DNSKEY** | Zone's public key used to verify signatures |
| **RRSIG** | Digital signature attached to a signed RRset |
| **DS** | Record in the parent zone linking to a child zone's DNSKEY to build the trust chain |
| **Trust anchor** | Initial trusted starting point for a validator, typically a properly managed root trust anchor |
| **NSEC/NSEC3** | Signed proof of non-existence under the respective mechanism |
| **Validating resolver** | Resolver that actively checks signatures and trust chains before accepting data |

### 5.2. Conceptual Validation Flow

~~~mermaid
flowchart TD
    A[Resolver holds trusted trust anchor] --> B[Verify DS / DNSKEY links across zones]
    B --> C[Receive RRset and RRSIG at signed zone]
    C --> D{Are signature and chain of trust valid?}
    D -- Yes --> E[Secure state: may return validated data]
    D -- No when data must be verified --> F[Bogus: do not use data as valid answer]
    B --> G{Child zone unsigned and non-signing properly confirmed?}
    G -- Yes --> H[Insecure: handle per DNSSEC policy, do not treat as secure]
~~~

Not every missing signature leads to **SERVFAIL**: an unsigned zone properly proven **insecure** can still resolve normally without DNSSEC guarantees. By contrast, **bogus** data (expected to validate, but failing verification) usually causes a validating resolver to reject it and return an appropriate error, typically SERVFAIL.

### 5.3. What Are DNSSEC's Limitations?

- DNSSEC **does not encrypt queries** and does not hide hostnames from network observers.
- DNSSEC **does not authenticate users**, check website authorization, or replace TLS/HTTPS certificates.
- If an **authoritative zone or valid signing key is compromised**, false yet properly signed data can still pass validation; protect DNS administration and key lifecycles.
- DNSSEC does not automatically protect clients against **rogue resolvers, apps bypassing the validator, misconfigured trust anchors**, or tampering downstream of the validation point.
- **Unsigned** zones receive no cryptographic protection from DNSSEC.
- DNSSEC does not solve volumetric **DoS/DDoS**; signed responses still consume network and server capacity.

**DoT/DoH is not DNSSEC.** DNS over TLS (DoT) or DNS over HTTPS (DoH) protects the channel between a client and an authenticated resolver, reducing eavesdropping and tampering **on that hop**, but **does not prove authoritative data is signed** if the resolver does not validate. Conversely, DNSSEC can protect signed data even over unencrypted UDP DNS, provided the client trusts a valid validating resolver and answers are not altered post-validation.

### 5.4. Operational Risks of DNSSEC

DNSSEC requires attention to **system clocks, signature expiration, key rollovers, DS records at the registrar/parent zone, and trust anchors**. Misconfigured DNSSEC can cause validators to reject legitimate records—an availability incident, not automatically an attack.

When SERVFAIL occurs, check DNSSEC validation failures, authoritative connectivity, TCP/UDP transport, firewalls, MTU, and zone status. **Never disable DNSSEC validation system-wide merely to mask an undiagnosed fault.**

## 6. How Does DNS Cache Poisoning Differ from Other DNS Issues?

| Phenomenon | Key Mechanism | Indicators / Distinctions |
|---|---|---|
| **DNS cache poisoning** | Cache stores false/untrusted data | Multiple clients on the same resolver receive identical bad data; must confirm data resides in cache |
| **DNS response spoofing** | Forging responses on-path or off-path | May be rejected by resolver; becomes cache poisoning only if bad data is accepted/cached |
| **DNS hijacking** | Forcing clients to use a different resolver or altering resolution path | Check DHCP, VPN, routers, browser DoH, endpoint configs |
| **Authoritative DNS compromise** | Zone/records altered without authorization at the source | Check zone change logs, registrar/DNS provider IAM, authoritative NS consistency |
| **DNS rebinding** | DNS answers change over time to exploit browser/network boundaries | Does not necessarily poison recursive cache; requires web/network-layer controls |
| **DNS tunneling** | Data encoded/carried inside DNS queries and responses | Primarily channel abuse/exfiltration, not necessarily false cached answers |
| **Cache staleness** | Cache holds older data within TTL, serve-stale, or local app cache | Can be normal by design; check TTL and change timestamps |
| **Split-horizon / CDN geo-routing** | Legitimately different answers by network, region, or time | Compare against policy and authoritative records for each perspective |

Base investigations on **which record is correct per the zone owner** and **the specific client's resolution path**. Never infer an attack solely from "two resolvers returning different IPs."

## 7. Risks Affecting Users and Services

### 7.1. Website or API Redirection

If wrong A/AAAA records cause clients to connect to an unexpected server, risks include phishing, data theft, or disruption. However, when applications use **HTTPS with proper certificate/hostname verification**, reaching a machine lacking a valid certificate usually triggers a **TLS warning or connection failure**, rather than creating a valid HTTPS session with an imposter endpoint.

Defenses require **DNS integrity + TLS hostname verification + authentication**. Never disable TLS verification just because DNS is misbehaving.

### 7.2. Email and Service Discovery

False MX/SRV information can cause applications to try sending data to unexpected endpoints. For email and services with additional authentication layers, actual impact depends on TLS, domain policies, authentication workflows, and mail routing configs. Evaluate **what data is actually exchanged**, not just the DNS record.

### 7.3. Widespread Impact

A recursive resolver serving multiple subnets, branches, or VPN users can cause one poisoned answer to affect **many users simultaneously**. Protecting centralized resolvers, restricting DNS change permissions, and monitoring critical zones are therefore vital.

### 7.4. Availability and Reliability

Poisoned negative caches, broken delegations, or persistent validation failures can prevent a service from resolving, causing application timeouts even when the origin is healthy. DNS outages can look like firewall, VPN, or backend failures; separate **name resolution** from **IP connectivity** during diagnostics.

## 8. Secure Enterprise Resolver Architecture

Suppose an enterprise has **Users, Application, Database, Guest Wi-Fi, VPN-admin, Management, and Cloud workloads**, using centralized resolvers for managed assets.

~~~mermaid
flowchart TB
    U[Users subnet] --> F[DNS egress policy]
    A[Application subnet] --> F
    V[Managed VPN clients] --> F
    G[Guest Wi-Fi] --> GF[Separate DNS policy for Guest]
    F --> R[Internal validating recursive resolver]
    R --> Q[Controlled DNS forwarder / upstream]
    Q --> I[Internet authoritative DNS]
    R --> L[DNS query / validation logs]
    F --> L
    L --> S[SOC / SIEM]
    M[Management / IAM] -. Controlled administration .-> R
    GF --> GR[Policy-scoped guest resolver]
~~~

This diagram is a **logical model**: a validating resolver may resolve iteratively instead of using a forwarder; with split DNS, internal zones may be conditionally forwarded to internal authoritative servers. **Do not give public authoritative and internal recursive roles unrestricted shared access merely because they run the same DNS software.**

### 8.1. Boundaries That Must Be Protected

| Boundary | Design Rule |
|---|---|
| **Client → resolver** | Clients may only query authorized resolvers over UDP/TCP 53 or managed DoT/DoH per architecture |
| **Resolver → DNS sources** | Role-scoped egress, patched software, NAT awareness, and filtering of anomalous responses |
| **Resolver management** | Only authenticated Management subnets/VPN-admin may edit configs; MFA, RBAC, change logs |
| **Internal DNS / split horizon** | Define internal authoritatives/forwarders accurately; avoid leaking internal names externally |
| **Guest Wi-Fi and IoT** | No default access to internal zones; DNS policies matched to trust level |
| **Cloud/VPN** | Account for routes, VPC/VNet resolvers, split DNS, private zones, and bypass paths |
| **Resolver → SOC** | Normalized logs, minimized sensitive data, independent monitoring transport where appropriate |

### 8.2. DNS Egress Policy Cannot Be Just One UDP/53 Rule

DNS can use **TCP 53**, DoT typically uses **TCP 853**, DoH can run inside **HTTPS 443**, and applications can embed private resolvers. Blocking outbound UDP/53 alone does not prove every application uses the internal resolver.

In centrally managed networks, combine:

- Device resolver configuration via DHCP/VPN and endpoint policies.
- Subnet/zone egress firewalls covering appropriate UDP/TCP 53 flows.
- DoT/DoH governance via endpoint management, browser policies, or capable egress gateways rather than relying solely on ports.
- Testing across both **IPv4 and IPv6**, VPN split-tunneling, and Wi-Fi networks.
- Monitoring alternate resolution paths such as cloud or container DNS proxies/forwarders.

Forcing DNS through a trusted resolver **does not replace DNSSEC validation** and does not protect against compromise of the internal resolver itself.

## 9. Hardening Recursive Resolvers

### 9.1. Foundational Control Checklist

| Control | Role Against Cache Poisoning | Operational Notes |
|---|---|---|
| **Patch resolvers regularly** | Fixes parsing, validation, or cache-handling flaws | Track CVEs and maintain rollback plans |
| **Restrict recursion by client** | Prevents open resolvers and reduces abuse surface | Separate public authoritative from internal recursive |
| **Configure DNSSEC validation properly** | Verifies signed DNS data and chain of trust | Monitor bogus/SERVFAIL, rollovers, and trust anchors |
| **Randomize transaction ID / source port** | Reduces chance of accepting unmatched forged responses | Verify NAT and middleboxes do not reduce entropy |
| **Proper bailiwick and delegation handling** | Prevents trusting out-of-authority records in responses | Rely on maintained resolver engines, avoid obsolete software |
| **Trusted egress/upstream** | Reduces unexpected response sources | Protect connections when forwarding |
| **Least privilege for service accounts** | Limits blast radius if resolver is exploited | Separate admin access, logging, filesystem, and sandboxing if supported |
| **Separate roles and permissions** | Reduces risk of modifying both zones and recursive caches via shared accounts | IAM, MFA, audit, and change control |
| **Policy-based abuse/rate limiting** | Supports availability and mitigates overload | Avoid arbitrary hard thresholds that block legitimate DNS |
| **Telemetry and baselines** | Detects anomalous answer and validation shifts | Protect log data |

### 9.2. Policy Intent, Not Product-Specific Syntax

~~~yaml
# Pseudocode expressing requirements; DO NOT apply directly to BIND/Unbound/CoreDNS.
resolver_policy:
  name: "enterprise-validating-resolver"
  role: "recursive"
  listeners: ["approved-internal-interfaces"]
  allowed_clients: ["managed-users", "app-subnets", "approved-vpn-pools"]
  public_open_recursion: false
  dnssec_validation: true
  trust_anchor_management: "automated-and-monitored"
  accept_only_matching_responses: true
  source_port_randomization: true
  enforce_bailiwick: true
  upstreams:
    - "approved-forwarder-or-iterative-resolution"
  management:
    authorized_roles: ["network-security-admin"]
    audit_changes: true
  monitoring:
    track: ["answer_changes", "dnssec_failures", "cache_events", "query_errors"]
    redact_sensitive_queries: true
  incident_response:
    preserve_evidence_before_cache_invalidation: true
~~~

Behaviors like source port randomization and bailiwick handling may be **built-in engine defaults** without identically named config flags. Always translate policy intent using official documentation for the exact resolver version deployed.

## 10. Monitoring DNS to Detect False Data

Detecting cache poisoning is harder than matching one signature: many answers change legitimately due to TTLs, CDNs, or geography. Detection should combine **data accuracy, network context, and activity timelines**.

| Signal | Possible Explanation | Evidence to Cross-Check |
|---|---|---|
| Critical hostname suddenly returns unexpected IP | Poisoning, legitimate DNS change, or failover | DNS owner, authoritative data, change ticket, CDN policy |
| Multiple clients on same resolver get bad data | Shared cache/forwarder is suspect | Resolver identity, per-hop lookup, TTL, and cache status |
| Spike in DNSSEC validation failures/SERVFAIL | Bogus data, key/signature error, network path fault | DS/DNSKEY/RRSIG, validator logs, authoritative reachability |
| Unusual records in authority/additional | Possible unwanted delegation/glue data | Bailiwick logic, authorized query-response trace |
| IPv4 vs. IPv6 DNS answer discrepancy | AAAA config, CDN, split-horizon, or DNS issue | Inspect both A/AAAA, VPN, and DNS egress path |
| Sudden resolver change on endpoints | DHCP/RA/VPN/browser misconfig or hijacking | Endpoint policy, DHCP logs, router logs, browser DoH |
| Widespread DNS errors after network change | Firewall/NAT blocking TCP 53 or EDNS/PMTU | Routes, ACLs, logs, TCP fallback, packet sizing |
| Unexpected cache TTL or record values | Stale data or differing cache policy | Authoritative TTL, serve-stale, negative caching, query timing |

### 10.1. Where to Collect Telemetry

- **Resolver query/response/validation logs** or DNS security telemetry where supported.
- **Firewall flow logs** between clients and resolvers, and between resolvers and upstreams.
- **Endpoint configurations/logs**, including DNS server changes, VPN, and DoH/DoT policies.
- **Authoritative DNS/provider audits**, zone versions, record updates, and registrar events.
- **IDS/IPS/NDR** along DNS paths visible to sensors.
- **Synthetic DNS checks** from multiple networks/locations, compared against authoritative sources per split-horizon view.

DNS query logs can expose **internal hostnames, services users visit, or sensitive behaviors**. Apply data minimization, strict access control, retention limits, and redaction when sharing incident artifacts.

### 10.2. Do Not Mistake Anomalies for Conclusions

Returning multiple A/AAAA records or rotating CDN IPs is normal in many architectures. Decreasing TTLs across queries is normal cache countdown behavior. Some resolvers serve **controlled stale data** to preserve availability when authoritatives fail. Understand local policies before labeling an entry "poisoned."

## 11. Safely Reading DNS Responses and DNSSEC

### 11.1. Useful DNS Flags

| Flag or Field | Practical Meaning | What Not to Infer |
|---|---|---|
| **QR** | Whether message is query or response | Does not indicate data correctness |
| **AA** | Responder marks response as authoritative | Does not prove source trustworthiness or absence of tampering |
| **RD / RA** | Client requests recursion / server supports recursion | Does not mean the resolver validates DNSSEC |
| **AD (Authenticated Data)** | Trusted validator marks data as DNSSEC-authenticated | Untrustworthy if received from an untrusted server/path without local validation |
| **CD (Checking Disabled)** | Client requests skipping certain resolver validation checks per DNSSEC semantics | Should not be used to mask production DNSSEC errors |
| **RCODE** | Status such as NOERROR, NXDOMAIN, SERVFAIL | SERVFAIL has many causes beyond DNSSEC |
| **TTL** | Remaining or response cache duration | Not a cryptographic guarantee of record accuracy |

Running `dig` with **+dnssec** requests DNSSEC records where appropriate; **seeing RRSIG in the output does not mean `dig` itself validated DNSSEC**. Use a trusted validating resolver or a tool that verifies signatures against an appropriate trust anchor.

### 11.2. Statuses to Distinguish

- **NXDOMAIN:** queried name does not exist in the answered DNS context.
- **NOERROR with empty answer (NODATA):** name may exist, but lacks the queried record type.
- **SERVFAIL:** resolver did not complete resolution; could be DNSSEC bogus, timeout, connectivity failure, or misconfiguration.
- **REFUSED:** server declined to serve the query type or client source per policy.

Do not interpret every **NXDOMAIN** or **SERVFAIL** as cache poisoning.

## 12. Authorized Diagnostic Queries and Checks

The examples below perform ordinary DNS queries for systems you are authorized to monitor. **10.50.0.53** is a hypothetical internal resolver; **portal.example.com** and example IPs do not represent live systems.

### 12.1. Linux / macOS (with dig)

~~~bash
# Observe A answer from hypothetical internal resolver
dig @10.50.0.53 portal.example.com A

# Observe AAAA for dual-stack environments
dig @10.50.0.53 portal.example.com AAAA

# Request DNSSEC data where applicable; does not itself prove validation
dig @10.50.0.53 portal.example.com A +dnssec

# Test DNS over TCP 53 to diagnose UDP/path issues
dig @10.50.0.53 portal.example.com A +tcp

# On systemd-resolved systems, inspect configured system resolvers
resolvectl status
~~~

**Note:** queries may traverse system resolvers or VPN tunnels depending on configuration. Confirm you are comparing the **same DNS view**. When querying an authoritative server, first verify the true server from zone ownership/documentation rather than assuming an arbitrary address is authoritative.

### 12.2. Windows PowerShell

~~~powershell
# Check system DNS servers per interface
Get-DnsClientServerAddress

# View Windows DNS Client cache if available
Get-DnsClientCache

# Query an authorized test resolver
Resolve-DnsName portal.example.com -Type A -Server 10.50.0.53
Resolve-DnsName portal.example.com -Type AAAA -Server 10.50.0.53
~~~

**Difference between direct queries and local cache:** querying a specific resolver only shows what that server returns at that moment. Clients may still hold local cache entries, or apps/browsers may use separate resolvers. Never conclude local caches are clean from a single direct query.

### 12.3. Verifying DNSSEC

Where an independent validating tool such as **delv** is installed with properly configured trust anchors, it can be used in authorized environments:

~~~bash
# Verify using the tool's configured trust anchor and resolver
delv example.com A
~~~

Do not rely on an **AD** flag from an untrusted resolver as sole proof, and never disable validation to "make it work." Unsigned domains must be evaluated as legitimately insecure; do not assume `delv` will yield signed answers for every domain.

## 13. DNSSEC in Cloud, VPN, Kubernetes, and Wi-Fi

### 13.1. Cloud DNS and Private Zones

Cloud providers can offer internal resolvers, forwarding rules, private hosted zones, and certain DNSSEC features. **Zone signing capability and resolver validation capability are separate features**; never equate authoritative DNSSEC signing support with recursive resolvers automatically validating answers.

When deploying, verify:

- Which private/public zones are authoritative, and whether split-horizon or conditional forwarding exists.
- Which VPC/VNet uses which resolver via which routes/firewalls.
- For which queries/zones the resolver performs DNSSEC validation per vendor documentation.
- Whether requests from peering, VPN, serverless, containers, or other workloads can bypass the internal resolver.
- Whether DNS logs reach the SOC with proper access boundaries.

### 13.2. Kubernetes and Internal Service Discovery

In Kubernetes, **CoreDNS** typically handles cluster service name resolution and can forward external queries upstream. Caching can live in CoreDNS, NodeLocal DNSCache (if deployed), runtimes, or applications.

Inspect **ConfigMaps, upstream forwarding, network policies, service discovery, config update permissions**, and DNSSEC behavior of queried zones. Do not assume internal cluster names are automatically protected by public DNSSEC. Before altering upstream or DNS egress rules, test dependencies of pods, control plane, and system services.

### 13.3. VPN, Wi-Fi, and Endpoints

VPNs can push internal DNS resolvers and search suffixes, sometimes scoped to specific domain namespaces (**split DNS**). Multi-interface devices may query different resolvers depending on OS and browser policies.

On Wi-Fi networks, DHCPv4, DHCPv6, or **Router Advertisements with DNS info (RDNSS)** can influence a client's DNS choice where supported. **Rogue APs, DHCP servers, or RAs** are access-layer threats requiring Wi-Fi authentication, NAC, DHCP snooping/RA Guard (where appropriate), client isolation, and endpoint policy. DNSSEC validation does not replace protecting the **path to the resolver** or authenticating devices.

## 14. Example Analysis of Incorrect DNS Data

Suppose an organization owns **portal.example.com**, which under an approved change has A record **203.0.113.24** in a specific DNS view. Helpdesk receives reports that some devices in the Users subnet are getting **198.51.100.66**.

### 14.1. Initial Observations

| Component | Hypothetical Result | Question |
|---|---|---|
| Authoritative DNS (correct view) | 203.0.113.24 | Confirmed by owner against the change record? |
| Internal recursive resolver R1 | 198.51.100.66 | Returning bad data from cache or forwarder? |
| Internal recursive resolver R2 | 203.0.113.24 | Why does R1 differ from R2? |
| Host A using R1 | 198.51.100.66 | Is there any local cache or alternate DNS proxy? |
| Host B using R2 | 203.0.113.24 | Different DNS view/VPN/interface? |

**This is not yet proof of an attack.** Verify addresses, TTLs, CNAME chains, split DNS, recent record updates, CDN policies, authoritative NS, and resolver data.

### 14.2. Hypotheses to Evaluate

1. R1 has a **poisoned cache** after accepting an untrusted response.
2. R1 is querying a **different forwarder/upstream** that returned altered data.
3. R1 is serving a **different internal view** or holding unexpired TTL from a legitimate change.
4. An **authoritative zone/registrar change** occurred that the application team was unaware of.
5. The client is not actually querying R1 due to **browser DoH/VPN/split DNS**.
6. DNSSEC is misconfigured or not deployed, and data is evaluated via plain DNS mechanics.

### 14.3. Controlled Remediation

Collect R1 logs and cache entries before making changes; record timestamps, remaining TTL, QNAME/QTYPE, returned data, queried upstreams, config versions, recent changes, and DNSSEC status. After identifying root cause, fix policy/forwarding/validators or the authoritative source, then perform **minimally scoped invalidation** of affected caches. Retest from real clients, from R1/R2, and across A/AAAA and HTTPS/TLS.

**Do not flush caches enterprise-wide immediately before preserving evidence and fixing the source of bad data.** A resolver still receiving forged responses can be re-poisoned; broad flushes also spike upstream queries and can degrade performance.

## 15. DNS Cache Poisoning Incident Response Process

### Phase 1 — Detection and Scoping

1. Receive reports from users, SOC, synthetic monitoring, EDR, or application systems.
2. Identify **hostname, QTYPE, DNS view, subnet, clients, resolvers, timestamps**, and impact on HTTPS/API/email/VPN.
3. Record both the **wrong answer and the owner-verified expected answer** with timestamps/TTLs; do not rely on a "familiar" IP from outdated docs.
4. Compare logs/responses from the **correct authoritative source**, trusted validating resolvers, and suspect resolvers, accounting for geo/CDN/split-horizon.
5. Determine whether one client, one resolver, one branch, or the entire organization is affected.

### Phase 2 — Evidence Collection

- Resolver configuration/version, upstreams/forwarders, NAT/firewall paths, and access permissions.
- Query/response logs, cache entries, negative caches, and validation states where available.
- DNS provider audits, zone/registrar change history, DNSKEY/DS/RRSIG if using DNSSEC.
- Endpoint DNS settings, VPN/DoH policies, Wi-Fi/DHCP/RA logs.
- Client connection traces to the **received IP**, along with TLS errors, application logs, and proxy logs.

Store investigation artifacts with proper scoping and access controls, and **never record tokens or passwords** in evidence files.

### Phase 3 — Containment and Source Remediation

| Finding | Priority Action |
|---|---|
| Poisoned recursive cache, upstream/config verified clean | Invalidate only affected RRsets/cache entries, verify propagation |
| Untrusted or altered forwarder | Switch to approved source under change control, secure connection |
| Compromised resolver | Isolate management, preserve forensic evidence, rebuild trusted system |
| Compromised DNS provider/registrar | Lock access, restore records per owner, audit MFA/keys/logs |
| Rogue DNS at client/Wi-Fi | Fix DHCP/RA/VPN/endpoint policy and remove unauthorized source |
| Operational DNSSEC chain break | Fix signatures/DS/DNSKEY/clocks/rollover per owner, keep validation enabled |

Never resolve a DNS incident by **disabling TLS hostname verification, permitting arbitrary DNS servers, bypassing MFA, or disabling DNSSEC validation network-wide**.

### Phase 4 — Recovery Verification

- Queries across multiple clients and zones match authoritative policy.
- Validators handle **secure/insecure/bogus** data accurately with no new DNSSEC errors.
- False cache entries have been replaced or expired across relevant layers.
- DNS over UDP/TCP, IPv4/IPv6, VPN, and cloud forwarding operate as designed.
- Applications enforce **TLS certificate/hostname verification**, and API/SSO/email work properly.
- Query/validation logs, firewall/IDS telemetry, and alert pipelines return to normal.

### Phase 5 — Post-Incident Review

Document timeline, root cause, blast radius, broken trust paths, factors that allowed false data into cache, response decisions, residual risks, and improvement actions. Assign an **owner, due date, and regression test** for every DNS infrastructure change.

~~~mermaid
flowchart TD
    A[Alert on wrong / anomalous DNS] --> B[Verify owner, view, and authoritative answer]
    B --> C[Isolate cache / forwarder / endpoint]
    C --> D[Preserve evidence before changes]
    D --> E{Where is the root cause?}
    E -- Cache/Resolver --> F[Hardening / fix forwarding / scoped invalidation]
    E -- Authoritative/Registrar --> G[Restore zone, permissions, and DNSSEC]
    E -- Client/VPN/Wi-Fi --> H[Fix resolver selection and NAC/endpoint policy]
    F --> I[Test A/AAAA, DNSSEC, app/TLS]
    G --> I
    H --> I
    I --> J[Monitor recurrence and post-incident review]
~~~

## 16. Metrics and Alerts to Maintain

| Metric / Alert | Purpose | Misinterpretation Risk |
|---|---|---|
| RRset changes for critical domains outside change windows | Detect discrepancies needing verification | Legitimate CDN/failover also changes IPs |
| DNSSEC validation errors by zone and resolver | Detect bogus data or misconfiguration | SERVFAIL also has connectivity causes |
| NXDOMAIN/NODATA/SERVFAIL rates | Spot resolution anomalies | Typos or probing apps also raise NXDOMAIN |
| Share of queries via managed resolvers | Measure DNS egress policy coverage | DoH/DoT and embedded app resolvers may sit outside visibility |
| Resolver config/forwarder/trust-anchor drift | Detect shifts in trust sources | Must correlate with change tickets |
| Anomalous TTLs and serve-stale events | Help pinpoint cache issues | Counting-down TTL is normal cache behavior |
| DNS returning IPs outside expected inventory | Speed up redirection detection | Geo/CDN/split-horizon can be legitimate |
| Service TLS errors coinciding with DNS shifts | Correlate DNS results with app impact | Standalone cert issues mimic symptoms |
| Spike in recursive queries or outbound port anomalies | Aid detection of resolver/network anomalies | Needs baseline; do not declare spoofing from one metric |

Do not monitor only **DNS query counts**. Cache poisoning targets **returned data trustworthiness**; a poisoned cache can serve the same bad answer repeatedly without creating a query spike.

## 17. Testing and Verifying Defenses Without Launching Attacks

Testing should rely on **approved permissions and environments**. There is no need to forge packets, guess transaction IDs, or inject malicious responses on live networks to evaluate defense quality.

| Test | Scenario | Expected Outcome | Evidence |
|---|---|---|---|
| T-01 | A/AAAA queries from Users, App, and VPN | Resolver/path matches each zone's policy | DNS server config, flow logs, responses |
| T-02 | Valid DNSSEC domain checked by trusted validator | Data returned with proper validation status | Validator status, logs, or validation tool output |
| T-03 | Invalid DNSSEC data in a controlled lab | Validator rejects bogus data as valid | Validation error and response status |
| T-04 | Unsigned domain proven insecure | Resolver follows trust model without marking secure | Validator classification |
| T-05 | Client tries unauthorized external DNS | Egress policy detects/blocks as designed | Firewall, endpoint policy, and logs |
| T-06 | Client enables browser DoH or uses VPN split DNS | Does not break corporate DNS policy | Browser/VPN policy, resolver logs |
| T-07 | Approved record update with controlled TTL | Cache expires/updates per policy | Authoritative, recursive, client timing |
| T-08 | Temporary upstream outage in lab | Resolver recovers or errors per design without caching bad data | Availability logs, serve-stale metrics |
| T-09 | DNS server altered via rogue DHCP/RA in isolated lab | NAC/endpoint detects or blocks per policy | DHCP/RA Guard events and client config |
| T-10 | Test DNSSEC rollover configuration | Signatures and DS/DNSKEY transition cleanly without widespread SERVFAIL | Pre/post DNSSEC validation |
| T-11 | Resolver holding stale test entry in isolated environment | Follows evidence → scoped invalidation → verification workflow | Cache audit, query responses, change log |
| T-12 | Application receives wrong IP in lab | HTTPS hostname verification is not disabled to "fix" DNS | TLS error and client logs |

In tests T-03 and T-09, use only an **isolated lab or authorized dedicated test harness**—never inject false data into production resolvers or affect other users' devices.

## 18. Common Mistakes

| Misconception | Why It Is Wrong | Proper Approach |
|---|---|---|
| "DNS cache poisoning is whenever returned IPs differ." | CDNs, split DNS, and failover change IPs legitimately | Compare authoritative view, owner, TTL, and change history |
| "Enabling DNSSEC on authoritative protects all clients." | Requires trusted validators and verified trust chains | Test end-to-end, manage trust anchors |
| "DoH/DoT guarantees authoritative records are accurate." | Single-hop encryption does not prove zone signing/validation | Combine transport protection with DNSSEC validation |
| "Matching transaction ID means the response is real." | Limited field width, not cryptographic authentication | Port entropy, matching, bailiwick, and DNSSEC |
| "Seeing AD means the server is definitely trustworthy." | Flag can arrive over an untrusted path | Use a trusted validator, protect client–resolver channel |
| "Every SERVFAIL proves an attack." | Could be a broken DNSSEC rollover, timeout, or blocked TCP 53 | Inspect validator logs, routing, clocks, DS/DNSKEY |
| "Flushing cache fixes everything permanently." | Compromised upstreams or resolvers can re-serve bad data | Preserve evidence, fix source, perform scoped invalidation |
| "Blocking outbound UDP/53 stops all DNS bypass." | TCP 53, DoT, DoH, and embedded resolvers may still exist | Endpoint/browser policy, egress controls, and visibility |
| "DNSSEC eliminates the need for HTTPS certificates." | DNSSEC authenticates DNS data, not TLS sessions | Keep certificate/hostname validation and authz |
| "Measuring query rate alone detects poisoning." | One poisoned entry can be cached and reused for a long time | Monitor RRsets, validation, DNS views, and config sources |
| "DNS only has A records, so IPv6 doesn't matter." | AAAA and many other RRsets also affect connectivity | Check A/AAAA/CNAME/NS/MX and dual-stack |

## 19. DNS Cache Protection Checklist

- [ ] Maintain an inventory of recursive resolvers, forwarders, stub caches, and DNS paths across LAN, VPN, cloud, and Kubernetes.
- [ ] Know authoritative zone owners, registrars/providers, and change approvers.
- [ ] Permit only authorized clients to use recursive resolvers; never expose public open recursion accidentally.
- [ ] Keep resolvers patched and verify version/health, source-port entropy, and NAT behavior.
- [ ] Ensure resolvers match responses to queries and enforce bailiwick via maintained engines.
- [ ] Enable DNSSEC validation for signed data; manage trust anchors, DS/DNSKEY/RRSIG, and rollovers.
- [ ] Distinguish secure, insecure, and bogus states; never disable validation to dodge SERVFAIL.
- [ ] Govern DNS egress across UDP/TCP 53, DoT, DoH, IPv4/IPv6, and workload DNS proxies.
- [ ] Control DNS server selection via DHCP, VPN, Wi-Fi, RA, and endpoint/browser policies.
- [ ] Isolate Management and Guest Wi-Fi from unnecessary internal DNS privileges.
- [ ] Separate admin permissions across resolvers, authoritative DNS, and registrars; use IAM/MFA, auditing, and change control.
- [ ] Monitor RRsets/TTLs for critical names and DNSSEC validation errors against valid baselines.
- [ ] Correlate resolver logs with firewall, IDS/IPS, endpoint, VPN, and application/TLS telemetry.
- [ ] Protect DNS query logs from exposing internal names, personal data, secrets, and unauthorized access.
- [ ] Maintain a playbook to verify authoritative views, preserve evidence, fix sources, run scoped cache invalidation, and retest.
- [ ] Test DNSSEC, split DNS, cloud forwarding, cache expiry, and redundancy.
- [ ] Never treat DNSSEC as a replacement for TLS hostname verification, secure applications, or incident monitoring.

## 20. Self-Check Questions

**1. How does DNS cache poisoning differ from DNS spoofing?**  
DNS spoofing is supplying or forging a false answer; cache poisoning occurs when a resolving component **accepts and stores** false data, impacting subsequent queries. Not every forged response enters a cache.

**2. Why are source-port randomization and transaction IDs insufficient to prove data accuracy?**  
They make responses harder to predict and forge, but cannot verify cryptographic signatures over RRsets. DNSSEC provides origin/integrity assurance for properly signed and validated data.

**3. What does bailiwick checking protect against?**  
It prevents resolvers from accepting/caching accompanying DNS data from sources lacking proper authority, especially in authority/additional sections and delegation handling.

**4. Why can two recursive resolvers return different IPs without an attack?**  
Due to CDNs, split DNS, geo-routing, TTLs, serve-stale, or legitimate record updates. Verify the DNS view and authoritative policy before drawing conclusions.

**5. Does DNSSEC encrypt DNS queries?**  
No. DNSSEC authenticates the integrity and origin of signed data. DoT/DoH protects the channel between corresponding endpoints and does not replace DNSSEC validation.

**6. Why can an unsigned zone still resolve through a validating resolver?**  
If the absence of protection is properly proven along the chain of trust, the resolver can classify it as **insecure** and return results per policy without falsely marking it secure.

**7. Why shouldn't you flush every cache immediately upon seeing an unfamiliar IP?**  
Because doing so can destroy evidence and leaves the bad data source unfixed. First verify the authoritative view, isolate affected caches, remediate the root cause, and then invalidate in a controlled scope.

**8. How do you verify whether a client uses the corporate resolver?**  
Cross-check DNS server settings, DHCP/VPN, IPv4/IPv6, browser DoH, network flow logs, and queries from the actual client. Do not rely solely on a UDP/53 rule.

**9. If DNS returns a wrong IP but HTTPS raises a certificate error, what does that show?**  
It shows TLS hostname/certificate verification is likely blocking an untrusted connection. The wrong DNS still needs fixing; never disable TLS checks.

**10. Does a wave of SERVFAIL responses after a DNSSEC key change automatically mean cache poisoning?**  
No. It could be mismatched DS/DNSKEY, bad signatures, or wrong trust anchors/clocks. Check validation logs and the rollover process before concluding.

## 21. References

- [RFC 3833 — Threat Analysis of the Domain Name System (DNS)](https://www.rfc-editor.org/rfc/rfc3833): analysis of threat classes targeting DNS.
- [RFC 5452 — Measures for Making DNS More Resilient against Forged Answers](https://www.rfc-editor.org/rfc/rfc5452): query-matching controls, source-port randomization, and forged answer resistance.
- [RFC 4033 — DNS Security Introduction and Requirements](https://www.rfc-editor.org/rfc/rfc4033): DNSSEC concepts, trust model, and limitations.
- [RFC 4034 — Resource Records for DNSSEC](https://www.rfc-editor.org/rfc/rfc4034): DNSKEY, DS, RRSIG, and DNSSEC records.
- [RFC 4035 — Protocol Modifications for DNSSEC](https://www.rfc-editor.org/rfc/rfc4035): data verification and DNSSEC handling at resolvers.
- [RFC 2308 — Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308): caching of negative answers.
- [RFC 7873 — Domain Name System (DNS) Cookies](https://www.rfc-editor.org/rfc/rfc7873): an additional mechanism limiting DNS spoofing/abuse.
- [RFC 7858 — DNS over Transport Layer Security (TLS)](https://www.rfc-editor.org/rfc/rfc7858): protecting the DNS channel with TLS.
- [RFC 8484 — DNS Queries over HTTPS (DoH)](https://www.rfc-editor.org/rfc/rfc8484): DNS over HTTPS and governance considerations.
- [NIST SP 800-81-2 — Secure Domain Name System (DNS) Deployment Guide](https://csrc.nist.gov/pubs/sp/800/81/2/final): guidance for secure DNS/DNSSEC deployment.

**Key takeaway:** DNS cache poisoning is an incident where **untrusted resolution data is accepted into a cache**, potentially affecting numerous users and applications. Effective defense requires **maintained resolvers, strict response matching, DNSSEC validation, client DNS path governance, authoritative zone change control, and multi-layer monitoring**. During investigations, verify the **exact DNS view and authoritative source**, preserve evidence, fix the **bad source**, and only then invalidate caches and confirm service recovery.
