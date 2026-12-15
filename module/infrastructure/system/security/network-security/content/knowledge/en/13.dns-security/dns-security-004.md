# DNS Spoofing: Detection, Defense, and Investigation of Forged Name Resolution

**DNS spoofing** is the phenomenon in which an unauthorized actor causes a client, resolver, or network component to **receive and use a DNS answer that does not match a trusted data source**. A legitimate domain name may be steered to an unintended address, email records altered, or a device convinced to use a DNS resolver controlled by another party. The impact depends on the resource and downstream authentication layers: web misdirection, service disruption, data collection, or facilitating impersonation.

In the **SECURITY_NETWORK_SECURITY** module, DNS spoofing ties closely to **DNS protection, network segmentation, Wi-Fi/Ethernet access control, firewalls, VPNs, traffic monitoring, threat modeling, and cloud architecture**. It is not merely a matter of "DNS returning the wrong IP": you must understand **who supplied the answer, at which link in the chain, what decision the client makes with it, and what evidence proves tampering**.

This lesson focuses on **defense, observation, and investigation within authorized environments**. All domains, IPs, and log records are illustrative examples; it does not instruct how to inject forged DNS responses or hijack third-party resolvers.

## 1. How Does DNS Work in a Normal Query?

A user enters a hostname such as **www.example.net**. The application asks the system to resolve the name into an address; involved components may include:

- **Stub resolver** in the OS or application.
- **Recursive resolver**: receives client questions and answers from cache or performs further lookups.
- **Root, TLD, and authoritative name servers**: form the delegation chain and supply zone data.
- **DNS caches** at the client, application, resolver, or intermediate layers.
- **DNS policy services**: may intentionally alter answers based on network segment, internal scope, security filtering, or access policy.
- **Applications and post-DNS protocols**: HTTPS/TLS, SMTP, VPN, or connections to the resolved service.

```mermaid
sequenceDiagram
    participant C as Client / Stub resolver
    participant R as Recursive resolver
    participant A as Authoritative DNS
    participant S as HTTPS Service
    C->>R: Query A/AAAA www.example.net
    alt No valid cached answer
        R->>A: Query authoritative system
        A-->>R: DNS response / zone data
    else Valid cache present
        Note over R: Return from cache per TTL/policy
    end
    R-->>C: Answer with address and TTL
    C->>S: Connect to selected IP
    S-->>C: TLS/certificate + HTTP response
```

Simplified diagram: a recursive resolver may query multiple tiers, follow referrals/CNAMEs, validate DNSSEC, or use upstream forwarders rather than walking the whole chain itself. Clients may also use DNS over TLS/HTTPS or resolution proxies depending on the OS and application.

### 1.1. What Does a DNS Record Contain?

| Attribute | Meaning in Investigations |
| --- | --- |
| **QNAME** | Queried domain name, e.g., www.example.net |
| **QTYPE** | Record type: A, AAAA, MX, CNAME, TXT, NS, PTR... |
| **RRset** | Set of records sharing name, type, and class; may hold multiple valid values |
| **TTL** | Duration a record may be cached under operational conditions |
| **RCODE** | Outcome such as NOERROR, NXDOMAIN, SERVFAIL, REFUSED |
| **Responding resolver/server** | Point from which the client actually received the result, distinct from authoritative origin |
| **DNSSEC metadata** | DNSKEY, DS, RRSIG, NSEC/NSEC3, validation status if applicable |

**TTL is not an authentication signature.** TTL governs caching behavior and does not prove a record is trustworthy. An answer with a low TTL can still be wrong; a high TTL can also be completely normal.

### 1.2. DNS and Application Connections Are Two Separate Steps

DNS tells an application where to connect. DNS **does not prove** that the target server is a legitimate entity. For HTTPS websites, browsers also verify the **TLS certificate, hostname, and trust chain**. If DNS is altered and the new destination lacks a valid certificate, modern browsers raise a TLS warning or block the connection. **Never ask users to bypass certificate warnings** during diagnostics.

## 2. What Is DNS Spoofing and How Does It Differ from Other DNS Phenomena?

Broadly, DNS spoofing describes causing a recipient to trust a **forged DNS answer** or unauthorized DNS configuration. Distinguish the underlying mechanisms because they require different mitigations.

| Phenomenon | Conceptual Mechanism | Characteristic Evidence | Priority Defensive Layer |
| --- | --- | --- | --- |
| **Forged DNS response** | Answer crafted by an unauthorized party but accepted as real by recipient | DNS packet from improper source/path, answer mismatches valid query | Response verification, DNSSEC, network path control |
| **DNS cache poisoning** | Resolver cache stores bad answer or delegation and serves it to many clients | Multiple clients on same resolver get bad data until cache changes/expires | Resolver patching, DNSSEC validation, cache protection |
| **Rogue DNS / DNS server redirection** | Client config changed to query an unapproved resolver | DHCP/DHCPv6/RA/VPN policy or OS config points to unfamiliar DNS | NAC, DHCP snooping, RA Guard, MDM/VPN policy |
| **Hosts-file/local override** | Host or app has local entries overriding DNS | Hosts file, browser/OS resolver settings, policy overrides | Hardening, EDR, config edit permissions |
| **Authoritative DNS/registrar compromise** | Source DNS data or zone management rights altered | Registrar/DNS provider audit, zone history, NS/DS changes | MFA, RBAC, domain locking, change control |
| **DNS hijacking via network device** | Router/CPE/proxy or in-path device redirects queries | Gateway DNS config, NAT/redirects, and packet path | Router admin, segmentation, device authentication |
| **Legitimate DNS misconfiguration** | Records or resolvers return unintended results without forgery | Change tickets, rollouts, TTL/cache, split-horizon | Change control and operational procedures |

**Not every discrepancy between two resolvers is an attack.** CDNs, geographic load balancing, location-aware DNS, split-horizon, negative caching, and zone updates can all legitimately produce answers that vary by time and vantage point.

### 2.1. Distinguishing Spoofing, Phishing, and Domain Hijacking

- **DNS spoofing:** falsifying resolution results or the path used to fetch DNS answers.
- **Phishing:** tricking users into submitting data or taking actions; can use lookalike websites **without** touching DNS.
- **Domain hijacking:** seizing or manipulating domain ownership, registrar accounts, or delegation configs; can lead to wrong DNS but has a different control point.
- **BGP hijacking/route leak:** altering network routing; can assist DNS interception or disrupt connectivity, but does not automatically mean DNS content was forged.

