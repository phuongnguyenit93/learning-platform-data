# DoH and DoT: Encrypting DNS Queries and Designing Secure Name Resolution

**DNS over HTTPS (DoH)** and **DNS over TLS (DoT)** are two mechanisms that carry DNS queries over a TLS-protected channel. They limit observers along the path between a **DNS client** and the **chosen DNS resolver** from reading or modifying query and response contents. Both address a traditional DNS weakness: historically, DNS queries were sent unencrypted, making them easy to observe or tamper with at certain network points.

Within the **DNS security** chapter of **SECURITY_NETWORK_SECURITY**, DoH and DoT must be understood in the broader architecture: network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, Wi-Fi protection, and cloud services. **Encrypting DNS does not make DNS completely private, does not prove records are accurate, and does not automatically protect endpoints or networks from all attacks.**

This lesson explains the protocols, trust models, strengths and limitations, enterprise resolver deployment, split DNS/VPN challenges, security monitoring, testing, and operational troubleshooting.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Describe the DNS journey from application and stub resolver to recursive resolver and authoritative DNS.
2. Explain why plaintext DNS can leak information or be modified in transit.
3. Compare DoT and DoH across protocol layers, ports, resolver identity, observability, and governance.
4. Distinguish **securing the DNS channel with TLS** from **authenticating DNS data with DNSSEC**.
5. Identify privacy limits: the resolver still sees queries, and network metadata still leaks to a degree.
6. Design DNS policies for workstations, browsers, VPNs, guest networks, cloud, and internal systems.
7. Verify encrypted DNS configs using endpoint, resolver, and network evidence rather than a single port probe.
8. Plan error handling, monitoring, and prevention of DNS queries bypassing managed resolvers.

## 2. How Does Traditional DNS Work?

When an application needs to connect to a domain name, it asks the OS or a DNS library to look up the corresponding address or record. In the standard model:

~~~mermaid
sequenceDiagram
    participant A as Application
    participant S as Host stub resolver
    participant R as Recursive resolver
    participant Z as Authoritative DNS
    A->>S: Need address for app.example
    S->>R: DNS query
    alt Not yet cached
        R->>Z: Query required records
        Z-->>R: Records and related data
    end
    R-->>S: DNS response
    S-->>A: Resolution result
~~~

The **stub resolver** is the client or application component issuing the request. The **recursive resolver** responds from cache or queries additional DNS servers. **Authoritative DNS** supplies authoritative data for the target domain zone.

Real resolution paths can be more complex than this diagram, involving browser caches, OS caches, proxies, recursive forwarders, DNS64, or internal coordination mechanisms.

### 2.1. Traditional DNS and Transport Layers

DNS commonly uses **UDP/53** and also **TCP/53**. TCP is needed for specific responses and DNS situations; never treat DNS as UDP-only. DNS over HTTPS/TLS protects dedicated client–resolver paths and does not mean turning off all UDP/TCP 53 traffic inside infrastructure.

For example, when a client on public Wi-Fi sends plaintext DNS to a resolver:

~~~text
Client --(Unencrypted UDP/53 DNS)--> Resolver
                 ^
                 |
        On-path observation point
~~~

Someone positioned appropriately along the path can observe details such as **queried domain, record type, resolver IP, and timing**, and could tamper with packets if they control part of the path. However, do not assume every device on the same Wi-Fi sees all unicast traffic of others; isolation, switching, and link-layer protections determine actual exposure.

### 2.2. DNS Is Not HTTP Content

When a user opens an HTTPS website, DNS resolves the domain name before the connection starts, yet the DNS query stream and the website's HTTP traffic are separate flows. **HTTPS protects HTTP** inside the application TLS session; it does not automatically encrypt OS-level DNS if DNS is sent in plaintext.

DoH or DoT protects the **client → resolver connection**. Neither encrypts the website's HTTP traffic, replaces application TLS, nor guarantees the target website is legitimate.

## 3. Motivations for Encrypted DNS

Plaintext DNS creates several issues in certain threat models:

- **Exposure of name lookup history:** observers can learn portions of domains queried by a client.
- **In-transit modification or spoofing on unprotected paths:** adversaries able to manipulate traffic can attempt to steer results.
- **Opaque policy injection or misdetection:** intermediate networks can return answers different from the intended resolver.
- **Lack of transport integrity:** clients have no cryptographic proof that replies from the intended resolver arrived unaltered.

DoH and DoT limit those capabilities **on a properly established and authenticated TLS hop**. They do not protect content if the resolver itself is compromised or if the application/endpoint is controlled by an attacker.

### 3.1. Which Exact Properties Are Protected?

| Property | Plaintext DNS without channel protection | Properly configured and authenticated DoH/DoT |
|---|---|---|
| Domain name confidentiality in payload on client–resolver hop | Readable at suitable observation points | Encrypted within the TLS session |
| DNS message integrity on that hop | Modifiable if an adversary controls the path | TLS protects session integrity |
| Resolver identity authentication | Usually no cryptographic authentication in classic DNS transport | Resolver can be authenticated by name/certificate and client policy |
| Resistance to blocking or disruption | No | No; TLS does not guarantee availability |
| Does the resolver see queries? | Yes | **Yes**: the resolver is the TLS termination endpoint |
| Does authoritative DNS see queries from recursive? | Depends on query path | Still partially visible depending on recursive resolver config |
| Is DNS data guaranteed valid per DNSSEC? | Not automatically | Not automatically; requires separate DNSSEC validation |

**Principle:** TLS protects a **channel to an authenticated resolver**, whereas what answers the resolver returns is a matter of **trust and DNS data verification**.

## 4. What Is DoT (DNS over TLS)?

**DNS over TLS** transports DNS messages over a TLS connection, commonly on **TCP/853**. The protocol is standardized, grounded in **RFC 7858** and privacy usage profiles in **RFC 8310**.

~~~text
Application
   |
Stub / system DNS resolver
   |
TCP + TLS to configured resolver
   |       typically TCP/853
   v
DoT resolver
   |
Recursive cache / DNS infrastructure
~~~

