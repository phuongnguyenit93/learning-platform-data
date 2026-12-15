# Recursive and Authoritative DNS: Roles, Resolution Flow, and Network Security

In the **DNS security** chapter of the **SECURITY_NETWORK_SECURITY** module, distinguishing between a **recursive DNS resolver** and an **authoritative DNS server** is foundational for designing DNS protection, analyzing traffic, writing firewall rules, monitoring intrusions, and troubleshooting service access issues. Both use the Domain Name System, yet they have **different responsibilities, data, trust relationships, and attack surfaces**.

When a user opens a web page, the browser needs to know the domain's IP address. A recursive resolver **finds the answer** on the user's behalf, potentially using its cache and querying multiple other DNS servers. An authoritative server **publishes authoritative answers for the DNS zones it is responsible for**. Confusing the two roles easily leads to exposing recursion to the Internet, granting overly broad DNS zone transfer permissions, or drawing false conclusions from DNS logs.

After this lesson, you will be able to:

- Distinguish **stub resolvers, recursive resolvers, root/TLD servers, and authoritative servers** in the DNS resolution process.
- Describe iterative queries, delegation, referrals, NS/glue records, SOA records, and cache lifecycles.
- Read key fields of DNS queries/responses and distinguish authoritative results, recursive results, and resolution errors.
- Explain why **DNSSEC** protects DNS data authenticity/integrity, whereas **DoT/DoH** protects the transport channel on supported hops.
- Select controls for DNS recursion, authoritative DNS, zone transfers, cache poisoning prevention, and DNS amplification mitigation.
- Inspect resolution paths, network configuration, and failure symptoms using common DNS commands and authorized logs.

## 1. The Big Picture: Two Irreplaceable Roles

DNS is a hierarchical, distributed system that maps names such as **www.example.test** to one or more DNS records, such as **A**, **AAAA**, **MX**, **TXT**, or **NS**. The name **example.test** and the example addresses are used for learning and do not imply live services.

| Criterion | Recursive Resolver | Authoritative DNS Server |
| --- | --- | --- |
| **Primary clients** | End-user devices, applications, DNS forwarders, or another resolver | Recursive resolvers and parties querying data within a zone |
| **Responsibility** | Receives requests, finds complete answers per policy, returns results to clients | Answers from managed zone data or returns delegations |
| **Data sources** | Cache, queries to other DNS servers, local policy, forwarders if configured | Zone files/databases and administered records/metadata |
| **Caching** | Essential to reduce latency, query volume, and load on DNS infrastructure | Does not depend on recursive caching to publish zone records |
| **Recursion** | Can perform recursion for authorized clients | Normally does not provide recursion to the Internet |
| **Common DNS flags** | May set **RA=1** when recursion is supported; cached answers usually have **AA=0** | Authoritative answers may carry **AA=1** for managed names |
| **Key risks** | Open resolver, cache poisoning, query abuse, privacy of DNS logs | Zone manipulation, AXFR exposure, DDoS attacks, delegation/DNSSEC misconfiguration |
| **Core controls** | Recursion ACLs, DNSSEC validation, cache protection, egress policy, monitoring | Recursion separation, zone update protection, AXFR restriction, DNSSEC signing, HA/anycast |

**Both roles can run on the same software or host**, but functions, access permissions, and configuration should be separated according to security requirements. A public authoritative server should not automatically accept recursive queries from arbitrary Internet clients. Conversely, an internal recursive resolver should only serve authorized networks/identities.

### 1.1. Components Participating in Name Resolution

1. **Application:** a browser or service that needs to resolve a domain name.
2. **Stub resolver:** an OS or runtime component that receives the application's request and sends DNS queries to a configured resolver; it usually does not query root/TLD/authoritative servers directly.
3. **Recursive resolver:** performs lookup and responds; may cache records, validate DNSSEC, and apply policies.
4. **Root DNS:** authoritative for the root zone **.**; primarily directs resolvers to appropriate TLD servers.
5. **TLD authoritative:** authoritative for zones such as **.com**, **.org**, or **.test** as applicable; returns referrals to lower-level zones.
6. **Domain authoritative:** serves a specific zone and returns final data or referrals to further delegated zones.

A DNS server receiving a query does not necessarily perform only one of these two roles: a DNS forwarder can forward and partially cache; an internal resolver can simultaneously serve private zones. Always check **configuration and policies per view/client** rather than inferring role from software name alone.

## 2. Resolution Flow: Client Asks Once, Recursive Queries Many

Suppose a client wants the **A** record for **www.example.test** and the recursive resolver has no matching cache entry. In a standard DNS environment with corresponding delegation, the conceptual flow is:

~~~mermaid
sequenceDiagram
    participant C as Stub resolver / Client
    participant R as Recursive resolver
    participant Root as Root DNS
    participant TLD as TLD authoritative
    participant Auth as Authoritative example.test
    C->>R: Q: www.example.test A (RD=1)
    R->>Root: Q: www.example.test A (iterative)
    Root-->>R: Referral to TLD servers
    R->>TLD: Q: www.example.test A (iterative)
    TLD-->>R: Referral to example.test NS
    R->>Auth: Q: www.example.test A
    Auth-->>R: Answer A + TTL (if present)
    R->>R: Validate and cache per policy/TTL
    R-->>C: Answer A, or error status
~~~