Investigators must name the exact mechanism accurately to pick the right evidence and remediation point.

## 3. Trust Boundaries That Can Be Affected

DNS has many links. An attacker does not need to control authoritative DNS to make a client receive a false result.

```mermaid
flowchart TD
    C["Client / application"]
    Local["Hosts, DNS client cache,\nOS/app resolver settings"]
    LAN["Wi-Fi / switch / DHCP,\nIPv6 RA / VPN config"]
    R["Recursive / forwarding resolver"]
    Auth["Authoritative DNS / registrar"]
    Web["Website / API"]
    C --> Local --> LAN --> R --> Auth
    C -. "connects to chosen IP" .-> Web
    X1["Risk 1:\nlocal config change"] -.-> Local
    X2["Risk 2:\nrogue DHCP/RA, on-path"] -.-> LAN
    X3["Risk 3:\ncache / resolver compromise"] -.-> R
    X4["Risk 4:\nzone/delegation change"] -.-> Auth
```

At each boundary, answer three questions:

1. **Who is authorized to modify the data?** Administrator, DHCP server, registrar, DNS operator, resolver policy, or app owner?
2. **Which data is trusted?** Client configuration, delegation chain, DNSSEC-validated records, or answers from a DNS forwarder?
3. **If altered, who is impacted?** One laptop, one VLAN, an entire VPN user group, one recursive resolver, or global Internet users?

A **hosts-file override** affects only that machine. **Cache poisoning at a recursive resolver** can affect many hosts querying that resolver. **Zone compromise** can affect every resolver fetching fresh data from the authoritative system, subject to caches and TTLs.

## 4. Forged DNS Responses at the Protocol Level

In classic DNS over UDP, queries and responses use fields allowing the resolver to match an answer to a request: transaction ID, address/port, QNAME, QTYPE, and other protocol attributes. A forged response is only dangerous if the recipient **accepts it as a valid answer**.

Factors that reduce accidental acceptance include:

- **Transaction ID and source-port randomization** make predicting valid responses harder.
- Resolvers validate **QNAME/QTYPE**, address/port tuple, and pending query state.
- **Bailiwick** checks prevent accepting additional records outside proper delegation scope.
- Record/delegation validation and caching rules per resolver implementation.
- **DNSSEC validation** verifies data authenticity in zones with a valid signing chain and configuration.

These factors do not replace each other. Randomization and source validation reduce the chance of accepting stray packets, whereas DNSSEC provides cryptographic verification for signed zones.

### 4.1. Why Care About Ports and Transport?

DNS uses **UDP/53** and **TCP/53** in many cases; TCP is used when transferring larger data or when responses are truncated and the client/resolver falls back appropriately. Resolvers may also use **DNS over TLS (DoT)** or **DNS over HTTPS (DoH)** when configured.

UDP DNS has no TCP handshake, yet that does not mean any packet arriving at port 53 should be accepted by clients/resolvers. DNS software still must match the exact query, protocol/session state, and policy.

### 4.2. What Is Bailiwick Checking?

When querying a domain, a recursive resolver may receive referrals, NS records, and additional records (*additional data*). **Bailiwick checking** prevents a resolver from blindly trusting and caching every address attached to a response outside its proper delegation scope.

A safe interpretation:

- Resolvers should accept data aligned with **trusted zone delegation relationships**.
- Records lacking appropriate authority should not be treated as authoritative for another domain.
- Implementation specifics, glue acceptance rules, and DNS optimizations depend on the resolver and protocol standards.

Do not confuse bailiwick with **DNSSEC**: bailiwick enforces contextual and structural delegation boundaries, while DNSSEC relies on cryptographic signatures and a chain of trust.

## 5. Cache Poisoning and the Role of TTL

Recursive resolvers routinely cache results to speed up lookups and reduce load on authoritative servers. If a **false answer is cached**, many clients using that resolver may see the wrong result for a window of time.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant R as Recursive resolver
    participant X as Bad DNS data in cache
    A->>R: Query portal.example.net A
    R->>X: Cache lookup
    X-->>R: Cached bad RRset
    R-->>A: Wrong answer
    B->>R: Query portal.example.net A
    R->>X: Cache lookup
    X-->>R: Same bad RRset
    R-->>B: Wrong answer
    Note over A,B: Many clients can be affected\nif they trust and share the same resolver
~~~

This is a logical scenario illustrating **blast radius propagation**. Not every unexpected cached answer is poisoning; a DNS cache can hold legitimate old data whose TTL has not expired, a recently updated record, or an administrator-configured **local policy override**.

### 5.1. TTL and Negative Caching

- **TTL** is the cache duration associated with a record and counts down across subsequent replies.
- Resolvers and clients may enforce custom TTL bounds and caching behaviors, so observed values may differ from authoritative values.
- **Negative caching** stores certain negative outcomes (non-existent name or record type) per DNS rules to avoid repetitive lookups.
- Authoritative record edits do not immediately appear to all clients while caches remain valid.

During incident response, determine whether the **bad record came from cache, authoritative, policy, or local override** before flushing caches. **Flushing cache** can limit exposure to a stored bad entry, yet does not fix the root cause if the upstream source remains bad or the resolver keeps accepting forged responses.

### 5.2. Which Records Can Be Affected?

| Record Type | Impact if Unauthorizedly Changed | Investigation Note |
| --- | --- | --- |
| **A/AAAA** | Steers clients to wrong IPv4/IPv6 addresses | Compare full RRset, CDN, and split-horizon |
| **CNAME** | Redirects alias to another name | Trace CNAME chain and owners |
| **MX** | Alters email delivery destination for domain | Cross-check mail flow, TLS/MTA policy, and DNSSEC if present |
| **NS / delegation** | Changes where a zone is delegated | Check registrar, parent zone, DNS provider audit |
| **TXT** | Breaks policies or domain verification | Do not blindly delete valid SPF/DKIM/DMARC or verification tokens |
| **SRV** | Points SRV-aware clients to wrong host/port | Verify which apps actually rely on SRV |
| **PTR** | Maps IP to a different name, affecting logs/policies | Inspect reverse zone and authorized owner |
| **DNSSEC DS/DNSKEY** | Alters or breaks validation chain when update access exists | Check key rollover, chain of trust, audits, and clocks |

Many DNS records are intentionally public for services to work. Seeing NS/MX/TXT records is not a secret leak; the issue is **accuracy, authoritative origin, and protection against unauthorized changes**.