DoT protects DNS query/response contents **within the TLS session from client to DoT resolver**. The resolver may still query authoritative DNS over other mechanisms; never assume the entire path to authoritative DNS is encrypted solely because the client uses DoT.

### 4.1. How DoT Uses TLS and TCP Connections

Conceptually:

1. Client knows or discovers the DoT endpoint through a managed mechanism.
2. Client opens a TCP connection to the resolver, usually on port 853.
3. Client and resolver perform a TLS handshake.
4. Client verifies the resolver's identity according to authentication policy.
5. DNS queries and responses travel as framed DNS messages inside the TLS connection.

In DoT, DNS messages are framed as DNS-over-TCP streams with a length prefix, rather than using HTTP requests/responses. One TLS connection can be reused across multiple queries, reducing handshake overhead during bursts.

### 4.2. Strict Privacy and Opportunistic Privacy

Two key profiles when deploying DoT:

- **Strict Privacy Profile:** client requires the resolver to authenticate properly via configured name/certificate or accepted pinning and enforces an adequate TLS channel. If validation fails, the client must treat it as a security failure per policy rather than silently falling back to plaintext.
- **Opportunistic Privacy Profile:** client tries to use channel encryption when feasible, yet may accept weaker authentication conditions or fall back to unencrypted transport by design. Therefore, never claim strict-mode protection guarantees for opportunistic mode.

In enterprise administration, explicitly decide **fail closed, fail open, or conditional fallback**. Allowing automatic fallback to unencrypted DNS on any TLS error creates a **downgrade** opportunity if an untrusted network blocks port 853.

### 4.3. Port 853 Alone Does Not Prove Secure DoT

Seeing a **TCP/853** connection only suggests DoT usage; it does not prove:

- The client properly verified the resolver's certificate.
- Valid DNS messages actually traversed the link.
- The resolver is enterprise-approved.
- All applications on the host use DoT.
- No parallel plaintext queries or fallbacks are happening.

Check resolver configuration, TLS status, endpoint logs, and resolver logs—not merely a firewall rule permitting TCP/853.

## 5. What Is DoH (DNS over HTTPS)?

**DNS over HTTPS** carries DNS messages over HTTPS, standardized in **RFC 8484**. DoH typically uses **HTTPS on TCP/443**, and can use HTTP/3 over QUIC on **UDP/443** if both client and server support it.

~~~text
Browser / application / OS DNS client
                  |
                  v
             HTTPS request
       typically /dns-query (depends on endpoint)
                  |
                  v
               DoH server
                  |
              DNS resolver
~~~

Unlike DoT carrying DNS directly over TLS, DoH uses **HTTP requests/responses** as the application layer. Under RFC 8484, standard exchange typically uses media type **application/dns-message**, carrying wire-format DNS messages.

### 5.1. Common DoH Methods

- **HTTP POST:** sends the binary DNS message in the request body with media type `application/dns-message`.
- **HTTP GET:** encodes the DNS message into an unpadded base64url **dns** query parameter on the endpoint URI.

Both GET and POST travel inside the HTTPS session in standard DoH. Do not assume GET automatically leaks domain names to network observers: URI path and query parameters are protected by TLS inside standard HTTPS. However, **the DoH server, TLS termination point, and its access logs** can see the URI or body, so design privacy and caching carefully.

### 5.2. Endpoint Paths Are Not Always Fixed

The path **/dns-query** is common, but not every deployment mandates that exact URI. Clients need an appropriately configured or discovered endpoint/URI template.

Proxies, CDNs, or load balancers may sit in front of a DoH server. If HTTPS terminates at a proxy, **the proxy can read DNS messages after decryption**. Know who holds the actual TLS termination point and who is trusted to process the data.

### 5.3. Why Is DoH Hard to Distinguish from Other HTTPS Traffic?

DoH can share port **443** used by countless legitimate websites and APIs. Firewalls matching only IP/port cannot reliably separate DoH queries from normal web traffic, especially with TLS, HTTP/2/HTTP/3, or shared CDN IPs.

This aids connectivity through HTTPS-permitting networks, yet poses a governance challenge: **blocking port 53 or 853 does not force every app onto internal DNS**, because apps may reach external DoH resolvers over 443.

## 6. Comparing DoH, DoT, and Traditional DNS

| Criterion | Traditional DNS | DoT | DoH |
|---|---|---|---|
| Transport layer model | UDP/TCP | DNS inside TLS over TCP | DNS inside HTTPS |
| Common ports | UDP/53 and TCP/53 | TCP/853 | HTTPS TCP/443, optionally HTTP/3 over UDP/443 |
| Client–resolver payload protection | No default channel encryption | TLS | TLS via HTTPS |
| Resolver authentication via TLS | No | Yes, when client verifies per policy | Yes, when HTTPS client verifies endpoint |
| Port-based firewall visibility | Identifiable as DNS/53 | Often identifiable as DoT/853 | Hard to separate from other HTTPS/443 |
| Typical usage | Existing DNS infra, LAN | OS/routers/forwarders/resolvers configured for DoT | Browsers, OS, apps, API clients, DoH gateways |
| Requires HTTP stack | No | No | Yes |
| HTTP proxy/CDN integration | Not directly | Not at HTTP app layer | Yes, depending on architecture |
| Protects against malicious resolver | Not automatically | Not automatically | Not automatically |
| Can it replace DNSSEC? | No | No | No |

There is no universal answer that "DoH is always safer than DoT" or vice versa. With **properly configured TLS cryptography**, both protect the transport path similarly; differences lie in application layering, deployment, policy management, routing, resolver privacy, and ecosystem support.

### 6.1. Difference Between DoH and DoQ

**DNS over QUIC (DoQ)** is a distinct mechanism running over QUIC with its own standard. DoQ is not identical to **DoH over HTTP/3**, even though both can use QUIC underneath. When analyzing packets, identify the exact protocol and endpoint rather than labeling all DNS-related UDP traffic as DoH.

## 7. What Does TLS Protect and What Still Must Be Trusted?

DoT and DoH use TLS to protect confidentiality and integrity of messages in session while authenticating the resolver endpoint.