This is a **normalized learning model**; real-world queries may differ due to caching, DNSSEC, QNAME minimization, forwarders, CNAMEs, multi-level delegations, or resolver optimizations. The **.test** TLD is reserved for testing, so this example diagram does not require public Internet infrastructure to hold live records for **example.test**.

### 2.1. Two Query Types: Recursive and Iterative

**Recursive query:** the client asks the resolver to supply the final answer or report an error according to the resolver's capabilities and policies. In the DNS header, the **RD (Recursion Desired)** bit expresses this request. The resolver may answer immediately from cache or perform further queries.

**Iterative query:** the resolver queries a nameserver and accepts either an answer or a **referral** to a nameserver closer in the DNS tree. Root/TLD servers do not need to walk down to the end of the domain on behalf of the client.

Key points:

- **RD=1** is a request for recursion, not proof that the server performed or will perform recursion.
- **RA=1** in a response indicates the server advertises recursion availability; whether a specific client can use it still depends on ACLs/policies.
- **AA=1** in a response indicates the server considers the answer authoritative in the answered context; **AA is not cryptographic authentication**.
- Resolvers may serve cached data, so clients do not observe all upstream iterative queries.

### 2.2. When the Recursive Resolver Has a Cached Entry

~~~text
Client A -> Resolver: www.example.test A ?
Resolver -> Cache: valid record present, TTL not expired
Resolver -> Client A: respond immediately without querying authoritative

Client B -> Resolver: www.example.test A ?
Resolver -> Cache: reuse data if still valid
Resolver -> Client B: respond
~~~

Caching improves latency and reduces request volume to authoritative servers. However, editing a record on the authoritative server **does not immediately purge** cached copies across all recursive resolvers. That is why service IP migration plans must account for TTLs and rollout timing.

## 3. DNS Zones, Delegation, Referrals, and Glue

### 3.1. Domain vs. Zone

**Domain name** describes a position in the DNS naming tree. **Zone** is the portion of DNS data delegated to a set of authoritative servers to manage. Zone boundaries can be split when delegating a subdomain.

Example:

~~~text
.
└── test
    └── example.test       [zone managed by one authoritative group]
        ├── www.example.test
        ├── api.example.test
        └── research.example.test
            └── app.research.example.test
~~~

If **research.example.test** is delegated to separate nameservers, it can become an **independent zone**. The **example.test** authoritative servers will publish the delegation (NS) for the child zone instead of directly managing all records beneath it.

### 3.2. NS, SOA, and Referrals

| Record / Concept | Role | Security Takeaway |
| --- | --- | --- |
| **NS** | Specifies nameservers serving a zone or delegation | Maliciously modifying NS can steer queries to improper infrastructure |
| **SOA** | Contains zone metadata such as primary nameserver, admin mailbox in DNS format, serial, and timing parameters | Serial supports zone update tracking; the minimum field participates in negative caching per current rules |
| **A / AAAA** | Maps names to IPv4/IPv6 addresses | Tampered data can direct clients to rogue endpoints |
| **CNAME** | Aliases a name to another name, requiring the resolver to resolve the target | CNAME can cross into another zone; an alias does not guarantee same ownership |
| **MX** | Specifies mail exchangers for a domain | Misconfiguration can disrupt or misroute email |
| **DS / DNSKEY / RRSIG** | Components of DNSSEC authentication | Trust chains and key lifecycles must be managed properly |

A **referral** normally contains the child zone's NS records in the **Authority section**. It may include **glue** addresses in the **Additional section** when required. Referrals do not mean the authoritative server returned the final A/AAAA record for the queried name.

### 3.3. Why Glue Exists

Suppose the **example.test** zone is delegated to **ns1.example.test**. To query the authoritative server, a resolver must know the IP address of **ns1.example.test**, yet that nameserver name sits inside the very zone being queried. The parent zone can provide **A/AAAA glue** to avoid circular dependency:

~~~text
Parent zone:
  example.test.      NS   ns1.example.test.
  ns1.example.test.  A    192.0.2.53       # Illustrative glue

Child zone:
  example.test.      NS   ns1.example.test.
  ns1.example.test.  A    192.0.2.53       # In-zone record
~~~

Glue is **helper information to locate nameservers**, not automatically the final authoritative source for all queries to that name. Resolvers must enforce proper scope rules (bailiwick) and prevent out-of-bailiwick data from polluting caches.

For production systems, verify **NS at parent and child**, glue addresses (where needed), nameserver reachability, and zone consistency. Broken delegation can cause widespread query failures even when application servers are healthy.

## 4. Reading DNS Packets and Common Field Meanings

A basic DNS message has **Header, Question, Answer, Authority, Additional**. The protocol can run over multiple transports and include extensions, but the following fields are vital during analysis:

| Field | Function | How to Read in Investigations |
| --- | --- | --- |
| **Transaction ID** | Matches queries with responses within a communication exchange | Must be paired with network tuple and timing; not source authentication |
| **QR** | Distinguishes query (0) from response (1) | Identifies exchange direction |
| **OPCODE** | DNS operation type | Standard query or other standardized operations |
| **RD** | Recursion Desired | Client requests the resolver to perform recursion |
| **RA** | Recursion Available | Server advertises that recursion is available |
| **AA** | Authoritative Answer | Server treats response as authoritative in current context |
| **TC** | Truncated | Data was truncated; client/resolver may need to retry via TCP or another supported transport |
| **AD / CD** | Bits related to DNSSEC validation | AD reflects data validated in the resolver's context; CD requests bypassing DNSSEC checks if supported |
| **RCODE** | Response status | NOERROR, NXDOMAIN, SERVFAIL, REFUSED... |
| **QNAME / QTYPE / QCLASS** | Queried name, type, and class | E.g., querying A or AAAA for a hostname |
| **TTL** | Duration an RR may be cached per rules | Expired TTL warrants re-query; resolvers may apply local policies |
| **Answer / Authority / Additional** | Record sections in the message | NS referrals and glue differ from direct answers |