## 6. Rogue Resolvers and DNS Spoofing in LAN/Wi-Fi Networks

In enterprises, a critical failure mode is clients **querying the wrong resolver**. An unauthorized device or setting can push clients to out-of-policy DNS servers via DHCP, router configs, VPNs, or other mechanisms.

### 6.1. DHCPv4 and DNS Server Selection

DHCPv4 can assign clients an **IP address, subnet/gateway, DNS resolvers**, and other options. If an unauthorized DHCP source exists on the network, clients may receive a rogue resolver. Indicators to inspect:

- Current DNS servers configured on the client.
- DHCP server identifier, lease timestamp, interface/VLAN/SSID.
- Switch/AP logs and approved DHCP server logs.
- Whether multiple DHCP sources respond within the same broadcast domain.
- Whether client/MDM/VPN policies override DHCP DNS servers.
- Whether the DNS server belongs in approved inventory and scope.

**DHCP snooping** on switches can restrict trusted DHCP servers to designated ports where hardware and topology support it. It cannot fix an endpoint whose malware alters resolver settings directly, nor does it automatically secure IPv6.

### 6.2. IPv6: Router Advertisements and DNS Settings

IPv6 clients can learn network settings via **Router Advertisements (RA)**, and some environments use **RDNSS** inside RAs or **DHCPv6** to supply DNS servers. Consequently:

- Checking only DHCPv4/IPv4 DNS can miss IPv6 resolution paths.
- **RA Guard** and **DHCPv6 Guard**, where supported, help curb unauthorized RA/DHCPv6 sources.
- Evaluate deployment constraints, extension headers, and device compatibility.
- **IPv6 Neighbor Discovery** is essential; blindly blocking ICMPv6 or RAs can break legitimate networking.

### 6.3. 802.1X, NAC, and Network Segmentation

A secure Wi-Fi/Ethernet design should include:

- **802.1X/NAC** on appropriate enterprise segments, enforcing device identity and posture.
- Separation of **guest, employee, IoT, management**, and sensitive zones along trust boundaries.
- Preventing ordinary clients from serving DNS responses as unauthorized internal authoritative/recursive resolvers.
- Restricting access to DNS management interfaces, zone transfers, and control planes.
- Monitoring configuration changes on switches/APs, DHCP servers, and DNS resolvers.
- Securing Wi-Fi with proper authentication/encryption; **hiding SSIDs** is not DNS security.

**Note:** a device on the same VLAN can still affect clients through non-DNS Layer-2 vectors such as ARP/ND if Layer-2 controls are lacking. Investigations must distinguish a **rogue DNS responder** from a **redirected network path**.

## 7. DNSSEC: Authenticating DNS Data with Signatures

**Domain Name System Security Extensions (DNSSEC)** adds **data origin authentication and RRset integrity** for signed zones via digital signatures and a **chain of trust**. DNSSEC does not encrypt DNS contents and does not make domain names secret.

### 7.1. Key Record Types

| Record | Role |
| --- | --- |
| **DNSKEY** | Publishes the public key used in the zone's DNSSEC operations |
| **RRSIG** | Signature over a signed RRset |
| **DS** | Trust link from the parent zone to the child zone's key |
| **NSEC / NSEC3** | Authenticated proof of non-existence for names or record types in supported cases |
| **SOA / NS** | DNS management/delegation data, not signatures themselves |
| **A/AAAA/CNAME/MX...** | Operational records protected by RRSIG when the zone is properly signed |

### 7.2. Conceptual Authentication Chain

```mermaid
flowchart TD
    Root["Trusted trust anchor\ntypically at DNS root"]
    Parent["Parent zone\nchild's DS"]
    Child["Child zone\nDNSKEY + RRSIG"]
    Record["RRset A / AAAA / MX...\nRRSIG"]
    Validator["Validating recursive resolver"]
    Client["DNS client"]
    Root --> Parent --> Child --> Record
    Record -. "validator verifies signature\nand chain of trust" .-> Validator
    Validator -->|"validated response / status"| Client
```

This is a simplified diagram omitting per-zone DS/DNSKEY/RRSIG details and key rollover steps. The critical point is that the resolver verifies signatures against keys chained back to a **trusted trust anchor**, rather than merely checking whether some RRSIG exists.

### 7.3. Validation States

A validating resolver may encounter four logical states:

- **Secure:** data verified through a valid DNSSEC chain.
- **Insecure:** no DNSSEC chain to verify, yet its absence is validly confirmed, such as an unsigned zone.
- **Bogus:** data expected to validate fails verification; the resolver typically refuses to treat it as valid and may return **SERVFAIL**, depending on policy/implementation.
- **Indeterminate:** status cannot be determined under certain special conditions.

**An unsigned zone is not automatically "bogus."** DNSSEC only authenticates zones with valid trust chains; unsigned zones still require other anti-spoofing controls.

### 7.4. AD, DO, and CD Are Not the Same

In DNS tools, understand the differences:

- **DO (DNSSEC OK)**: indicates the requester can receive DNSSEC data; **does not request or prove validation by itself**.
- **AD (Authenticated Data)**: flag set by the resolver indicating data was validated in its context; meaningful only when **trusting both the resolver and the communication channel** and understanding its behavior.
- **CD (Checking Disabled)**: flag requesting the resolver skip certain validation checks for the query; **never use it as proof data is valid**.

Never interpret "RRSIG appears in the response" as "the client definitely validated it" or "AD on an unprotected packet from an unfamiliar resolver" as a security guarantee.

### 7.5. Limitations of DNSSEC

- DNSSEC **does not encrypt** QNAME/QTYPE or response contents.
- DNSSEC **does not stop a client configured to ask a rogue resolver**; a validating client or trusted channel mitigates this depending on the model.
- DNSSEC **does not stop a compromised registrar or authorized operator** from signing and publishing false data.
- DNSSEC does not replace **TLS certificate validation** and application security.
- DNSSEC can produce **SERVFAIL** when signing/DS/rollover fails, causing legitimate outages.
- For **split-horizon/private zones**, design validation, internal names, and policy overrides carefully; do not assume every local response can validate via public DNS.

A sound DNSSEC deployment needs **rollover procedures, key management, monitoring, and recovery plans**, not just toggling an option at a DNS provider.

## 8. How Does DNSSEC Differ from DoH, DoT, and HTTPS Protection?