### 7.1. Checking Resolver Certificates and Identity

A secure configuration must specify:

- Which **name or identity** represents the trusted resolver endpoint?
- Does the client validate the TLS certificate, trust chain, service name, and expiration?
- If using pinning or a fixed identity, is the key/certificate rotation procedure safe?
- Does the client reject connections when certificates are invalid, expired, or mismatched?
- When TLS fails, does the application fall back to plaintext, and is such fallback allowed?

**A padlock icon or TLS handshake is insufficient if the client skips identity verification.** TLS to an unintended resolver only encrypts the link to **that rogue resolver**—it does not guarantee the client is talking to the intended DNS provider.

### 7.2. Connection Setup and the Bootstrap Problem

If a DoH endpoint is configured by hostname (e.g., **resolver.lab.example**), the client may first need to resolve that endpoint's IP before opening the HTTPS connection. This is the **DNS bootstrap** problem.

Common approaches:

1. OS uses an initial resolver to look up the DoH endpoint name, then upgrades to DoH.
2. Client is preconfigured with the endpoint IP addresses, while still verifying the **proper TLS server name**.
3. Managed environments use trusted encrypted resolver discovery or centralized configuration.
4. An application retaining resolver data from an earlier session may reuse cached entries under appropriate policy.

**Bootstrapping can expose an initial lookup** if it uses plaintext DNS. That does not mean subsequent queries after DoH connects are plaintext. Still, account for DNS leakage, cache poisoning, and resolver spoofing if bootstrap is unauthenticated.

### 7.3. Downgrades and Connection Failures

Suppose a client prefers DoT but falls back to DNS/53 whenever TCP/853 fails. On an untrusted network, an adversary blocking TCP/853 can force the client onto plaintext via its fallback policy.

**Design recommendation:** for sensitive workloads, explicitly require **approved encrypted resolvers only** or risk-assessed, logged conditional fallback. Never allow silent downgrades while claiming "end-to-end encrypted DNS."

## 8. DoH/DoT and DNSSEC Are Different Layers

This is a frequent security misconception.

**DNSSEC** uses signatures and DNS validation chains so a **validating resolver** or checker can verify origin authenticity and integrity of data from signed zones. DNSSEC **does not encrypt DNS queries**.

DoH/DoT encrypts the **client → resolver** channel, yet does not verify whether a zone's DNS answer is DNSSEC-valid or whether the resolver operates honestly.

| Scenario | Can DoH/DoT Handle It? | Can DNSSEC Handle It? |
|---|---|---|
| Wi-Fi eavesdropper reading domains from client–resolver DNS payloads | Mitigates when TLS session is valid | No; DNSSEC does not encrypt |
| On-path attacker altering DNS messages in client–resolver session | TLS detects/blocks tampering effectively | DNSSEC can also detect tampering of signed data when validated |
| Resolver intentionally returning false data for an unsigned zone | No guarantee of detection | No valid signatures to verify |
| Resolver returning false data for a signed zone when client/checker validates | Protects transit only; insufficient alone | Can detect invalid data along trust chain |
| Resolver logging client domain history | Does not prevent resolver from observing | Does not address |
| Outage/DoS making DNS unreachable | No | No |

**A strong architecture** combines DoH/DoT to a trusted resolver **and** DNSSEC validation at the appropriate point. Always clarify who performs DNSSEC validation and what proof the client has of it. Never equate receiving a reply over TLS with verifying DNSSEC signatures yourself.

### 8.1. QNAME Minimization and Other Data-Reduction Layers

**QNAME minimization** is a recursive resolver technique limiting how much of the full domain name is sent to each authoritative server at intermediate steps. It addresses another privacy segment—**resolver ↔ authoritative DNS**—and does not replace DoH/DoT on client ↔ resolver.

Additionally, some systems use **DNS padding**, log-minimization policies, vetted resolver selection, or mechanisms like **Oblivious DoH (ODoH)** where supported. ODoH separates the party seeing client identity from the party seeing query contents under its architecture, yet it is **not standard DoH default** and does not guarantee absolute anonymity.

## 9. Trust Model: What Information Still Leaks?

Encryption is one protective layer; it does not erase all metadata trails.

~~~mermaid
flowchart LR
    C[Client] -->|Encrypted DoH or DoT| R[Recursive resolver]
    R -->|Further lookups, cache, policy| A[Authoritative DNS]
    C -->|Application connection post-DNS| W[Website / API]
    N[Intermediate network point] -.Observes metadata.-> C
    R -.Can log queries.-> L[(Resolver logs)]
~~~

### 9.1. Network Observers

Suitably positioned observers can still learn:

- Client IP, resolver IP, timestamps, and traffic volumes.
- Protocols/ports or fingerprints suggesting DoT/DoH under certain conditions.
- Packet sizes, frequencies, directions, and connection patterns.
- Observable TLS metadata depending on version, ECH support, and vantage point.

**Never claim network observers cannot tell which website was opened.** Once the client connects directly to the website after resolution, destination IPs and metadata can still enable inference even when DNS payloads are encrypted. HTTPS/ECH/VPNs alter exposure, yet do not grant automatic anonymity.

### 9.2. The Recursive Resolver Still Sees Requests

The resolver is the **TLS termination endpoint**, so it reads queried names and applies caching, policies, security filtering, or logging. Privacy depends on:

- The resolver operator, logging policies, and retention windows.
- Account data, IP addresses, tokens, EDNS Client Subnet if sent, and usage context.
- Potential data sharing with third parties or external infrastructure.
- Auditing, access controls, and hardening of the resolver platform.
- Configuration of DNSSEC, DNS filtering, QNAME minimization, and enabled security features.

**DoH to an external resolver is not automatically more private than DoT to an internal resolver** when trust models and data policies differ. Users must evaluate **whom they trust**, not just pick a protocol acronym.

### 9.3. Authoritative Servers and Destination Websites

Authoritative DNS sees queries coming from recursive resolvers per their resolution behavior; it usually does not directly see the originating client IP unless extra info is forwarded. Destination websites also keep connection logs seeing client/proxy IPs or login identities by design.

