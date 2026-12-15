# DNS in the Connection Flow

> **Module:** `SECURITY_NETWORK_SECURITY` · **Chapter:** TCP IP  
> In network security, DNS links name resolution with defensive layers such as network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, and monitoring. Understanding the DNS flow helps protect internal infrastructure, wireless networks, and cloud environments while distinguishing name-resolution failures from connectivity failures.

## Learning Objectives

After this lesson, learners will be able to:

1. Trace a domain name from an application through caches, recursive resolvers, and authoritative DNS servers to an IP address.
2. Distinguish DNS, TCP/QUIC, TLS, and HTTP during a service request.
3. Explain how records, TTLs, plain DNS, encrypted DNS, and DNSSEC affect connections.
4. Identify DNS threats, analyze logs/traffic, and design appropriate controls.
5. Use `dig`, `Resolve-DnsName`, and network tools to isolate faults.

## 1. Where Does DNS Fit in the TCP/IP Flow?

The **Domain Name System (DNS)** is a hierarchical system for looking up information associated with domain names. In web access flows, DNS is queried to translate `www.example.com` into reachable IP addresses. DNS **does not establish** TCP, QUIC, or TLS connections itself; it simply supplies data so the application can pick a target.

Suppose a user opens `https://www.example.com/`:

1. The browser parses the URL: protocol HTTPS, hostname `www.example.com`, and default port 443.
2. The application checks available resolution sources such as app caches, OS mechanisms, or DNS; exact order depends on platform.
3. If a lookup is needed, the client queries for `A` (IPv4), `AAAA` (IPv6), and possibly other service record types.
4. The resolver returns addresses or an error. The client chooses a suitable IP and may try IPv4 and IPv6 per application strategy.
5. The client opens TCP 443 and runs the TLS handshake for traditional HTTPS, or QUIC over UDP 443 for HTTP/3 when supported.
6. The client authenticates the service identity via TLS, then exchanges HTTP requests and responses.

**Core point:** DNS success does not guarantee server connection success. Routing, ACLs, firewalls, listeners, TLS, or the application itself can still fail.

### Typical Flow Diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Application
    participant S as Stub resolver / Cache
    participant R as Recursive resolver
    participant A as Authoritative DNS
    participant W as Web server
    C->>S: Look up IP for www.example.com
    alt Valid cache hit
        S-->>C: Cached result
    else Cache miss
        S->>R: Query A / AAAA
        alt Resolver cache hit
            R-->>S: Cached result
        else Fresh resolution needed
            Note over R,A: Follow root → TLD → zone delegation as needed
            R->>A: Query name and record type
            A-->>R: Authoritative records / answer
            R-->>S: Processed result
        end
        S-->>C: DNS result or error
    end
    opt Target address obtained
        C->>W: Establish TCP + TLS or QUIC + TLS
        W-->>C: Handshake response
        C->>W: HTTPS request
        W-->>C: HTTPS response
    end