**AD=1** from a resolver the client genuinely trusts can indicate DNSSEC-validated results per policy. However, an AD bit in an unprotected UDP packet **does not prove** the result is safe; secure and authenticate the channel to the resolver where appropriate.

### 4.1. Key Status Codes

| RCODE | Basic Meaning | Analysis Hint |
| --- | --- | --- |
| **NOERROR** | Query had no DNS-level error | May include an answer, or **NODATA**: the name exists but lacks the queried record type |
| **NXDOMAIN** | Queried domain name does not exist in the response context | Cross-check domain, delegation, negative cache, and DNSSEC |
| **SERVFAIL** | Server failed to complete query processing | Could be authoritative failure, timeout, DNSSEC validation failure, forwarder misconfig, or other errors |
| **REFUSED** | Server refused to process per policy | Could be recursion ACL, zone policy, or server not serving that request type |
| **FORMERR** | Message not formatted as expected | Check extensions/EDNS, packet bytes, and compatibility |

**NOERROR with an empty Answer** is not synonymous with NXDOMAIN. **SERVFAIL** also does not automatically confirm broken DNSSEC; inspect validation logs, delegation chains, and reachability to authoritative servers.

## 5. Caching, TTL, and Negative Caching

### 5.1. Caching Changes What You Observe

Recursive resolvers can cache RRsets and negative results per protocol rules. The TTL advertised by the authoritative server influences cache lifetime; the remaining TTL typically counts down as clients query.

IP migration example:

~~~text
09:00  Authoritative publishes A = 192.0.2.10, TTL 3600s
09:30  Recursive R already cached the above result earlier
09:45  Admin updates authoritative A = 192.0.2.20
09:46  Client queries R; R may still return old IP while cache TTL remains
10:00+ Client may see new IP after cache expires and is re-queried
~~~

Timestamps are illustrative; actual TTL behavior depends on query timing, local caches, TTL cap policies, and serve-stale settings. Lowering TTL right before a cutover **does not force** records previously cached under a long TTL to update immediately.

### 5.2. NXDOMAIN and NODATA Can Also Be Cached

**Negative caching** lets resolvers store non-existent name (`NXDOMAIN`) or missing RR type (`NODATA`) results for an appropriate duration based on SOA data and DNS rules. This reduces load on authoritative servers when the same non-existent name is queried repeatedly.

Consequence: after adding a brand-new record, clients may still observe **NXDOMAIN** because a resolver still holds a negative cache entry. When diagnosing, compare the authoritative server directly, recursive caches, and negative TTL; do not flush cache on a single workstation and assume the entire network has updated.

Some validating resolvers also support **aggressive use of DNSSEC-validated cache** to synthesize negative answers from valid NSEC/NSEC3 records. This is a conditional optimization worth understanding when logs show queries not reaching authoritative servers.

### 5.3. Caching and Cache Poisoning Risks

**DNS cache poisoning** occurs when false or untrusted data enters a resolver's cache, causing clients sharing that resolver to receive incorrect addresses. Defensive layers include:

- Validating that responses match pending queries, checking source/destination and data validity, and rejecting out-of-bailiwick additional data.
- Increasing unpredictability via **source port randomization, transaction IDs**, and resolver hardening; these reduce spoofing probability but do not replace cryptographic authentication.
- **DNSSEC validation** for signed zones with valid trust chains.
- Patching resolver software, restricting who can send queries/use recursion, and monitoring suspicious discrepancies.
- Protecting the stub → recursive channel when the threat model includes tampering or eavesdropping on that segment.

**DNSSEC authenticates DNS data for signed zones**, but does not replace endpoint/application protection, prove a website is safe to access, or prevent malicious edits made by authorized zone administrators.

## 6. DNS Transport: UDP, TCP, EDNS, and Encryption

### 6.1. UDP/53 and TCP/53

Traditional DNS normally sends small queries over **UDP port 53**. When responses are large, packets are lost, specific requirements apply, or zone transfers occur, **TCP port 53** is equally vital. Modern recursive and authoritative servers must support TCP per DNS standards; configurations allowing only UDP/53 can break DNSSEC and large responses.

**EDNS(0)** extends how DNS parameters are communicated, such as the UDP payload size a client can accept. Setting UDP payload size too high can cause IP fragmentation and firewall/path issues; setting it too low can increase TCP fallbacks. Choose platform-appropriate settings and monitor truncated responses, fragmentation, and timeouts.

~~~text
Client ---- UDP/53 query ----> Resolver
Client <--- UDP/53 response -- Resolver

If response is truncated (TC=1), or policy/transport requires:
Client ---- TCP/53 query ----> Resolver
Client <--- TCP/53 response -- Resolver
~~~

This is a conceptual flow; DNS can also run over DoT, DoH, or other mechanisms, and exact retry behavior depends on the resolver/client.

### 6.2. Which Hop Do DoT, DoH, and DoQ Protect?