DoH/DoT does not hide information users themselves send to websites and does not replace HTTP/TLS, cookie protections, app permissions, or access policies.

## 10. Which Resolver Does a Client Use? OS, Browser, and Applications

A single host can have **multiple name resolution paths**:

- **OS stub resolver** uses DNS servers assigned via DHCP, VPN, MDM, or system policy.
- **Browser secure DNS** may use its own DoH resolver, partially independent of the OS resolver.
- **Applications** may bundle custom DNS clients or libraries calling specific DoH endpoints.
- **Containers/Kubernetes** may use cluster DNS such as CoreDNS, where forwarders govern upstream paths.
- **Proxies** may resolve domain names on the proxy side rather than on the client.
- **VPN clients** may inject DNS servers, suffixes, and split DNS rules.

Therefore, configuring DoT in the OS **does not prove** every browser or app uses that resolver. Conversely, enabling DoH in a browser **does not prove** the OS, VPN client, or other apps switched to DoH.

### 10.1. Enterprise Management Model

An organization may prefer:

1. Managed DNS clients sending DoT/DoH to corporate resolvers where supported.
2. Corporate resolvers enforcing policy-based logging, DNSSEC validation where applicable, and security filtering.
3. Firewalls restricting plaintext DNS or unauthorized DoT in controlled zones.
4. Endpoint/MDM and browser policies preventing apps from picking out-of-policy resolvers where manageable.
5. High-availability resolvers with availability monitoring and safe failure handling.

Not every organization must block public DoH; decisions depend on **network trust level, privacy requirements, regulations, and threat detection needs**. Blocking DoH carelessly can break legitimate apps or drive traffic onto unintended paths.

### 10.2. Different Policies for Different Device Groups

| Group | Common Requirements | Items to Clarify |
|---|---|---|
| MDM-managed employee endpoints | Corporate resolver, split DNS, auditing, threat filtering | Do OS, browsers, and apps obey the same policy? |
| Guest/BYOD network | Privacy and Internet access, isolated from LAN | Captive portal needs, DNS filtering, handling external DNS? |
| Internal servers | Stable resolvers, private zones, DNSSEC where suitable | DNS access across VLAN/host firewalls and HA |
| Container/cloud workloads | Cluster/service discovery, controlled DNS upstreams | CoreDNS/kube-dns, egress policies, NAT, resolver identity |
| IoT devices | Limited TLS/DNS protocol support | Gateway protection, destination allowlists, segmentation |
| Remote VPN | Resolving corporate zones and DNS policy | Full/split tunnel, DNS leaks, resolver priority |
| Untrusted public networks | Resolver authentication and anti-downgrade | Captive portals, bootstrap, TLS failures |

## 11. Split DNS, Private Zones, and VPNs

**Split DNS (split-horizon DNS)** returns different answers for the same name or domain group based on the client's resolver, network, or context. Many enterprises rely on internal DNS to resolve private service names.

Example:

~~~text
Internet client queries: api.corp.example
  -> Public resolver: does not return internal private IP by design

Authorized VPN client queries: api.corp.example
  -> Internal resolver: 10.20.30.15

Browser independently uses public DoH resolver:
  -> May fail to receive the matching private record
~~~

Domains ending in **.example** are purely illustrative. In production, organize zones/suffixes and DNS access controls carefully.

### 11.1. Public DoH Can Break Split DNS

If a browser routes internal names to a public DoH resolver, the public resolver has no knowledge of private zones. Outcomes include **NXDOMAIN**, missing internal records, or unexpected public records.

**Possible solutions:** manage browser/OS settings via enterprise policies, suffix-based split resolvers, managed DNS proxies, or enterprise DoH/DoT supporting private zones. Test specific client behavior because products differ in bypass/fallback logic and resolver precedence.

### 11.2. VPN Does Not Guarantee Zero DNS Leaks

When a machine connects to a VPN, DNS queries may go:

- Into the tunnel to the corporate resolver.
- Directly to the Internet over the default interface if an app/browser uses another resolver.
- Through a split tunnel determined by destination and suffix.
- To a pre-VPN resolver due to caching, fallback, or OS interface priority.

**DNS leak** here means queries escaping the resolver/tunnel path mandated by policy. Do not declare a DNS leak solely because a host sends an HTTPS request to the Internet, as that may be normal app traffic. Collect evidence of resolver endpoints, query origins, and effective policy.

### 11.3. When Encrypted DNS Fails

If a client enforces strict DoT/DoH to a corporate resolver and the tunnel/path drops, the client cannot resolve names even if target IPs remain reachable. That is **correct fail-closed security behavior**, though it impacts usability.

Provision **authenticated fallback resolvers**, maintain availability/HA, and surface clear errors; never silently open plaintext DNS or unapproved public resolvers just to mask failures.

## 12. Captive Portals, Bootstrap, and Discovery

Hotels, airports, or public Wi-Fi often use **captive portals** requiring login or terms acceptance before granting Internet access.

A client in strict DoH/DoT mode may struggle when the DNS endpoint is unreachable or the portal must be resolved to unlock the network. Some OSes/browsers implement captive-portal detection that temporarily adjusts network behavior per policy.

**Distinguish two objectives:**

- **Network onboarding:** portal access and DNS bootstrap must function under restricted connectivity.
- **Post-onboarding security:** encrypted DNS must establish cleanly to an authenticated resolver without quietly remaining in plaintext when policy mandates strict mode.

### 12.1. Encrypted Resolver Discovery

Beyond static configuration, some platforms support **discovering or designating encrypted resolvers** via OS policies, network configs, or standardized mechanisms such as **Discovery of Designated Resolvers (DDR)** and **Discovery of Network-designated Resolvers (DNR)** where supported.

These differ in how information is obtained and authenticated. **An unauthenticated resolver advertisement is not enough to trust an endpoint**, especially on public Wi-Fi: evaluate how the encrypted resolver proves its relationship to the expected resolver/network and how downgrades are prevented.

In enterprise environments, centralized provisioning via MDM, OS policies, or VPN profiles typically provides clearer resolver identity and logging than relying on opportunistic discovery.