```

This diagram is a logical model. Browsers may use dedicated DoH, HTTP connections may be reused, and resolvers may query multiple sources or run concurrent lookups. **Not every HTTP request triggers a new DNS query.**

## 2. Components Involved in DNS Resolution

| Component | Role | Things to Watch |
|---|---|---|
| **Application / stub resolver** | Receives hostname, initiates lookup or uses cached entries | Some browsers maintain private caches and DNS settings |
| **Recursive resolver** | Accepts queries, uses cache or queries other DNS servers, returns answer | Must restrict recursion access, monitor, and protect cache |
| **Root name server** | Directs to servers responsible for top-level domains | Normally does not hold a website's final IP |
| **TLD name server** | Directs to authoritative servers for `example.com`, `.vn`, etc. | Serves as a delegation link |
| **Authoritative name server** | Serves data for zones under its management | Must protect zone edit permissions and record updates |
| **DNS forwarder** | Forwards queries to another resolver per policy | Common in internal DNS, VPNs, hybrid cloud |
| **Multi-tier caches** | Store answers to reduce latency and queries | Stale caches can make clients see different IPs |

### Recursive vs. Iterative Queries

Clients normally send queries to a **recursive resolver** and wait for the result. If the resolver lacks a cached answer and does not forward upstream, it performs **iterative** queries:

- Query root to find servers for the `.com` TLD.
- Query TLD servers to find authoritative servers for `example.com`.
- Query authoritative servers for `www.example.com`.
- Follow `CNAME` aliases or related lookups if needed, then return the answer to the client.

Root and TLD servers primarily return **referrals** (delegation info). Because of caching, resolvers rarely traverse all tiers for every query. In enterprise networks, recursive resolvers may forward specific internal names to private forwarders.

### Common Record Types

| Record | Purpose | Connection Relevance |
|---|---|---|
| `A` | Name → IPv4 | Provides one or more destination IPs |
| `AAAA` | Name → IPv6 | Enables clients to connect over IPv6 |
| `CNAME` | Alias name → canonical target name | May require further resolution to obtain addresses |
| `NS` | Identifies DNS servers for a zone | Supports DNS delegation |
| `SOA` | Zone administrative info | Plays a role in negative response caching |
| `MX` | Mail exchange server | Used in email delivery flows |
| `TXT` | Text data | Commonly used for domain verification, SPF, etc. |
| `PTR` | IP → name in reverse DNS | Aids diagnostics; not absolute identity authentication |
| `SRV` | Service, host, port | Depends on application support |
| `HTTPS` / `SVCB` | Endpoint selection parameters, service protocols | Can supply ALPN and target info; does not replace TLS verification |
| `CAA` | Policy of CAs allowed to issue certificates | Ties to certificate issuance controls |
| `DNSKEY`, `DS`, `RRSIG` | DNSSEC components | Support authenticating DNS data integrity and origin |

Illustrative record example:

```dns
api.example.com.  300  IN  A     203.0.113.10
api.example.com.  300  IN  AAAA  2001:db8::10
```

`203.0.113.0/24` and `2001:db8::/32` are documentation ranges, not claims that those illustrative IPs are live services.

## 3. Dissecting a DNS Query and Response

When a client needs the IP for `api.example.com`, it crafts a query with:

- **QNAME:** queried name, e.g., `api.example.com`.
- **QTYPE:** record type requested, e.g., `A` or `AAAA`.
- **QCLASS:** usually `IN` (Internet).

The client may set the **RD** (Recursion Desired) flag requesting recursive resolution. On receipt, the resolver checks cache, resolves as needed, may perform DNSSEC validation, and returns a response. Responses carry a status code and sections such as `ANSWER`, `AUTHORITY`, and `ADDITIONAL`.

| Indicator | Meaning | Common Misinterpretation |
|---|---|---|
| `NOERROR` | Query reported no DNS error | Does not guarantee records of the asked type exist; may be `NODATA` |
| `NXDOMAIN` | Queried name does not exist per answering source | May result from asking the wrong resolver for an internal name |
| `SERVFAIL` | Server failed to complete processing | May stem from upstream, network, or DNSSEC validation failure |
| `AA` | Authoritative Answer | Does not itself prove data carries valid cryptographic signatures |
| `RD` / `RA` | Client requests / server supports recursion | `RA` does not mean every client is permitted |
| `TC` | Response truncated | May require retrying DNS over TCP for full data |
| `AD` | Resolver reports data was authenticated | Trust only when a proper trust relationship exists with the resolver/DNS channel |

When a record returns a `CNAME`, resolution may continue following the target name. When multiple `A`/`AAAA` records exist, clients choose among them per OS, network, and application policy. DNS can return multiple IPs without guaranteeing every IP is currently healthy.

## 4. UDP, TCP, and Encrypted DNS

Traditional DNS commonly uses **UDP 53** to minimize overhead. **TCP 53** is also a valid, standard part of DNS—for instance when UDP replies truncate, for administrative operations like zone transfers, or when client/server need reliable transport. Permitting only UDP 53 through a firewall can break valid queries.

**EDNS(0)** advertises extended capabilities and larger UDP payload sizes than classic DNS. Large replies may still encounter fragmentation or network blocks; when `TC=1` appears, examine DNS over TCP paths, firewall policies, and MTU.

| Mechanism | Typical Channel | Benefits | Limitations |
|---|---|---|---|
| Standard DNS | UDP/TCP **53** | Ubiquitous, broadly compatible | Query payloads are normally unencrypted |
| **DoT** – DNS over TLS | TLS/TCP **853** | Encrypts client ↔ resolver leg | Resolver still sees queries; must authenticate resolver |
| **DoH** – DNS over HTTPS | HTTPS, usually **443** | Protects DNS payloads inside HTTPS | Can bypass internal DNS policies if endpoints self-configure |
| **DoQ** – DNS over QUIC | QUIC/UDP **853** | DNS queries over encrypted QUIC channel | Practical support varies by deployment |

**DNSSEC** differs from the encryption protocols above: it lets validating resolvers verify origin authenticity and integrity of signed DNS data via a chain of trust. DNSSEC **does not encrypt** queried domain names and does not prevent an untrusted resolver from observing queries. Conversely, DoH/DoT protect the channel to the resolver yet do not make answers from a malicious resolver trustworthy. DNSSEC and DoH/DoT can be used together.

Traffic control note: DoH commonly runs on `443` like HTTPS. Port-only firewalls cannot distinguish arbitrary web connections from DoH. Combine browser/endpoint policy, approved resolver lists, appropriate logs, and network controls.

## 5. Caching, TTL, and Service IP Changes

In `api.example.com. 300 IN A 203.0.113.10`, `300` is the **TTL (Time To Live)** in seconds: compliant caches may retain the record while valid. Resolvers answering from cache decrement the remaining TTL.

Multiple cache layers exist: recursive resolvers, OS, applications, browsers, or network libraries, each with independent rules and caps. **Lowering TTL does not make every client switch IPs instantaneously:** some caches already hold older records, some apps keep existing TCP/QUIC connections open, and some systems cache independently.

Besides caching found data (**positive cache**), DNS performs **negative caching** for `NXDOMAIN` or empty-record (`NODATA`) responses per `SOA` rules. If you just created a previously nonexistent domain, clients may continue seeing cached negative answers.

When migrating endpoints:

1. Check TTLs and responses across all relevant resolvers.
2. Distinguish recently updated authoritative records from client-side cached data.
3. Check whether applications are reusing old persistent connections.
4. Confirm cutover completion only after testing both name resolution and application connectivity.

**DNS TTL differs from HTTP TTL/cache-control.** DNS TTL does not govern how long browsers cache images, CSS, or API responses.

## 6. DNS Combined with TLS, VPNs, and Network Segmentation

### 6.1 DNS Finds the Target, TLS Authenticates the Service

If an attacker feeds a client the wrong IP for `login.example.com`, the client may attempt connecting to that IP. However, in properly validated HTTPS, the TLS certificate must match the hostname the client intends to visit. An impostor server lacking a valid certificate normally causes the TLS handshake to fail or the browser to warn. **Never bypass certificate errors** to work around DNS issues.

**SNI** carries the hostname the client may send during the TLS handshake so the server selects the matching config; the TLS certificate is verified against the connection's hostname. HTTP `Host` or `:authority` headers handle application-layer routing. These concepts relate to yet do not replace DNS lookups. With ECH, network-level SNI visibility can change.

### 6.2 Split DNS and VPNs

**Split-horizon DNS** returns different answers for the same name depending on client/resolver and network context:

| Client | Resolver | `intranet.corp.example.com` |
|---|---|---|
| In office | Internal DNS | `10.20.30.40` |
| At home, VPN off | Public DNS | Likely `NXDOMAIN` |
| At home, VPN DNS configured properly | Internal DNS over VPN | `10.20.30.40` |

If a VPN provides routes to private networks yet clients still query public DNS, applications may receive `NXDOMAIN` even with the tunnel up. If a browser enables DoH to a public resolver, it can bypass internal DNS settings and **leak internal hostnames**. Conversely, if DNS returns the right private IP yet routing fails or firewalls block it, the fault lies on the network path.

### 6.3 Segmented Networks, Wi-Fi, and Cloud

Reference architecture:

```text
[User VLAN] -------DNS----> [Internal Resolver] ----> [Upstream DNS]
     |
     +-----------HTTPS----> [Firewall / Proxy] -----> [Applications]