| Mechanism | Common Transport | Protection | Limitations |
| --- | --- | --- | --- |
| **Classic DNS** | UDP/53 and TCP/53 | Provides name resolution service | Does not encrypt or authenticate content in transit |
| **DNS over TLS (DoT)** | TLS over TCP, usually port **853** | Encrypts and can authenticate the client ↔ DNS server channel when properly configured | Does not verify authoritative record correctness without DNSSEC validation |
| **DNS over HTTPS (DoH)** | HTTPS, usually port **443** | Encrypts DNS queries inside HTTPS to the selected resolver | Can bypass internal DNS policies if endpoints are unmanaged |
| **DNS over QUIC (DoQ)** | QUIC over UDP, usually port **853** | Encrypted DNS channel with QUIC properties | Requires client/server support and matching network policy |
| **DNSSEC** | Signatures at the DNS data layer, transport-independent | Authenticates zone data origin and integrity of signed RRsets along chain of trust | Does not encrypt queries; does not hide queried domain names |

For example, a client using DoH to a recursive resolver has an encrypted connection **on the client–resolver hop**. The recursive resolver may still query root/TLD/authoritative servers using traditional DNS; downstream queries are not automatically encrypted simply because the client started with DoH.

DoT/DoH can improve privacy and anti-tampering on certain hops, but enterprise networks must also consider **DNS policy enforcement, minimal necessary logging, resolver identity, and split DNS**. Do not blindly block all port 443 to forbid DoH, since many legitimate services use 443; policies should rely on architecture, device identity, and supported control points.

## 7. DNSSEC: Authoritative Signs Data, Recursive Validates

DNSSEC is a DNS data authentication mechanism built on digital signatures and a chain of trust. Responsibilities are typically divided as follows:

- **Signed zone authoritative servers** publish **DNSKEY**, **RRSIG** signatures for RRsets, and appropriate proof-of-non-existence records such as **NSEC/NSEC3**.
- **Parent zones** publish **DS** records pointing to the child zone's DNSKEY, forming the *chain of trust* link.
- **Validating recursive resolvers** use trust anchors and the DS/DNSKEY/RRSIG chain to classify data as **secure**, **insecure** (no valid signing chain per model), or **bogus** (expected to be protected but validation failed), depending on outcome and context.

~~~mermaid
flowchart TD
    TA["Root trust anchor"] --> RK["Verified Root DNSKEY"]
    RK --> DS1["DS for TLD at parent"]
    DS1 --> TK["Verified TLD DNSKEY"]
    TK --> DS2["DS for example.test at TLD"]
    DS2 --> CK["DNSKEY of example.test"]
    CK --> S["RRSIG verifies A/AAAA/... RRset"]
    S --> V["Recursive returns validated data"]
~~~

The diagram illustrates **the case of a signed zone with a valid DS chain**. A domain that is legitimately unsigned is **insecure**, not automatically **bogus**; DNSSEC validators must distinguish these states per standard.

### 7.1. DNSSEC Failures Can Cause SERVFAIL

Common causes:

- Parent DS **does not match** child DNSKEY after a key change.
- RRSIG **expired** or not yet valid according to system clocks.
- Only part of the authoritative servers updated the zone, yielding inconsistent responses.
- Delegation or NSEC/NSEC3 data is inconsistent.
- Resolver cannot reach servers to fetch validation records, or system time is skewed.

When DNSSEC validation fails on data expected to be signed, a validating resolver typically returns **SERVFAIL** instead of serving bogus data to the client. **Do not disable DNSSEC validation across the board as a quick fix**. Inspect DS/DNSKEY/RRSIG, zone status, and clocks, then fix the root cause or follow safe key rollover procedures.

### 7.2. What Does DNSSEC Not Do?

DNSSEC **does not**:

- Encrypt QNAMEs or hide client IPs from the resolver being used.
- Certify that an HTTP/HTTPS endpoint is free of malware or that the domain owner is trustworthy.
- Replace **TLS, service authentication, certificate management**, or network access policies.
- Block volumetric DNS DDoS attacks or stop an authorized zone administrator from publishing a wrong IP.

DNSSEC can increase response sizes, so pair it with proper **EDNS, TCP fallback, anti-amplification, and monitoring**.

## 8. Threat Models Specific to Recursive and Authoritative DNS

The two roles face different risks; some attack paths affect both.

| Threat / Scenario | Related Weakness | Appropriate Controls |
| --- | --- | --- |
| **Open recursive resolver abuse** | Recursion open to the Internet, usable by unmanaged sources | Permit recursion only for authorized clients/subnets/VPN; ingress firewall; QPS monitoring |
| **DNS reflection/amplification** | UDP allows source IP spoofing; large responses and public resolvers/authoritatives | BCP38/ingress anti-spoofing at source networks, authoritative RRL where appropriate, restrict open recursion, upstream DDoS protection |
| **Cache poisoning** | Resolver accepts forged responses or invalid additional data | Resolver hardening, bailiwick checks, randomization, DNSSEC validation, software patching |
| **Zone tampering/hijack** | Overly broad registrar/DNS provider/API permissions, admins without MFA | Phishing-resistant MFA where possible, least privilege, audit logs, change approval, domain/registrar locks |
| **Zone transfer exposure** | AXFR permitted to unnecessary hosts | AXFR/IXFR ACLs to secondary DNS, TSIG where appropriate, port restriction, auditing |
| **DNSSEC chain break** | Out-of-sync DS/DNSKEY, expired RRSIG, skewed clocks | Key rollover procedures, signature and DS monitoring, checks from validating resolvers |
| **DNS tunneling / data exfiltration** | Clients allowed to query arbitrary resolvers, lacking logs/monitoring | Managed resolvers, DNS/DoH/DoT egress policies per model, DNS analytics, EDR/DLP as needed |
| **Rogue DHCP/DNS resolver** | Device steers client DNS to an unauthorized server | DHCP snooping/RA Guard on supported networks, managed resolver config, Wi-Fi protection |
| **DDoS against authoritative** | Domain relies on few nameservers/links, lacking distribution | Multiple independent authoritatives, anycast where appropriate, upstream mitigation, availability monitoring |
| **Wrong split-DNS view** | Internal records leak publicly or internal resolver returns wrong data | Separate public/private zones and update permissions, per-view/client testing, policy routing/DNS forwarding |

