# Tracing Hostnames, IPs, and Certificates in Network Forensics

A SOC receives an alert that an application server is sending numerous TLS connections to an IP address not listed in the dependency inventory. The PCAP shows only source address, destination IP, port 443, and a few handshake details. The investigator looks up the IP and finds a CDN provider, checks current DNS to see an unfamiliar hostname pointing to that IP, while a certificate lookup tool returns multiple unrelated domains. **Can one conclude that the unfamiliar hostname was the actual destination accessed, that the IP owner is the attacker, and that every domain in the certificate is tied to the incident?**

**No such conclusion can be drawn from a single static mapping.** In modern networks, the relationship between **hostname ↔ DNS response ↔ IP ↔ TLS endpoint ↔ certificate ↔ workload/user** is **dependent on time, vantage point, and shared-infrastructure mechanisms**. Cloud load balancers, CDNs, NAT, split-horizon DNS, IPv6, virtual hosting, QUIC, and TLS 1.3 can all make evidence appear different from expectations.

This lesson explains how to **trace and correlate multiple evidence sources** to answer specific questions:

- Which hostname did the client query or intend to connect to?
- Which IP did the resolver return **at the time of the incident**?
- A flow from which workload connected to which IP:port, before/after NAT?
- Which hostname did the client propose in TLS SNI, if any and if observable?
- Which certificate did the server present, which identities does that certificate contain, and could it be verified?
- What do these traces prove, **what do they fail to prove**, and which additional sources are needed?

This topic belongs to the **Network Forensics** chapter of the **SECURITY_NETWORK_SECURITY** module, connecting DNS protection, TLS/PKI, firewalls, VPNs, network segmentation, IDS/IPS, network telemetry, packet capture, cloud, and incident response.

> **Key Principle:** **A hostname, an IP, or a certificate does not by itself identify an attacker.** Draw conclusions only to the extent the evidence supports, clearly recording timestamps, vantage points, data sources, and alternative explanations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Diagram the many-to-many, time-varying relationships among **hostnames, DNS records, IPs, TLS SNI, and certificates**.
2. Distinguish **queried hostname**, **DNS answer**, **hostname in URL/HTTP Host**, **TLS SNI**, and **Subject Alternative Name (SAN)**.
3. Collect evidence from **resolver logs, authoritative DNS, passive DNS, endpoint DNS caches, network flows, proxies, TLS logs, certificate inventories, and Certificate Transparency (CT)** within authorized scope.
4. Explain why **PTR/reverse DNS, ASN, WHOIS/RDAP, shared IP, shared certificate, or shared CA issuer** do not automatically prove ownership or actor attribution.
5. Correctly read certificate **subject/SAN, issuer, serial, validity, key usage/EKU, public key/SPKI, SHA-256 fingerprint, and chain**.
6. Understand observability differences between **TLS 1.2 vs. TLS 1.3, ECH, QUIC/HTTP/3, session resumption, proxies, and mTLS**.
7. Construct a **timeline and correlation graph** linking DNS → flow → TLS → application → workload/identity with confidence levels and chain of custody.
8. Use **read-only commands and lab examples** to inspect DNS, certificates, and PCAPs without expanding monitoring beyond authorization.
9. Evaluate IOCs and threat intelligence using **time windows, shared infrastructure, false positives, lifecycle changes, and privacy**.
10. Write verifiable forensic reports listing limitations and recommending controls/next investigative steps.

## 2. First: What Kind of Identity Are We Tracing?

| Trace | Meaning When Observed | Does Not By Itself Prove |
|---|---|---|
| **FQDN/hostname** | Name referenced by an application, user, or resolver | Which server actually received the request or who owns the content |
| **DNS QNAME/QTYPE** | Name and record type queried by a client/resolver | That a connection occurred or that the client used that DNS answer |
| **DNS answer** | Address/alias returned for a specific time and resolver | That the IP remains the same at another time, or that all traffic went to that IP |
| **Destination IP:port** | Network destination at a specific capture point | The actual hostname/virtual host or URL invoked |
| **TLS SNI** | Server name declared by the client during handshake when present/observable | That the hostname was validated by the server or who the real user is |
| **Certificate SAN** | DNS/IP identities the certificate claims to authenticate under proper trust validation | That all listed names are simultaneously served at one IP |
| **Certificate fingerprint** | Digest of a specific DER certificate | That the operator has not changed or that the cert was deployed at another time |
| **SPKI/public key hash** | Fingerprint of a certificate/key pair's public key | That a single organization or actor owns that key in all contexts |
| **HTTP Host / :authority** | Virtual host name at the HTTP layer if observable | That the client sent it honestly or that the backend authorized access |
| **Cloud account/workload ID** | Infrastructure/workload identity from inventory/audit | Whether an action was performed by a legitimate user or an attacker controlling credentials |

**Separate routing identity from security identity:** hostnames and IPs help locate an endpoint; certificates verify a TLS identity when validated properly; identifying users and workloads additionally requires **IdP, IAM, service identity, application logs, and other evidence**.

### 2.1. Not a One-Way Mapping

~~~mermaid
flowchart LR
    A["api.orders.example.test"] --> D["DNS CNAME / A / AAAA over time"]
    B["static.orders.example.test"] --> D
    D --> I1["203.0.113.20"]
    D --> I2["2001:db8:20::20"]
    I1 --> V["Shared CDN / LB / reverse proxy"]
    I2 --> V
    V --> C1["Certificate X: SAN api.orders..."]
    V --> C2["Certificate Y: SAN static.orders..."]
    C1 -.-> HOST["Virtual-host selection: SNI / Host / policy"]
    C2 -.-> HOST
~~~

Illustrative diagram, not a real topology. **One hostname can have multiple A/AAAA records**, one IP can serve many hostnames/certificates, one certificate can carry multiple SANs, and one endpoint can rotate certificates.

### 2.2. Three Distinct Investigative Questions

1. **Network destination:** "Did Flow A send packets to IP B:443 at 12:34 UTC?" — verifiable via logs/PCAP at the proper vantage point.
2. **Application destination:** "Did the client intend to speak to `api.orders.example.test`?" — requires DNS/SNI/proxy/app logs, while still accounting for split DNS/redirects/proxies.
3. **Actor attribution:** "Who controls the backend and why did the traffic occur?" — requires account/infrastructure ownership, endpoint/process evidence, and behavior, never IP/ASN/certificate alone.

Conflating these three questions leads to **blocking shared CDNs by mistake**, misattributing an innocent domain, or missing the true endpoint.

## 3. Time-Based Investigation, Not Current DNS Snapshots

### 3.1. Why Does Time Matter?

A hostname may point to `203.0.113.20` at 09:00 and `203.0.113.21` at 10:00 due to CDN failover, autoscaling, DNS changes, or TTL expiration. When an incident happened at 09:15, a DNS lookup run at 15:00 **is not proof confirming the DNS response at 09:15**.

What matters is not just which records exist now, but:

- **Timestamps** of the query, response, connection, handshake, logs, and certificate observations.
- Resolver/view used: corporate resolver, cloud private zone, public recursive, or local cache.
- Actual DNS answer, TTL, and CNAME/HTTPS/SVCB chain when relevant.
- IPv4/IPv6 address family, DNS caching/Happy Eyeballs, and network path.
- That DNS records **change over time** and certificates can also rotate.

~~~mermaid
sequenceDiagram
    participant C as Client app
    participant R as Recursive resolver
    participant D as Authoritative DNS
    participant E as CDN / endpoint
    C->>R: T0: A/AAAA lookup host H
    R->>D: Lookup on cache miss
    D-->>R: A/AAAA/CNAME, TTL
    R-->>C: T1: DNS answer valid per cache
    C->>E: T2: TCP/QUIC connect to selected IP
    C->>E: T3: TLS handshake (SNI if present)
    E-->>C: Certificate/handshake; TLS validation
    C->>E: T4: HTTP/API request over protected channel
    Note over C,E: These milestones do not all appear automatically in one PCAP
~~~

### 3.2. DNS History Cannot Be Fully Inferred from One Query

- **Recursive resolver cache:** responses may be served from cache without generating an upstream authoritative query at call time.
- **Client-side cache:** applications/OS/browsers cache results; resolver logs may not record a fresh request.
- **Negative caching:** NXDOMAIN/NODATA responses also have cache lifetimes per DNS semantics; do not assume clients always re-query.
- **Split-horizon/private DNS:** the same name can return different addresses across networks, accounts, or resolvers.
- **Geo/latency-aware CDN:** resolvers in two regions can receive different answers.
- **Round-robin/weighted records:** clients may pick one of several returned IPs.
- **DoH/DoT/DoQ or hard-coded IPs:** traditional UDP/53 logs may not see the query.
- **Hosts files/service discovery:** some applications obtain IPs without network DNS queries.

**When historical DNS logs are missing**, state clearly that **no evidence exists for the DNS answer at that time** rather than treating a current query as historical truth.

## 4. Choosing Evidence Sources and Vantage Points

| Source | Can Answer | Blind Spots |
|---|---|---|
| **Endpoint resolver cache/logs** | Which process/host queried which hostname, responses/TTLs when supported | Cache reflects only recent state and can be cleared/overwritten |
| **Recursive DNS logs** | QNAME/QTYPE, client/resolver identity, response codes/answers per config | Misses external browser DoH outside resolver and client cache hits |
| **Authoritative DNS logs/history** | Names and records served over time | Does not itself show which client used the answer or connected |
| **Passive DNS** | Historical domain→IP observations at participating sensors | Gaps in regions/private DNS, collection bias, and coarse timestamps |
| **PCAP/flow logs** | Source/destination IP, port, protocol, bytes, timestamps | Does not itself reveal hostname or identity; NAT/overlay may alter view |
| **TLS proxy/ingress logs** | SNI, certificate/client auth, connection status where platform supports | May see only the proxy rather than the real origin |
| **Application HTTP logs** | Host/:authority, URL/path, caller, request ID when logged | Header values may be client-supplied; TLS payloads require endpoint logs |
| **Certificate Transparency** | That a publicly trusted certificate was logged in CT | Does not prove the cert was ever deployed, destination IP, or traffic occurred |
| **RDAP/registry/ASN/cloud inventory** | Allocation, routing organization, cloud resource ownership per source | Does not firmly bind an IP to an actor or tenant |
| **IdP/IAM/EDR/CNI** | User/workload/process/role and network context | Does not explain an entire flow if telemetry is missing |

### 4.1. Pre-NAT vs. Post-NAT View