Many people confuse "encrypted DNS" with "DNS data authenticated from the authoritative zone." Those are **two separate goals**.

| Mechanism | Primary Goal | Does Not Guarantee |
| --- | --- | --- |
| **DNSSEC** | Authenticate signed DNS data and chain of trust | Query encryption, privacy, or website content safety |
| **DoT (DNS over TLS)** | Protect client ↔ DNS server channel with TLS when endpoint is properly verified | Signed authoritative data or honest resolver policy |
| **DoH (DNS over HTTPS)** | Protect DNS exchanges over HTTPS to a configured resolver | Automatic DNSSEC validation of every RRset |
| **VPN** | Protect tunneled traffic per route/DNS config | Protection against misconfigured DNS or resolver tampering |
| **Website HTTPS/TLS** | Authenticate server by hostname/certificate and protect app connection | Correctness of DNS IP alone; does not replace AuthZ/business logic |
| **HSTS** | Enforce HTTPS for in-policy hosts on supporting browsers | Protection against all DNS spoofing or non-web protocols |
| **DNS filtering/RPZ** | Block or alter answers per security policy | Cryptographic proof of origin for every DNS record |

**DoH/DoT protects the hop from client to verified resolver**, yet the resolver still fetches/evaluates data from DNS and applies its own policies. You can combine **DoH/DoT + DNSSEC validation + endpoint protection + HTTPS** to cover multiple boundaries.

Organizations may need to govern approved resolvers and DoH/DoT usage to balance privacy with DNS filtering/telemetry. Never assume all DoH is malicious: users and apps use it legitimately. Verify policies and application paths before blocking.

## 9. Designing Enterprise Networks Against DNS Spoofing

A secure architecture defines **which resolvers clients may query, where resolvers fetch data, who can edit zones, and how decisions are logged**.

```mermaid
flowchart LR
    Users["Employee / VPN zone"]
    Guest["Guest Wi-Fi"]
    IoT["IoT zone"]
    DNS["Enterprise DNS resolvers\nvalidation + filtering + logging"]
    Public["Authoritative / upstream DNS"]
    Apps["Internal applications"]
    Firewall["Firewall / NAC / segmentation"]
    SIEM["SIEM / DNS monitoring"]
    Users --> Firewall --> DNS
    IoT --> Firewall
    Guest -->|"DNS per guest policy"| Firewall
    DNS -->|"approved forward / recursion"| Public
    Users --> Apps
    DNS -. "query/validation/action logs" .-> SIEM
    Firewall -. "policy / flow logs" .-> SIEM
```

Illustrative diagram; not every zone must share one resolver. Some organizations use internal forwarding, cloud DNS resolvers, split-horizon, and dedicated private zones; what matters is **clear ownership and consistent DNS policies**.

### 9.1. Control Layers

| Layer | Measure | Rationale |
| --- | --- | --- |
| **Endpoint** | Hardening, MDM/EDR, restrict DNS/hosts edits, verify VPN client | Prevent unauthorized resolver/hosts changes |
| **Wi-Fi/Ethernet** | WPA-Enterprise/802.1X, NAC, DHCP snooping, RA/DHCPv6 Guard where suitable | Reduce unauthorized DNS assignment on LAN |
| **Firewall/ACL** | Client zones query only approved DNS endpoints on allowed protocols | Limit out-of-policy DNS egress |
| **Recursive resolver** | Patching, DNSSEC validation, source-port randomization, bailiwick checks, client ACLs | Reduce cache poisoning and recursive abuse |
| **Authoritative DNS** | MFA, RBAC, change approval, registrar protection, DNSSEC where suitable | Prevent unauthorized zone/delegation edits |
| **Cloud/SaaS** | IAM for DNS zones, audit logs, private endpoints, drift checks | Govern distributed record creation/updates |
| **Application** | HTTPS/TLS validation, certificate pinning if designed appropriately, authorization | Contain downstream impact of misdirection |
| **Monitoring** | Resolver logs, DNS change logs, endpoint DNS config, flow, IDS/IPS/NDR | Identify root cause and blast radius |

### 9.2. Split-Horizon DNS and Internal Zones

**Split-horizon DNS** returns different answers depending on client/resolver location. For example, **portal.corp.example.net** resolves internally within the corporate network, while external guests receive another response or no data.

This is **not spoofing if it is an approved design**. To avoid false investigations, document:

- Which zone/view answered the query.
- Which client zone/interface or VPN group originated it.
- Forwarding and caching policies per view.
- Whether internal names appear in Certificate Transparency or public DNS due to improper certificate issuance.
- How DNSSEC validation and exceptions are designed for private zones.

Never use internal DNS as the sole defense: **administrative services still need firewalls, VPN/ZTNA, MFA, and access controls** even when hostnames are absent from public DNS.

## 10. Signals for Detecting DNS Spoofing

No single indicator confirms DNS spoofing. Cross-check **DNS answers, DNS source, timestamps, network path, and application impact**.

| Signal | Hypothesis to Check | Data Source |
| --- | --- | --- |
| Client uses resolver outside inventory | Rogue DHCP/RA/VPN policy or user change | OS/MDM, DHCP, AP, switch, VPN |
| Multiple clients on same resolver get unusual answer | Poisoned cache, policy rewrite, or affected resolver | Recursive DNS logs, cache status, zone/view |
| Authoritative differs from recursive | Stale cache, split-horizon, CDN, or poisoning | Authoritative vs. recursive comparison in proper context |
| DNSSEC validation failure/SERVFAIL | DNSSEC misconfig, broken rollover, or tampered data | Validator logs, DS/DNSKEY/RRSIG, zone edits |
| Returned IP outside expected infrastructure | Unapproved change, CDN routing, or spoofing | Asset inventory, DNS change history, provider logs |
| Browser shows TLS certificate mismatch | Wrong DNS/route/proxy or bad certificate config | TLS cert validation, DNS answers, proxy/app logs |
| Sudden QNAME/TTL/RCODE shift | Zone update, cache behavior, DNS outage, or tampering | Query logs, timestamps, authoritative answers |
| Many DNS responses with no pending query | Protocol bug, duplication, weird network path, or forged replies | Scoped packet capture, IDS/NDR |
| NS/DS/zone change without ticket | Unauthorized edit or operational mistake | Registrar/DNS provider audit, IaC diff |
| Resolver sees spike in validation errors | Upstream reachability, DNSSEC change, attack, or deployment bug | Resolver metrics, provider status, network |