**Rate limiting does not solve every DNS threat.** It can curb query or response bursts, but does not authenticate content; similarly, DNSSEC and zone governance cannot save an Internet link saturated by volumetric DDoS. Choose controls matched to **the specific attack path**.

### 8.1. Why Are Open Resolvers Dangerous?

An unintentional public recursive resolver allows anyone to submit queries. Attackers can exhaust processing/cache resources, leverage the server as a UDP reflection/amplification source, and generate heavy query loads against downstream authoritative servers.

Defenses should include:

1. **Recursion ACLs:** restrict usage to managed subnets/sources; public authoritatives must not enable broad recursion.
2. **Network controls:** prevent out-of-scope clients from reaching internal resolvers using firewalls, segmentation, and VPN policies.
3. **Rate/abuse monitoring:** track query counts by source, QTYPE, RCODE, NXDOMAIN, and spikes.
4. **Host protection:** patch resolvers, apply resource limits, monitor anomalies, and back up configurations.
5. **External boundary tests:** confirm Internet clients cannot perform recursion when policy forbids it.

For enterprise networks, opening UDP/TCP 53 on a public authoritative server to serve its zones is normal and **does not mean** providing recursion to everyone. Test **RD/RA and actual server behavior**, not merely whether port 53 is open.

### 8.2. AXFR/IXFR Are Not Normal Queries

**AXFR** is the full zone transfer mechanism between authorized DNS servers, typically over TCP. **IXFR** handles incremental changes where supported. Zone data can reveal host inventories, service layouts, and sensitive internal details.

- Authorize **specific** secondary DNS servers rather than permitting zone transfers to any client.
- Use **TSIG** to authenticate and protect message integrity between servers where supported, managing and rotating secrets properly.
- **TSIG does not encrypt zone transfer contents.** If transit confidentiality is required, use a suitable encrypted tunnel/channel such as VPN or vendor-supported encryption.
- Monitor serial updates, synchronization failures, and discrepancies among authoritative servers.

Refusing a zone transfer from an unauthorized client is an **intended security outcome**; do not treat every REFUSED/transfer denial as a public service outage.

## 9. Designing Secure DNS Architecture for Enterprise and Cloud Networks

A conceptual model:

~~~mermaid
flowchart LR
    C["Internal clients / managed Wi-Fi"] -->|Policy-controlled DNS| R["Internal recursive resolver"]
    V["Authenticated VPN clients"] -->|DNS via tunnel| R
    R -->|Iterative DNS / approved forwarder| I["Internet DNS hierarchy"]
    I --> P["Public authoritative DNS"]
    P --> A["Organization public zones"]
    R --> Z["Private authoritative zones if needed"]
    B["Authorized DNS admin / CI"] -->|Audited changes| A
    B -->|Audited changes| Z
    R -. "Query/RCODE/validation metrics" .-> S["SOC / SIEM / DNS monitoring"]
    P -. "Availability + zone health" .-> S
~~~

In real deployments, an internal recursive resolver may **forward** specific names to internal authoritatives or cloud private DNS rather than sending iterative queries to root/TLD for every name. Clearly document which flows are **public**, which are **private**, and which VPN/hybrid paths carry those queries.

### 9.1. Recursive Design Principles

- **Managed resolvers:** distribute trusted resolver lists via DHCP, MDM, VPN profiles, or server configuration; restrict clients from using out-of-policy resolvers as needed and authorized.
- **Recursion ACLs:** separate user/tenant groups and network zones; never operate internal resolvers as open resolvers.
- **DNSSEC validation:** deploy validating resolvers, monitor SERVFAIL/bogus counts, and maintain runbooks for signature/DS errors.
- **Privacy:** log QNAME/IP/user only when genuinely required for operational goals, limit access and retention, and apply appropriate anonymization.
- **Response policy:** DNS firewalls/RPZ/sinkholes can handle confirmed malicious names, backed by strict exception control, testing, and false-positive workflows.
- **Resilience:** deploy independent redundant resolvers with proper timeouts/failover, monitoring latency, cache hit ratio, QPS, and upstream health.
- **Egress rules:** govern DNS over UDP/TCP 53 and DoT/DoH per policy without breaking essential resolution or assuming all encrypted DNS is malicious.

A private resolver may need to query public authoritative servers over the Internet. **Blocking all outbound UDP/TCP 53 from the resolver itself** breaks iterative resolution unless an appropriate forwarder or alternative is configured. Therefore, rules must distinguish **client → internal resolver** from **resolver → upstream/authoritative**.