~~~mermaid
flowchart LR
    POD["Pod orders-api: 10.2.1.7"] --> NAT["Node SNAT / cloud NAT"]
    NAT -->|"Public 203.0.113.50"| EDGE["Remote IP 198.51.100.20:443"]
    EN["CNI flow: source Pod identity"] -.-> POD
    NL["NAT translation log"] -.-> NAT
    FL["Cloud flow: public source"] -.-> EDGE
    APP["App/proxy: hostname + request ID"] -.-> POD
~~~

Addresses are documentation-range examples. If only cloud flow logs behind SNAT are available, one public IP can represent **many Pods or servers**. Identifying the true source requires **translation logs, port/time windows, CNI/workload identity, or application traces**—never attribute an entire NAT IP to a single Pod.

### 4.2. Vantage Points Before and After a Proxy

A browser may send TLS to a **corporate proxy**, and the proxy establishes a separate connection to the origin. Client-side PCAP shows the proxy's IP, not the origin's destination IP. If the proxy terminates TLS, **the two connections can use different certificates** and HTTP Host headers may be rewritten by the gateway.

Therefore, trace diagrams must separate hops:

~~~text
Client
  -> [TLS hop 1] ZTNA/HTTP proxy/gateway
  -> [TLS hop 2 or upstream connection] load balancer/CDN/origin
  -> application

Hostname/IP/certificate at each hop can differ.
Always record which hop produced the observation.
~~~

Never blend the proxy's certificate into a conclusion stating "the origin used this certificate" without upstream verification.

## 5. Tracing Hostnames Through DNS

### 5.1. Common Record Types

| Record | Role | Interpretation Caveats |
|---|---|---|
| **A** | IPv4 address for a name | Multiple A records, TTL/caching, CDN rotation |
| **AAAA** | IPv6 address | Checking only A records misses IPv6 flows |
| **CNAME** | Canonical name alias in DNS | Does not by itself identify destination owner; follow the chain |
| **PTR** | Reverse mapping IP→name | Reverse zone owner may set any name; PTR does not confirm forward DNS |
| **NS/SOA** | Delegation, authoritative zone metadata | DNS provider is not necessarily the application content owner |
| **MX** | Mail routing | Not the primary HTTPS endpoint of a domain |
| **TXT** | Metadata/SPF/verification and other data | TXT may hold arbitrary strings; does not automatically prove exfiltration |
| **CAA** | Hints/rules on which CAs may issue certs for a DNS name | Does not prove a specific cert was issued or is in use by a server |
| **HTTPS/SVCB** | Service binding, may advertise endpoints/supported parameters | Client support and actual resolution path must be verified |
| **DS/DNSKEY/RRSIG** | DNSSEC signing/validation where deployed | DNSSEC authenticates the DNS response chain, not the benign intent of the server |

Do not equate a CNAME target with the hostname typed by the user or the final HTTP virtual host. When tracing a chain, record **each record and observation timestamp**.

### 5.2. CNAME Chains Can Lead to Shared Infrastructure

~~~text
api.billing.example.test
  CNAME billing.edge.example.test
  CNAME region-a.cdn.example.test
  A     203.0.113.20
  AAAA  2001:db8:20::20

Hypothetical lab example.
A CDN name in the chain does not prove the CDN operates the application.
~~~

One endpoint IP can serve hundreds of tenants. **Sharing the same CDN, ASN, or certificate issuer** is typically an indicator of shared infrastructure, not proof that the associated names belong to the same actor.

### 5.3. Forward Lookup and Reverse Lookup Are Separate Operations

- **Forward DNS:** hostname → A/AAAA/CNAME.
- **Reverse DNS (PTR):** IP → a name configured by whoever manages the reverse zone.

A PTR returning `node-123.cloud.example.test` **does not prove** the flow was sent to that hostname, nor does it prove the original hostname resolved to that IP. **Forward-confirmed reverse DNS** checks partial consistency in specific contexts, but does not turn PTR into proof of ownership or application identity.

### 5.4. Passive DNS and Historical Limits

Passive DNS services aggregate records observed over time. They can help answer:

- When a name was **seen by a given sensor** pointing to an IP.
- Whether a domain previously pointed to other addresses, countries/ASNs, or CDNs.
- Which other hostnames shared an IP during a **time window**.
- Which DNS responses are **candidates** to examine for an incident timeframe.

However, **first seen / last seen in a passive DNS source is not necessarily when a record was created or deleted**. It only reflects when that sensor observed it. Private zones, internal resolvers, caching, geographic differences, and collection gaps create blind spots.

### 5.5. Query Only Approved Domains

For hands-on practice, use zones you manage or names under **`example.test`** with a lab resolver. Never scan real domains in bulk, submit sensitive hostnames to public services, or harvest others' DNS data just to practice techniques.

~~~bash
# Reference dig syntax — run only against an existing localhost lab resolver.
# Output below will be empty if the lab has not configured the .test zone.
dig @127.0.0.1 api.billing.example.test A +noall +answer
dig @127.0.0.1 api.billing.example.test AAAA +noall +answer
dig @127.0.0.1 api.billing.example.test CNAME +noall +answer
dig @127.0.0.1 api.billing.example.test HTTPS +noall +answer
~~~

This command shows the lab resolver's answers **at runtime**, not historical DNS from an incident. Negative results must also account for negative caching, DNS policies, and authority.

## 6. Tracing IPs: Network Destinations, Shared Infrastructure, and Churn

### 6.1. An IP Is a Network Attribute, Not an Operator Identity

An IP address can:

- Serve **multiple virtual hosts** via SNI/HTTP Host.
- Be a CDN/DNS anycast IP announced simultaneously from many network locations.
- Be an egress NAT gateway representing many hosts/Pods/tenants.
- Be reallocated by a cloud provider to another account later.
- Be an overlapping private address across two independent VPCs/VNets.
- Shift roles from a load balancer to another service after release.

Never treat an IP as a permanent "C2 address" from an old report without checking time windows, ASN/cloud account records, and corroborating evidence.

### 6.2. RDAP, ASN, WHOIS, and Route Announcements

Registry/RDAP/ASN data helps identify the **allocating entity and potentially the ISP/cloud provider**, but rarely identifies the **specific tenant or application**.

| Data | Reveals | Cannot Reliably Reveal |
|---|---|---|
| RDAP/IP allocation | Address block and registry/organization | Which actor issued the request |
| ASN/BGP path | Routing path or network announcing prefix | Who owns the data/application behind a proxy |
| GeoIP | Estimated location per dataset | Exact physical location or user identity |
| Passive DNS same-IP | Domains observed on the same IP | Whether they share control or belong to the same campaign |
| Cloud resource inventory | Owner of IP/ENI/LB in accounts you manage | External client or actor behind a compromised role |

**IP ownership, application control, and actor attribution are three distinct evidentiary levels.** Attribution requires coordinating with asset owners, providers, IAM/audit logs, application records, and appropriate legal/IR procedures.

### 6.3. IP Families and NAT64

Flows to check include:

- IPv4 A responses and TCP/UDP IPv4 flows.
- IPv6 AAAA responses and TCP/UDP IPv6 flows.
- Dual-stack Happy Eyeballs may attempt/choose a different address family than expected.
- DNS64/NAT64 can synthesize AAAA records and translate traffic, making client-side IPs differ from server-side IPs.
- Per-direction load balancers/NATs can create discrepancies between client, proxy, and backend IPs.

Therefore, using **A-only + IPv4-only PCAP** to conclude "no connection occurred" lacks evidence for dual-stack applications.

### 6.4. Time Windows and Reuse

When an IP is reassigned, an IP-based IOC can become **stale**. Organizations should:

1. Tag IOCs with **first known seen, last known seen, confidence, and source**.
2. Record hostname, certificate/flow/application context at that time.
3. Enforce review/expiration dates and evaluate risks of blocking shared resources.
4. Combine multiple signals (principal, process, URL, resource ID, SNI, flow pattern) before blocking.

Never apply permanent IP blocks solely because an external blacklist flagged an IP in the past.

## 7. What Does a Certificate Help Verify?

In TLS, a certificate typically binds a **public key** to **identities listed in the certificate** and is issued/signed by a CA or PKI under a trust model. For standard HTTPS, the client must verify the **certificate chain**, **hostname match**, **validity period**, **intended usage**, and applicable trust/revocation rules per policy.

A certificate presented on a connection **does not prove who operates the endpoint**, nor does it guarantee the destination is free of malware. Attackers can register their own domains, obtain valid TLS certificates, and host phishing/C2 over HTTPS.

### 7.1. Important X.509 Fields to Analyze

| Field / Attribute | Investigative Purpose | Common Mistake |
|---|---|---|
| **Subject** | Subject attributes recorded in the certificate | Using CN as primary matching source instead of SAN |
| **SAN dNSName / iPAddress** | DNS/IP identities the certificate claims for verification | Treating every SAN as actively served/connected at the server |
| **Issuer** | Signing entity name in the chain | Assuming two certs from the same CA belong to one actor |
| **Serial number** | Serial assigned by the issuer | Treating serials as globally unique without checking issuer |
| **Not Before / Not After** | Declared certificate validity period | Inferring from validity dates that the cert was deployed at incident time |
| **Basic Constraints** | CA vs. end-entity certificate | Trusting a root/intermediate as a leaf server cert |
| **Key Usage / EKU** | Key capabilities and `serverAuth`/`clientAuth` as needed | Checking hostname match while ignoring usage/trust policy |
| **Subject Public Key Info (SPKI)** | Public key/algorithm and key fingerprint | Assuming identical public keys guarantee identical operators |
| **Authority/Subject Key ID** | Hints linking chains/keys | Using as sole proof of provenance |
| **AIA / CRL Distribution Points** | Metadata aiding issuer/revocation lookup | Assuming revocation status solely from URL presence |
| **SCT/CT-related evidence** | Issuance/logging observation in the CT ecosystem | Inferring the cert was actively used at an observed IP |
| **SHA-256 fingerprint** | Identifies bytes of a specific DER certificate | Assuming fingerprints remain unchanged after certificate renewal |

**Validation status cannot be inferred from a single field.** You must assess the trust chain up to an acceptable trust anchor, verification time, hostname, usage, critical extensions, and application/client requirements.

### 7.2. SAN Is Central to Hostname Verification

A lab certificate might look like:

~~~text
Subject: CN=api.billing.example.test
X509v3 Subject Alternative Name:
  DNS:api.billing.example.test
  DNS:api.internal.example.test
  IP Address:192.0.2.20
Not Before: 2026-01-01 00:00:00 UTC
Not After : 2027-01-01 00:00:00 UTC
Issuer   : Example Lab CA
~~~

This example is purely structural; **it is not a real certificate** and does not mean the lab CA resides in any trust store.