**Isolated differences in TTL, IP, or SERVFAIL do not prove spoofing.** For example, a CDN can return different regional IPs, a resolver may hold old cache, or a zone may have a DNSSEC misconfiguration.

### 10.1. Minimum Log Fields

Logs should include:

- **Event time** with UTC/timezone and clock source.
- Client/source IP or device identifier per privacy policy.
- QNAME, QTYPE, QCLASS as needed.
- Responding resolver/server, applied view, or policy.
- Response code, answer RRset, TTL, and CNAME chain when present.
- Cache hit/miss and validation status where supported.
- DNS transport (UDP/TCP/DoT/DoH), destination/port, and session ID if available.
- Concurrent changes to DNS/DHCP/VPN/MDM/registrar.
- Request/trace ID or application session when correlatable to TLS and HTTP outcomes.

Not all resolvers log every field above; **inspect actual schemas** before interpreting. Do not collect employees' full QNAMEs indefinitely if data protection policies prohibit it.

## 11. Investigation Workflow When Domain Redirection Is Suspected

Recommended sequence:

### Step 1 — Confirm the User's Symptom

Record domain name, timestamp, device, active network (Wi-Fi, Ethernet, VPN), browser/application, and behavior:

- Does the page fail to load?
- Does a different page appear than expected?
- Is there a TLS certificate warning?
- Does the DNS query return NXDOMAIN/SERVFAIL?
- Was the user redirected to an internal corporate page or legitimate captive portal?

Avoid inferring the attack source from a single screenshot.

### Step 2 — Identify the Actual Resolver on the Client

Read DNS server configuration across **every interface** as well as VPN/MDM policies; inspect both IPv4 **and IPv6**. A browser may use its own DoH resolver distinct from what the OS displays.

Determine:

1. Which resolver was actually queried?
2. What supplied that configuration (static/MDM/DHCP/RA/VPN)?
3. Does a hosts file or local cache take precedence?
4. Does switching the same client to another network change the behavior?

### Step 3 — Compare Answers Across Trusted Points

Using **an authorized public domain or approved test name**, collect answers from:

- The resolver currently used by the client.
- A backup corporate resolver if available.
- The domain's authoritative DNS per design, when authorized.
- An approved reference resolver, accounting for split-horizon/CDN.

Record full RRsets, TTLs, CNAME chains, RCODEs, timestamps, and resolver sources. **Never conclude solely from two differing IPs.**

### Step 4 — Verify Intentional Changes

Check:

- Change tickets, deployments, zone updates, DNS provider, and registrar.
- DNS filtering/RPZ policies or captive portals.
- Split-horizon, DNS forwarding, negative caches.
- DNSSEC key rollovers/DS updates and validation logs.
- Concurrent DHCP/RA/VPN/MDM updates.

### Step 5 — Contain and Remediate

If evidence shows only one **client** had its DNS altered, prioritize isolating and investigating the endpoint, restoring config via trusted management channels, and ensuring persistence is removed. If **multiple clients sharing a resolver** are affected, investigate the resolver/cache/policy and cut off the source of false responses. If evidence shows **zone or registrar** tampering, trigger account lockdown, DNS correction, and source integrity restoration.

### Step 6 — Check Application and Data Impact

Even after restoring DNS, verify:

- Did users bypass TLS warnings or enter credentials on an untrusted site?
- Were connections made to unfamiliar IPs for the affected hostname?
- Were there unusual logins/sessions or unexpected token usage?
- Were mail/API/VPN services misrouted?
- Must credentials be rotated, sessions revoked, logs audited, and incidents reported per policy?

**Restoring DNS does not prove data was not exposed.** Conversely, do not assume data compromise without supporting evidence.

## 12. Safe DNS Inspection Commands Within Authorized Scope

The following commands are **read-only observations**, never generating forged responses or modifying configs. Substitute domains and resolvers with assets you are authorized to manage. We use **example.net** and documentation addresses to avoid confusion with real assets.

### 12.1. On Linux/macOS with dig

```bash
# View answers via the system/tool default resolver
dig www.example.net A
dig www.example.net AAAA

# Compare against an organization-approved reference resolver
# 192.0.2.53 is an example address; replace with your real lab DNS server
dig @192.0.2.53 www.example.net A +noall +answer

# Check NS records and alias chains
dig example.net NS
dig www.example.net CNAME

# Request DNSSEC data (DO) to inspect when the zone supports it
dig +dnssec example.net DNSKEY
dig +dnssec example.net A
```

`dig +dnssec` requests DNSSEC records where available, yet **does not guarantee validation occurred**. To verify RRset trustworthiness, query a trusted validating resolver and evaluate its validation status. Do not assume example names enable DNSSEC or return a fixed record set.

On Linux with systemd-resolved, you can inspect:

```bash
# Configured resolvers per interface and current status
resolvectl status

# Query a name via systemd-resolved's resolution path
resolvectl query www.example.net

# Check network interfaces (commands may vary by distro)
ip address
ip route
```

**resolvectl status** reflects systemd-resolved when active; browsers with DoH enabled may query another resolver. Some distros use NetworkManager or another DNS stack; commands and output fields vary by OS.

### 12.2. On Windows PowerShell

```powershell
# Configured DNS servers on each interface
Get-DnsClientServerAddress

# Standard DNS queries
Resolve-DnsName -Name www.example.net -Type A
Resolve-DnsName -Name www.example.net -Type AAAA

# View locally cached entries on the client
Get-DnsClientCache

# Inspect network configuration, DHCP, and gateways
Get-NetIPConfiguration
```

These commands do not alter configuration. Some features or outputs vary by Windows version, system policy, or application-specific DNS clients.

### 12.3. Filtered Packet Capture When Necessary

In an authorized test network:

```bash
# Take only a brief sample of UDP/TCP port 53 DNS traffic
# on the relevant interface, avoiding unbounded full-network captures.
sudo tcpdump -ni eth0 -c 100 '(udp port 53 or tcp port 53)'
```

**Captures see only protocols traversing the tap point.** Encrypted DoH/DoT will not show query names as plain UDP/53; DNS via proxies or local resolvers may not cross the monitored interface. When saving pcaps, document interface, timestamps, filters, direction, and monitoring boundaries. QNAMEs can expose personal activity, so collect and retain them strictly per authorization and investigative need.

### 12.4. Reading Results Without Jumping to Conclusions