## 13. Enterprise DoH/DoT Deployment Architecture

An illustrative approach uses managed centralized resolvers with upstream policies and monitoring:

~~~mermaid
flowchart TD
    STAFF[Employee host / OS DNS] -->|DoT 853 or DoH HTTPS| R[Enterprise DNS resolver]
    BROWSER[Policy-managed browser] -->|Approved DoH| R
    VPN[Remote VPN device] -->|DNS via VPN/split policy| R
    APP[App / K8s workload] --> D[DNS proxy / CoreDNS]
    D -->|Configured DNS path| R
    R --> CACHE[(Cache / private zones)]
    R --> UP[Authoritative / upstream DNS]
    R -.DNS telemetry.-> SIEM[SIEM / SOC]
    FW[Firewall / egress policy] -.Controls DNS path.-> R
~~~

This diagram is a **logical design**, not a physical wiring diagram or claim that every device simultaneously supports both DoT and DoH. DNS servers can be deployed as multi-instance HA clusters; CoreDNS forwards according to configured protocols and plugins.

### 13.1. Architectural Decisions to Document

| Decision | Choices to Align On |
|---|---|
| Who operates the resolver? | On-prem, cloud-managed, partner, or approved public provider |
| Which clients use DoH/DoT? | OS, browsers, apps, VPN clients, IoT, workloads |
| Endpoint identity | DoT hostname, DoH URI, TLS certificate, authentication policy |
| Internal DNS | Private zones, search suffixes, split DNS, resolver routing |
| DNSSEC validation | Where validation occurs, error handling, unsigned zone policy |
| Availability | HA, health checks, caching, approved backup resolvers |
| Egress | Where DNS/53, TCP/853, and DoH/443 are permitted; app bypass controls |
| Logging | Query logs, allow/deny, TLS errors, change audits, retention |
| Privacy | Who accesses logs, retention duration, data minimization, resolver privileges |
| Incident response | Handling resolver outages, expired certs, bad policies, or suspected compromise |

### 13.2. Network Segmentation and DNS Policy

A conceptual policy:

~~~text
STAFF_MANAGED -> ENTERPRISE_RESOLVER   TCP/853    ALLOW if using DoT
BROWSER_MANAGED -> ENTERPRISE_DOH      HTTPS/443  ALLOW if using DoH
APP_WORKLOAD  -> CLUSTER_DNS           UDP/TCP 53 ALLOW per design
CLUSTER_DNS   -> ENTERPRISE_RESOLVER   Approved channel ALLOW
GUEST         -> INTERNAL_DNS_PRIVATE  Policy DENY if unauthorized
UNKNOWN       -> EXTERNAL_DNS_53       UDP/TCP 53 DENY in managed zones where required
~~~

These are pseudo-rules, not copy-paste firewall syntax. Specify real IP/service identities, NAT, IPv4/IPv6, stateful/stateless behavior, server ports, and backup paths.

**Important:** if clients/apps send DoH to external resolvers over TCP/443 or HTTP/3/UDP/443, rules blocking only DNS/53 **are insufficient** to control this path. Detecting out-of-policy DoH can require endpoint/browser management, DNS egress governance, and complementary controls rather than assuming arbitrary blocking of all HTTPS is viable.

## 14. Impact on Firewalls, IDS/IPS, DNS Filtering, and Monitoring

Encrypted DNS prevents in-path IDS/NDR sensors from **reading queried domain names out of DNS payloads** unless placed at a decryption point.

### 14.1. Where DNS Remains Visible

- **Resolver logs:** trusted resolvers can record QNAME, record type, response code, and client identity per policy.
- **OS/browser endpoint telemetry:** can show which application requested resolution where supported.
- **DNS proxy/forwarder logs:** link queries to workloads and namespaces.
- **Firewall/flow logs:** show connections to DoH/DoT endpoints, metadata, and rule verdicts.
- **SIEM/NDR:** correlate metadata, vetted domain classifications, and endpoint events.
- **Cloud audits:** track edits to DNS resolver configs, policies, security groups, and IAM.

### 14.2. Sensors Seeing Only Ciphertext Cannot Parse QNAME

A NIDS between client and DoH resolver sees encrypted HTTPS and can infer traffic to a resolver IP/port, yet cannot extract domain names from TLS payloads. QNAME-based IDS signatures only work when fed **decrypted DNS data** from resolvers, endpoints, or authorized logging sources.

When an enterprise needs **malware domain detection**, the sound path is usually monitoring at managed resolvers or integrating endpoint telemetry rather than disabling TLS network-wide without assessing privacy impact.

### 14.3. DoH and Enforcing DNS Policy

Many organizations rely on DNS filtering to block known risky domains. If clients pick external resolvers freely, corporate resolver policies no longer apply. Mitigations combine:

1. Publishing mandatory/approved resolvers per device group.
2. Enforcing browser/OS/application configurations via admin controls.
3. Restricting unapproved DNS paths in ways compatible with applications.
4. Collecting DNS logs at resolvers and monitoring unusual DoH/DoT connections.
5. Periodically testing across internal LAN, VPN, and guest networks.

Do not treat **all public DoH as inherently malicious**. Users may rely on it for privacy; any restrictions must rest on your threat model, disclosure policies, and organizational requirements.

## 15. Performance, Caching, and Reliability

DoH/DoT introduces a TLS handshake and extra protocol framing, yet **is not automatically slower than plaintext DNS in every scenario**. Real performance depends on resolver proximity, caching, connection reuse, HTTP version, server tuning, and network stability.

### 15.1. Connection Reuse and Caching

- **DoT:** can keep a TLS/TCP connection open for many DNS queries rather than handshaking per query.
- **DoH:** leverages HTTP/2 or HTTP/3 connection reuse and multiplexing where supported.
- **Client/OS/browser cache:** cuts queries sent to the resolver.
- **Recursive cache:** cuts lookups to authoritative DNS.
- **TTL:** governs record cache lifetime per policy; resolver logs may not record every time an app reuses a cached name.

DoH using HTTP caching must still obey DNS semantics, TTLs, and data integrity rules; never cache arbitrary DNS responses publicly like static HTML. Server logs and caches handling sensitive queries/responses must be strictly controlled.