### 9.2. Authoritative Design Principles

- **Public authoritative:** serves public zones and may receive Internet queries; recursion must be disabled or strictly restricted by policy.
- **Zone administration separation:** only authorized principals may modify records, NS, DS, and server settings; enforce MFA, auditing, and change approval.
- **DNSSEC signing:** safeguard signing keys, plan rollovers, and verify the chain of trust at the parent.
- **Availability:** deploy multiple nameservers across independent infrastructure and network paths; use anycast where suitable while still protecting the control plane.
- **Zone transfers:** restrict AXFR/IXFR, authenticate secondaries, and encrypt transit when required.
- **Data consistency:** monitor SOA serials, secondary sync lag, consistency across authoritatives, and delegation/glue.
- **Abuse mitigation:** RRL, upstream DDoS protection, and bandwidth monitoring; verify legitimate resolvers are not mistakenly blocked.

### 9.3. Split-Horizon DNS and Cloud/Hybrid Systems

A name can be answered differently depending on the **network view**:

~~~text
Public API:  api.example.test -> 203.0.113.20 (illustrative)
Private API: api.example.test -> 10.20.10.20  (illustrative)
~~~

When designing split DNS, verify:

- Can public clients unintentionally see private records?
- Do VPN clients use the **correct internal resolver**, and could search domains cause name collisions?
- Do VPC/VNet peering, private endpoints, and hybrid forwarders have proper bidirectional routing?
- How is DNSSEC validation handled for private zones—do private zones have suitable trust anchors/signing or are they managed under internal policy?
- When cloud resolvers or VPN fail, can fallback inadvertently send internal names to public resolvers?

**DNS returning a private IP does not grant access**: routing, security groups, firewalls, service authentication, and TLS must be designed separately. DNS only helps clients identify a target; successful name resolution does not prove an application port is open.

## 10. Traffic Analysis and DNS Inspection Tools