| Test Result | Reasonable Inference | What to Verify Next |
| --- | --- | --- |
| Client uses unfamiliar DNS IP | DNS config mismatches inventory | DHCP/RA/VPN/MDM, app config, who changed it |
| Two resolvers return different A records | Difference exists at query time | CDN, cache, split-horizon, RRset, authoritative |
| Resolver returns SERVFAIL for DNSSEC-signed zone | Failure to complete resolution or validation | Validator logs, chain/DS/DNSKEY/RRSIG, upstream network |
| Browser reports wrong certificate | Target TLS identity mismatches hostname/expectation | DNS, proxy, TLS config, system time, trust store |
| AD bit present in response | Resolver indicates data validated in its context | Do we trust resolver/channel? Is validation actually enabled? |
| No DNS/53 seen in capture | Traffic does not traverse that point | DoH/DoT, different interface, local cache, wrong filter |
| Answer changes after cache expires | Fresh data fetched or policy changed | Zone history, TTL, cache source; do not immediately assume poisoning |

## 13. Investigation Practice: Three Cases with Identical Symptoms

Suppose employees report **portal.example.net** resolves to an unexpected address. Below are three outwardly similar scenarios.

### 13.1. Case A — Rogue DHCP on Guest Wi-Fi

**Context:** Several devices on guest Wi-Fi begin using a DNS resolver absent from the corporate list. Devices on the employee VLAN are unaffected.

**Evidence to inspect:**

- Client DHCP leases show a non-inventory DNS server.
- AP/switch logs record DHCP offers from an unapproved source.
- Valid DHCP server logs do not match the config clients received.
- DNS queries from affected hosts go to the unfamiliar resolver.
- Applications receive records inconsistent with the corporate resolver.

**Appropriate conclusion if verified:** DNS config assignment in the guest zone was tampered with; this is **rogue DNS redirection via DHCP**, not necessarily cache poisoning.

**Remediation:** isolate the unauthorized DHCP source per procedure, fix switch/AP controls (DHCP snooping, NAC, client isolation where appropriate), renew leases/DNS over the trusted network, and check whether users accessed unintended destinations.

### 13.2. Case B — Resolver Cache Holding Legitimate Old Record

**Context:** Operations just changed a backend IP from **192.0.2.20** to **192.0.2.21**. A few clients still receive the old address until TTL expires.

**Evidence:**

- DNS change ticket and authoritative zone history confirm an authorized update.
- Older resolver has a cached entry with remaining TTL; a freshly started resolver sees the new RRset.
- No unexpected changes in DHCP, registrar, or DNSSEC validation.
- Discrepancy disappears once cache updates.

**Conclusion:** **stale cache / TTL propagation**, insufficient evidence to call it DNS spoofing.

**Remediation:** refine DNS rollout procedures, lower TTL ahead of changes when needed, keep old backends running during transition windows, and verify across resolvers. Avoid turning every cache discrepancy into a security incident.

### 13.3. Case C — Recursive Resolver Returns Bad Answer With No Approved Change

**Context:** Multiple clients sharing a recursive resolver see an IP absent from inventory. Authoritative DNS and reference validating resolvers return the expected RRset, yet the suspect resolver keeps serving unfamiliar data.

**Investigation steps:**

1. Record full QNAME/QTYPE, RRset, TTL, resolver IP, timestamps, and affected clients.
2. Compare the resolver's cache/policy/forwarding against approved config.
3. Inspect audit logs for config edits, software versions, and DNSSEC validation state.
4. Where traffic captures exist, correlate packets and query logs.
5. Rule out split-horizon, RPZ, CDN geo-answers, upstream forwarders, or deployment bugs.
6. Verify whether the bad record stems from **cache poisoning**, **internal policy**, or **resolver compromise**.

**Conclusion:** apply the **cache poisoning** label only after establishing the source and mechanism by which bad data entered cache without authorization; until then, report "resolver returning unapproved answer; suspected compromise/poisoning."

**Remediation:** fail clients over to clean approved resolvers; isolate/rebuild the suspect resolver; audit software, admin accounts/keys, forwarding policies, and recurrence paths. **Do not just flush cache** and close the ticket while the root cause remains unknown.

## 14. DNS Spoofing and HTTPS/TLS Verification

Redirected DNS **does not automatically make a spoofed website pass as the real site**. Browsers/HTTP clients also execute TLS steps:

1. Client resolves hostname to IP.
2. Client connects to the selected address.
3. Server presents a TLS certificate and performs the handshake.
4. Client checks **hostname, validity period, chain of trust, and related conditions**.
5. Application processes HTTP only after TLS succeeds.

If the wrong target lacks a matching certificate, browsers normally warn or abort. **HSTS** prevents automatic fallback to HTTP and curbs users bypassing HTTPS errors in supporting browsers. However:

- Users may still face risk if they manually ignore TLS warnings without HSTS or in apps with broken certificate checks.
- Plain HTTP applications have fewer server-identity protections.
- Devices with modified trust stores or abused CAs pose a separate risk not solved by DNS alone.
- SMTP, legacy protocols, and custom apps may use different target authentication models than HTTPS.
- Valid TLS authenticates the destination per the certificate model; **it does not prove the app enforces proper internal authorization**.

**Never treat disabling TLS checks as a way to "fix DNS spoofing."** When encountering certificate errors, verify the domain name, IP, proxy path, and trust origin first.

## 15. Incident Response and Evidence Preservation

A DNS spoofing runbook must simultaneously **restore DNS trustworthiness** and **assess user/application impact**.

```mermaid
flowchart TD
    Alert["User complaint / DNS monitoring alert"]
    Scope["Identify QNAME, RRset,\nresolver, client, time"]
    Compare["Compare authoritative,\nrecursive, client, policy"]
    Classify{"Confirmed signs of\nunauthorized change?"}
    Normal["Handle change/caching/\nDNSSEC misconfig per process"]
    Contain["Isolate bad DNS source,\nsteer to trusted resolver"]
    Investigate["Check DHCP/RA, cache,\nzone audit, DNSSEC, endpoint"]
    Impact["Check TLS, logins,\ndata and downstream impact"]
    Fix["Fix root cause,\nre-validate, increase monitoring"]
    Alert --> Scope --> Compare --> Classify
    Classify -- No/Unclear --> Normal
    Classify -- Yes/Likely --> Contain --> Investigate --> Impact --> Fix
    Normal --> Investigate
```

*Not all steps are strictly sequential. When urgent risk to credentials or data exists, isolation or session revocation may occur before the entire mechanism is mapped.*