### 15.2. Component-Level Latency Metrics

Practical metrics:

| Metric | Explanation |
|---|---|
| DNS resolution latency p50/p95/p99 | Client-observed resolution performance |
| TLS handshake failures | Issues with resolver name, certificate, protocol, or network |
| DoH HTTP status/error rate | Distinguish HTTP endpoint failures from errors inside DNS payloads |
| DNS RCODE distribution | NOERROR, NXDOMAIN, SERVFAIL... per data source |
| Cache hit/miss ratio | Whether resolvers effectively utilize caching |
| Connection reuse | Share of sessions/connections reused |
| Fallback to plaintext | Whether encryption policy is being violated |
| Resolver availability | Rate of clients connecting and receiving answers |
| Query volume by identity/zone | Spot anomalies and capacity needs |
| Ingest/telemetry quality | Whether logs suffer drops or delays |

**DoH HTTP 200 does not prove the DNS query returned a valid record**: parse the DNS message and inspect RCODE/answers. Likewise, a successful TLS handshake does not ensure the resolver resolved the name.

### 15.3. Capacity and DoS Risks Against Resolvers

Centralized resolvers are critical infrastructure; outages or overload impact numerous applications. Ensure:

- Multiple instances or availability zones per SLO.
- Caching and per-client/tenant resource limits where appropriate.
- Monitoring of requests/connections, CPU, memory, query rates, and upstream latency.
- Network and application-layer DDoS defenses for public resolvers.
- Zero-downtime certificate and key rotation workflows.
- Failover testing confirming backup resolvers are equally **authenticated**.

## 16. Safe Observation and Verification Practices

The examples below apply strictly to **resolvers, clients, and lab environments you manage or are authorized to test**. Never scan, load-test, or probe third-party DNS infrastructure. Domains ending in **.example** are documentation placeholders, not live endpoints.

### 16.1. Inspecting OS DNS Configuration

On Linux with systemd-resolved:

~~~bash
# Read system DNS servers and domain routing
resolvectl status

# Query DNS records through the system resolver; does not itself prove DoH/DoT channel
resolvectl query app.example
~~~

Depending on distro, systems may use NetworkManager, dnsmasq, unbound, or another resolver. If `resolvectl` is absent, use your platform's DNS management tool. Reading `/etc/resolv.conf` alone may point only to a local stub and **is insufficient to confirm whether upstream uses TLS**.

On Windows PowerShell:

~~~powershell
# Inspect DNS servers assigned per interface
Get-DnsClientServerAddress

# Inspect DNS client settings per interface
Get-DnsClient | Select-Object InterfaceAlias, ConnectionSpecificSuffix
~~~

A list of DNS server IPs **does not prove** queries are encrypted. OS support for DoH/DoT settings varies by version and policy; verify via the exact management tooling for your OS release.

### 16.2. Testing a DoT Endpoint in a Lab

If a real lab DoT endpoint exists at **resolver.lab.example**, you can inspect the TLS handshake with OpenSSL:

~~~bash
# Replace name with a DoT endpoint you administer with valid DNS/IP
openssl s_client -connect resolver.lab.example:853 \
  -servername resolver.lab.example -brief
~~~

This opens a TLS connection to inspect handshake and certificate details; **it does not send a valid DNS query** and does not validate full DNS client policy. Seeing OpenSSL print certificate details also does not prove the app's own trust/name policy passes; verify chain, SANs, and client validation rules.

To test actual DNS over DoT, use a DNS client **whose version explicitly supports DoT** pointed only at your configured lab resolver. Never assume flags are identical across all builds of `dig`, `unbound`, or `kdig`.

### 16.3. Testing DoH in a Lab

Some builds of **curl support DoH** via **`--doh-url`**. Conceptual example:

~~~bash
# Run only against a real lab endpoint using a DoH-enabled curl build
curl --doh-url https://resolver.lab.example/dns-query \
  https://app.lab.example/
~~~

This instructs curl to use DoH to resolve the **HTTP target hostname**, not print raw DNS wire messages. If `resolver.lab.example` itself needs resolution first, examine how curl bootstraps and never disable TLS verification. An HTTP response from the app also does not prove other OS or browser queries use DoH.

If you run your own lab DoH endpoint, full protocol tests send RFC 8484 wireformat DNS queries with a suitable client and decode RCODE/answers; avoid sending random queries to production endpoints where they create log/error noise.

### 16.4. Controlled Network Flow Observation

Example on Linux when authorized to capture on a lab interface:

~~~bash
# Capture only metadata/packets for sessions you are authorized to inspect
sudo tcpdump -i eth0 -nn \
  'tcp port 53 or udp port 53 or tcp port 853 or tcp port 443 or udp port 443'
~~~

This command does not prove which **443** packets are DoH since many apps use HTTPS/QUIC. Captures can expose sensitive data, so scope interfaces, durations, and targets strictly per authorization; the filter above is illustrative and should be narrowed in practice.

**Seeing no UDP/53 traffic does not guarantee zero DNS leaks:** queries may use other ports/endpoints, caches, different interfaces, or in-app stacks.

### 16.5. Cross-Checking Three Evidence Sources

A reliable verification combines:

1. **Client config:** DoH/DoT endpoint, strict policy, browser/app settings.
2. **Actual connections:** client establishes TLS to the right resolver without unauthorized fallback.
3. **Resolver logs:** valid queries arrive from the expected client/identity, hitting the right zones and answers.

Test both **positive cases** (resolver healthy, queries resolve) and **negative cases** (invalid certificate or unreachable endpoint) in a lab to confirm clients do not silently drop back to plaintext DNS.

## 17. DoH/DoT Deployment Test Matrix