[VPN client] ------DNS----> [Internal Resolver for corporate names]
[Cloud VPC/VNet] --forward-> [Internal DNS / private zone]
```

Restrict endpoints to managed resolvers where appropriate; recursive resolvers should serve only authorized sources. Firewall policies toward resolvers must cover **UDP/TCP 53**, designed encrypted DNS channels, and forwarding for internal names. Guest Wi-Fi, employee, management, and cloud workload zones may need distinct query and connection rights.

A DNS answer returning a private IP **does not grant access** to that IP. Segmentation, IAM, VPN, routing, and service protections still decide whether access succeeds.

## 7. DNS Threats

| Threat | Mechanism | Impact | Key Controls |
|---|---|---|---|
| **DNS spoofing / cache poisoning** | Injecting forged replies into client or resolver cache | Redirects connections to wrong target | Patched resolvers, query randomization/anti-spoofing, DNSSEC validation where supported |
| **Zone admin compromise** | Leaked credentials, API keys, or record-edit permissions | Unauthorized changes to `A`, `MX`, `NS`, etc. | MFA, least privilege, audit logs, and change control |
| **Rogue resolver / DNS hijacking** | Wi-Fi/router or malware alters resolver settings | Surveillance, tampered replies, resolution blocking | Endpoint DNS config management, network protections, trusted resolvers/channels |
| **DNS tunneling** | Encoding data into domain labels or DNS payloads | Malware C2, data exfiltration | Egress DNS restrictions, monitoring long/anomalous queries, endpoint investigation |
| **DNS rebinding** | Domain flips resolution from public IP to internal IP in exploitable conditions | Abuses app/browser to reach internal resources | Authenticate internal services, validate Host/Origin, limit rights, rebinding filters |
| **DNS reflection/amplification** | Open resolvers or DNS servers abused to send large replies to spoofed source IP | DDoS against victim | Disable open recursion, rate limiting, source anti-spoofing (BCP 38) |
| **Phishing/typosquatting** | Lookalike domain names mimicking official names | Credential theft, malware delivery | Malicious domain filtering, URL/certificate checks, account protection |
| **DNS leakage** | Internal queries sent to public resolvers or plaintext DNS | Exposes service names and access behavior | Proper split DNS, encrypted DNS where appropriate, VPN/DoH management |

**DNSSEC does not solve every risk**: it does not encrypt queries, does not stop a compromised legitimate admin from editing zone data and signing it validly, and does not protect users who voluntarily open a different phishing domain.

### Signals to Monitor

- Sudden spikes in `NXDOMAIN` or `SERVFAIL` across multiple endpoints.
- Numerous queries to random subdomains, unusually long labels, or suspiciously periodic beacons.
- Workstations querying unapproved resolvers or changing resolvers after joining Wi-Fi/VPN.
- Unexpected out-of-window changes to critical domain `A`/`NS`/`MX` records.
- Oversized DNS replies or sudden outbound response spikes on servers not intended for public recursion.

These signals are only **investigation leads**. CDNs, management agents, service updates, and legitimate software can create similar patterns. Always correlate firewall, IDS/IPS, endpoint logs, and change calendars before concluding an attack.

## 8. Practice: Observing the DNS Flow

Use an environment you are authorized to test. `example.com` is a documentation domain; actual IPs and TTLs depend on network, time, and resolver.

### 8.1 Linux/macOS with `dig`

```bash
# Query A record and view TTL via configured resolver
dig example.com A +noall +answer