### 15.1. Minimizing Risk During Recovery

- **Do not change DNS network-wide** when only one client has been verified; scope remediation to the actual blast radius.
- **Do not bulk-delete records** without checking records needed for mail, VPN, CDN, certificates, and partners.
- **Do not leave DNSSEC validation disabled** long-term just for SERVFAIL; locate DS/DNSKEY/signature/rollover or upstream network errors.
- **Do not flush resolver caches** before capturing evidence when investigating unauthorized activity.
- **Do not blame the client** solely for seeing an unfamiliar IP; it could be CDN, captive portal, or legitimate split-horizon.
- **Do not declare all clear** simply because A/AAAA records look normal again; check credential, session, and access-log impacts.
- **Do not put raw packet captures or logs containing personal data** into unauthorized channels.

### 15.2. Incident Report Contents

A report should separate **observed evidence**, **hypotheses**, and **conclusions**:

```yaml
case_id: "DNS-SEC-004-EXAMPLE"
first_observed_at: "2026-11-28T03:10:00Z"
domain: "portal.example.net"
qtype: "A"
client_zone: "guest-wifi"
suspected_resolver: "192.0.2.53"
expected_answer:
  - "192.0.2.20"
observed_answer:
  - "198.51.100.20"
evidence:
  - source: "client-dns-settings"
    detail: "DNS server does not match approved inventory"
  - source: "dhcp-lease"
    detail: "DNS option from unexpected source; needs validation"
  - source: "dns-query-log"
    detail: "Same QNAME/QTYPE and unexpected answer"
alternative_explanations:
  - "split-horizon or approved policy response"
  - "stale cache or recent authorized change"
assessment: "Possible rogue DNS redirection; not yet proven"
containment: "Use approved resolver via managed configuration"
owner: "Network Security + DNS Operations"
next_step: "Correlate DHCP/AP audit with endpoint timeline"
```

**192.0.2.0/24** and **198.51.100.0/24** are documentation IP ranges. This record is a workflow example, not a real incident.

### 15.3. Evidence to Preserve

| Group | Useful Details |
| --- | --- |
| Client | DNS settings, cache, hosts file status, VPN profile, timestamps |
| LAN/Wi-Fi | AP association, switch port, VLAN, DHCP/RA events, NAC state |
| Resolver | Query logs, cache/policy status, validation logs, forwarder config, software changes |
| Authoritative/registrar | Zone history, NS/DS changes, acting accounts, audit timestamps |
| Network | Scoped DNS flow/pcap, routing/NAT, firewall policy events |
| Application | TLS errors, certificate observations, HTTP/request traces |
| Identity | Login/session anomalies if impact is indicated |
| Change management | Tickets, deployments, rollbacks, update timestamps |

Logs and pcaps must be protected under privacy policies because QNAMEs, client addresses, usernames, and traffic can expose personal or sensitive information.

## 16. Safely Testing DNS Spoofing Defenses

Testing aims to **verify policies and observability**, not inject forged packets onto live networks. Build an isolated lab with resolvers, clients, and authoritative zones owned by your team.

### 16.1. Configuration Tests

| Test ID | Objective | Expected Result |
| --- | --- | --- |
| **T01** | Corporate client receives DNS servers from DHCP/MDM/VPN as designed | Resolver matches inventory per interface and group |
| **T02** | Guest client cannot directly access sensitive internal resolvers | Firewall/NAC blocks properly while client still gets assigned DNS |
| **T03** | Block unauthorized DHCP/RA in a managed lab | Client does not accept DNS server from out-of-policy source |
| **T04** | Validating resolver queries a valid DNSSEC zone | Validation succeeds as designed |
| **T05** | Resolver encounters a lab zone intentionally configured with broken DNSSEC | Validator returns appropriate error without silently accepting bad data |
| **T06** | Approved A/AAAA change in lab zone | Cache/TTL and client update within expected window |
| **T07** | Split-horizon policy change per ticket | Internal/external clients get expected answers; not mislabeled as spoofing |
| **T08** | Client accesses HTTPS at an address mismatching TLS identity in lab | Client reports certificate error and does not auto-bypass |
| **T09** | Primary resolver unavailable | Client fails over per policy and retains proper DNSSEC validation capability |
| **T10** | Trigger an approved DNS server change event | Audit/logs/alerts accurately reflect the event with owner and timestamp |

**Note on T05:** simulate DNSSEC validation failures using an **isolated lab zone** or organization-managed test data. Never break DS or keys on production domains to create test failures.

### 16.2. Negative and Positive Testing

- **Positive:** legitimate DNS queries resolve accurately; HTTPS reaches the right service with valid certificates; users run business workflows normally.
- **Negative:** unauthorized DNS sources cannot assign resolvers to clients; traffic to forbidden resolvers is blocked by policy; invalid DNSSEC data in the lab is never treated as secure.
- **Measure false positives:** legitimate CDNs, split DNS, private zones, failovers, and TTL updates do not trigger high-severity false alerts.
- **Measure observability:** logs pinpoint enforcement points and join across time/zone/client for investigation.
- **Measure availability:** rule changes do not break DNS for email, VPN, SSO, OS updates, or internal services.

## 17. Common Mistakes

| Misconception | Why It Is Incorrect | Proper Practice |
| --- | --- | --- |
| "Two resolvers returning different IPs is DNS spoofing" | CDNs, TTLs, split-horizon, and policies can differ | Compare context, RRsets, authoritative data, and changes |
| "Stale DNS cache must be poisoning" | Cache may legitimately hold valid TTL | Check timestamps, TTL, cache source, and zone history |
| "DNSSEC encrypts DNS" | DNSSEC authenticates data; it does not hide content | Use DoT/DoH when channel confidentiality is needed |
| "Using DoH eliminates the need for DNSSEC" | TLS transport protects the hop to resolver, not authoritative RRsets | Combine trusted resolvers with DNSSEC validation |
| "Seeing RRSIG means the client validated it" | Signature records can be relayed to non-validating clients | Verify resolver/client validation |
| "AD bit is always trustworthy" | AD must come from a trusted resolver/channel and policy | Check source, connectivity, and resolver state |
| "SERVFAIL proves DNS is under attack" | Network errors or DNSSEC rollovers also cause SERVFAIL | Check validator, DNSKEY/DS, and upstreams |
| "With HTTPS, DNS spoofing is harmless" | Non-HTTPS services, credential/config flaws, and DoS still pose risks | Maintain TLS validation, DNS protection, and impact checks |
| "Internal DNS alone protects admin panels" | Hostnames can leak via other channels | Enforce MFA, VPN/ZTNA, firewalls, and AuthZ |
| "Blocking all DNS/53 solves everything" | Clients/services may need DNS, and DoT/DoH exists | Design clear DNS egress policies and failover |
| "DHCP snooping covers every DNS scenario" | Does not govern local hosts files, IPv6 RAs, or in-app DNS proxies | Combine NAC, RA Guard, MDM/EDR, and monitoring |
| "Flushing cache fixes the root cause" | Resolvers or authoritatives may still supply bad data | Identify bad source and fix the control point |
| "Switching from one public resolver to another is always safe" | Can violate policy, break split DNS, and leak internal names | Switch only to approved resolvers |
| "No DNS/53 logs means no queries occurred" | Local cache, DoH/DoT, other interfaces, or logging gaps | Check endpoints and actual traffic paths |
| "A DNSSEC-signed zone makes the registrar unhijackable" | Anyone with zone/DS/key access can sign and publish bad data | Enforce MFA, RBAC, domain protection, and auditing |