- **DNS SAN** is used for DNS name matching.
- **IP SAN** is used for IP address verification when a client connects by IP literal and the profile requires it.
- **CN** should not be treated as primary over SAN in modern TLS hostname verification.
- **Wildcard `*.example.test`** does not validate arbitrary subdomain depths or automatically match the apex `example.test`; exact matching rules depend on standards/applications.
- Having a SAN does not mean the server IP you observed **actually served that SAN** during the incident.

### 7.3. Checking Signatures and Chains Is Not "Having a Nice Issuer Name"

A chain typically looks like:

~~~mermaid
flowchart TD
    ROOT["Root CA / trust anchor"]
    INT["Intermediate CA"]
    LEAF["Leaf server certificate: SAN api.billing.example.test"]
    ROOT -->|"Signs intermediate per chain"| INT
    INT -->|"Signs leaf per chain"| LEAF
    CLIENT["TLS client trust policy"] -.->|"Validate chain, identity, time, usage"| LEAF
~~~

In PKI:

1. The **leaf** certificate carries the public key used in endpoint authentication.
2. Intermediates/roots are evaluated by **certification path validation** against trust anchors accepted by the client.
3. An attacker can send a forged certificate chain; clients must never blindly trust whatever chain a server supplies.
4. Self-signed certificates **can be valid in private PKIs/labs** if explicitly trusted by policy, but must not be trusted by default on the Internet.
5. An **unexpired** certificate is not necessarily valid if the hostname mismatches, the chain is untrusted, usage is inappropriate, or revocation policy fails.

**Never disable hostname/certificate verification** to claim "TLS connected successfully": that only proves a channel could be established with checks bypassed, not that the peer identity was verified.

## 8. Fingerprints, SPKI, and Certificate Rotation

### 8.1. Certificate Fingerprint

A SHA-256 fingerprint is the hash of the **DER-encoded certificate**. Changing any byte in the cert (e.g., serial, SAN, validity, signature) changes the fingerprint.

~~~text
Certificate v1 (serial A, validity X): fingerprint F1
Certificate v2 (serial B, validity Y): fingerprint F2

Possible:
  SPKI v1 == SPKI v2 if the same public key is reused.
  F1 != F2 because the certificate was reissued.
~~~

An IOC relying solely on a leaf certificate fingerprint can **lose relevance after renewal**. Conversely, matching fingerprints prove certificate bytes match, **not that an endpoint currently serves that cert**, and the corresponding private key could have been copied.

### 8.2. SPKI Hash and What It Adds

An SPKI hash helps locate different certificates that share the same public key. It is useful for studying rotation/reissuance or checking pinning, but:

- Key reuse may reflect poor operational hygiene rather than malicious activity.
- A public key may be copied/restored from backups or shared across multiple endpoints under the same owner.
- Different certificates may use different keys while still serving the **same application**.
- Always distinguish **certificate fingerprint** from **SPKI fingerprint** in every report.

### 8.3. Serial and Issuer

Certificate serial numbers are interpreted **within an issuer's scope**. Never link two certificates by serial alone while ignoring issuer/public key/chain. Some sources display serials in hex vs. decimal; normalize formatting during correlation.

### 8.4. Certificate Transparency (CT)

CT logs record certificates/precertificates in the public-trust ecosystem according to their rules, helping detect unusual certificate issuance or SAN history.

A CT entry can help show:

- Which **SANs** a certificate carried and its key/issuer/validity.
- The **log timestamp** of the entry, aiding issuance-history investigations.
- Whether a domain had different certificates before/after a change point.

However, **CT does not prove**:

- That a client actually connected to the domain.
- That the certificate was deployed on the investigated IP.
- That a website at the domain existed or served content.
- That the domain/certificate is part of an attack campaign.
- That private enterprise PKI is logged in public CT; most private certificates do not appear in public CT.

**CT is evidence of issuance/logging, not evidence of network flows or deployment state.** Combine it with historical DNS, TLS observations, and infrastructure audits.

## 9. TLS SNI, HTTP Host, and Certificate: Three Layers to Distinguish

An HTTPS request typically involves:

~~~text
DNS query:         api.billing.example.test A/AAAA
DNS answer:        203.0.113.20
Network connect:   203.0.113.20:443
TLS ClientHello:   SNI api.billing.example.test (if sent and observable)
TLS server:        certificate SAN api.billing.example.test
HTTP request:      Host/:authority api.billing.example.test (inside TLS)
Application:       route /payments, user/workload authorization
~~~

This illustrates the ideal flow, not a promise that every field will appear in a single PCAP.

### 9.1. TLS SNI Is Client-Declared Intent, Not Server Verification

**Server Name Indication (SNI)** in ClientHello helps the server choose a virtual host/certificate. Seeing SNI `api.billing.example.test` in a ClientHello lets you conclude **the client declared that name in the observed handshake**. However:

- Clients may send an inaccurate SNI or omit SNI altogether.
- Servers may return a default certificate, reject the handshake, or route differently.
- A proxy may send a **different SNI** on the upstream hop.
- ECH may conceal the target name inside ClientHello; the visible name is the **outer SNI**, not necessarily the inner target.
- QUIC/TLS has transport and handshake-decryption differences.

**SNI alone is not proof that a certificate was verified.**

### 9.2. HTTP Host or HTTP/2/3 :authority

The HTTP authority sits **inside TLS-protected application data**, so a passive network observer **cannot read it directly in properly implemented HTTPS** without being a TLS endpoint or holding decryption authorization.

With trustworthy reverse proxy, gateway, or application logs, HTTP authority may be visible, provided you:

- Know whether the header came from the **client**, proxy, or trusted server.
- Know whether the gateway **overwrites/normalizes** untrusted forwarded headers.
- Correlate request IDs, upstream routes, and actual backends.
- Never treat raw `X-Forwarded-Host` or `X-User` from the Internet as authenticated identity.

### 9.3. Certificate SAN and SNI May Mismatch

An SNI H paired with a certificate SAN lacking H typically causes a **hostname validation failure** on a properly verifying client. It may also reflect probing, a client bug, proxy configuration, a load balancer's default cert, or virtual-hosting interaction.

**Do not conclude MITM or phishing solely from a mismatch** without checking chain validation logs, TLS termination points, and server configuration.

## 10. Observability Differences Across TLS 1.2, TLS 1.3, and QUIC

This is critical in network forensics: not all packet captures contain the same certificate visibility.

| Field / Signal | TLS 1.2 Full Handshake (Typical) | TLS 1.3 Full Handshake | QUIC with TLS 1.3 |
|---|---|---|---|
| IP/UDP/TCP and timing | Visible at network layer per vantage point | Visible per vantage point | UDP/QUIC outer metadata visible |
| SNI in ClientHello without ECH | Usually visible in passive capture | Usually visible in ClientHello unless ECH | QUIC Initial may be parsed where config/format permits; ECH hides inner name |
| Server certificate from passive PCAP | **Usually visible** in full TLS 1.2 handshake unless special mechanisms apply | **Encrypted** in handshake; unreadable from ordinary passive PCAP | TLS certificate is protected; unreadable from ordinary packet capture |
| Application HTTP Host/path/body | Encrypted after TLS establishment | Encrypted | Encrypted |
| Session resumption / 0-RTT | May omit full certificate message | May omit full certificate message; 0-RTT conditional | May use resumption/0-RTT; requires proper decoding |
| Observation at TLS endpoint | Cert/session details visible per permissions | Cert/session details visible per permissions | Cert/session details visible if endpoint logs support |

### 10.1. TLS 1.2: Certificate Often Visible on the Wire

In a **full TLS 1.2 handshake**, the server Certificate message is normally sent before handshake encryption begins, so it can be parsed from PCAP if:

- The capture has the **exact connection and start of handshake**, with no dropped packets.
- Sufficient packet bytes are captured without snaplen truncation.
- Proxy/tunnel encapsulation does not obscure the inner TLS flow.
- It is not a resumed handshake omitting the full certificate.

**Absence of a certificate in a TLS 1.2 PCAP** may result from capture window boundaries, session resumption, wrong decoding, NAT/packet loss, or non-TLS traffic. Never jump to "the server has no certificate".

### 10.2. TLS 1.3: Certificate Message Is Encrypted

In TLS 1.3, most server handshake messages **after ServerHello**, including **Certificate**, are encrypted with handshake traffic keys. An observer with only an ordinary passive PCAP **cannot directly read/decrypt the server certificate**.

To determine which certificate a TLS 1.3 endpoint actually presented, use:

- Approved **TLS endpoint/reverse proxy logs**.
- Host/load balancer **certificate inventory/deployment records**.
- **Active TLS verification** against an authorized lab endpoint/asset, recording timestamp and SNI.
- PCAP paired with session secrets only when forensic authority permits and key-handling controls are enforced; never request arbitrary secret dumps.

**Do not run `tshark -r file.pcapng` expecting to extract TLS 1.3 server certificates without key material.**

### 10.3. QUIC and HTTP/3

QUIC runs over UDP, commonly on port 443, though **port alone does not prove QUIC**. QUIC Initial packets use standardized key-protection derivation from public packet fields and can be decoded by compatible dissectors, revealing parts of TLS ClientHello when ECH is absent and capture is intact. HTTP/3 application payloads and TLS certificates **do not appear in plaintext** in ordinary passive PCAPs.

Do not use a `tcp port 443` capture filter and declare there is no HTTPS; HTTP/3 can run over **UDP/443**, and applications can use non-standard ports.

### 10.4. ECH and Outer/Inner SNI

**Encrypted ClientHello (ECH)**, when supported and successfully negotiated by client and server, hides sensitive parts of ClientHello—including the **inner server name**; the outer ClientHello may carry a different public cover name.

Therefore:

- Observers must not treat outer SNI as the final application hostname.
- Lack of ECH on one connection does not mean hostnames are logged at every sensor.
- DNS HTTPS/SVCB records may carry ECH config in supporting deployments, but a record **does not prove a session used ECH**.
- Determining origin/authority may require authorized endpoint, proxy, or app logs.

### 10.5. mTLS and Proxy TLS Termination

When client and server use mTLS, both may use certificates to authenticate peers. In TLS 1.3, client/server certificate messages may also be unreadable from passive PCAPs. A request traversing a service mesh sidecar, ingress gateway, or ZTNA connector has **multiple TLS endpoints**:

~~~mermaid
flowchart LR
    B["Browser"] -->|"TLS A: Gateway cert"| G["Ingress / ZTNA Gateway"]
    G -->|"mTLS B: workloads cert"| P["Service mesh proxy"]
    P -->|"Local / application connection"| APP["Application"]
    C1["Certificate A"] -.-> G
    C2["Certificate B"] -.-> P