# Query IPv6 and aliases if any
dig example.com AAAA +noall +answer
dig www.example.com CNAME +noall +answer

# Read status, flags, resolver, and query time
dig example.com A

# Compare TCP transport against standard DNS
dig +tcp example.com A

# Trace hierarchy; may fail if network blocks direct outbound DNS
dig +trace www.example.com
```

Illustrative answer snippet:

```text
;; ANSWER SECTION:
api.example.com.   300   IN   A   203.0.113.10
```

`300` is the TTL; the address is illustrative only. If `ANSWER SECTION` is absent, inspect `status` and other sections; `NOERROR` can accompany an empty answer for the queried record type.

### 8.2 Windows PowerShell

```powershell
# Query IPv4
Resolve-DnsName example.com -Type A

# Query IPv6
Resolve-DnsName example.com -Type AAAA

# View OS DNS cache
ipconfig /displaydns

# Basic query
nslookup example.com
```

`Resolve-DnsName` may differ from browsers using private DNS/caches. When comparing, note the **actual resolver**, network/VPN, protocol, and timestamp.

### 8.3 Packet Observation with Wireshark/tcpdump

```bash
# Run only on networks/hosts you are authorized to monitor
sudo tcpdump -ni any 'port 53 or port 853'
```

In Wireshark, the `dns` filter typically shows decodable DNS. For standard DNS, match query name, record type, source/dest addresses/ports, transaction ID, and timing to pair queries and replies. Never match packets **solely** by transaction ID when concurrent flows run.

DoT/DoQ typically appear on port 853 with encrypted payloads; DoH normally runs inside HTTPS 443 and will not expose queried names under standard `dns` or `port 53` filters. When investigating encrypted DNS, consult authorized resolver or endpoint logs.

### 8.4 Testing the Application After DNS Succeeds

```bash
curl -v https://example.com/
```

Observe the attempted IP, transport connection, TLS handshake, certificate verification, and HTTP status code. If DNS returns an IP yet TCP/QUIC times out, inspect routing/firewalls/listeners. If it connects yet the certificate is invalid, investigate hostname/certificate or TLS config. If HTTP `4xx` or `5xx` returns, diagnose application, proxy, and backend.

## 9. Isolating Failures by Layer

| Symptom | Priority Hypothesis | Next Check |
|---|---|---|
| `NXDOMAIN` | Name absent on queried resolver, wrong suffix, or split DNS | Verify name, resolver, zone, and VPN |
| `NOERROR` with no `A` | Name may have only other record types | Query `AAAA`, `CNAME`; check `NODATA` |
| `SERVFAIL` | Upstream failure, DNSSEC validation failure, or resolver error | Check resolver logs, query rights, DNSSEC chain |
| DNS timeout | DNS channel blocked, resolver down, connectivity loss | Check UDP/TCP 53, DoT/DoH, routes, and ACLs |
| Works on one network, fails on another | Split DNS, IPv4/IPv6, different resolvers or firewalls | Compare outputs and paths from each network |
| IP returned yet TCP/QUIC times out | Routing, NAT, firewall, or listener | Test IP/port connectivity, segmentation policy |
| TCP works yet TLS fails | Certificate, hostname, clock, SNI, or TLS interception | Read TLS handshake error; preserve cert validation |
| TLS works yet HTTP `4xx/5xx` | Access permissions or app fault | Check HTTP, reverse proxy, backend logs |
| DNS changed yet old IP still returned | Cache, TTL, reused persistent connections | Check resolver, remaining TTL, and old sessions |

Follow the diagnostic order: **hostname → resolver → DNS response/TTL → chosen IP → route → TCP/QUIC → TLS → HTTP**. Record timestamp, network, VPN state, tool, and actual IP used for accurate comparison.

## 10. Real-World Scenario: VPN Connected Yet Intranet Won't Open

**Context:** A remote employee opens `https://intranet.corp.example.com`. The VPN shows "Connected," yet the browser reports the domain cannot be found. The internal service is healthy at `10.20.30.40:443`.