| Test | Origin | Condition | Expected Outcome |
|---|---|---|---|
| T1 | Managed internal host | Valid DoT resolver, valid cert | Resolves cleanly; TLS channel authenticated |
| T2 | Managed internal host | Wrong/expired resolver cert | Rejected as unauthenticated; handled per strict policy |
| T3 | Managed internal host | TCP/853 temporarily blocked in lab | Fails or falls back explicitly per policy; no silent downgrade |
| T4 | Managed browser | Valid corporate DoH endpoint | Browser uses approved resolver |
| T5 | Browser with split DNS | Query internal private-zone name | Reaches internal resolver and receives private record |
| T6 | Remote VPN | VPN connected with DNS policy | Corporate zone queries traverse approved resolver/tunnel |
| T7 | Kubernetes workload | Pod queries cluster service | CoreDNS and upstream work without egress policy block |
| T8 | Unauthorized client | Attempts out-of-policy external resolver | Governed/blocked per policy without breaking valid HTTPS |
| T9 | Resolver HA | One instance stopped in lab | Client switches to authenticated backup; meets SLO |
| T10 | Network sensor | Observes encrypted DoH/DoT traffic | Captures metadata without claiming to read QNAME from ciphertext |
| T11 | DNSSEC validation | Lab name with broken DNSSEC data | Validating resolver enforces policy properly |
| T12 | Dual-stack network | IPv4 and IPv6 to DNS endpoint | Consistent authentication and egress boundary enforcement |

Document **owner, scope, device configuration, timestamp, and observed results** for every test. Never mark "PASS" just because pinging an IP succeeded; collect evidence of actual DNS queries and active TLS policy enforcement.

## 18. Troubleshooting Common Issues

### 18.1. DoT Times Out While Plaintext DNS Works

**Symptom:** client reaches UDP/53 resolver yet cannot complete TLS on TCP/853.

**Checks:** routing, egress firewalls, DoT listener, NAT, proxies, MTU, TLS handshake, and ISP/network policies. If port 853 is blocked by Wi-Fi/ISP, strict mode rightly refuses resolution.

**Do not fix by enabling plaintext fallback by default** if policy mandates encryption; prefer an approved DoH resolver or proper network path.

### 18.2. DoH Returns HTTP Errors While TCP/443 Is Open

**Symptom:** HTTPS TCP connection opens, yet DoH client fails to resolve names.

**Checks:** exact endpoint URI, HTTP status, Content-Type, DNS message wireformat, RCODE, certificate, GET/POST support, proxy auth, and rate limits. Open TCP/443 only proves basic reachability, not a functioning DoH service.

### 18.3. Browser Reaches the Internet, Internal Apps Fail

**Possible cause:** browser uses public DoH lacking private zones, while OS/VPN uses the corporate resolver.

**Checks:** browser and OS DNS policies, split DNS, VPN suffixes/routes, caches, and actual active resolver. Do not blame API firewalls before confirming the app can resolve the hostname.

### 18.4. System Reports DNS Leaks Over VPN

**Checks:** which resolver queries actually reach, over which interface, at which timestamp; DNS caches and browser DoH settings; split tunneling and OS resolver priority; IPv6 vs. IPv4. HTTPS traffic to an external IP could belong to any app and does not prove DoH leakage.

### 18.5. DNSSEC Validation Returns SERVFAIL

**Possible cause:** invalid DNSSEC signatures/chain, upstream connectivity fault, or other resolver issues. Do not blame DoH/DoT solely because DNS returned SERVFAIL.

**Checks:** DNSSEC validation logs, authoritative data, resolver health, clocks, and upstream connectivity. TLS authentication of the resolver and DNSSEC validation are separate checks.

### 18.6. IDS Stops Displaying QNAMEs

**Explanation:** when DNS is encrypted and the sensor does not sit at a decryption point, DNS payloads are no longer readable in transit.

**Solution:** collect logs at managed resolvers or endpoints, deploy suitable DNS security telemetry, and protect logs via access control—never attempt indiscriminate user traffic decryption.

### 18.7. DoH/DoT Slower Than Expected

**Checks:** TLS connection reuse, resolver distance, cache hit rate, HTTP/2/3 support, DNS retries, DNSSEC validation latency, proxies/CDNs, IPv6 paths, packet loss, CPU, and resolver saturation. Do not attribute all latency to encryption overhead itself.

## 19. Practical Scenarios and Suggested Solutions

### Scenario A — Employee on Public Wi-Fi

A managed laptop uses strict DoT to a corporate resolver with proper certificate validation. Someone on the same Wi-Fi asks whether they can inspect DNS query names via packet capture.

**Hint:** without controlling the endpoint or decryption point, they cannot read DNS payloads inside the TLS session from packet capture alone. From a suitable vantage point, they may still observe metadata or disrupt connectivity; DoT does not guarantee anonymity or availability.

### Scenario B — Blocking Port 53 to Force Encrypted DNS

The firewall blocks outbound UDP/TCP 53 to the Internet, yet browsers still reach an external DoH resolver over HTTPS.

**Hint:** this does not mean the firewall is broken. DoH can run over 443 and look like regular HTTPS; admins must combine browser/OS policies, approved resolver lists, targeted egress controls, and endpoint telemetry.

### Scenario C — Internal Domains Fail to Resolve

After enabling browser secure DNS with a public resolver, an employee loses access to **api.corp.example** even though VPN is connected.

**Hint:** inspect split-horizon DNS, browser resolver overrides, search suffixes, and OS/VPN DNS. Point to the corporate resolver or proper internal resolution policy; never open direct unauthenticated access to DBs or internal apps because of a DNS failure.

### Scenario D — Resolver Certificate Error

A DoT client previously worked, then began rejecting connections right after a DNS server certificate rotation.

**Hint:** strict clients may be protecting you properly by rejecting an invalid cert. Check SNI, SANs, certificate chain, expiration, resolver hostname, and trust store; fix the endpoint/certificate properly rather than disabling verification.

### Scenario E — Public Resolver Logs Queries

A user switches from unencrypted local DNS to public DoH and assumes "nobody can see which domains I visit anymore."

**Hint:** on-path observers cannot easily read DNS payloads, yet the DoH resolver still receives every query. Destination websites, authoritative DNS, and network metadata also retain distinct visibility. Privacy depends on evaluating the resolver operator, logging, endpoint, and data policy.

### Scenario F — Invalid DNSSEC Despite Healthy DoH Connection