~~~

**The browser verifying the gateway certificate does not prove the gateway→service hop is protected by mTLS.** Likewise, do not assume the mTLS proxy certificate is the certificate the browser saw.

## 11. Certificate Conclusions: Distinguishing Evidentiary Levels

| Evidence Available | Valid Conclusion | Must Not Be Escalated To |
|---|---|---|
| CT entry for SAN H | A certificate/precertificate bearing H was logged in CT | H was deployed on or exchanged traffic with IP X |
| Certificate file in inventory | The asset holds that certificate artifact | The live endpoint served that cert at incident time |
| TLS 1.2 PCAP full handshake with cert F | The observed server hop sent bytes of certificate F | The client validated it successfully |
| Lab active TLS check with SNI H returns cert F | The endpoint presented F at the time of testing | The historical incident used the same F |
| Client log confirms chain + H verified | The client verified per trust policy at log time | The application is secure and uncompromised |
| Same certificate appears on multiple hosts | Shared cert/key or shared hosting possible | All hosts are controlled by the same attacker |
| Expired certificate in inventory | Expired artifact | Every connecting client received that cert and failed |
| Certificate fingerprint changed | Certificate artifact changed | Server ownership definitely changed |

In forensic reports, use precise verbs: **"observed", "verified at time T", "correlates with", "consistent with hypothesis"**. Never write "proves actor X" when evidence consists only of a shared CDN and a certificate from a common issuer.

## 12. Evidence Collection: Prioritize Existing Data, Control Active Actions

**Digital forensics** requires original data, trustworthy sources, and explainable processing. Prefer **existing read-only logs/PCAPs** before generating new network queries; every active DNS/TLS check reflects only **current query time** and generates new logs/traffic.

### 12.1. Authorized Collection Workflow

1. Create an incident/ticket ID, defining the question and authorized scope of assets/accounts.
2. Record timestamps, timezones, clock offsets, collector identity, and collection authority.
3. Identify short-TTL logs needing early export: recursive DNS, VPC flow, proxy, edge, CNI, TLS gateways.
4. Preserve raw evidence in an access-controlled vault with hashes, retention, and access audits.
5. Analyze on **copies**; never alter raw PCAPs, certificates, or original logs.
6. Link evidence by source, asset ID, timestamp, client connection/request ID, and IP/port translations.
7. Separate new active observations from historical logs recorded at incident time.
8. Document gaps and alternative explanations; avoid patching gaps with current DNS/CT lookups.

### 12.2. Fields an Evidence Record Should Contain

~~~yaml
# Illustrative data, not a mandatory SIEM schema.
incidentId: NET-FOR-EXAMPLE-004
evidenceId: E07
sourceType: recursive-dns-log
sourceSystem: internal-resolver-lab-a
collector: authorized-analyst
eventTimeUtc: "2026-11-28T09:12:03.240Z"
ingestedTimeUtc: "2026-11-28T09:12:05.001Z"
collectedTimeUtc: "2026-11-28T09:20:00Z"
vantagePoint: "client-side DNS resolver"
rawArtifact: "stored-in-restricted-evidence-vault"
integrity: "SHA-256 digest recorded separately from actual file bytes"
clockOffset: "documented"
fieldsPresent:
  - query-name
  - query-type
  - response-addresses
  - client-identity
limitations:
  - "Only queries handled by this resolver are visible"
  - "Client/browser caches and external DoH are not necessarily visible"
dataSensitivity: internal-confidential
~~~

In real evidence records, the hash field needs the **actual SHA-256 value**, not prose like "recorded separately" instead of a digest. Never store raw access tokens, session cookies, or private keys in metadata.

## 13. Read-Only DNS Commands for Lab Environments

Examples use the **`example.test` zone, documentation IPs, and a localhost resolver**. Use only on authorized assets/labs. They **were not executed during the writing of this lesson**. Active DNS queries still generate network traffic, so never use them to probe unauthorized domains.

### 13.1. Linux: Querying a Designated Resolver

~~~bash
# Read-only query against a lab DNS resolver if configured on localhost:53.
# Do not assert results represent historical incident records.
dig @127.0.0.1 api.billing.example.test A +noall +answer
dig @127.0.0.1 api.billing.example.test AAAA +noall +answer
dig @127.0.0.1 api.billing.example.test CNAME +noall +answer
dig @127.0.0.1 api.billing.example.test HTTPS +noall +answer

# PTR for a lab/documentation IPv4 address:
dig @127.0.0.1 -x 192.0.2.20 +noall +answer
~~~

To view status/TTL/answer context:

~~~bash
# Avoid +short if you need response codes/flags during investigation.
dig @127.0.0.1 api.billing.example.test A +noall +comments +answer

# Query TXT records in a lab when authorized.
dig @127.0.0.1 api.billing.example.test TXT +noall +answer
~~~

**DNS responses from `127.0.0.1` are meaningful only if a lab DNS service is actually listening there.** Empty answers or an inactive resolver are normal in standalone examples, not evidence of a broken production DNS server.

### 13.2. Windows PowerShell: Resolvers and Cache

~~~powershell
# Some cmdlets require appropriate OS/versions; read-only.
Get-DnsClientServerAddress
Get-DnsClientCache

# Query the localhost lab DNS server, if present.
Resolve-DnsName -Name "api.billing.example.test" -Type A -Server 127.0.0.1
Resolve-DnsName -Name "api.billing.example.test" -Type AAAA -Server 127.0.0.1
Resolve-DnsName -Name "api.billing.example.test" -Type CNAME -Server 127.0.0.1
~~~

**Limitation:** browsers/apps may maintain separate DNS caches or use DoH; `Get-DnsClientCache` may not show all mappings used. Avoid flushing caches (`ipconfig /flushdns`) before collecting evidence if doing so would destroy needed state.

### 13.3. Inspecting Network Paths on a Host

~~~bash
# Do not alter routes/NICs; read-only state inspection on Linux.
ip -br address
ip -4 route show
ip -6 route show
ip -s link show
ss -tan
~~~

~~~powershell
# Do not alter firewall/VPN routes.
Get-NetIPConfiguration
Get-NetRoute | Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric
Get-NetTCPConnection | Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
Get-Date -Format o
~~~

A socket showing only `RemoteAddress` and port **does not prove a hostname**. To bind to the right process/user, use authorized endpoint/EDR/process telemetry and log correlation; PIDs can be reused, so timestamps and process instance identities are needed.

## 14. Read-Only Commands for Inspecting Lab Certificates

### 14.1. Analyzing an Approved X.509 File

Assume an authorized **`./approved-lab-server.pem`** provided by the lab team; never place certificate private keys or credentials into exercises.

~~~bash
# Leaf certificate identity fields and certificate hash.
openssl x509 \
  -in ./approved-lab-server.pem \
  -noout \
  -subject -issuer -serial -dates -fingerprint -sha256

# Display Subject Alternative Names specifically.
openssl x509 \
  -in ./approved-lab-server.pem \
  -noout -ext subjectAltName

# Detailed extension/chain-related fields:
openssl x509 \
  -in ./approved-lab-server.pem \
  -noout -text
~~~

**`-text` prints full public certificate contents and identifiers**, so check sensitivity before pasting output into tickets. Public certificates are not private keys, yet SANs/organization metadata can expose internal topology or environments.

### 14.2. Computing SPKI SHA-256 vs. Certificate Fingerprint

~~~bash
# Extract certificate public key/SPKI and hash DER SPKI.
# Does not print or read any private key.
openssl x509 -in ./approved-lab-server.pem -pubkey -noout |
  openssl pkey -pubin -outform DER |
  openssl dgst -sha256
~~~

**`openssl x509 -fingerprint -sha256` hashes the certificate**, whereas the pipeline above hashes the **public key/SPKI**. Never use an ambiguous `fingerprint` field without stating which object was hashed.

### 14.3. Verifying TLS Against a Live Lab Endpoint

~~~bash
# Use only against a lab TLS server on localhost:8443 that you manage.
# CA file holds an approved lab CA certificate; contains no private keys.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.billing.example.test \
  -verify_hostname api.billing.example.test \
  -verify_return_error \
  -CAfile ./approved-lab-root-ca.pem \
  -showcerts < /dev/null
~~~

**Notes:**

- Inspect **verify return code/handshake result**, chain, certificate validity, hostname, trust policy, and active endpoint; a command exit code does not reflect every application policy.
- `-servername` sets SNI; `-verify_hostname` enforces hostname verification; these are **two separate functions**.
- `-CAfile` uses an acceptable lab CA; never swap in arbitrary certificates just to force a "PASS".
- Checking **at current time** does not prove the same certificate was served during a past incident.
- If the system requires client certificates/mTLS, the lab must supply an approved identity; never disable authentication to test.
- `-showcerts` printing the chain sent by the endpoint **does not prove the whole chain is trusted**; check the validation outcome.

### 14.4. Windows: Hashing and Storing Evidence Safely

~~~powershell
# Preserve authorized PEM file and hash for integrity verification.
Get-FileHash -LiteralPath ".\approved-lab-server.pem" -Algorithm SHA256

# Record workstation evidence collection timestamp.
Get-Date -Format o
~~~

**The SHA-256 of a PEM file** (including text/base64/newlines) can **differ from the SHA-256 fingerprint of the DER certificate** if PEM formatting changes. In reports, specify the exact **hashed target**: raw evidence file, DER cert, or DER SPKI.

## 15. Analyzing DNS/TLS from Existing PCAPs

Work only with **lawfully collected PCAP/PCAPNG files** stored in an authorized vault. Never start unauthorized broad network captures or decrypt traffic without authorization.

### 15.1. Reading Flow Summaries with tcpdump

~~~bash
# Existing lab PCAP; read-only file inspection, no live traffic capture.
tcpdump -nn -r ./approved-lab-traffic.pcap \
  'host 192.0.2.10 and host 203.0.113.20 and (tcp port 443 or udp port 443)'
~~~

Do not use narrow display/capture filters as negative proof against packets already excluded **during initial capture**. An empty PCAP can result from the wrong interface, wrong filter, NAT, fragmentation, IPv6, or packet loss.

### 15.2. Inspecting DNS Fields in a Lab PCAP with TShark

~~~bash
# -Y is a display filter on an existing file; does not alter original bytes.
# QNAME can appear in both queries and responses; inspect dns.flags.response.
tshark -r ./approved-lab-traffic.pcap \
  -Y 'dns' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src -e ip.dst \
  -e dns.flags.response \
  -e dns.qry.name \
  -e dns.a -e dns.aaaa -e dns.cname