Illustrative data:

```text
Host in office:
  DNS resolver = 10.20.0.53
  intranet.corp.example.com A = 10.20.30.40

Host at home after enabling VPN:
  Actual DNS resolver = public resolver
  intranet.corp.example.com A = NXDOMAIN
  Route to 10.20.30.40 exists
```

**Analysis:** The VPN established network routing, yet DNS queries still went to the public namespace, which has no intranet record. This is a resolver selection / split-DNS fault. If the OS queries internal DNS properly while the browser still fails, check whether the browser uses DoH or its own cache.

**Remediation:** Configure policy so `corp.example.com` uses internal DNS over the VPN, confirm the resolver serves VPN clients, and verify routing and firewalls to the service IP/port. Compare queries at both OS and browser levels and check resolver logs. Never publish internal records to the public Internet merely to mask a DNS configuration mistake.

**Self-check:**

1. If DNS returns `10.20.30.40` properly yet port 443 times out, what should be checked first?  
   *Routes, ACL/firewalls, listener, VPN, and IP/port reachability.*
2. If `Resolve-DnsName` succeeds while the browser still gets `NXDOMAIN`, what is a reasonable hypothesis?  
   *The browser is using DoH/a different resolver or cache.*
3. If TLS warns that the certificate does not match the hostname, should the warning be ignored?  
   *No. Inspect hostname, virtual host, and TLS certificate.*

## 11. Secure DNS Design Checklist

1. **Centralize resolver governance:** know whom clients in each VLAN, Wi-Fi, VPN, and cloud ask; grant recursion only to authorized clients.
2. **Restrict DNS paths:** govern UDP/TCP 53 and encrypted DNS per design; manage DNS policies in browsers and endpoints.
3. **Protect zones:** enforce MFA, least privilege, API key and zone transfer security, and change auditing.
4. **Verify authenticity:** enable DNSSEC validation where supported and monitor DNSSEC failures; never disable checks just to hide symptoms.
5. **Keep DNS and VPN aligned:** test split DNS, private zones, forwarding, and connectivity across internal/cloud networks.
6. **Monitor with context:** log response codes, resolver/zone changes, and query anomalies; correlate with firewalls, IDS/IPS, and endpoints.
7. **Test the target service too:** valid DNS is only one step; also verify routing, transport, TLS, and the application.

## Conclusion

In the TCP/IP connection flow, DNS provides target discovery. Operating systems and applications may involve multiple cache and resolver layers; after resolution, network, transport, TLS, and HTTP layers determine the actual outcome. Seeing every handoff clearly makes fault isolation sharper, prevents DNS abuse, and integrates DNS with firewalls, segmentation, VPNs, and IDS/IPS in a secure network architecture.

**Standard references for deeper study:** RFC 1034/1035 (DNS), RFC 2308 (negative caching), RFC 4033–4035 (DNSSEC), RFC 7858 (DoT), RFC 8484 (DoH), RFC 9250 (DoQ), RFC 9460 (SVCB/HTTPS).