The DoH TLS handshake succeeds and HTTP responds, yet the validating resolver reports invalid DNSSEC for a signed domain.

**Hint:** these are independent layers. TLS authenticates communication with the resolver endpoint; it does not validate DNSSEC records. Inspect DNSSEC logs, authoritative chains, signatures, and root cause rather than disabling validation to hide the error.

### Scenario G — Guest Network with Captive Portal

A new device joins guest Wi-Fi, yet strict DoH cannot reach its endpoint before clearing the portal; the browser reports a DNS failure.

**Hint:** check portal requirements and bootstrap connectivity; use the OS's policy-governed captive-portal detection mechanism. Once portal authentication finishes, re-verify the DoH endpoint and prevent unintended plaintext fallback.

### Scenario H — SOC Loses DNS Queries in NIDS

After migrating all managed endpoints to DoT, the UDP/53 NIDS dashboard drops sharply.

**Hint:** reduced plaintext DNS at the sensor can be an expected outcome, not proof DNS traffic vanished. Shift visibility to resolver query logs, endpoint telemetry, TLS/DoT monitoring, and sensible privacy/retention controls.

## 20. Common Mistakes

1. **DoH or DoT is DNSSEC.** Channel encryption differs from DNS data authentication.
2. **DoH is unconditionally safe because it runs on 443.** HTTPS secures the channel to the endpoint; it does not prove the resolver is honest.
3. **DoT on 853 is definitely authenticated.** Establishing a connection does not mean strict certificate validation occurred.
4. **Encrypted DNS equals anonymity.** Resolvers and other observers still see queries or metadata.
5. **Enabling browser DoH means the whole machine uses DoH.** OS, VPN, apps, and containers may use separate resolvers.
6. **Blocking port 53 stops all external DNS.** DoH typically uses HTTPS/443, and other transports exist.
7. **Connecting to VPN forces all DNS through the tunnel.** Split tunnels, browser overrides, and IP versions can bypass it.
8. **Plaintext and encrypted DNS provide equal security under fallback.** Downgrades strip expected cryptographic protections.
9. **Permitting TCP/853 in the firewall proves system-wide encrypted DNS.** You must verify actual queries, TLS identity, and client policies.
10. **DoH GET exposes the URI to all network observers.** HTTPS protects the URI in transit; TLS termination points still see and may log it.
11. **DoH is always faster or slower than DoT.** Performance depends on caching, routing, TLS reuse, HTTP version, and resolvers.
12. **DNSSEC is unnecessary if DoH is enabled.** When verifying signed zone authenticity, DNSSEC remains valuable.
13. **One public resolver works for all private zones.** Split DNS and corporate policies require appropriate internal resolvers.
14. **Zero UDP/53 traffic means zero DNS leaks.** Queries can traverse DoH/DoT, IPv6, other interfaces, or caches.
15. **IDS must decrypt QNAMEs from DoH/DoT.** Outside TLS termination points, only metadata is legitimately visible.
16. **A single DoH endpoint suffices for availability.** You need HA, cert rotation workflows, redundancy, and DDoS controls.
17. **Ignoring IPv6.** A host may use IPv6 DNS resolvers or paths outside IPv4 rules.
18. **Retaining all DNS logs indefinitely.** DNS queries can be sensitive; enforce retention and access controls.
19. **Treating all external encrypted DNS as malicious.** Policies should rest on trust models and security objectives.
20. **Trusting a single test.** Verify DNS answers, TLS identity, path, fallback, and OS/browser/app consistency.

## 21. DoH and DoT Deployment Checklist

- [ ] Identify assets, threat models, and privacy requirements across client groups.
- [ ] Select trusted resolvers and document owners, operators, and logging policies.
- [ ] Configure DoT hostnames or DoH URIs alongside certificate/TLS validation.
- [ ] Define strict privacy, fallback, and resolver-failure behavior.
- [ ] Specify endpoint bootstrap and discovery mechanisms if used.
- [ ] Ensure split DNS/private zones work across LAN and VPN.
- [ ] Align policies across OS, browsers, apps, containers, and proxies.
- [ ] Test both IPv4 and IPv6, off-VPN paths, and alternate egress routes.
- [ ] Avoid equating DoH/DoT with DNSSEC; enable DNSSEC validation where needed.
- [ ] Protect edit rights for resolvers, certificates, browser policies, VPN DNS, and firewalls.
- [ ] Design HA/authenticated backup resolvers, health checks, and certificate rotation plans.
- [ ] Collect telemetry at resolvers/endpoints; account for NIDS blind spots on encrypted traffic.
- [ ] Monitor latency, cache hits, TLS errors, DNS RCODEs, fallback events, and resolver availability.
- [ ] Protect DNS query logs with RBAC, encryption, retention limits, and auditing.
- [ ] Test both public and private names, allow/deny cases, and certificate failures in a lab.
- [ ] Ensure DoH HTTP events are parsed down to DNS answers/RCODEs, not only HTTP status codes.
- [ ] Verify interactions with captive portals, proxies, CDNs, firewalls, WAFs, and DoS defenses.
- [ ] Maintain procedures for misconfigurations, downgrades, DNS leaks, and outages.
- [ ] Review settings whenever network, VPN, browser, cloud, DNS provider, or policy changes occur.
- [ ] Record end-to-end evidence of **client → TLS endpoint → resolver → DNS answer**.

## 22. Conclusion

**DoT** and **DoH** both use TLS to protect DNS contents along the hop from a client to an authenticated resolver. DoT typically uses **TCP/853**, whereas DoH transports DNS over **HTTPS**, typically on **443**. The main differences lie in framing, application integration, governance, and observability—not that DoH is inherently "stronger" than DoT or vice versa.

To deploy them effectively within **SECURITY_NETWORK_SECURITY**, combine **trusted resolver selection, certificate validation, anti-downgrade controls, DNSSEC validation where appropriate, split DNS/VPN alignment, firewall/egress policies, resolver logging, IDS/IPS monitoring, and infrastructure availability**. A successful design proves both that queries are protected in transit and that users reliably resolve the right services while meeting organizational security, privacy, and operational standards.