~~~

**Limitations:** fields may be blank for IPv6 traffic, undecodable protocols, truncated frames, or DNS carried inside DoH/DoT/DoQ. Add `ipv6.src`/`ipv6.dst` for IPv6. Do not rely on a single TShark output line to summarize an entire historical DNS timeline if capture coverage is partial.

### 15.3. Inspecting TLS ClientHello/SNI in a Lab PCAP

~~~bash
# Displays only ClientHello packets recognized by the dissector.
# Under ECH, this field may be the outer name or omit the inner name.
tshark -r ./approved-lab-traffic.pcap \
  -Y 'tls.handshake.type == 1' \
  -T fields \
  -e frame.time_epoch \
  -e ip.dst -e ipv6.dst \
  -e tcp.dstport \
  -e tls.handshake.extensions_server_name
~~~

These field names are common examples; **field names and decoding capability depend on Wireshark/TShark version, capture contents, and protocol**. Empty output does not mean the client did not use TLS or "sent no SNI"; the PCAP may lack ClientHello, ECH may hide the name, traffic may use QUIC, or the dissector may not recognize it.

### 15.4. Do Not Assume Old Handshake Extraction Works for TLS 1.3 Certificates

Before attempting to read a certificate from PCAP, verify:

1. Is the flow **TLS 1.2 or 1.3**, TCP or QUIC, and are proxies/tunnels involved?
2. Was a **full handshake** captured or only an existing connection?
3. TLS 1.3 certificates are encrypted—observers without keys/endpoint logs cannot read plaintext certs.
4. If TLS 1.2, is the complete Certificate handshake message present without snaplen truncation or drops?
5. Across multiple proxy hops, **which hop** does an observed certificate belong to?

**Never treat automated tool output saying "unknown cert" as proof the server lacked a certificate.**

### 15.5. How Can Flows and DNS Be Matched Using 5-Tuples?

A network flow is commonly described by:

~~~text
Transport protocol:
  TCP or UDP
Source IP / port:
  192.0.2.10:51324
Destination IP / port:
  203.0.113.20:443
Start/end times:
  timestamps with timezone
Network vantage:
  before-NAT client NIC / after-NAT gateway / cloud flow logger
~~~

DNS logs lack the flow's TCP source port; linking them requires **client identity/process logs, timing, and address selection**. On a shared DNS resolver where thousands of clients query the same domain, **matching QNAME and IP within a few seconds is not enough to prove the same user**.

## 16. Building a Correlation Timeline: From Fragments to Argument

### 16.1. Simulated Case Study

All data below is **fictional**, using documentation IPs and names:

| UTC | Source | Observation |
|---|---|---|
| 09:12:03.240 | Corporate DNS resolver | Client asset A queried `api.billing.example.test A` |
| 09:12:03.251 | Resolver response | CNAME to `region-a.cdn.example.test`; A `203.0.113.20`, observed TTL 60s |
| 09:12:04.010 | Endpoint process telemetry | Process `orders-api` on asset A opened a TCP connection |
| 09:12:04.025 | Egress firewall | Pre-NAT source asset A, destination `203.0.113.20:443`, allow |
| 09:12:04.032 | Client-side PCAP | TLS ClientHello with SNI `api.billing.example.test` (no ECH in lab) |
| 09:12:04.090 | TLS client/gateway log | Handshake validation succeeded; SHA-256 certificate fingerprint logged |
| 09:12:04.150 | Application trace | Request ID `req-lab-901` to billing API, response 200 |
| 11:30:00.000 | New active DNS lookup | Hostname now resolves to a different IP |

**Cautious Analysis:**

1. The resolver returned `203.0.113.20` to client A at 09:12:03, per in-scope logs.
2. Process `orders-api` on asset A opened a connection to `203.0.113.20:443` immediately afterward, matching time and destination.
3. ClientHello declared SNI `api.billing.example.test` on the observed flow, strengthening alignment between the hostname and connection.
4. TLS gateway/client logs recorded validation and certificate fingerprint; **fingerprints cannot be read from passive TLS 1.3 PCAP** without keys.
5. Application trace links request ID to business behavior, providing stronger evidence than IP/hostname alone.
6. The fresh DNS lookup at 11:30 **does not invalidate** the 09:12 answer; it may simply reflect CDN rotation.

### 16.2. What the Case Study Still Does Not Prove

- That the CDN IP owner is the product owner or the actor behind every tenant on that IP.
- That no other requests occurred on the host if telemetry covers only one process/session.
- That the entire payload reached the origin unchanged if a gateway/proxy is authorized to process it.
- That the token/user in the request was business-authorized merely because TLS succeeded.
- That no exfiltration occurred based solely on HTTP 200 and a single flow.

Increasing confidence in **data impact** requires application/DB audits, data classification, endpoint process context, and identity events.

### 16.3. Correlation Graph

~~~mermaid
flowchart TD
    DNS["E1: resolver response at 09:12:03"] -->|"A=203.0.113.20"| IP["IP 203.0.113.20"]
    PROCESS["E2: orders-api process telemetry"] -->|"Opened connection"| FLOW["E3: TCP flow: client A → IP:443"]
    IP --> FLOW
    SNI["E4: observed TLS ClientHello SNI"] -->|"Matches requested hostname"| FLOW
    TLS["E5: endpoint verified certificate SAN"] -->|"Peer identity validated at hop"| FLOW
    FLOW --> REQ["E6: app request ID req-lab-901"]
    REQ --> IMP["Application authorization & data-impact analysis"]
    CT["CT historical certificate entry"] -.->|"Issuance context only"| TLS
~~~

Solid lines illustrate **evidence-backed links** in the lab; the dashed line indicates CT supplies issuance context only. In real investigations, every edge requires provenance, timestamps, matching methodology, and alternative explanations.

## 17. Confidence and Provenance: Avoiding Leaps in Conclusions

Use qualitative levels **Low/Medium/High** for communication (not a standardized scoring scale):

| Conclusion | Evidence | Illustrative Confidence |
|---|---|---|
| "A current DNS record points to IP B" | One active query at resolver R | High **only at R and query time**, says nothing about history |
| "Client A received DNS answer H→B at T" | Resolver log with source client, answer, and timestamp | High if logs/clocks/scope are trustworthy |
| "Client A connected to IP B:443" | Endpoint flow + firewall logs matching pre/post NAT | High if 5-tuple and times align |
| "Flow used hostname H" | DNS H→B near T + SNI H + app request ID | Higher than single signals, still check proxy/ECH |
| "Server presented cert F at T" | TLS endpoint log or TLS 1.2 full handshake with F | Depends on hop, collection, and log trust |
| "Cert F passed CA/hostname validation" | Client verification record and trust policy | High per client policy at T |
| "IP B belongs to actor X" | Only RDAP/ASN or same-IP passive DNS | **Low/insufficient** for actor attribution |
| "Data exfiltration occurred" | Only outbound bytes to B | **Insufficient**; requires app/data/process evidence |

### 17.1. Reasoning Formula

~~~text
Observation
  + timestamp and time uncertainty
  + vantage point
  + evidence integrity/source reliability
  + matching identifiers
  + negative/alternative hypotheses
  = justified inference (not automatically actor attribution)
~~~

This is a reasoning checklist, not a probability equation. **Confidence** increases through **multiple independently corroborated sources**; two dashboards pulling from the same log feed are not two independent sources.

### 17.2. When Evidence Conflicts

For example, DNS resolver logs show H→B, while an application trace says the request went to H2:

- Did the browser/client use its own cache or DoH?
- Did an upstream proxy rewrite Host/SNI or route to H2?
- Did DNS query H belong to the **same process/request**?
- Were both logs normalized for timezone and NAT source?
- Are multiple virtual hosts served on the same IP?
- Were redirects, Alt-Svc, HTTPS/SVCB records, or connection coalescing (where permitted by client/protocol) involved?

**Never cherry-pick the "cleanest" evidence and discard contradicting logs.** Document the conflict, propose testable hypotheses, and lower confidence accordingly.

## 18. Chain of Custody and Investigative Ethics

### 18.1. Protecting Network Forensics Data

DNS, TLS metadata, and PCAPs can be sensitive: queried domains can reveal employee activity, internal addresses/topology, and tenant IDs; certificates can expose SANs of unpublished systems.

- Enforce **scope/approval** for assets and timeframes; never scan third-party domains/hosts.
- Prefer **scoped flows/metadata and logs** over raw payloads when sufficient to answer questions.
- Never paste access tokens, cookies, TLS private keys, session key logs, or PII into open chats/tickets.
- Store evidence in repositories with encryption, RBAC, access audits, and retention limits.
- Generate SHA-256 digests of **raw artifacts**, recording source hashes and every transfer.
- Analyze on copies; never alter original PCAPs/logs/certs to fit a hypothesis.
- Coordinate with appropriate authorities when legal holds or privacy obligations apply.

### 18.2. Why Redaction Has Limits

Hashing IPs or stripping hostnames in a report may not guarantee anonymization:

- Timestamps and traffic volumes can enable re-identification of users.
- Remaining ASNs/domains/paths/metadata may still reveal identities.
- IP hashes over a small address space are easily brute-forced without proper protection.
- Truncating packet contents can remove forensic evidence/offsets and introduce discrepancies.

Keep **preserved originals** separate from **redacted shared copies**, documenting removed fields and their impact on conclusions.

## 19. Special Cases That Often Lead to Misattribution

### 19.1. Same IP, Different Tenants

A single CDN IP can simultaneously serve:

~~~text
cdn IP 203.0.113.20
  - shop-a.example.test
  - docs-b.example.test
  - api.billing.example.test
~~~

If DNS/CT shows three names sharing an IP, **they do not automatically belong to one organization or actor**. On SNI/Host-routed CDNs, proving a client called a specific tenant requires request/proxy logs or appropriate TLS signals.

**Containment impact:** blocking the entire IP can disrupt many legitimate applications. For a suspicious hostname, apply DNS/proxy/application policy or IP blocks only after assessing scope and shared infrastructure.

### 19.2. Same Certificate, Different Backends

A wildcard certificate can be deployed across many servers/regions, and copied certs can appear on unauthorized systems. Sharing a certificate links a **credential artifact**, not necessarily the same backend or operator across all IPs.

Conversely, a service may deploy **different certificates across edge nodes**, so differing fingerprints do not automatically mean a domain was hijacked.

### 19.3. DNS Rebinding

DNS rebinding is a class of techniques where a DNS name returns **different addresses over time**, causing issues when an application ties access control to a hostname without protecting the resolved IP/target resource. During investigation:

- Check historical DNS responses, TTLs, and connection timestamps.
- Never assume a domain is currently "safe" because today's query returns a public IP.
- Check whether the application **re-validates targets after resolution/redirects** and enforces SSRF defenses.
- Do not treat every IP rotation/CDN behavior as malicious rebinding.

### 19.4. Domain Fronting and SNI/HTTP Authority Mismatch

Certain proxy/CDN configurations and clients allow **SNI, HTTP authority, and backend route** to differ. This can be legitimate or abused:

- Passive network observers typically see only part of ClientHello, not the TLS-protected HTTP authority.
- At TLS termination, logs/routing tables may expose actual authority if recorded.
- Do not apply a rule "SNI ≠ Host means attacker" without accounting for reverse proxies, connection coalescing, and policies.
- Controls blocking domain fronting must account for false positives on CDNs/shared hosting.

### 19.5. CNAME Cloaking

A hostname under an organization's domain may be a CNAME pointing to a third-party service. This **is not inherently malicious**, yet can make network monitoring treat the name as first-party while a vendor backend processes traffic.

Required steps:

1. Trace the CNAME chain over time and verify the owner of each dependency.
2. Assess what data reaches the third-party backend and review legal/privacy obligations.
3. Distinguish legitimate DNS configurations from attacker-controlled DNS changes.
4. Never assume the same domain suffix implies the same trust boundary.

### 19.6. Encryption or Caching Hiding the Hostname

Absence of SNI/DNS in a PCAP does not prove the client used no hostname:

- DNS was cached by the host, browser, or resolver.
- The application used DoH/DoT or an OS proxy.
- The client sent TLS 1.3 with ECH, hiding the inner name.
- The session started before capture; no ClientHello fell inside the window.
- The client connected to a proxy/VPN endpoint instead of the origin.
- Traffic used HTTP/3 over QUIC UDP.

Write "**hostname not observed in source X**" rather than "connection had no hostname" unless endpoint evidence supports it.

## 20. Threat Model: 26 Pitfalls in DNS–IP–Certificate Tracing

| ID | Risk | Consequence | Evidence / Control |
|---|---|---|---|
| F01 | **Using current DNS lookup as history** | Wrong IP attributed at incident time | Timestamped resolver/passive DNS logs |
| F02 | **Treating PTR as requested hostname** | Misattributed application/tenant | Forward/resolver records, SNI/app logs |
| F03 | **Attributing a CDN IP to one actor** | Collateral blocking of shared users | Tenant/SNI/request context and ownership |
| F04 | **Ignoring NAT/SNAT** | Wrong source host attributed | NAT mapping, time+port, CNI/process evidence |
| F05 | **Ignoring IPv6** | Missing flows/hostname answers | A+AAAA, IPv6 logs, dual-stack tests |
| F06 | **Monitoring only UDP/53** | Blind to DNS cache/DoH/DoT | Endpoint/browser/resolver visibility |
| F07 | **Mixing recursive DNS views** | Attributing another resolver's IP to client | Record source resolver/view and time |
| F08 | **Treating CT as deployment evidence** | Wrong historical cert/IP attribution | TLS endpoint observation at incident time |
| F09 | **Shared issuer treated as shared actor** | Large-scale false linkage | SAN, cert/key, infrastructure audit |
| F10 | **Shared SAN treated as same live server** | Misattributed shared artifacts | Per-hop live cert and flow evidence |
| F11 | **Confusing cert vs. SPKI hash** | Broken IOCs and rotation timelines | Artifact type, hash algorithm/input |
| F12 | **Serial without issuer** | Mis-correlated certificates | Issuer + serial + certificate fingerprint |
| F13 | **CN instead of SAN** | Incorrect hostname verification | SAN matching + client validation |
| F14 | **Assuming cert validity equals verification** | Accepting invalid chains/hostnames | Full trust/usage/time/revocation policy |
| F15 | **Trying to read TLS 1.3 certs from passive PCAP** | False conclusions or fabricated evidence | Endpoint logs; understand encrypted handshake |
| F16 | **Ignoring session resumption** | Seeing no cert and assuming no TLS | Client/proxy session context |
| F17 | **Treating outer ECH SNI as real target** | Misattributed inner hostname | Proxy/client/app logs, ECH caveat |
| F18 | **Omitting UDP/443/QUIC** | Incomplete flow coverage | Dual TCP/UDP telemetry and decoding |
| F19 | **Confusing TLS hops at gateway/mesh** | Attributing gateway cert to origin | Hop diagram and endpoint logs |
| F20 | **Incomplete/unidirectional PCAP** | Wrong handshake/network interpretation | Sensor drops, vantage, filters, timeline |
| F21 | **Clock skew and stale PIDs** | Mismatched process↔flow | Clock offsets, process instance IDs |
| F22 | **Trusting forwarded hostname headers** | Spoofing or misattributed user/route | Trusted gateway rewriting and app audit |
| F23 | **Treating hashed data as encrypted** | Exposure of raw PCAP/cert inventories | Encrypted evidence vault and RBAC |
| F24 | **Failing to expire IOCs** | Stale IP blocks, false positives | First/last seen, review/expiry |
| F25 | **Actor attribution from IP/ASN alone** | Wrong attribution and escalation | Independent IAM/process/provider evidence |
| F26 | **Out-of-scope active scans** | Privacy breach or target state alteration | Written scope, lab-only probes, owner approval |

### 20.1. Prioritizing by Real Risk

An error in **TLS chain/hostname verification** can miss MITM attacks or trust fake endpoints. An error involving a **CDN shared IP** can block numerous legitimate tenants during containment. An error in **post-NAT source IPs** can isolate the wrong host. Prioritize by **impact, likelihood, blast radius, and evidence quality**, not how mysterious a hostname looks.

### 20.2. Never Treat a Single IOC as an Absolute Signature

IOCs for hostnames/IPs/certificate fingerprints need:

~~~text
type:
  hostname / IP / certificate SHA-256 / SPKI SHA-256
value:
  normalized artifact, exact type
observedAt:
  time range, source logs
vantage:
  resolver / gateway / endpoint / passive intelligence
confidence:
  supported / suspected / unverified
expiration:
  reassessment window
alternativeExplanations:
  legitimate CDN/hosting/NAT/proxy/rotation?
action:
  observe / enrich / alert / block after approval
~~~

**IOC enrichment is not an incident response decision.** Blocking requires knowing impacted systems and having a rollback plan.

## 21. Positive/Negative Correlation Test Matrix

The tests below use **PCAPs/logs/certificates in an authorized lab**, without capturing third-party traffic or running active scans on out-of-scope domains.

| ID | Scenario | Expected Outcome | Evidence |
|---|---|---|---|
| P01 | DNS A H→B at T0, flow A→B at T1 | Correlate time/source accurately | DNS answer + 5-tuple |
| N01 | DNS lookup H→C after incident | Do not overwrite historical H→B | Two timestamps + source views |
| P02 | DNS CNAME chain H→Alias→B | Preserve every link and TTL | Resolver response records |
| N02 | PTR(B) returns name other than H | Do not assume H was replaced | PTR/forward/SNI distinction |
| P03 | H has A and AAAA | Inspect both IPv4/IPv6 candidates | Dual-stack DNS logs |
| N03 | Only IPv4 capture on IPv6 flow | Report coverage gap, not absence of traffic | IPv6 control |
| P04 | Endpoint process A opens connection B:443 | Correlate process/time/flow | EDR + firewall logs |
| N04 | NAT public source represents many Pods | Do not attribute flow to a Pod without translation | NAT and CNI logs |
| N05 | Shared CDN IP has 3 hostnames | Do not assert same tenant/actor | Tenant/Host context |
| P05 | TLS 1.2 full handshake with leaf cert F | Identify certificate/hop accurately | PCAP handshake bytes and fingerprint |
| N06 | TLS 1.3 passive capture lacks plaintext cert | Do not assume server lacks certificate | Protocol version and endpoint logs |
| N07 | TLS resumption sends no full cert | Avoid false absence-of-certificate | Session/handshake status |
| P06 | Client SNI H, server SAN H, verification PASS | Record conditional identity validation | Client/proxy verification log |
| N08 | Client SNI H but cert SAN lacks H | Hostname mismatch flagged | TLS validation denial |
| N09 | Valid-dates cert with untrusted chain | Do not call cert valid for client | Chain validation result |
| N10 | Leaf cert fingerprint changes on renewal | Do not assume owner changed | Cert version and SPKI comparison |
| P07 | Cert v1/v2 reuse same key | Same SPKI hash, different cert fingerprint | DER cert/SPKI hashes |
| N11 | Common certificate issuer shared | Do not infer common actor | Multiple independent leafs |
| N12 | CT entry includes H | Conclude only cert logged, not deployed | CT source metadata |
| P08 | TLS client log records fingerprint F at T | Bind cert F to exact TLS hop/time | Endpoint log and flow ID |
| N13 | Proxy and origin certs differ | Do not attribute proxy cert to origin | Per-hop trace |
| N14 | Outer ECH SNI differs from inner | Do not treat outer name as certain target | ECH capability/endpoint log |
| P09 | HTTP request ID links TLS/flow | Clear source and timestamp correlation | Request ID/proxy logs |
| N15 | Client sends forged raw `X-Forwarded-Host` | Do not trust header as authenticated identity | Gateway sanitation and route |
| N16 | DNS over HTTPS outside corp resolver | Do not infer lack of DNS from port 53 | Client/DoH usage evidence |
| N17 | QUIC UDP/443 while capture is TCP/443 only | Detect coverage gap | UDP/QUIC lab packet control |
| P10 | Multi-resolver split DNS H | Show exact view/source for each answer | Resolver ID/namespace |
| N18 | Two sensors skewed by 30 seconds | Do not mis-correlate unrelated flows | Clock offset correction |
| N19 | Same IP reused at different time | Expired IOC flagged for review | Time-bounded asset allocation |
| P11 | Raw evidence hash check PASS | Transferred artifact unchanged byte-for-byte | SHA-256 of source/target |
| N20 | PEM file hash differs from DER cert fingerprint | Do not conflate two hash types | Hash target documentation |
| N21 | Unauthorized raw PCAP sharing attempted | Blocked; provide approved extract only | RBAC and download audit |
| N22 | PCAP misses SNI due to mid-flow capture | Do not conclude "client sent no SNI" | Capture window and session |
| N23 | Data-exfil suspected to an IP | Do not declare exfil from network flow alone | App/DB audit correlation |
| P12 | Workload + DNS + flow + SNI + app logs match | Report confidence with provenance | Multi-source timeline |
| N24 | Evidence field lacks timezone | Do not auto-assume UTC | Timestamp normalization rule |
| N25 | DNS/CT provider "first seen" is late | Do not treat as domain creation date | Source semantics/coverage |
| N26 | Authorized active TLS check today differs from old log | Keep conclusions separate by timestamp | Live check timestamp and archive |