Run the following examples only on **authorized networks or servers**. `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are documentation ranges; commands using illustrative IPs **do not imply querying a live DNS service**.

### 10.1. Testing Commands with dig

~~~bash
# Query the machine's default configured resolver.
dig www.example.com A

# Inspect ANSWER, flags, and TTL in the response.
dig www.example.com AAAA

# Query a specific nameserver; replace 192.0.2.53 with an authorized resolver IP.
dig @192.0.2.53 www.example.com A

# Request NO recursion; useful when testing an appropriate authoritative server.
dig @192.0.2.53 www.example.com NS +norecurse

# Request DNSSEC records if supported by the responder.
dig www.example.com A +dnssec

# Trace delegation/resolution path approximating iterative resolution;
# use only for authorized names and networks.
dig +trace www.example.com A

# Test DNS over TCP/53 per server capability and network policy.
dig +tcp www.example.com A
~~~

These commands demonstrate observational operations; **example.com** is a standard illustrative domain. To test private DNS, substitute your internal zone name and actual authorized resolver/authoritative IP. Read **SERVER**, **flags**, **ANSWER**, **AUTHORITY**, **ADDITIONAL**, **status**, **TTL**, and query time rather than looking only at one IP address.

**Caution with dig +trace:** query behavior, contacted servers, and source addresses depend on implementation; in egress-restricted or split-DNS networks, results may not match the normal path through the enterprise recursive resolver. Never use +trace to claim private DNS data must appear on the public Internet.

### 10.2. Reading a Sample Response

~~~text
;; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 30125
;; flags: qr rd ra; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 1
;; QUESTION SECTION:
;www.example.test.           IN  A
;; ANSWER SECTION:
www.example.test.      120   IN  A    192.0.2.10
~~~

Analysis:

- **qr** indicates this is a response.
- **rd** indicates the recursion request is echoed in the response.
- **ra** indicates the responding server advertises recursion capability.
- **aa** is absent, so this is **not presented** as an authoritative answer.
- **120** is the TTL reported at response time, not necessarily the zone's original TTL.
- Returning an A record does not prove TLS/HTTP to that IP is secure.

### 10.3. Controlled DNS Packet Observation

~~~bash
# Observe up to 30 classic DNS packets on an authorized host or interface.
sudo tcpdump -ni any -c 30 '(udp port 53 or tcp port 53)'

# Bounded duration/volume capture for offline analysis.
# Run only in authorized environments; captures may contain sensitive domain names.
sudo tcpdump -ni eth0 -c 100 -w dns-observation.pcap '(udp port 53 or tcp port 53)'
~~~

In Wireshark, display filters help classify packets:

~~~text
dns
dns.flags.response == 1
dns.flags.rcode == 3
dns.flags.truncated == 1
dns.qry.type == 1
tcp.port == 53
~~~

The **dns** filter captures only packets recognized/dissected as DNS by Wireshark. Encrypted DoH/DoT/DoQ queries may show only TLS/HTTPS/QUIC channels and metadata, meaning **no cleartext QNAME** appears in standard packet captures.

### 10.4. Isolating Errors by Location

| Observation | Possibilities to Check | Next Evidence |
| --- | --- | --- |
| One client fails to resolve, others work | Client DNS config, local network, VPN, local cache, split view | Resolver list, routes, direct query to authorized resolver |
| All clients on the same resolver get SERVFAIL | Unreachable upstream, DNSSEC validation, broken forwarder, overloaded resolver | Resolver logs/metrics, authoritative queries, DNSSEC chain |
| Resolver returns old IP, authoritative has new IP | Positive cache/TTL, stale answer, view mismatch | Compare TTL and query each layer; check cache policy |
| Some recursives return NXDOMAIN, others return A | Negative cache, out-of-sync delegation, split DNS | SOA/NS, each resolver, TTL and zone update logs |
| UDP fails while TCP works | Response size/EDNS, fragmentation, UDP ACL, packet loss | TC flag, tcpdump on both sides, firewall, path |
| UDP works but TCP/53 is blocked | Firewall permits UDP only, DNS server not listening on TCP, network policy | TCP test, listeners, firewall/session logs |
| Only validating resolvers return SERVFAIL | Possible DNSSEC chain/record/signature error | DS/DNSKEY/RRSIG, time sync, validator logs |
| Public domains work, private zone fails over VPN | Forwarding, resolver selection, policy, route to private authoritative | VPN DNS config, forwarding rules, internal firewall |

You cannot determine root cause from **a single error line on a client**. Compare the same name/QTYPE across **client, recursive, and authoritative**, verify which resolver is actually being used, and record timestamps.

## 11. Practical Scenario: Service IP Changed, Yet Some Users Still Hit the Old Server

### 11.1. Context

An operations team updates the A record for **api.example.test** from **192.0.2.10** to **192.0.2.20**. The authoritative server already returns the new address, yet some VPN clients still reach the old service while Internet clients work normally.

Reasoning map:

~~~text
VPN Client -> Internal recursive -> cache? -> Public/private authoritative?
                                 -> forwarder? -> third-party resolver?
Internet Client -> Public recursive -> Public authoritative
~~~

### 11.2. Hypotheses to Test in Order

1. **Same name or different view?** Does private DNS publish a different IP than public DNS?
2. **Which resolver does the client use?** Does the VPN push the proper resolver/search domain, and is split-tunneling active?
3. **Does the recursive hold stale cache?** How much TTL remains, is serve-stale active, or is there a secondary cache?
4. **Are authoritatives consistent?** Do all zone nameservers return the same data/SOA serial?
5. **Is delegation correct?** Do parent NS/glue records point to the right servers?
6. **Is there a DNSSEC error?** If SERVFAIL occurs, inspect validation status and DS/DNSKEY/RRSIG.
7. **Does the application have its own cache?** Browsers, OSes, runtimes, or service discovery may retain results under different rules.

### 11.3. Verification Plan

| Check Point | Method | What to Confirm |
| --- | --- | --- |
| VPN client | Inspect effective DNS server, query A/AAAA with appropriate tool | Right resolver and right address |
| Internal recursive | Query same QNAME/QTYPE directly, check TTL and cache logs | Whether stale data or negative cache remains |
| Public recursive | Query from an authorized environment, compare results | Whether public view differs from private |
| Zone authoritatives | Query each authoritative server per policy | Whether all return the new data/serial |
| DNSSEC | Check validation and signatures if enabled | No DS/key/expiration errors remain |
| Application | Check connection/hostname/IP logs to final endpoint | Do not confuse DNS failure with network/TLS/app errors |

**Safe action:** identify which layer still serves stale data before flushing caches or modifying the zone; if lowering TTL for future service migrations, do so early enough for previously cached high-TTL records to expire naturally. Never weaken DNSSEC protections or open network-wide firewalls just to hide symptoms.

## 12. Monitoring and Measuring DNS Security Quality

Monitoring must track **resolver experience** and **authoritative health** separately, because one side working well does not guarantee the other is fault-free.

| Group | Metric / Signal | Usage |
| --- | --- | --- |
| **Recursive availability** | Success/error rate, request latency, upstream timeouts | Detect slowness or resolution failures |
| **Recursive cache** | Cache hit/miss ratio, TTL behavior, evictions, memory | Understand load and stale results during zone changes |
| **DNSSEC validation** | Bogus/SERVFAIL due to validation, trust-anchor state | Spot signature/trust-chain errors vs. network failures |
| **Query behavior** | QPS by client group, QTYPE, NXDOMAIN rate, query length, subdomain entropy | Spot query spikes or tunneling patterns worth reviewing |
| **Amplification/abuse** | UDP response bytes, queries from untrusted sources, RRL hits | Monitor reflection risks and rate-limiting effects |
| **Authoritative availability** | Successful queries from multiple vantage points, response time, packet loss | Assess zone reachability |
| **Delegation correctness** | Parent/child NS, glue, SOA serials across servers | Detect wrong NS/glue or lagging secondaries |
| **DNSSEC zone health** | Expiring RRSIGs, DS mismatches, rollover state | Prevent outages from broken DNSSEC signing |
| **Zone administration** | Who added/edited/deleted records, changed NS/DS, API updates | Detect unauthorized changes |
| **Privacy/retention** | Query log access controls, retention duration, sensitive fields | Reduce risk from monitoring data itself |

### 12.1. Reducing False Positives in DNS Analytics

A high **NXDOMAIN** rate can come from DGA/malware, or from misconfiguration, workstation search suffixes, applications probing hostnames, or legitimate availability checks. Queries to many random-looking subdomains can indicate tunneling, or relate to telemetry, CDNs, or tracking.

When SOC investigates, correlate **source, time, query type, domain, volume, policy, endpoint/process**, web/proxy logs, and environmental context. DNS analytics should **prioritize investigations**, not declare an endpoint compromised from a single metric alone.

## 13. Misconceptions to Avoid

1. **"An authoritative server will query upstream on behalf of the client."** An authoritative's primary job is returning zone data or referrals; recursion is typically performed by a recursive resolver.
2. **"If one server both returns AA and accepts recursion, the two concepts are identical."** They may share software, but their functions and permissions differ; evaluate the specific view/response.
3. **"RD=1 means the resolver performed recursive resolution."** RD only indicates the client's desire; the outcome depends on RA, policy, and server capability.
4. **"A resolving domain name proves the service is safe."** DNS can point to legitimate or malicious IPs; TLS, certificates, authentication, and other layers are still required.
5. **"DNSSEC encrypts DNS queries."** DNSSEC authenticates DNS data; DoT/DoH/DoQ encrypt the corresponding transport channel.
6. **"Enabling DoH means every hop to authoritative is encrypted."** DoH only protects the HTTPS hop, without automatically altering how the resolver queries upstream.
7. **"Changing a record on authoritative makes every host see it immediately."** Positive/negative caching, TTLs, and multiple views can delay visibility.
8. **"SERVFAIL is always caused by a firewall."** It could be DNSSEC validation, unresponsive nameservers, resolver misconfiguration, or other causes.
9. **"DNS only needs UDP/53 open."** TCP/53 is needed for many legitimate cases, notably large responses and zone transfers.
10. **"Opening port 53 publicly equals an open resolver."** Public authoritatives must answer zone queries, while restricting recursion separately.
11. **"TSIG encrypts AXFR."** TSIG authenticates and protects message integrity; it does not encrypt zone transfer contents.
12. **"Seeing no DNS queries at authoritative means clients aren't querying."** Caching, forwarders, split DNS, and negative caching reduce upstream queries.
13. **"DNS returning a private IP protects the service."** Access still depends on routing, firewalls, service identity, and application controls.
14. **"No DNS logs means no DNS activity."** DoT/DoH, local caches, alternate resolvers, sampling, or wrong monitoring placement can all create missing visibility.

## 14. Applied Exercises and Hints

### Exercise 1 — Distinguishing Role from Logs

A client queries **www.example.test A** with RD=1. The server responds NOERROR, RA=1, AA=0, and an A record with 75 seconds remaining TTL. Is this proof the server answered from cache?

**Hint:** It strongly matches a recursive resolver returning a non-authoritative answer likely from cache, yet **those bits/TTL alone are not conclusive proof**. Check cache statistics/logs or compare upstream. RA=1 does not confirm internal processing details.

### Exercise 2 — Open Recursion vs. Public Authoritative

A public authoritative server serves the organization's zone over UDP/TCP 53. Admins plan to block all Internet DNS queries to stop amplification. What happens, and how should it be protected instead?

**Hint:** blocking all public queries breaks domain resolution through this system. Keep public authoritative service running, **disable/restrict recursion**, configure appropriate RRL, DDoS protection, and redundancy; source-network anti-spoofing is a vital preventive layer against reflection.

### Exercise 3 — DNSSEC Failure After Provider Migration

After moving authoritative hosting to a new provider, some validating resolvers return SERVFAIL while non-validating resolvers still return the A record. Which three data groups should be checked?

**Hint:** (1) DS at the parent, (2) child DNSKEY/RRSIG and signature validity windows, (3) zone sync status, delegation/NS, and system clocks. An old DS still pointing to a key absent at the new provider is a prime suspect.

### Exercise 4 — VPN Client Cannot Read Private Zone

A VPN client resolves public domains, but querying **db.corp.example.test** returns NXDOMAIN. Where should you check before opening firewall rules?

**Hint:** the client's active resolver, VPN DNS configuration, split DNS/forwarders, private authoritative zone, view-specific query logs, negative caching, and only then related routes/ACLs. The client may simply be querying a public resolver rather than hitting a firewall block.

### Exercise 5 — Designing a DNS Security Policy

Given a network with three zones **GUEST**, **USER**, and **SERVER**, an internal recursive resolver, and a public authoritative server, specify the requirements:

- Who may use recursion?
- May clients send DNS directly to the Internet or must they go through managed resolvers?
- Which resolvers are allowed to query upstream/root/authoritative servers?
- Which secondary DNS servers are permitted zone transfers, and how are transfers protected?
- Which metrics, logs, and positive/negative tests prove the policy is enforced?

**Hint:** authorized users must resolve both public domains and permitted private zones; clients denied recursion must be rejected per policy; the public authoritative still answers public zones without broad recursion; AXFR is restricted to approved secondaries.

## 15. Summary and Application to Secure Network Design

A **recursive resolver** finds and can cache answers on behalf of clients; **authoritative DNS** publishes authoritative zone data and delegation pointers. **Root/TLD**, NS/glue, SOA, TTL, and negative caching shape how a name is located and reused. During investigations, separate **client-to-recursive queries** from **recursive-to-authoritative queries**, and distinguish fields inside a response from its actual trustworthiness.

In **SECURITY_NETWORK_SECURITY** architectures, DNS protection must be placed at the **right trust boundaries**: restrict recursion, safeguard zone updates and AXFR, deploy DNSSEC validation/signing where suitable, encrypt the client–resolver hop per threat model, enforce DNS egress controls, monitor anomalous queries, and maintain DDoS-resilient authoritative servers. Correlate evidence across resolvers, authoritatives, firewalls, VPNs, DNSSEC validators, and applications to spot errors or attacks while keeping legitimate connections working.