## 18. DNS Protection Implementation Checklist

- [ ] Maintain an inventory of domains, authoritative zones, recursive resolvers, forwarders, and owners.
- [ ] Know which resolvers clients in each zone/VLAN/SSID/VPN use over both IPv4 **and IPv6**.
- [ ] Restrict DNS, DHCP/RA, and zone configuration edits to authorized principals only.
- [ ] Enforce NAC/802.1X, DHCP snooping, and RA/DHCPv6 Guard on Wi-Fi/LAN where applicable.
- [ ] Configure firewalls for permitted DNS egress paths without breaking legitimate DNS needs.
- [ ] Apply DNS/hosts/VPN policies and lock down config modification permissions on managed endpoints.
- [ ] Keep recursive resolvers patched, client-restricted, cache-protected, bailiwick-checked, and backed by proper randomness.
- [ ] Enable and monitor DNSSEC validation where required by design; maintain SERVFAIL/rollover runbooks.
- [ ] Distinguish DNSSEC from DoH/DoT and DNS filtering policies.
- [ ] Protect authoritative DNS/registrars with MFA, RBAC, auditing, and change approval.
- [ ] Monitor DS/DNSKEY/RRSIG/negative answers on DNSSEC-enabled domains.
- [ ] Document split-horizon/private DNS to avoid flagging legitimate answers as anomalies.
- [ ] Ensure HTTPS apps verify certificates against exact hostnames; discourage bypassing TLS warnings.
- [ ] Restrict administrative access and direct origin access for sensitive apps.
- [ ] Ensure DNS logs capture query, result, resolver, validation, timestamp, and policy context appropriately.
- [ ] Correlate DHCP/RA, DNS changes, zone/registrar audits, firewalls, VPNs, and application traces.
- [ ] Maintain an investigation playbook for redirected DNS and scoped resolver/zone recovery.
- [ ] Test valid records, lab DNSSEC failures, split DNS, failover, and HTTPS identity.
- [ ] Assign each finding an owner, confidence level, observed facts, competing hypotheses, and closure criteria.
- [ ] Protect logs/packet captures, redact sensitive fields, and enforce retention limits.

## 19. Capstone Scenario: Protecting DNS for an Organization with VPN, Cloud, and Wi-Fi

A company operates:

- **www.example.net**: customer website behind a CDN.
- **api.example.net**: public API behind a WAF.
- **portal.corp.example.net**: internal app for employees only over VPN/ZTNA.
- **Employee Wi-Fi**: 802.1X-authenticated, receiving corporate-managed DNS servers.
- **Guest Wi-Fi**: isolated segment with a separate DNS policy.
- **Cloud private zone**: holds internal management/app workload names.

### 19.1. Defensive Design

1. Public zones require change approval, auditing, and protected DNS admin accounts.
2. DNSSEC enabled on public zones when designed/operated with proper rollover support.
3. Corporate resolvers perform policy-based validation and separate internal/public views.
4. Managed devices receive DNS via approved MDM/VPN/DHCP; never rely on hidden internal domain names for AuthZ.
5. Guest/IoT cannot access DNS management or application networks directly.
6. VPN/ZTNA enforces identity groups, routes, and resolvers per design; portal access still requires MFA/authorization.
7. Web/API enforce TLS; origins accept connections only from approved paths.
8. SIEM correlates DNS queries and DNS admin changes with network/identity/application alerts.

### 19.2. Operational Scenario

One day, several laptops on Guest Wi-Fi report that the public portal resolves to an unusual IP, while employees on VPN operate normally.

**Do not immediately conclude** the company's Internet DNS was hijacked. Operations cross-checks active DNS servers on those laptops, Guest SSID DHCP/RA events, query logs, and authoritative answers. If it proves clients received an unapproved resolver, the team fixes the LAN/Wi-Fi provisioning source. If DNS servers are correct yet the resolver returns different data without a policy/change, investigation pivots to the resolver/cache. If authoritative records changed outside schedule, check zone/registrar access controls.

In parallel, check whether clients saw TLS warnings, logged into an unfamiliar endpoint, or require session revocation. After remediation, re-measure **DNS answer accuracy, HTTPS handshakes, valid logins, and alert volume**.

## 20. Key Takeaways

**DNS spoofing is not just one bad response packet.** It can stem from **endpoint resolver tampering, rogue DHCP/IPv6 RA, cache poisoning, DNS path interception, or unauthorized changes to authoritative zones and registrars**. Accurate analysis requires pinpointing the trust boundary, answer origin, affected clients/resolvers, and data modification mechanism.

Effective defense combines **client hardening, 802.1X/NAC and Wi-Fi segmentation, DNS egress policy, secure recursive resolvers, DNSSEC validation, DoH/DoT in suitable contexts, DNS admin account protection, HTTPS/TLS verification, and multi-source monitoring**. DNSSEC authenticates signed data, DoH/DoT secures the hop to the resolver, and application TLS authenticates the post-resolution service—each mechanism protects a distinct segment.

When encountering an unexpected answer, **compare against DNS design and approved changes before declaring an attack**, preserve evidence, and assess credential/access impact. The ultimate goal is ensuring **clients receive accurate DNS data, reach the right services, and avoid out-of-policy redirection or disruption**, while keeping legitimate business traffic flowing.