### 21.1. Testing a Negative Conclusion Requires Positive Controls

For example, claiming "client never accessed hostname H" solely from **absence of H in DNS logs** is overreaching. Check:

- Was the resolver actively receiving queries from **client A**, with known-good events in the same window?
- Does the client have local/browser cache, a hosts file, or DoH?
- Does the destination IP match H in historical DNS or a shared CDN?
- Did traffic traverse a proxy or open connections prior to capture?
- Under ECH, is the SNI seen by the observer merely the outer name?

**Absence of an observed hostname** can only be stated relative to **source and scope**: "In resolver R from T0 to T1, no query for H from client A was observed, subject to the described visibility."

## 22. 10-Step Investigation Workflow from Alert to Conclusion

### Step 1 — Define Question and Scope

Example: "Did process `orders-api` on host A connect to `api.billing.example.test` or another endpoint at 09:12 UTC?" Identify asset, source identity, timeframe, protocol, and objective.

### Step 2 — Preserve Volatile Evidence

Collect authorized short-TTL logs: resolver, proxy, flow, CNI, host process, cloud audit, and TLS gateways. Store raw evidence with chain of custody, recording sensor health.

### Step 3 — Map Topology and TLS Hops

Diagram client → resolver, NAT, proxy, CDN/LB, origin, and TLS termination points. Note VPC/VNet, subnet, namespace, IPv4/IPv6, and DNS view.

### Step 4 — Retrieve Historical DNS Answers

Obtain QNAME/QTYPE, answers, CNAME chains, TTLs, resolver source, and cache/DoH caveats at incident time. **Never substitute current lookups for old logs.**

### Step 5 — Link Source Identity to Network Flow

From EDR/application/CNI, bind process/workload to the 5-tuple; account for NAT/IP translation. Record observation IDs and timestamps/time uncertainty.

### Step 6 — Analyze TLS/Protocol

If TLS ClientHello/SNI exists, record exact hop and ECH possibility. Determine TLS version/TCP/QUIC, full handshake vs. resumption; never request unauthorized decryption.

### Step 7 — Cross-Check Certificates

Obtain certificates from TLS 1.2 full handshakes (if present) or endpoint/proxy logs/inventory/lab checks; record issuer/serial/SAN/fingerprint/SPKI. Verify trust/hostname/validity per policy, distinguishing current time from incident time.

### Step 8 — Enrich Cautiously

Use internal asset inventory and passive DNS/CT/ASN/RDAP subject to authorization and privacy review. Explicitly note **shared infrastructure, allocation timing, and telemetry coverage**.

### Step 9 — Assess Behavior and Impact

Correlate request IDs, app/DB audits, user/workload identity, and data access; if malicious activity is suspected, coordinate with IR/Legal prior to containment/attribution.

### Step 10 — Report Conclusions and Limitations

Document **confirmed observations, supported inferences, unverified hypotheses, data gaps, owners, next steps, and recommended controls**. Never publish actor attribution or data-breach claims without sufficient evidence.

## 23. Scenario Playbook: Unfamiliar Hostname on Shared Cloud IP

### 23.1. Hypothetical Scenario

Cloud flow logs report workload `analytics-job` connecting over TCP/443 to `203.0.113.20`. A threat intelligence feed flags this IP for past phishing activity. An analyst runs a current DNS lookup showing `login-alert.example.test` pointing to that IP, and CT logs show a certificate with SAN `login-alert.example.test`.

**Missing facts:** DNS queries from the workload at incident time, SNI/HTTP Host of the flow, the certificate actually presented by the server on that hop, process/API call context, and time-bounded ownership of the IP.

### 23.2. Three Competing Hypotheses

| Hypothesis | Required Evidence | What Disproves It |
|---|---|---|
| **H1: analytics-job called the phishing endpoint** | Historical resolver answer, flow + SNI/Host, app/process/network audit | App logs show a different legitimate endpoint |
| **H2: workload called a legitimate app on the same CDN IP** | App request ID, DNS history of legitimate name, verified cert | Real SNI/Host is the suspicious domain and app context is anomalous |
| **H3: IP/CNAME changed tenant after the incident** | Time-bounded passive DNS, allocation/CT and deploy records | Historical logs confirm suspicious domain was tied to the flow |

### 23.3. Sound Investigation Path

1. **Do not block the IP across the entire cloud region immediately** based solely on a TI feed, unless urgent containment is approved after blast-radius assessment.
2. Gather flow 5-tuple/time and resolve source Pod/process via NAT/CNI.
3. Inspect DNS/cache/proxy logs in the same time window, including A/AAAA/DoH possibilities.
4. Check SNI from captures if available, noting ECH and TLS version; obtain endpoint logs if certs are encrypted.
5. Correlate app request IDs, user/workload entitlements, and business dependencies.
6. Establish **confidence and impact** before turning IOCs into deny policies.
7. If malicious behavior is confirmed, coordinate scoped IR containment and preserve evidence.

### 23.4. Illustrative Conclusion

> "At 09:12 UTC, workload analytics-job connected to 203.0.113.20:443 (flow and CNI logs correlated). No evidence confirms hostname `login-alert.example.test` was used in this flow; the current DNS lookup and CT certificate reflect separate state/history. The IP belongs to shared infrastructure per inventory. Correlating TLS proxy and application logs to identify the target virtual host before considering blocks."

This is a **qualified conclusion**, not downplaying risk. It avoids **elevating correlation to attribution** while data is missing.

## 24. When Evidence of Real Compromise Is Found

Suppose EDR confirms an out-of-baseline process running under the workload's service account, application logs show requests to an unapproved external URL, TLS gateway logs confirm target hostname H, and data audits show confidential data read right before an outbound burst.

At that point, **transition from forensics to incident response**:

1. Identify incident commander, severity, scope, and privacy/data owners.
2. Preserve evidence and restrict access to sensitive data.
3. Consider **scoped** host/workload isolation or egress destination blocking under delegated authority.
4. Revoke/rotate at-risk account credentials and active sessions, verifying revocation.
5. Analyze lateral movement, alternative DNS/egress paths, and impacted tenants/data.
6. Remediate compromised hosts/apps/CI, rebuild from trusted sources, and fix root cause.
7. Recover via canarying, positive/negative tests, and enhanced monitoring.
8. Post-incident review: why telemetry or policy failed to block or detect earlier.

**A hostname/IP/certificate IOC is an investigative lead**, not a substitute for proving unauthorized access or data leaving the environment.

## 25. Troubleshooting: Why Do Hostname/IP/Certificate Results Mismatch?

| Symptom | Possibilities to Distinguish | Priority Evidence |
|---|---|---|
| Current DNS differs from historical flow IP | TTL/CDN rotation, failover, allocation change | Historical resolver logs and event timestamps |
| Resolver log lacks QNAME despite TCP/443 | Cache, DoH, hosts file, hard-coded IP, proxy | Client/EDR DNS cache, app/proxy logs |
| A record matches, yet client used IPv6 | AAAA/Happy Eyeballs | Dual-stack DNS + flow logs |
| PTR points to unfamiliar hostname | Reverse zone named differently from forward lookup | PTR vs. SNI/Host/forward DNS |
| One IP matches many unrelated domains | CDN/virtual hosting | SNI/Host, app request ID, tenant/backend audit |
| Flow source IP absent from asset inventory | SNAT, NAT64, VPN/proxy, reassigned IP | NAT translation, CNI, session records |
| Hostname H has CNAME to third party | CDN/service vendor or CNAME cloaking | Chain, asset owner, vendor relationship |
| TShark hides TLS server certificate | TLS 1.3 encryption, resumption, capture truncation | TLS version and endpoint/proxy certificate logs |
| ClientHello lacks SNI | ECH, no SNI, wrong capture point, incomplete handshake | Endpoint logs, ECH context, packet completeness |
| SNI and HTTP Host differ | Proxy routing, connection coalescing, misconfig, fronting | TLS endpoint/app logs, gateway route |
| Server returns different cert when SNI changes | Virtual host cert selection | Active lab test with proper SNI and per-host config |
| Cert SAN lists domain with no network traffic | Certificate issuance does not equal deployment | Endpoint logs/flows, not just CT |
| Cert fingerprint changed while SPKI stayed same | Certificate reissuance with same key | DER certificate & SPKI hash |
| PEM file hash differs from fingerprint | Different hashed objects | Raw PEM vs. DER X.509 |
| Same issuer appears across many hosts | Common CA | Leaf certificate/tenant context |
| Hostname verification FAIL despite valid dates | Wrong SAN/chain/usage/clock/revocation | Validation reason, trust policy |
| Today's active TLS check returns cert F2 vs. F1 in incident | Renewal, failover, different edge, session time | Historical deployment/handshake evidence |
| Cloud flow source IP is NAT gateway | Egress SNAT of multiple Pods | NAT port/time mapping, CNI identity |
| No HTTP path in HTTPS PCAP | HTTP lies inside TLS encrypted records | Authorized application/proxy logs |
| CT log has cert without DNS record | Undeployed cert, removed DNS, wildcard, preview | CT vs. DNS historical comparison |
| Threat intel marks IP "malicious" from old data | IP reuse, CDN sharing, false positives | Indicator time/expiry/source |
| PCAP lacks TLS handshake | Capture started late, connection reused | Flow start time, endpoint logs |
| Flow missing at a sensor | Wrong NIC, asymmetric routing, tunnel, drops | Vantage and sensor health |
| Logs differ by a few seconds | Clock skew, delayed ingestion, different timezones | Raw UTC/offset and receive time |

### 25.1. Never "Fix" Inconsistencies by Picking the Nicest Evidence

A DNS response may point to hostname H while an application trace shows request H2. Check:

1. Do Flow A and the DNS event share the same **process/client identity**, not just the same NAT IP?
2. Was the DNS record returned by resolver R actually **used by the client**?
3. Were redirects, proxy rewrites, virtual hosting, or connection reuse involved?
4. Do logs record event time or ingest time, and what is the clock offset?
5. Did hostname H2 merely share the IP via CDN with no application relationship to H?

If conflict persists, record **unresolved correlation** and lower confidence rather than inventing a neat linear story unsupported by data.

## 26. Auditable Network Forensics Report Template

A useful report cleanly separates sections:

~~~text
CASE: NET-FOR-EXAMPLE-004
Analyst / evidence custodian:
Authorization / scope:
Authorized assets, accounts, networks, and time window:

INVESTIGATION QUESTION
Did workload A connect to hostname H via IP B at T?

CONFIRMED OBSERVATIONS
E1: Resolver R response at T0, H -> B (TTL; view)
E2: Workload/process A flow to B:443 at T1 (before NAT)
E3: TLS ClientHello SNI H at T2 (if observed)
E4: TLS endpoint verified SAN H with cert F at T3
E5: Application trace request ID X at T4

INFERENCES
I1: E1+E2+E3 support client A intended to contact H at T.
I2: E4 supports TLS peer authentication at the logged hop.

ALTERNATIVE EXPLANATIONS
Shared CDN, multiple IPs, proxy, cache, ECH, stale DNS, NAT.

LIMITATIONS
Resolver visibility, clock offsets, missing ClientHello,
packet drop/sample rate, incomplete data audit.

IMPACT
Observed network communication vs confirmed app/data impact.

CONFIDENCE
By conclusion and source, not one global label.

RECOMMENDATIONS
Telemetry, scope extensions subject to approval, safe controls.

EVIDENCE INDEX
Artifact ID, digest, raw file location, collector, custody,
time/version, retention.
~~~

### 26.1. Correct vs. Overstated Conclusion Language

| Overstated Phrasing | Evidence-Based Phrasing |
|---|---|
| "This IP definitely belongs to attacker X." | "Per registry records at lookup time, the IP falls in an allocation announced by organization Y; evidence is insufficient for actor attribution." |
| "The client called this hostname because current DNS points to that IP." | "Current DNS resolves to that IP, but historical answer/client connection evidence at incident time is unavailable." |
| "CT shows this cert, so the server used it." | "CT logged certificate issuance; deployment status is unconfirmed." |
| "No cert in PCAP means the server has no cert." | "Passive TLS 1.3 PCAP does not expose plaintext Certificate messages; endpoint logs are needed." |
| "Same SAN means same attack campaign." | "Certificates share a SAN, a correlation signal requiring infrastructure/actor evidence verification." |
| "No DNS query means no hostname." | "Resolver R observed no query in the window; caching/DoH/hosts/proxies must be considered." |
| "Large HTTPS egress means data was exfiltrated." | "Outbound bytes were observed; object/data content and unauthorized nature are not established." |

## 27. Self-Assessment Exercises

### 27.1. Questions

1. Why cannot a current `dig` output verify which IP a hostname pointed to three hours ago?
2. Resolver logs show CNAME H→C→B and flows go to B:443. What else is needed to tie the flow to hostname H?
3. PTR(B) returns R while TLS SNI is H. Is that necessarily a security conflict?
4. When a CDN IP serves three tenants, what risk arises from blocking based on the IP IOC?
5. Compare **DNS QNAME**, **TLS SNI**, **HTTP Host**, and **certificate SAN** in meaning and observability.
6. Why does the same certificate fingerprint not prove two endpoints share the same actor?
7. Why can a cert fingerprint change after renewal while the public key/SPKI hash remains identical?
8. Distinguish **PEM file hash**, **DER certificate fingerprint**, and **SPKI hash**.
9. Why does a passive TLS 1.3 PCAP not allow extracting a plaintext certificate without endpoint/key context?
10. When ECH is active, what does outer SNI reveal and what does it hide?
11. Which transport does HTTP/3 use, and why might a `tcp port 443` filter miss it?
12. When post-SNAT flow logs show only a public IP, how do you identify the right Pod/process?
13. If a device supports DoH, can corporate resolver logs miss queries while the client still reaches a hostname?
14. What does a CT entry for name H assist with, and what does it fail to prove?
15. If TLS client logs report "certificate verify PASS", why must app-level AuthZ still be verified?
16. Should an IP flagged "malicious" last year be blocked today? What conditions require review?
17. List three types of **negative evidence** often misread as "no traffic".
18. List three fields to record in the chain of custody for a PCAP file.
19. Does an active TLS check to IP B returning cert F today prove an earlier incident used cert F?
20. Draft a one-paragraph conclusion with confidence and limits when you have only flow B:443 and passive DNS/CT.

### 27.2. Key Answer Hints

- **Historical DNS:** must use resolver logs/passive DNS/authoritative history at the **same time and right view**; current lookups add only current state.
- **Hostname tracing:** combine client identity, DNS answers, NAT/flow 5-tuples/time, ClientHello SNI when available, and proxy/HTTP request logs.
- **PTR:** a reverse name record that does not verify what name the client requested.
- **TLS certificates:** SAN supports hostname matching; fingerprint identifies cert bytes; SPKI hash identifies key data; certificate issuer does not identify an actor.
- **TLS 1.3:** Certificate message is encrypted in full handshakes; ordinary passive PCAP misses plaintext certificates, though some ClientHello metadata may appear.
- **Shared IPs:** source/destination may be shared CDN/NAT; IP IOCs require scope/time/tenant context.
- **NAT:** use translation logs, network timestamps, ports, and CNI/EDR/process evidence—never attribute a whole egress IP to one workload.
- **Data exfiltration:** outbound network bytes are insufficient; app/DB/data access and owner/authorization context are needed.
- **Evidence:** retain raw artifacts, exact byte-target hashes, UTC/clock offsets, custody, and distinguish observations from inferences.

### 27.3. Group Lab Exercise

Create an **approved simulated dataset**:

~~~text
Resolver response R1:
  09:00:00 UTC
  H1 -> CNAME edge.example.test -> A 203.0.113.20

Resolver response R2:
  09:03:00 UTC
  H2 -> A 203.0.113.20

Flow F1:
  09:00:01 UTC
  workload A -> 203.0.113.20:443

TLS client log T1:
  09:00:01 UTC
  SNI H1; server cert SHA-256 F1; hostname verification PASS

CT record C1:
  Public certificate issuance logged at some earlier date
  SAN includes H2
~~~

**Task:** build an evidence table, correlation graph, confidence ratings, and limitations. **Expected conclusion:** workload A has strong evidence for a flow to H1 given TLS log T1, whereas H2 sharing the IP/CT SAN does not prove H2 was F1's target. Clearly separate historical logs from issuance records.

## 28. Pre–During–Post Checklist for Tracing Hostnames, IPs, and Certificates

### 28.1. Before Tracing

- [ ] Incident/ticket ID, investigative question, time window, and approved assets established.
- [ ] Evidence owner, privacy rules, retention, and repository permissions assigned.
- [ ] DNS views, resolvers, proxies, VPN/NAT, CDN, cloud/LBs, and TLS termination points inventoried.
- [ ] Method defined to map process/workload identity to traffic across NAT/IPv6.
- [ ] UTC/clock offsets established and event time distinguished from ingestion time.
- [ ] Identified that raw logs/PCAPs may contain sensitive data.
- [ ] Recognized that active DNS/TLS lookups **do not replace historical evidence**.

### 28.2. When Analyzing DNS and IPs

- [ ] Distinguished QNAME/QTYPE, CNAME chains, A/AAAA, HTTPS/SVCB, and TTLs.
- [ ] Recorded resolver/source view, response timestamps, and DNS cache caveats.
- [ ] Checked private/split DNS, DoH/DoT/DoQ, client caches, and hosts files where relevant.
- [ ] Avoided treating PTR as the hostname accessed by the client.
- [ ] Obtained network flow 5-tuples, pre/post-NAT source/destination, and IP family.
- [ ] Accounted for shared CDN/anycast/load balancers/NAT64/IP reuse before attributing IPs.
- [ ] Avoided using RDAP/ASN/GeoIP as proof of a specific actor's identity.
- [ ] Avoided treating passive DNS first/last seen as definitive record creation/deletion dates.
- [ ] Avoided attributing current IPs to historical flows without time-specific corroboration.

### 28.3. When Analyzing TLS and Certificates

- [ ] Distinguished TLS SNI, HTTP Host/:authority, DNS hostname, and SAN.
- [ ] Recognized SNI may be absent/altered due to ECH, proxies, QUIC, or capture windows.
- [ ] Identified the exact **TLS hop**: client→gateway, gateway→origin, or mesh workload.
- [ ] Determined TLS 1.2 vs. TLS 1.3, and full handshake vs. session resumption.
- [ ] Avoided demanding plaintext TLS 1.3 Certificate messages from ordinary passive PCAP.
- [ ] Read full certificate fields: SAN, issuer, serial, validity, usage/EKU, and chain.
- [ ] Verified hostname, trust anchor, validity time, and chain/usage per client policy.
- [ ] Avoided replacing certificate validation with `--insecure` or skipping hostname verification.
- [ ] Specified whether hashes cover PEM file, DER leaf certificate, or DER SPKI.
- [ ] Accounted for cert fingerprints changing on renewal; shared key/SPKI does not guarantee shared actor.
- [ ] Used CT for issuance history, not as proof of endpoint deployment.
- [ ] Where mTLS is present, separated workload peer identities from user/app authorization.

### 28.4. When Correlating and Concluding

- [ ] Every correlation edge carries source ID, timestamp, vantage point, and observation limits.
- [ ] Evaluated scenarios involving proxies/NAT/tenant sharing/certificate renewal.
- [ ] Addressed conflicting evidence instead of selecting only logs favoring a hypothesis.
- [ ] Checked positive controls and sensor health before concluding "not seen means did not happen".
- [ ] Avoided attributing actors or asserting exfiltration solely from hostnames/IPs/certificates.
- [ ] Included app/DB/identity/process evidence before concluding impact or unauthorized actions.
- [ ] Assigned confidence **per conclusion**, not a single global label for the entire incident.
- [ ] Obtained approvals and clear purposes for any telemetry expansion or active probes.
- [ ] Protected raw PCAPs/certs/logs with hashes/custody and minimal sharing.
- [ ] Attached time ranges, expiry/review, and blast-radius assessments to indicators before blocking.
- [ ] Report separates confirmed observations, inferences, hypotheses, and unknowns.
- [ ] Assigned owners, next steps, recovery/incident escalation, and evidence retention timelines.

**Remember:** **Tracing hostnames, IPs, and certificates is a process of stitching together time-bounded, source-attributed evidence, not a simple lookup.** DNS answers reflect a resolver/view at a point in time; IPs may belong to NAT or shared CDNs; SNI is a client-declared name when observable; certificate SANs and fingerprints verify peers/artifacts without automatically identifying actors or accessed data. Solid conclusions require **resolver history + network flow + NAT/process context + TLS endpoint/certificate validation + application/identity evidence**, backed by **clock accuracy, chain of custody, confidence ratings, and stated observation limits**. Never escalate "same IP / same issuer / same certificate" into accusations or broad containment without matching proof.
