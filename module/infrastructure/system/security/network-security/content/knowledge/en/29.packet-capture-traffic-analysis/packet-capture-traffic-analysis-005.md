# Analyzing DNS Packets: Decoding Messages and Investigating Network Traffic

**DNS packet analysis** is the process of observing and decoding Domain Name System (DNS) messages to determine what name a client queried, how a resolver or authoritative server responded, what latency occurred, where failures arose, and which signals warrant further investigation. Because DNS typically precedes application connections to APIs, CDNs, SaaS, and internal services, DNS failures can masquerade as firewall, VPN, TLS, or application failures; anomalous DNS traffic can also signal C2, reconnaissance, or data exfiltration.

This lesson belongs to the **Packet Capture and Traffic Analysis** chapter of the **SECURITY_NETWORK_SECURITY** module. This knowledge supports network segmentation, firewalls, VPNs, IDS/IPS, connection validation, DNS protection, cloud infrastructure, and building **observable and verifiable** secure network architectures.

**Limitations:** DNS packets do not reveal TLS session contents, do not prove a domain was actually contacted after resolution, and are not always visible when clients use caching or encrypted DNS. `.example` domains and documentation address ranges are illustrative only, not real measurements. Practice solely on authorized PCAPs or lab networks; never capture others' traffic and never share PCAPs containing sensitive data.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish stub clients, recursive resolvers, authoritative servers, caches, queries, and responses.
2. Locate DNS payloads within Ethernet/IPv4/IPv6/UDP/TCP and recognize when payloads are encrypted.
3. Read the **12-byte DNS header**, transaction ID, flags, and section counts.
4. Understand Question, Answer, Authority, Additional; QNAME/QTYPE/QCLASS; and RR NAME/TYPE/CLASS/TTL/RDLENGTH/RDATA.
5. Identify name compression pointers and A/AAAA, CNAME, NS, SOA, MX, TXT, PTR, SRV, SVCB/HTTPS, and DNSSEC records.
6. Match queries/responses, calculate observed latency, and distinguish retries, timeouts, NXDOMAIN, NOERROR/NODATA, and SERVFAIL.
7. Analyze EDNS(0), OPT pseudo-RRs, UDP payload size, TC bit/TCP fallback, and fragmentation.
8. Understand what DNSSEC flags/records can and cannot prove.
9. Use Wireshark, tcpdump, and TShark within lab scope, distinguishing capture filters from display filters.
10. Identify visibility limits for DNS-over-TLS (DoT), DNS-over-HTTPS (DoH), and DNS-over-QUIC (DoQ).
11. Correlate DNS with flow logs, firewalls, IDS/IPS, proxies, endpoints, and cloud audits with proper provenance.
12. Build test matrices, dashboards, checklists, and DNS incident investigation runbooks.

## 2. Where Does DNS Operate?

When an application accesses `api.orders.example`, it may query A/AAAA records and receive multiple IPs, CNAME aliases, or an error. A resolver may answer from cache, query a forwarder, or perform iterative resolution across the DNS hierarchy.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Recursive Resolver
    participant C as Cache
    participant NS as Authoritative DNS
    A->>R: Query A api.orders.example
    R->>C: Lookup cache
    alt Valid cache hit
      C-->>R: Unexpired RRset
    else Cache miss
      R->>NS: Resolution steps (simplified)
      NS-->>R: Answer / negative / referral
      R->>C: Cache per policy
    end
    R-->>A: DNS response
    A->>A: Open separate connection if valid
~~~

**Capturing on client→resolver does not by default capture resolver→authoritative queries.** Conversely, upstream captures may show the forwarder's IP rather than the original application. A DNS response returning success does not guarantee subsequent TCP/TLS connections to that address will succeed.

### 2.1. Evidence Table

| Question | What DNS Packets Can Tell You | What Cannot Yet Be Concluded |
|---|---|---|
| What name did the client query? | QNAME/QTYPE when plaintext | End-user identity behind NAT/cache |
| What did the server answer? | Answer RRs, RCODE, TTL | Which record the application actually used |
| Was the response slow? | Query–response time delta at sensor | That the entire app slowdown is DNS |
| Is the domain trustworthy? | Presence of DNSSEC data/flags | Validated unless trust evidence exists |
| No query seen? | No packet in capture | That DNS wasn't used (cache/DoH/other path) |
| Saw NXDOMAIN? | RCODE=3 at observation point | That name doesn't exist in every split-horizon view |

## 3. DNS Across Transport Layers

Traditional DNS typically runs over **UDP/53**, while also using **TCP/53** where appropriate. Port numbers alone do not prove a packet is valid or strictly DNS.

### 3.1. DNS Over UDP

~~~text
Link-layer header (Ethernet/VLAN or other link type)
  -> IPv4/IPv6 header
  -> UDP header (source/destination port, length, checksum)
  -> DNS message:
       12-byte header
       Question section
       Answer section
       Authority section
       Additional section
~~~

On container veths, loopbacks, VPN tunnels, or cloud captures, link-layer headers may differ from Ethernet. IPv4 options, IPv6 extension headers, and VLAN tags shift offsets; **never use fixed offsets from frame start** to decode DNS.

### 3.2. DNS Over TCP

~~~text
TCP byte stream:
    [2-byte DNS message length, network order]
    [DNS message of exact declared byte length]
    [optionally followed by another length-prefixed DNS message]
~~~

**TCP can split one DNS message across multiple segments** or carry multiple messages in one stream. Wireshark/TShark require proper stream reassembly; one TCP packet does not equal one complete DNS message.

### 3.3. Common Ports

| Transport | Common Port | Plaintext DNS Visibility |
|---|---|---|
| DNS over UDP | UDP/53 | Yes, if capture sees payload and message is unencrypted |
| DNS over TCP | TCP/53 | Yes, with proper reassembly |
| DNS over TLS (DoT) | TCP/853 | No, without authorized decryption |
| DNS over HTTPS (DoH) | HTTPS usually TCP/443, optionally HTTP/3 | No, if only TLS/QUIC encrypted packets are visible |
| DNS over QUIC (DoQ) | UDP/853 per DoQ design | No, without authorized decryption |
| DNS inside tunnel/VPN | Tunnel-dependent | Outer taps usually hide inner payload |

**Nonstandard ports and DNS relays/proxies can exist.** Use protocol decoding, metadata, and endpoint configs rather than relying solely on port numbers.

## 4. DNS Wire Format: 12-Byte Header

| Offset from DNS Message Start | Length | Field | Meaning |
|---|---:|---|---|
| 0–1 | 2 bytes | ID | 16-bit transaction identifier |
| 2–3 | 2 bytes | Flags | QR/opcode/AA/TC/RD/RA/Z/AD/CD/RCODE |
| 4–5 | 2 bytes | QDCOUNT | Number of questions |
| 6–7 | 2 bytes | ANCOUNT | Number of answer records |
| 8–9 | 2 bytes | NSCOUNT | Number of authority records |
| 10–11 | 2 bytes | ARCOUNT | Number of additional records |

Multi-byte fields in the basic DNS header use **network byte order (big-endian)**. Source/destination IPs and ports reside in outer IP/transport headers, not in the DNS header.

### 4.1. Flags Bit Layout

~~~text
Bits in DNS 16-bit flags:
  QR    OPCODE      AA TC RD RA Z AD CD   RCODE
  1     4 bits      1  1  1  1  1  1  1    4 bits
 +---+------------+--+--+--+--+--+--+--+-----------+
 |QR | OPCODE     |AA|TC|RD|RA|Z |AD|CD|   RCODE   |
 +---+------------+--+--+--+--+--+--+--+-----------+
 15  14 ... 11   10  9  8  7  6  5  4    3 ... 0
~~~

Bits **AD/CD** are defined by DNSSEC extensions; do not treat all 3 bits after RA as reserved under current standards. Extended response codes can use EDNS OPT for upper bits.

### 4.2. Query Example

A standard query typically has:
- ID: 16-bit value for transaction correlation.
- QR=0, opcode=0.
- RD=1 when the client wants the resolver to perform recursion.
- QDCOUNT=1.
- ANCOUNT=NSCOUNT=0.
- ARCOUNT=0 or >0 if EDNS OPT and other options are present.

This is a **common pattern**, not universal for all messages: DNS also has UPDATE, NOTIFY, AXFR, and extensions.

## 5. Interpreting Flags and Response Codes

| Field/Flag | Meaning | Pitfall to Avoid |
|---|---|---|
| **QR** | 0=query, 1=response | Does not prove the network packet reached the app |
| **OPCODE** | Operation type, 0=QUERY | Not QTYPE |
| **AA** | Server returns authoritative answer per semantics | Not DNSSEC validation |
| **TC** | Truncated message | May trigger TCP fallback |
| **RD** | Recursion Desired | Does not prove a cache miss |
| **RA** | Recursion Available | Does not prove response came from iterative lookup |
| **Z** | Reserved bit in current layout | Do not lump together with AD/CD |
| **AD** | Authenticated Data per validator semantics | Not trustworthy alone over insecure stub paths |
| **CD** | Checking Disabled request semantics | Does not mean transport is protected |
| **RCODE** | Response Code | 0 does not prove desired record exists |

### 5.1. Common RCODEs

| Code | Name | Interpretation |
|---:|---|---|
| 0 | NOERROR | No DNS error in header; may contain Answer or NODATA |
| 1 | FORMERR | Message format error |
| 2 | SERVFAIL | Server failed to process; could be upstream/validation/policy |
| 3 | NXDOMAIN | Queried name does not exist in corresponding context/view |
| 4 | NOTIMP | Operation not implemented |
| 5 | REFUSED | Server refused by policy |
| 16 | BADVERS (EDNS) | Unsupported EDNS version per extended RCODE |
| Other | Extended RCODE | Inspect EDNS OPT and relevant spec |

**Never automatically blame SERVFAIL on DNSSEC errors.** Causes include upstream timeouts, resolver overload, forwarding failures, validation, or server-side bugs. Separating them requires resolver logs/counters and query context.

## 6. Four Sections of a DNS Message

| Section | Counted By | Usually Contains |
|---|---|---|
| Question | QDCOUNT | QNAME, QTYPE, QCLASS |
| Answer | ANCOUNT | Direct answer RRs, possibly CNAMEs |
| Authority | NSCOUNT | NS referrals, SOA in negative responses, DNSSEC metadata |
| Additional | ARCOUNT | Glue records, OPT pseudo-RR, and auxiliary info |

**OPT is not an ordinary zone record** and does not use TTL as a standard RR. `ANCOUNT=3` does not mean three IP addresses: inspect the **TYPE of each RR**.

### 6.1. Referrals and Glue

A recursive resolver querying a parent zone may receive NS records in Authority and glue A/AAAA in Additional to locate delegated nameservers. A referral is **not** the final answer for an application name.

### 6.2. Signs of Parsing Errors

If the header declares `ANCOUNT=2` yet only 1 record decodes:
- Was the packet cut by capture snaplen?
- Is the DNS message genuinely truncated/malformed?
- Is there an invalid compression pointer?
- Is TCP reassembly missing segments?
- Does the decoder lack support for an RR type/EDNS?
- Is the link-layer offset wrong due to VLAN/tunnel?

Never alter bytes to force a parse to PASS; preserve raw evidence and report incomplete/malformed records.

## 7. QNAME, QTYPE, and QCLASS

**Question** contains the length-prefixed label name, 16-bit QTYPE, and 16-bit QCLASS. Example wire encoding of `api.example.`:

~~~text
03 61 70 69 07 65 78 61 6d 70 6c 65 00
^  a  p  i  ^  e  x  a  m  p  l  e  root
3-byte label  7-byte label               zero-length label
~~~

Names are encoded with **each label's length**, without literal dots between labels. An ordinary label is at most 63 octets; total wire-format name length including labels and terminal root is 255 octets per DNS standards.

### 7.1. Common QTYPEs

| QTYPE/RR TYPE | Number | Role |
|---|---:|---|
| A | 1 | IPv4 |
| NS | 2 | Name server |
| CNAME | 5 | Canonical alias |
| SOA | 6 | Zone authority metadata |
| PTR | 12 | Reverse lookup |
| MX | 15 | Mail server preference |
| TXT | 16 | Text data |
| AAAA | 28 | IPv6 |
| SRV | 33 | Service priority/weight/port/target |
| OPT | 41 | EDNS pseudo-RR, not an ordinary zone record |
| DS | 43 | DNSSEC delegation signer |
| RRSIG | 46 | DNSSEC signature |
| NSEC | 47 | DNSSEC denial proof |
| DNSKEY | 48 | DNSSEC public key material |
| NSEC3 | 50 | DNSSEC hashed denial proof |
| SVCB | 64 | Service binding |
| HTTPS | 65 | HTTPS service binding parameters |

**`QTYPE=ANY` (255)** does not guarantee the server returns every record for a name; response and policy depend on server/standard.

### 7.2. QCLASS

Most Internet DNS uses **IN (1)**. Never confuse CLASS with TYPE. Certain messages/methods have specialized uses; rely on decoders and protocol specs.

### 7.3. Case Sensitivity and 0x20 Randomization

DNS name matching is normally case-insensitive; some resolvers randomize QNAME case as an extra defense when matching responses. Differing letter case does not mean a different domain. However, raw QNAME helps verify transaction consistency. Never treat this as a replacement for DNSSEC, randomized source ports, or authenticated transport.

## 8. Name Compression and Compression Pointers

Repeated names in Answer/Authority can be **compressed via pointers** to save message space.

~~~text
c0 0c
^^ ^^
High bits 11 indicate pointer; low 14 bits give offset 12
Offset is from start of DNS message, not Ethernet frame
~~~

Pointer `C0 0C` usually points to QNAME immediately following the 12-byte header in standard layout. It is not a 192-byte label.

### 8.1. Why Do Pointers Cause Parser Bugs?

- Offset exceeds message/capture bounds.
- Self-referential pointer or pointer loop.
- Confusing encoded length with decompressed name length.
- Computing offset from the TCP length prefix instead of the start of the DNS message.
- Ignoring RDLENGTH when RDATA contains multiple fields.
- Assuming every record type permits name compression in every field.

A safe decoder requires **bounds checks, cycle detection, expansion depth/name length limits, and exact record-specific parsing**.

## 9. Resource Records (RRs) and TTL

A typical RR consists of:

~~~text
NAME
TYPE       16 bits
CLASS      16 bits
TTL        32 bits
RDLENGTH   16 bits
RDATA      RDLENGTH octets, format depends on TYPE
~~~

For instance, A has 4-byte RDATA; AAAA has 16 bytes; CNAME points to a domain name; MX has preference + exchanger; TXT holds length-prefixed text strings; SVCB/HTTPS hold structured parameters.

### 9.1. What Does TTL Tell You?

- TTL is measured in seconds per caching semantics.
- Cached responses may return a lower TTL than original.
- `TTL=0` requests no caching under applicable rules.
- Differing TTLs across RRs are not inherently abnormal.
- High TTL **does not prove trustworthiness**, and low TTL does not automatically mean malicious.
- Applications/OS/caches may enforce custom TTL handling; never infer full client lifetime from a single packet.

### 9.2. Decoded Response Example

~~~text
Question: api.orders.example. IN A
RCODE: NOERROR
Answer:
  api.orders.example.  60  IN CNAME edge.orders.example.
  edge.orders.example. 120 IN A     198.51.100.25
  edge.orders.example. 120 IN A     198.51.100.26
ANCOUNT: 3
~~~

Names/IPs belong to documentation ranges. The three answer records here comprise **one alias and two IPs**, not three IPs.

## 10. RR Types and Investigative Meaning

| RR TYPE | What Can Be Seen | What Should Not Be Inferred |
|---|---|---|
| A/AAAA | Returned addresses and TTL | Client definitely connected to each IP |
| CNAME | Alias chain | HTTP redirect |
| NS | Delegation/referral | Lookup finished |
| SOA | Zone metadata/negative caching | Enumerates all domains in zone |
| TXT | Policy/verification/text strings | Long TXT definitely means exfiltration |
| PTR | Reverse name | Verified host identity |
| MX | Mail destination candidates | Email was actually sent |
| SRV | Target/port/priority/weight | App actually called the endpoint |
| CAA | CA issuance policy | Active certificate is valid |
| SVCB/HTTPS | Service/protocol hints/parameters | TLS connection succeeded |
| DNSKEY/DS/RRSIG | Data required for DNSSEC | Validation passed |
| NSEC/NSEC3 | Authenticated denial proof if validated | Name absent in all DNS views |
| OPT | EDNS negotiation/extended metadata | Ordinary Answer RR with cache TTL |

### 10.1. CNAME and DNAME

CNAME aliases an owner name, whereas DNAME provides redirection semantics for an entire subtree. Resolvers may synthesize CNAMEs from DNAME. When analyzing, check **TYPE** rather than assuming every alias stems from an explicit CNAME record.

### 10.2. Parallel A/AAAA Queries

A dual-stack client may query A and AAAA almost simultaneously. Two different QTYPEs are not retries by default. DNS packets also do not show whether the client subsequently chose IPv4 or IPv6; correlate with flow/TCP/TLS packets.

## 11. Correlating Query–Response Pairs and Measuring RTT

Correlate by **DNS ID + outer tuple + QNAME/QTYPE/QCLASS + time window + observation point**. The ID is only 16 bits and can repeat; never correlate by ID alone.

~~~text
08:00:00.100 10.24.8.15:53021 -> 10.24.0.53:53
             ID=0x4a91 QR=0 QTYPE=A QNAME=api.orders.example.

08:00:00.129 10.24.0.53:53 -> 10.24.8.15:53021
             ID=0x4a91 QR=1 RCODE=NOERROR ANCOUNT=2

Observed delta = 29 ms
~~~

**29 ms is elapsed time at the capture point**, potentially including network, cache, and resolver work; it does not equal authoritative query latency. Sensor clocks, direction, NIC offloads, and packet duplication affect accuracy.

### 11.1. Retries

- Client may retry the same resolver with same/different ID/port.
- Client may fail over to another resolver after timeout.
- A DNS response may arrive after a retry was sent.
- TCP fallback after TC=1 is a logical continuation, not necessarily a new name lookup.
- Resolver cache refresh/prefetch can generate upstream queries on a different cadence from clients.
- NAT/proxies may rewrite source ports and transaction IDs.

Never immediately label a duplicate query an attack; distinguish **network loss, retransmission, application retry, and transaction collision**.

### 11.2. Unmatched Responses

A response lacking a matching query in the file can result from the query preceding capture start, truncated pcap, one-way filter, UDP loss, asymmetric routing, NAT, or anomalous traffic. Record **unmatched** before assuming spoofing/cache poisoning.

## 12. Recursion, Forwarding, Caching, and Split-Horizon

A **stub resolver** normally queries a configured recursive resolver. The recursive resolver can answer from cache, forward upstream, or perform iterative resolution across root/TLD/authoritative servers.

### 12.1. RD and RA

- `RD=1`: client requests recursion.
- `RA=1`: server announces recursion capability.
- A response with `RA=1` does not prove a cache miss.
- `AA=1` appears in authoritative replies; AA does not equal DNSSEC authentic data.
- Cache hits need not generate root/TLD queries in the same time window.

### 12.2. Referrals and Glue

~~~mermaid
flowchart TD
    S[Stub client] --> R[Recursive resolver]
    R --> T[Parent/root/TLD chain]
    T -->|Authority NS referral| R
    T -.Glue A/AAAA when applicable.-> R
    R --> A[Authoritative server]
    A -->|Answer/negative response| R
    R --> S
~~~

A referral holds NS records and may include **glue** in Additional. Glue helps locate nameservers during delegation, without replacing authoritative answers. DNS delegation involves complex bailiwick rules, so never assume a glue address is trustworthy just because it sits in Additional.

### 12.3. Split-Horizon DNS

One hostname can return private addresses to corporate/VPN resolvers and public addresses to Internet resolvers. Comparing packets requires **client location, resolver, DNS zone/view, VPN state, and timestamp**; differing answers alone do not prove DNS hijacking.

### 12.4. Multiple Cache Layers

Applications, OS stubs, node-local DNS, CoreDNS, DNS forwarders, and recursive servers all cache. Captures inside a Pod see queries to local resolvers; upstream captures see the forwarder's source IP. Attributing to a Pod/user requires supplementary logs/mappings, not raw upstream IPs.

## 13. NXDOMAIN, NOERROR/NODATA, SERVFAIL, and Negative Caching

A frequent cause of misdirected DNS investigations is **conflating every response without A/AAAA with NXDOMAIN**.

### 13.1. Distinguishing States

| Outcome | How Packet May Look | Proper Interpretation |
|---|---|---|
| **NOERROR + A/AAAA** | RCODE=0, Answer has requested record type | RR satisfies query at observation point |
| **NOERROR / NODATA** | RCODE=0, Answer lacks requested type, Authority may carry SOA | Name exists in this view but lacks requested type (or equivalent) |
| **NXDOMAIN** | RCODE=3, Authority may carry SOA/NSEC(3) | Queried name does not exist per response/context |
| **SERVFAIL** | RCODE=2 | Resolver/server failed processing; root cause unknown |
| **REFUSED** | RCODE=5 | Server refused per policy or condition |
| **FORMERR** | RCODE=1 | DNS message deemed malformed |
| **Timeout/no response** | Only query seen, or pcap lacks reply | Not an RCODE; inspect path/capture |

### 13.2. Negative Caching

Resolvers cache negative answers per DNS negative caching rules; SOA/TTL govern **cache duration** per standards and policy. Never assume negative answers persist forever or that clients always re-query immediately. Per RFC 2308, negative caching TTL relates to the **minimum of SOA.MINIMUM and SOA TTL** under negative response semantics; implementations apply caps and tuning.

### 13.3. SOA Is Not an A Answer

Querying A and receiving Authority SOA with RCODE=0 and no A RR typically indicates **NODATA**. Do not treat seeing SOA as proof the zone does not exist. With DNSSEC, NSEC/NSEC3 provide verifiable denial proofs during validation.

### 13.4. Follow-Up Questions

- Is the name wrong/unpublished or is AAAA simply absent?
- Did the query reach the resolver for the right split-horizon view?
- Has the negative cache expired since the zone update?
- Is a resolver policy returning NXDOMAIN, REFUSED, or a sinkhole address?
- Did a DNSSEC validation failure cause SERVFAIL?
- Was the response from authoritative, forwarder, or local cache?

**Record timestamp, resolver, QNAME, QTYPE, RCODE, Authority SOA, and TTL**, rather than pasting a single Wireshark summary screenshot.

## 14. UDP, TCP Fallback, and DNS Response Size

DNS uses UDP efficiently for small queries, yet **TCP/53 is a normal, mandatory part** of modern DNS ecosystems. Never block TCP/53 assuming DNS is "UDP only."

### 14.1. When Is TCP Needed?

- Response truncated with **TC=1**, prompting client/resolver retry.
- Large replies such as certain DNSSEC RRsets.
- Zone transfers (AXFR) over TCP or standard protocol needs.
- Client/resolver choosing TCP for reliable message delivery or policy.
- DNS messages exceeding usable UDP sizes / avoiding fragmentation.

### 14.2. Typical Fallback Flow

~~~mermaid
sequenceDiagram
    participant C as DNS Client
    participant S as DNS Resolver
    C->>S: UDP/53 query
    S-->>C: UDP response TC=1 (truncated)
    C->>S: TCP SYN/ACK/handshake
    C->>S: TCP/53 length-prefixed DNS query
    S-->>C: TCP/53 full DNS response
~~~

This is **illustrative behavior**, without guaranteeing every client implements it identically or reuses transaction IDs/ports. Inspect TCP firewalls, stateful ACLs, SYN/ACK/resets, and stream reassembly when fallback fails.

### 14.3. TCP Length Prefix

If a DNS-over-TCP message is 45 bytes long, the 2-byte prefix is **`00 2d`** (45 decimal), followed by **DNS ID**. When reading hex, never confuse the length prefix with the 2-byte ID. One DNS TCP stream can carry multiple messages and pipelining depending on implementation.

### 14.4. Do Not Confuse Capture Truncation with the TC Bit

- **TC=1:** flag in the DNS header set by the server per protocol semantics.
- **Capture truncated:** sensor recorded fewer bytes due to snaplen/file corruption.
- **IP fragmented:** packet split into fragments on the network.
- **TCP segmented:** one DNS message split across multiple TCP segments.

These are four separate phenomena with distinct diagnostics.

## 15. EDNS(0) and the OPT Pseudo-Resource Record

**Extension Mechanisms for DNS (EDNS)** extends traditional DNS limits and control fields. EDNS(0) is normally represented by an **OPT pseudo-RR TYPE=41 in Additional**.

### 15.1. What Is Special About OPT?

| OPT Wire-Format Field | Interpretation |
|---|---|
| NAME | Root name (zero-length) |
| TYPE | 41 (OPT) |
| CLASS | UDP payload size advertised by sender per EDNS semantics |
| TTL, upper bytes | Extended RCODE, EDNS version, flags (including DO) |
| RDLEN | Length of options data area |
| RDATA | List of EDNS options as code/length/value |

Tools display OPT TTL subfields as **Extended RCODE, Version, Flags**; do not treat them as a zone RR cache TTL.

### 15.2. UDP Payload Size

Most applications use EDNS to advertise receivable UDP response sizes. Values like **1232 bytes** are widely chosen to reduce fragmentation risk over minimum IPv6 path MTUs under specific assumptions, yet **it is not mandatory for every environment/path**. Check resolver versions, device MTU, and policies; EDNS does not immunize against packet loss.

### 15.3. The DO Bit

**DO (DNSSEC OK)** in EDNS flags indicates the client wants DNSSEC-related records per semantics; **`DO=1` does not mean the response was cryptographically validated**. Validation depends on the resolver/client and chain of trust. Determining DNSSEC usage requires separating DO (capability/request) from AD/CD (signals/intent) and cryptographic validation evidence.

### 15.4. Extended RCODE

The lower 4 RCODE bits in the header combine with the extended portion in OPT to represent higher RCODEs, such as EDNS BADVERS. Reading only the lower 4 bits can misclassify an EDNS error as NOERROR. Wireshark normally shows the combined response code; manual decoding must inspect OPT.

### 15.5. Common EDNS Options

- **DNS Cookies:** help verify client/server context and mitigate certain spoofing/amplification vectors where supported; do not replace DNSSEC/mTLS.
- **EDNS Client Subnet (ECS):** supplies an address prefix for routing/CDN decisions; introduces privacy and cache-partitioning trade-offs.
- **EDNS Padding:** pads message sizes where supported, useful over encrypted DNS transports.
- **NSID:** supplies a server identifier for diagnostics.
- Other options per standards/vendors and versions.

**Do not treat every unknown EDNS option as an attack**; check registries/implementations and validate RDLEN/option lengths.

## 16. MTU, Fragmentation, and "DNS Fails Only on Large Answers"

Some DNSSEC responses are larger than typical queries. When a path suffers fragment loss, firewall drop policies, or mismatched EDNS sizes, clients experience **small A queries working while large DNSSEC/HTTPS/TXT responses time out**.

### 16.1. Packet-Level Identification

1. Check whether the query includes **EDNS OPT** and its advertised UDP payload size.
2. Check response length, TC flag, and transport.
3. Check IP fragmentation fields (IPv4 MF/fragment offset or IPv6 Fragment Header).
4. Check for **missing fragments** or IP reassembly warnings in the capture.
5. Check whether TCP fallback occurs after TC=1.
6. Correlate firewalls, VPN/tunnel MTU, PMTUD, and ICMP errors.
7. Check whether the capture point sits before or after fragmentation/drops.
8. Avoid concluding from a single packet when viewing incomplete fragments.

### 16.2. MTU and Encrypted Protocols

DNS-over-HTTPS/QUIC use different framing and encryption from UDP DNS; MTU/fragmentation or QUIC path faults will not surface as a DNS TC bit. Analyze at the proper layer and transport. Never simplify into "set buffer to 65535 on every resolver" without checking the path.

### 16.3. Changes Require Testing

Lowering advertised EDNS UDP size, enabling TCP fallback, or updating firewall rules can fix issues, yet must be measured for **latency, CPU, path behavior, TLS/HTTP3 compatibility, and security policy**. Changes need a config owner, testing, and rollback.

## 17. DNSSEC: Which DNS Packets Serve as Evidence?

**DNSSEC** uses digital signatures and a chain of trust to authenticate the origin/integrity of signed and validated DNS RRsets. DNSSEC **does not encrypt domain names** and **does not grant application authorization**.

### 17.1. Key Records

| Record | Role |
|---|---|
| **DNSKEY** | Zone public keys |
| **DS** | Hash/identifier linking delegation to child zone's DNSKEY |
| **RRSIG** | Signature over an RRset with validity/algorithm metadata |
| **NSEC/NSEC3** | Verifiable proof of non-existence per mechanism |
| **CDS/CDNSKEY** | Supports certain trust-chain automation workflows when used |

### 17.2. Conceptual Validation Flow

~~~mermaid
flowchart TD
    ROOT[Trusted Root Anchor] --> DS[Parent DS]
    DS --> KEY[Child DNSKEY]
    KEY --> SIG[RRSIG on RRset]
    SIG --> RES{Cryptographic validation}
    RES -->|Pass| SEC[Secure answer under trust policy]
    RES -->|Fail| BAD[Validation failure / bogus]
    RES -->|No chain or unsupported case| INDET[Insecure / indeterminate as applicable]
~~~

Secure/Insecure/Bogus/Indeterminate carry validator-defined semantics. **In a single packet**, seeing RRSIG or DS **does not prove validation PASSED**; it requires a valid chain of trust, accurate clocks, and cryptographic verification by a trusted validator.

### 17.3. AD and CD in Investigations

- **AD=1:** a resolver signals Authenticated Data per semantics; trust this signal only across properly protected paths/trust boundaries.
- **CD=1:** client requests checking disabled per standard; responses may differ when validation fails.
- **SERVFAIL:** some DNSSEC validation failures yield SERVFAIL, yet **SERVFAIL has many other causes**.
- **DO=1:** requests DNSSEC data; does not mean validation PASSED.

### 17.4. What DNSSEC Does Not Guarantee

DNSSEC does not:
- Encrypt DNS queries.
- Stop a signed domain from serving malicious IPs if the zone operator/credentials are compromised.
- Authenticate end users or API permissions.
- Replace TLS server certificate verification.
- Guarantee every resolver/client validates properly.

## 18. Encrypted DNS: DoT, DoH, and DoQ

Not every DNS query's QNAME is directly readable from network captures.

| DNS Type | Common Transport | Passive Sensor Typically Sees | Hidden When Encrypted |
|---|---|---|---|
| **Plain UDP/TCP DNS** | UDP/TCP 53 | DNS header, QNAME, RCODE, RRs if payload intact | Not applicable for plaintext DNS |
| **DoT** | TLS over TCP/853 | IP/port, timing, TLS metadata when visible | DNS message inside TLS |
| **DoH** | HTTPS usually TCP/443 or HTTP/3 | IP/port, TLS/QUIC metadata per visibility | HTTP DNS request/response bodies, QNAME |
| **DoQ** | QUIC over UDP/853 per DoQ spec | Limited IP/UDP/QUIC metadata | DNS message inside QUIC encryption |
| **VPN tunnel** | IPsec/WireGuard/other | Outer endpoints, bytes, timing | Inner DNS traffic at outer sensor |

### 18.1. Encrypted DNS Is Not Malicious by Default

DoT/DoH/DoQ protect privacy and reduce eavesdropping on untrusted networks. The security question is whether **the resolver is approved, where policy is enforced, and whether endpoint telemetry suffices**, not "all encrypted DNS is malicious."

### 18.2. How to Analyze Without Plaintext Payloads

- Check endpoint resolver settings, network policies, and flow logs.
- Collect telemetry from **approved resolvers** or applications/endpoints at authorized decryption points.
- Use authorized DNS query logs, private endpoints, or proxy auth metadata.
- Never guess QNAME from a shared CDN IP or visible SNI when evidence is insufficient.
- Never demand disabling TLS verification or stealing secrets just to read plaintext.
- For HTTP/3 DoH, remember requests traverse QUIC—not all port 443 traffic is TCP.

### 18.3. SNI and HTTPS Hostnames

Seeing TLS SNI (when present/visible) does not identify **the domain queried inside DoH**: the DoH server hostname is the resolver endpoint, while the DNS QNAME sits inside the encrypted HTTP request. **ECH** can further reduce TLS metadata visibility. Distinguish **resolver address** from **queried name**.

## 19. Choosing Capture Points: Location Shapes the Story

A PCAP may be accurate yet **unrepresentative of the path you are investigating**.

| Capture Point | What May Be Seen | Limitations |
|---|---|---|
| Application/stub resolver | Queries leaving the app socket | In-app cache may prevent packets |
| Pod veth/CNI | Pod DNS traffic if traversing hook | Pod IP reuse, NAT, overlay, hostNetwork |
| Node DNS cache | Queries/answers on node | Upstream source may be node IP |
| CoreDNS/recursive server | Client queries and upstream per interface | Loses original user behind forwarders/NAT |
| DNS forwarder edge | Northbound queries | Local cache hits generate no upstream queries |
| Firewall/VPN gateway | DNS flows at boundary | Encrypted tunnels expose outer traffic only |
| Authoritative server | Queries reaching server | Blind to client cache hits |
| Endpoint DoH client logs | DNS outcomes when properly instrumented | Privacy, API/SDK-specific |

### 19.1. Reversed Paths or NAT

A DNS response recorded post-SNAT will not share the same source/destination tuple seen pre-NAT. Never conclude spoofing merely because tuples changed when comparing two observation points. Correlate firewall/NAT logs and timestamps.

### 19.2. Mirror/SPAN, TAP, and Packet Drops

- **SPAN/mirror** can drop packets under overload; sometimes one direction is unmirrored.
- **Network TAPs** have different collection traits, still needing adequate capture appliances.
- **Host captures** are affected by CPU, kernel ring buffers, NIC offloads, and VLAN stripping.
- **PCAP snapshot length (snaplen)** can truncate DNS responses/fields.
- **Timestamp accuracy** depends on NIC/driver/clock synchronization.

Record sensor metadata, interface, directions, capture filter, snaplen, sampling/drop counters, and UTC time. **A one-way PCAP missing replies does not prove the resolver failed to respond.**

## 20. Wireshark: Reading DNS Packets Layer by Layer

Start with **authorized or synthetic** PCAPs before live captures.

### 20.1. Open and Identify Protocols

1. Open the PCAP/PCAPNG file in Wireshark.
2. Check timestamps and display timezone.
3. Select a plaintext DNS packet.
4. Expand **Frame → Link layer → IP → UDP/TCP → Domain Name System**.
5. Check **DNS ID, QR, flags, counts, QNAME/QTYPE, answer TTL, and RCODE**.
6. If TCP, verify length prefix and reassembled stream.
7. If OPT is present, expand EDNS details/DO bit/UDP payload size.
8. Follow packets/streams in a controlled manner; never export raw sensitive data indiscriminately.

### 20.2. Common Display Filters

~~~text
dns
dns.flags.response == 0
dns.flags.response == 1
dns.qry.name == "api.orders.example"
dns.qry.type == 1
dns.flags.rcode == 3
dns.flags.rcode == 2
dns.flags.truncated == 1
udp.port == 53 || tcp.port == 53
ip.addr == 10.24.0.53
~~~

These lines are **Wireshark display filter expressions**, used one line at a time in the filter bar—do not paste the entire block as one filter. Available field names depend on dissector/version; use **right-click field → Apply as Filter** or check your version's Field Reference.

### 20.3. Capture Filter vs. Display Filter

| Type | Example Syntax | When Applied |
|---|---|---|
| **Capture filter (BPF)** | `udp port 53 or tcp port 53` | During live capture, decides saved packets |
| **Display filter** | `dns.flags.response == 1` | Post-capture, decides displayed rows |

Never use Wireshark display filter syntax as a tcpdump capture filter. Capturing only port 53 can **miss DoH/DoT/DoQ**; never assert DNS traffic does not exist.

### 20.4. Does Wireshark Correlate Automatically?

Wireshark can link request/response pairs or compute response times when data and dissectors allow. Still verify **ID reuse, NAT, retransmissions, capture gaps, and TCP reassembly** rather than treating an auto-calculated field as complete proof. An expert-info "Malformed Packet" warning may stem from sensor truncation, not necessarily malformed server bytes.

## 21. tcpdump and TShark: Read-Only Offline Practice

Use these commands on **existing** synthetic PCAPs without modifying firewalls/routes or running unauthorized live captures.

### 21.1. Filtering Traditional DNS with tcpdump

~~~bash
# Read offline file, no new traffic captured
tcpdump -nn -r dns-lab.pcap \
  'udp port 53 or tcp port 53'

# Verbose decode of existing packets
tcpdump -nn -vv -r dns-lab.pcap \
  'udp port 53 or tcp port 53'
~~~

**tcpdump BPF filters** select packets by outer protocol/ports; if DNS traverses tunnels/DoH or custom ports, filters lack full visibility. tcpdump prints DNS summaries but is not a DNSSEC signature verifier.

### 21.2. Reading DNS Fields with TShark

~~~bash
# Supported fields depend on TShark version/dissector
tshark -r dns-lab.pcap -Y 'dns' -T fields \
  -e frame.time_epoch -e ip.src -e ip.dst \
  -e dns.id -e dns.flags.response \
  -e dns.qry.name -e dns.qry.type \
  -e dns.flags.rcode

# Only DNS responses with RCODE=3
tshark -r dns-lab.pcap -Y 'dns.flags.rcode == 3' \
  -T fields -e frame.time_epoch -e dns.id -e dns.qry.name
~~~

Use **IPv6 source/destination fields** for IPv6 packets. TShark may expose response-time and response-linking fields depending on version. Never declare a queried domain to be exfiltration solely from one CSV row.

### 21.3. Checking Field Names in Your TShark Version

~~~bash
# List installed dissector fields; output can be very long
tshark -G fields
~~~

This reads installed metadata without modifying PCAPs. When field names vary, inspect this output or the Wireshark GUI; never invent field names to make commands look plausible.

### 21.4. Privacy and Data Exports

When exporting CSV/JSON:
- Export only needed fields, never full DNS payloads by default.
- Redact internal hostnames, user IDs, and partner identifiers before sharing.
- Keep original PCAPs in approved/immutable storage when used as evidence.
- Document tool version, filename/checksum, and filtering assumptions.
- Never upload sensitive PCAPs to public packet analyzers.

## 22. Hex-Level DNS Packet Decoding Example

A DNS A query for **`api.example.`** (without EDNS) can have this DNS payload:

~~~text
Offset  Hex bytes                                 Interpretation
00      4a 91                                     ID = 0x4a91
02      01 00                                     Flags = 0x0100 (RD=1)
04      00 01                                     QDCOUNT = 1
06      00 00                                     ANCOUNT = 0
08      00 00                                     NSCOUNT = 0
10      00 00                                     ARCOUNT = 0
12      03 61 70 69 07 65 78 61 6d 70 6c 65 00 QNAME=api.example.
25      00 01                                     QTYPE=A
27      00 01                                     QCLASS=IN
~~~

This **DNS message is 29 bytes long**, excluding IP/UDP headers. QNAME spans 13 bytes at offsets 12–24, QTYPE at offsets 25–26, and QCLASS at offsets 27–28.

An illustrative DNS response for **`api.example. A 198.51.100.25, TTL=60`**:

~~~text
DNS HEADER
  4a 91 81 80 00 01 00 01 00 00 00 00
  ID=0x4a91, flags=0x8180 (QR=1, RD=1, RA=1, RCODE=0)
  QD=1, AN=1, NS=0, AR=0

QUESTION (same as query)
  03 61 70 69 07 65 78 61 6d 70 6c 65 00 00 01 00 01

ANSWER
  c0 0c                  NAME pointer -> DNS offset 12
  00 01                  TYPE=A
  00 01                  CLASS=IN
  00 00 00 3c            TTL=60 seconds
  00 04                  RDLENGTH=4
  c6 33 64 19            RDATA=198.51.100.25
~~~

The response DNS payload is **45 bytes** (12 header + 17 question + 16 answer). Note pointer `C0 0C` pointing to QNAME at offset 12. No EDNS/OPT, DNSSEC, TCP prefix, or Ethernet/IP/UDP outer headers are shown here.

### 22.1. Questions to Ask When Reading Hex

- At what offset in the packet does the DNS message begin?
- Which bits are set in `Flags=0x8180`?
- Do header counts match actual sections?
- Does QNAME use proper label length bytes?
- Does the answer pointer correctly target offset 12?
- What does TTL `00 00 00 3c` mean?
- Is `RDLENGTH=4` valid for `TYPE=A`?
- Which address is `c6 33 64 19`?
- Do the response's source IP/port match the query in the same transaction context?

## 23. Computing Latency, Failure Rates, and Coverage from PCAP

### 23.1. DNS Observed RTT

\[
t_{\text{DNS observed}} = t_{\text{response seen}} - t_{\text{query seen}}
\]

Valid only when transactions are properly correlated and the sensor sees both directions. For TCP, separate **connection setup** from DNS message exchange; for DoH, use authorized endpoint instrumentation to measure DNS latency inside HTTPS.

### 23.2. Error Ratio

Suppose a complete capture window contains 10,000 matched DNS transactions, of which 150 responses have `RCODE=2`:

\[
\text{Observed SERVFAIL share} = \frac{150}{10000}\times100\%=1.5\%
\]

This is the share of matched transactions within the selected scope, **not** the user error rate across all DNS calls if packet drops, cache hits, sampling, retries, DNS-over-HTTPS, or coverage gaps exist.

### 23.3. Key Metrics to Monitor

| Metric | Source | Limitations |
|---|---|---|
| Queries/s per resolver | Plaintext DNS packets / resolver metrics | Caches/DoH and sensor coverage |
| Response RCODE distribution | DNS headers | Must distinguish policy-manipulated responses |
| p50/p95 observed RTT | Matched queries/responses | Not equal to total app DNS latency |
| NXDOMAIN/NODATA/SERVFAIL shares | QTYPE + RCODE + answer context | Negative caching and split-horizon |
| TCP fallback ratio | TC responses and correlated TCP queries | Pcap may miss packets |
| EDNS usage/payload sizes | OPT fields | Does not guarantee real path MTU |
| DNSSEC flags usage | DO/AD/CD/RRs | Does not prove validation succeeded |
| Unmatched queries/responses | Correlation engine | Packet loss, NAT, retries, ambiguous IDs |
| Capture drop rate | Capture tooling/agent stats | Cannot infer from incomplete PCAP |
| Query size/name length | Packet/decoded name | Does not prove tunneling or DGA |
| Resolver destination mix | IP/port/identity | Resolver approval needs policy/inventory |
| Encrypted DNS egress | Network/endpoint signals | Does not reveal QNAME alone |

### 23.4. A Reproducible Report

An analysis report should record:
- Capture start/end UTC, sensor location/interface, and direction.
- File hash, file format, snaplen, tool version.
- Capture/display filters and DNS protocol/transport scope.
- Counts of queries/responses/matched/orphaned packets.
- Rules for retransmissions, TCP reassembly, NAT, and deduplication.
- Coverage exceptions: caches, DoH/DoT/DoQ, IPv6, tunnels, SPAN drops.
- Statistical windows, sample sizes, and uncertainty.
- Evidence IDs and data-bounded conclusions.

## 24. Threat Model When Analyzing DNS Packets

DNS participates in nearly every normal workflow, making it useful for spotting anomalies. Yet **a query to an unfamiliar name does not mean a host is malware-infected**; an unusual response does not automatically prove spoofing. A threat model must clarify **assets, trust boundaries, adversary capabilities, measurement points, and data reliability**.

### 24.1. Assets and Authorities

- DNS query data from clients, resolvers, and authoritative servers.
- Resolver caches, forwarder rules, conditional zones, and DNSSEC trust anchors.
- DNS zone records, registrars, and DNS change privileges.
- Service identities, endpoints, client devices, and IP allocation history.
- DNS query logs, PCAPs, IDS/IPS alerts, and firewall decisions.
- APIs/applications relying on DNS for resolution, certificate checks, and routing.
- Telemetry systems and personnel authorized to read DNS data.

### 24.2. Scenarios and Evidence

| Scenario | Observable DNS Signals | Must Verify With |
|---|---|---|
| Resolver configuration drift | Queries sent to uninventoried resolvers | DHCP/VPN/endpoint configs and change records |
| Lateral movement discovery | Spike in PTR/SRV/internal queries vs. baseline | Endpoint/process activity and authorized changes |
| DGA-related behavior | High unknown domain count, many NXDOMAINs, name churn | Domain reputation, endpoint telemetry, business baseline |
| Suspected DNS tunneling | Unusually long QNAMEs, TXT/subdomain patterns, query volume | Resolver logs, endpoint processes, DLP, classification |
| Cache poisoning/spoofing | Conflicting replies, source mismatch, ID/timing anomalies | Trustworthy resolver logs, path, DNSSEC validation |
| DNS amplification | Large responses, high UDP query rate, asymmetric traffic | Interface counters, firewalls, upstream providers |
| DNS rebinding | Name returns public IP first, then private/link-local IP | App SSRF controls and actual connected IP |
| DNSSEC validation failure | SERVFAIL with validator diagnostics | DNSSEC chain, clocks, resolver policy |
| Exfil over allowed DNS | Many names under an allowed domain | App/data audit, DNS content handling |
| DNS outage/packet loss | Retries/timeouts, missing responses at sensor | Network path, resolver health, capture drop stats |

### 24.3. Four Investigative Questions

1. **What was actually observed?** Query, response, record type, timestamp, flow, packet, or derived enrichment?
2. **What is merely inference?** Hostname ownership, end-user identity, intent, contents inside TLS, attack attribution?
3. **What might be missing?** Caches, DoH, IPv6, dropped packets, asymmetric routing, NAT, split-view resolvers?
4. **How can it be verified independently?** Resolver logs, endpoint/EDR, CNI/firewall, cloud audits, application logs, and DNSSEC validator state?

## 25. DGA, NXDOMAIN Spikes, and High-Entropy Domain Names

**Domain Generation Algorithm (DGA)** refers to generating numerous domain names algorithmically; DNS telemetry provides clues, yet **random-looking names are not conclusive proof**.

### 25.1. Useful Signals

- Surge in **unique QNAMEs** from one device.
- Unusually high NXDOMAIN ratio after filtering typos/tests.
- Many long labels with atypical character distributions.
- Newly seen domains outside SaaS/business allowlists.
- Cadence, time-of-day patterns, and matching domain patterns across hosts.
- Queries occurring near endpoint detections or unusual process executions.
- Changes in resolver destination, query types, or TTL patterns.

### 25.2. Entropy Is Not Final Proof

Tools can compute Shannon entropy on labels, yet CDN cache keys, content-addressed names, tracking/verification records, anti-abuse tokens, and legitimate build systems also produce long, unreadable strings. Never block production domains solely on an entropy threshold.

### 25.3. Aggregated Data Example

~~~text
Source A (build runner)
  1000 queries/hour to artifact hashes under approved CI domain
  NXDOMAIN share: 1%
  Approved change ticket: yes
  Interpretation: likely legitimate automated lookup; verify scope

Source B (user laptop)
  900 queries/15min to hundreds of unknown names
  NXDOMAIN share: 88%
  New browser process: not confirmed
  Interpretation: investigate, not yet classify malware
~~~

Values are **hypothetical for reasoning practice**. Always check policies, historical baselines, authorized scanners, and endpoint/process logs.

### 25.4. Watch Out for Negative Caching

Because NXDOMAIN/NODATA can be cached, client-side captures and upstream resolvers observe **different NXDOMAIN rates**. Do not compare both layers as identical statistical samples.

## 26. DNS Tunneling and Suspected Data Exfiltration

DNS tunneling uses DNS labels/records to transport metadata or payloads through various techniques. Defensive analysis looks for **deviations in query structure, volume, source identity, and access to sensitive data**.

### 26.1. Indicative Signals

| Feature | Possible Meaning | Sources of False Positives |
|---|---|---|
| QNAMEs near length limit or unusual labels | Data potentially encoded in names | Tracking IDs, service discovery, DNSSEC-related names |
| Single parent domain with many unique subdomains | Possible data exchange channel | CDNs, sharded services, verification automation |
| High TXT queries/responses | Non-standard data exchange | SPF/DKIM, domain verification, config/service discovery |
| Sudden shift in QTYPE mix | New task or unfamiliar traffic | Migrations, security tooling |
| High query rate and byte volume | Repeated metadata transmission | Monitoring agents, CI, service orchestration |
| Queries with small/failing responses | Query-driven channel or scan | DNS misconfiguration, DGA, offline services |
| Resolver outside corporate baseline | Potential policy bypass | Policy-permitted DoH clients or alternate VPNs |

### 26.2. What to Do When Signals Appear

1. Confirm whether DNS packets are plaintext or encrypted.
2. Identify source workload/endpoint via time-based mappings.
3. Group QNAMEs by registrable domain, accounting for public suffixes/zone ownership.
4. Analyze length distribution, labels, query types, RCODEs, and bytes/time.
5. Check whether SaaS vendors, build systems, or telemetry agents generate those patterns.
6. Correlate DNS resolver logs, network flows, EDR/process trees, and DLP/data access audits.
7. If policy requires, apply incident-approved containment per source rather than blocking an entire DNS resolver.
8. Preserve redacted evidence and state uncertainty.

### 26.3. Why a Single Long QNAME Is Insufficient

Legitimate SPF/DKIM/domain verification TXT records can be long. Service discovery systems create long technical names. Conversely, an adversary may use shorter queries at low rates. **Statistical anomalies are investigative leads, not absolute verdicts.**

### 26.4. Encrypted DNS and Visibility

When clients use DoH/DoT/DoQ, middleboxes cannot see QNAMEs inside encrypted messages. Use **endpoint-approved DNS telemetry, managed resolver logs, or EDR** instead of trying to guess payloads from TCP/443. Sensitive DNS data requires strict access policies.

## 27. DNS Spoofing, Cache Poisoning, and Transaction Consistency

Traditional DNS over UDP does not cryptographically authenticate individual responses. An actor able to inject forged packets or manipulate the path may try to supply false replies. **Defensive analysis checks consistency and DNSSEC/trust evidence**, without providing attack instructions against unauthorized resolvers.

### 27.1. Indicators to Investigate

- Multiple responses for the same query ID/tuple/time with conflicting contents.
- Responses from IP/port outside the approved resolver inventory.
- Transaction ID/port/QNAME/QTYPE failing to match any query.
- Domain returning IPs shifted to unexpected private/unknown destinations outside plans.
- TTL or answer chain deviating from baseline for the same resolver/zone view.
- DNSSEC validation failures or unexpected RRSIG/DS/DNSKEY changes.
- Resolver config, DHCP DNS options, or VPN settings changed outside change windows.

### 27.2. Legitimate Causes to Rule Out

- CDN/load balancing returning varying IPs by resolver/region/EDNS ECS.
- Anycast resolvers backed by multiple instances.
- Split-horizon and geo-aware responses.
- Delayed responses arriving after client retries.
- UDP packet duplication/reordering.
- Resolver cache and TTL expiration.
- QNAME case randomization.
- NAT/proxies or captures at two different points.

**Conflicting answers do not equal poisoning.** Confirming compromise requires evidence from trusted resolver logs, zone ownership/control-plane audits, DNSSEC verification, packet paths, and endpoint behavior.

### 27.3. How Does DNSSEC Help?

DNSSEC validation detects tampered DNS data violating a valid chain of trust, yet does not replace trust in the **zone operator**. A signed zone compromised at the zone-management level can still serve unwanted records. Combine registrar MFA, DNS management RBAC, audits, and certificate monitoring.

## 28. DNS Amplification/Reflection and Open Resolver Risks

In certain DDoS patterns, attackers abuse **DNS UDP reflection/amplification** when able to spoof sources or leverage misconfigured open resolvers. Analyzing DNS packets helps spot traffic asymmetry and oversized replies.

### 28.1. Defensive Perspective

- DNS responses far outnumbering queries observed at the sensor.
- Sudden surge in UDP/53 bandwidth toward a victim.
- Many source resolver addresses targeting one destination.
- Large answers containing EDNS/DNSSEC-related records.
- Distinct TCP/53 patterns not directly lumped into UDP reflection.
- Rising interface counters while captures drop due to overload.

### 28.2. Do Not Equate Simple Payload Ratio with Exact Amplification

If a request payload is 60 bytes and the response is 600 bytes, the illustrative payload ratio is 10:1. **Wire-level ratios** also depend on UDP/IP/L2 overhead and fragmentation. A victim-side PCAP may see zero queries; never assert source spoofing solely from query absence.

### 28.3. Preventive Architecture

- Restrict recursion to authorized clients.
- Avoid public open resolvers without a clear business purpose.
- Apply rate limiting and source validation per device capability.
- Implement BCP 38/source address validation on authorized networks.
- Monitor response size distributions, QTYPE mix, allowed clients, and device drops.
- Coordinate with upstream ISPs/CDNs/DDoS providers per incident playbook during volumetric attacks.

Never generate reflection traffic toward third-party hosts; in labs, use **small, isolated synthetic traffic** to test detection logic.

## 29. DNS Rebinding, SSRF, and Protecting Private Endpoints

**DNS rebinding** describes a domain resolving to different addresses over time to cross trust boundaries, particularly relevant to URL fetchers, webhook callbacks, or browser-to-local interfaces.

### 29.1. Conceptual Path

~~~mermaid
flowchart TD
    IN[User-supplied URL] --> APP[URL Fetcher]
    APP --> CHECK{Validate scheme/hostname/destination}
    CHECK -->|Approved| RES[Resolver + real connected IP]
    RES --> NET[Network enforcement]
    NET --> API[Approved external endpoint]
    CHECK -->|Denied| DROP[Reject + log]
    RES -.Risk if actual address unchecked.-> PRIVATE[Private/admin/metadata endpoint]
~~~

### 29.2. Why DNS Packets Alone Are Insufficient

A DNS response might return a public IP first and a private IP next. Proving successful SSRF requires showing **the application actually connected** to the restricted endpoint, along with browser/URL-fetcher behavior, redirects, and network policy. DNS packets lack HTTP paths or authorization context.

### 29.3. Defense in Depth

- Parse URLs with standard libraries, normalizing hostnames and ports.
- Restrict allowed schemes/protocols.
- Validate the resolved IP **actually used at connect time** to prevent TOCTOU.
- Block loopback/link-local/private/metadata ranges outside authorized scope.
- Revalidate across redirects, IDN/punycode, and IPv4/IPv6 literals.
- Enforce TLS hostname/certificate verification.
- Enforce egress proxies/NetworkPolicy/cloud firewalls rather than relying solely on app validation.
- Audit by source workload and data access without logging secrets.

## 30. DNS Anomaly Timeline: Separating Application, DNS, and Network Causes

Typical scenarios:
- DNS query sent with no response.
- Slow response or only backup resolver answers.
- NODATA for AAAA while A succeeds.
- SERVFAIL only on validating resolvers.
- Query returns an IP from the wrong zone view.
- TCP fallback blocked by firewall.
- App DoH succeeds while UDP/53 to corporate resolver fails.
- DNS query succeeds yet HTTPS fails afterward.

### 30.1. Decision Tree

~~~mermaid
flowchart TD
    START[Application reports name unreachable] --> CAP{DNS transaction visible?}
    CAP -->|No| COV[Check cache/DoH/capture point/drops]
    CAP -->|Query seen, no response| PATH[Check route/ACL/resolver/log/timestamp]
    CAP -->|Response seen| RC{RCODE/Answer}
    RC -->|NXDOMAIN/NODATA| ZONE[Check QTYPE/zone/view/cache/SOA]
    RC -->|SERVFAIL/REFUSED| R[Check resolver policy/upstream/DNSSEC]
    RC -->|NOERROR + expected answer| NEXT[Check TCP/TLS/HTTP/app separately]
    RC -->|TC=1| T[Check TCP fallback + MTU]
~~~

### 30.2. Do Not Fix DNS When the Fault Is Higher Up

If packets show NOERROR + expected address, yet HTTPS fails on certificate/route/authorization, changing DNS records won't solve it. Correlate:
- Client IP/port and DNS resolver.
- QNAME/QTYPE and response A/AAAA/CNAME/TTL.
- Actual destination IP of the TCP/QUIC connection.
- TLS SNI/server identity if visible, proxy status, and application logs.
- Firewall/CNI allowed/denied flows.
- Cloud endpoints/IAM and deployment changes.

### 30.3. Latency Waterfall

A request may span:
1. Stub cache lookup.
2. DNS lookup to recursive resolver.
3. TCP/TLS handshake or QUIC setup.
4. HTTP/gRPC request processing.
5. Database/other downstream calls.

**Low DNS response latency does not guarantee low total request latency**; DNS is one stage in the waterfall requiring traces/app instrumentation for the whole picture.

## 31. DNS in Kubernetes, Containers, and Cloud

### 31.1. Kubernetes DNS Involves Multiple Intermediaries

A Pod normally uses `/etc/resolv.conf` to query cluster DNS, involving CoreDNS/kube-dns, NodeLocal DNSCache, and upstream forwarders. Service discovery generates queries for:
- `service.namespace.svc.cluster-domain`.
- Pod/Service names with search suffixes.
- External domains per policy.
- A/AAAA and sometimes SRV queries.
- Retries when CoreDNS/NodeLocal cache is overloaded.

**Cluster domains and DNS configs can be customized**; never assume every cluster uses one fixed domain or identical ports/hooks.

### 31.2. Search Paths and `ndots`

When an app queries a name lacking a trailing root dot or below the threshold, the stub resolver appends **search suffixes** per config, issuing more DNS queries than expected—trying internal suffixes before external names. This impacts latency, RCODE distribution, and NXDOMAIN spikes without an attack.

A DNS packet capture inside the Pod can explain why so many similar queries appear after a resolver config change. Compare **`/etc/resolv.conf`, app behavior, `ndots` policy, and caches**.

### 31.3. Cloud-Managed DNS

Cloud private zones, VPC resolvers, conditional forwarding, and private endpoints create **split-horizon answers**. Flow logs may omit QNAMEs; managed resolver logs hold QNAMEs under separate permissions/retention. DNS query success does not prove IAM/resource access is granted.

### 31.4. Pod IP vs. Node IP

NAT, NodeLocal DNSCache, or overlays can cause upstream resolvers to see the node's IP rather than the Pod's. Attribution requires Pod/CNI captures, resolver logs, and historical Pod UID/IP mappings. **Never assign user identity to a shared source IP.**

### 31.5. Read-Only Inspection Commands in an Authorized Pod

~~~bash
# Illustrative commands on a lab Pod, making no configuration changes
kubectl get pods -n orders-lab -o wide
kubectl exec -n orders-lab orders-api-lab-0 -- cat /etc/resolv.conf

# Only if the lab container has nslookup
kubectl exec -n orders-lab orders-api-lab-0 -- \
  nslookup api.orders.example
~~~

Never install tools into production images or enable privileged packet capture just to see DNS. In managed environments, use **approved CNI/observability sensors** or synthetic PCAPs.

## 32. Correlating DNS with Network Telemetry and Security Controls

DNS packet analysis gains far greater value when linked with **NetFlow/IPFIX/sFlow, firewall, proxy, endpoint, IDS/IPS, service mesh, and application logs**.

| Source | What It Clarifies | Limitations |
|---|---|---|
| DNS packet | QNAME/QTYPE/RCODE/RR/TTL/EDNS when plaintext | Blind to HTTPS user/payload |
| Resolver logs | Cache/upstream/validation/policy decisions | May lose original client behind forwarder |
| NetFlow/IPFIX/sFlow | IP/port/bytes/timing/network behavior | Doesn't identify domains on shared IPs |
| Firewall/CNI logs | Denied/allowed flows, policy, and NAT context | Doesn't interpret DNS QNAMEs |
| HTTP proxy | Destination host, auth identity, request operation if L7 | Blind inside un-decrypted tunnels |
| Endpoint/EDR | Responsible process, DNS client API usage | Agent permissions and coverage |
| Service mesh logs | Verified workload identities, L7 outcomes in datapath | Excludes out-of-mesh traffic |
| Cloud DNS/API audit | Zone/policy changes, private resolver usage | Does not replace packet-level correlation |
| Application trace/log | Business operation, downstream latency | Doesn't directly show dropped packets |
| IDS/IPS/NDR | Sensor signature/anomaly alerts | Potential false positives and blind spots |

### 32.1. Linking DNS to Connections

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Resolver
    participant F as Firewall / CNI
    participant S as SaaS API
    A->>R: Query A api.orders.example
    R-->>A: 198.51.100.25
    A->>F: TCP SYN -> 198.51.100.25:443
    F->>S: Allowed flow if policy permits
    S-->>A: TLS/application response
    Note over A,F: DNS answer alone not proof of successful TCP/TLS
~~~

### 32.2. Do Not Attribute QNAME by "Most Recent DNS Answer for IP"

A single CDN IP can host many domains. Clients may use cached answers or resolutions prior to capture. Reverse DNS is also not authoritative proof of HTTP Host/SNI. Without explicit request IDs, authenticated identity, or endpoint process evidence, record **confidence** and treat domain association as inferred.

### 32.3. Separate Allow/Deny Decisions

A DNS query answered with REFUSED by a resolver differs from a firewall blocking UDP/53 (no DNS response). An HTTP 403 after DNS success is an HTTP/app/authZ failure, not a DNS RCODE. **Analyze each enforcement point independently.**

## 33. Privacy, PCAP Storage, and Chain of Custody

DNS query names can reveal:
- Internal hostnames, usernames in service names, Dev/Prod environments.
- Healthcare/financial domains, browsing habits, or SaaS usage.
- Partner APIs, product codenames, and internal admin tools.
- TXT tokens/verification strings if apps or zones are misconfigured.
- Partial accessed contents via sampled payloads/captures at other layers.

### 33.1. Data Minimization

- Capture only the host/interface/time window needed.
- Use appropriate BPF filters, keeping in mind encrypted DNS/tunnels may fall outside them.
- If raw PCAPs are needed, encrypt at rest and restrict read access.
- Export reports with QTYPE/RCODE/latency/aggregates only when sufficient.
- Redact internal QNAMEs and addresses before sharing outside scope.
- Separate synthetic samples from real incident evidence.
- Enforce retention, data residency, and secure deletion per organizational policy.

### 33.2. Chain of Custody

During incident investigations:
1. Record file source, device/sensor, and collector.
2. Record capture UTC start/end, interface, link-layer type, filter, and snaplen.
3. Compute/verify file checksum using approved procedures (without altering original).
4. Store original read-only in controlled storage.
5. Perform analysis on working copies, recording tool versions/filters.
6. Document packet loss, capture gaps, and timestamp uncertainty.
7. Tie conclusions to packet numbers/flows/time windows.
8. Enforce access controls and audit viewing/exporting.

### 33.3. Sampled Payloads Differ from Flow Metadata

Full packet captures can hold extensive non-DNS data; even a port-53 PCAP can hold TXT payloads or sensitive names. Never share raw files over public channels claiming "it's just packet headers."

## 34. Ensuring Capture Quality and Avoiding False Negatives

### 34.1. Ways Data Gets Lost

| Cause | Impact | Verification |
|---|---|---|
| Mirror/SPAN overload | Drops packets/directions | Capture drop counters/switch telemetry |
| Snaplen too short | Truncates DNS payloads/RRs | Captured length vs. original length |
| Overly narrow capture filter | UDP/53 only misses TCP/DoH/IPv6 | Filter inventory/protocol paths |
| NIC offloads/virtual interfaces | Packet shapes/checksums differ from wire | Host capture context/driver settings |
| Asymmetric routing | Only one direction of DNS transaction | Route maps/other sensors |
| Resolver cache | No upstream queries visible | Cache metrics/stub-side observation |
| Encrypted DNS | QNAME invisible at middlebox | Endpoint/resolver logs |
| NAT/forwarding | Original client IP hidden | NAT/DHCP/Pod UID time mapping |
| Packet timestamp skew | Negative/absurd RTTs | Clock sync/timestamp source |
| PCAP corruption/truncation | Malformed decode/missing records | File integrity and parser diagnostics |
| Overloaded capture process | Kernel/agent drops packets | Capture tool performance counters |
| Clock/timezone confusion | Wrong log correlation | UTC normalization |

### 34.2. Do Not Equate "Checksum Incorrect" with an Attack

Host captures taken prior to NIC checksum offloading can report invalid checksums in software paths. Check **capture point/offload settings and wire/TAP evidence** before concluding packets were tampered with or genuinely corrupted.

### 34.3. Packet Duplication

SPAN or multi-interface captures can produce duplicate packets, skewing query counts and RTT matching. Verify source/direction, packet hashes within a time window where needed, and preserve provenance; never blindly strip all duplicates by DNS ID, as legitimate DNS retries can share content.

## 35. Lab Workflow for Practicing with DNS Packets

Safe labs should use **simulated networks and synthetic or authorized PCAPs**; the milestones below are **test scenarios, not claims of execution**.

### 35.1. Preparation

1. Lab client, lab recursive resolver, and (if needed) lab authoritative server.
2. Owned/authorized DNS test zone to avoid impacting public DNS.
3. Synchronized clocks and captures at client/recursive resolver.
4. Matching versions of PCAP readers (Wireshark/TShark).
5. Network path policies (UDP/53 and TCP/53); never run on production outside change windows.
6. Mock `.example` domains or self-managed zones using dummy data and zero real tokens.
7. Baseline expected QNAME/QTYPE/RCODE, TTL, and timing.
8. PCAP storage, access control, retention, and redaction.

### 35.2. Progressive Exercises

| Step | Task | Skill |
|---|---|---|
| L1 | Open synthetic PCAP, separate queries/responses | QR, ID, tuple |
| L2 | Decode A/AAAA answers and TTL | QTYPE, RDATA |
| L3 | Decode CNAME chains, NS referrals, and glue | Sections |
| L4 | Analyze NXDOMAIN vs. NODATA | RCODE, Authority SOA |
| L5 | Inspect EDNS OPT and DO bit | EDNS0 |
| L6 | Read TC responses and TCP fallback | UDP/TCP |
| L7 | Analyze DNSSEC records/flags | Avoid assuming validation |
| L8 | Match transactions/retries and RTT | Correlation/time windows |
| L9 | Correlate pre/post-NAT captures | Source attribution |
| L10 | Separate normal DNS from DoH/DoT flow visibility | Encryption boundary |
| L11 | Analyze DNS query burst/length distributions | Detection vs. false positives |
| L12 | Write report with evidence, uncertainty, and privacy | Incident discipline |

### 35.3. Lab Acceptance Criteria

- All conclusions cite explicit packet numbers/times/rules.
- DNS ID is never used alone as authentication.
- Distinguishes IP/TCP/UDP/DNS messages and TCP length prefix.
- Never declares DNSSEC secure solely from `AD=1` outside trust context.
- Never calls NOERROR/NODATA an NXDOMAIN.
- Verifies sampling/capture drops/DoH coverage.
- Redacts sensitive QNAMEs and hostnames.
- Includes at least one **positive** and one **negative** test against lab DNS policy.
- Marks **NOT_RUN** explicitly for any unexecuted test.

## 36. Test Matrix for DNS Packet Decoding and Network Observation

The rows below represent an **acceptance test plan**, not executed tests. Each case must record **environment, source, destination, PCAP timestamp, capture point, protocol, DNS ID/tuple, expected vs. actual, evidence reference, and status PASS/FAIL/NOT_RUN/BLOCKED**. Tests modifying firewalls/zones/resolvers run only in isolated labs or approved change windows.

| ID | Scenario | Expectation | Evidence |
|---|---|---|---|
| D01 | Plain DNS A query over UDP/53 | Decode header and QTYPE=A | QNAME/ID/tuple |
| D02 | Plain DNS AAAA query | See IPv6 RR or type-matching negative answer | QTYPE/Answer |
| D03 | Query and response with same ID | Correlate accurately by tuple/time/question | Transaction record |
| D04 | Two concurrent queries reusing ID | Avoid conflating solely by raw ID | Five-tuple/QNAME |
| D05 | Response arrives after retry | Do not count response as a new request | Timing/retry evidence |
| D06 | Captured response missing request | Mark unmatched; do not assume spoofing | Capture window/route |
| D07 | DNS query QDCOUNT=1 | Decode QNAME/QTYPE/QCLASS | Header/Question |
| D08 | Answer has CNAME and A records | Count RR types accurately; don't mistake ANCOUNT for IP count | Answer list |
| D09 | Authority NS referral | Separate delegation from final answer | Authority/Additional |
| D10 | Additional glue A/AAAA | Do not treat glue as validated app destination | RR names/types |
| D11 | Valid `C0 0C` compression pointer | Decode offset 12 from DNS start properly | Raw hex/decoded name |
| D12 | Synthetic malformed compression pointer | Parser errors safely without out-of-bounds read | Decoder diagnostics |
| D13 | TTL=60 on A RR | Displayed in seconds | RR TTL |
| D14 | Negative cached response | Understand TTL/context; don't misread name existence | SOA/TTL |
| D15 | RCODE=NOERROR, Answer empty for queried type | Classify NODATA accurately | RCODE/Authority/QTYPE |
| D16 | RCODE=NXDOMAIN | Do not equate with SERVFAIL or NODATA | Header RCODE |
| D17 | RCODE=SERVFAIL | Identify failure without guessing root cause | RCODE/upstream logs |
| D18 | RCODE=REFUSED | Correlate resolver policy | RCODE/resolver audit |
| D19 | Query A then AAAA | Do not assume AAAA is a retry of A | QTYPE/time |
| D20 | RD=1 and RA=1 | Do not infer cache miss/upstream lookup | Flags/cache info |
| D21 | AA=1 in authoritative reply | Do not label DNSSEC secure | Flags/trust context |
| D22 | EDNS OPT in Additional | Decode TYPE=41/UDP size/version | Additional OPT |
| D23 | EDNS DO=1 | Do not infer AD=1 or validated | OPT flags |
| D24 | EDNS extended RCODE (synthetic) | Decode combined header + OPT | EDNS/RCODE |
| D25 | Valid unknown EDNS option | Decoder does not crash; preserves provenance | Option code/length |
| D26 | Response TC=1 | Observe DNS truncation flag | Header TC |
| D27 | TCP fallback after TC=1 | Observe TCP/53 and DNS length prefix | TCP stream |
| D28 | DNS TCP message across multiple segments | Proper TCP reassembly before decoding | Reassembly events |
| D29 | TCP stream containing multiple DNS messages | Parser separates each prefix/message | Stream boundaries |
| D30 | Snaplen truncates DNS response | Mark capture-truncated; don't blame TC | Captured/original lengths |
| D31 | Valid UDP IP fragments | Reassemble or explicitly note missing fragments | Fragment metadata |
| D32 | Large UDP response fails on MTU in lab | Check fragment loss/TCP fallback | IP/ICMP/firewall |
| D33 | DNSSEC RRSIG/DNSKEY/DS present | Record presence without asserting valid signatures | RR types |
| D34 | DNSSEC validator reports failure | Correlate SERVFAIL with validation diagnostics | Resolver validation logs |
| D35 | AD=1 over untrusted stub path | Do not assume client validated end-to-end | Trust path |
| D36 | DoT TCP/853 | Record encrypted DNS transport; don't read QNAME | TLS/flow evidence |
| D37 | DoH HTTPS/443 | Do not infer queried domain from resolver hostname | Endpoint/resolver logs |
| D38 | DoQ UDP/853 | Distinguish QUIC from plaintext UDP DNS | QUIC/flow metadata |
| D39 | 0x20 case randomization | Compare names without treating as different domains | Raw QNAME/transaction |
| D40 | Differing split-horizon A responses | Cite resolver/view rather than poisoning | Resolver/VPN context |
| D41 | Client stub/cache hit | Missing upstream packet not treated as outage | Cache/endpoint logs |
| D42 | NodeLocal DNSCache in Kubernetes | Map Pod→node cache→CoreDNS accurately | Pod UID/flow |
| D43 | `/etc/resolv.conf` search suffixes/`ndots` | Explain burst of similar name queries | Stub config/PCAP |
| D44 | IPv6 packet carrying UDP/53 DNS | Capture full IPv6 addresses/flows | IPv6 packet details |
| D45 | NAT changes DNS query source port | Correlate via mapping/time | NAT logs/two captures |
| D46 | Asymmetric DNS return path | Avoid concluding no response from one-way sensor | Routing/sensor coverage |
| D47 | Wireshark query display filter | Displays only matching packets | Field-filter result |
| D48 | tcpdump BPF port-53 filter | Do not treat results as capturing encrypted DNS | Filter scope |
| D49 | TShark export of timestamp/ID/QNAME/RCODE | Fields match parser/version | Structured output |
| D50 | Synthetic DNS NXDOMAIN burst | Detector separates test/misconfig/DGA hypotheses | Endpoint/app changes |
| D51 | Synthetic long QNAME burst | Flag anomaly without claiming confirmed exfil | Name lengths/process audit |
| D52 | Resolver response source mismatch | Test spoofing hypothesis ruling out NAT | Tuple/resolver inventory |
| D53 | Approved DNS resolver disconnected | Observe timeout/retry/secondary behavior | Query timeline |
| D54 | Firewall denies UDP/53 yet allows TCP/53 in lab | Separate transport paths | Firewall/packet captures |
| D55 | Capture agent dropped packets | Include coverage warning; avoid overclaiming | Capture stats |
| D56 | PCAP contains sensitive names | Redaction/access control verified before sharing | Security data review |

### 36.1. What Counts as PASS?

Never mark PASS if:
- DNS ID matches while tuple/time/QTYPE differ.
- Packet received yet header/section decoding fails.
- Query lacks visible response simply because sensor missed one direction.
- No plaintext DNS seen because all queries switched to DoH.
- TC=1 occurred yet TCP fallback was blocked by firewall.
- DNSSEC RRSIG is present yet validator marks bogus.
- Only one DNS response viewed without checking split-horizon resolvers.
- Dashboard redacts data while raw PCAP stays public.
- Alert detects long QNAME without checking false positives.
- Packet drop counters or capture metadata are missing.

**Valid results require protocol accuracy, visibility scope, and evidence quality.**

## 37. Eighteen Analysis Scenarios

### Scenario A — DNS A Query Succeeds, HTTPS Still Fails

PCAP shows NOERROR with the expected address; app hits a TLS certificate validation error.

**Analysis:** DNS resolution succeeded, while the TLS layer failed. Check SNI/server certificate/trust chain, proxy, and destination IP rather than blindly changing DNS records.

### Scenario B — Same Hostname Returns Private and Public IPs

A VPN client receives a private address; an external client receives a public one.

**Analysis:** split-horizon DNS or conditional forwarding may be intentional. Compare resolvers, VPN state, zone views, and policies before alleging DNS hijacking.

### Scenario C — QTYPE AAAA Has No Answer

A resolver returns NOERROR, ANCOUNT=0 with Authority SOA for AAAA, while A still resolves.

**Analysis:** typically NODATA for AAAA, not NXDOMAIN. Inspect QTYPE and sections/negative caching.

### Scenario D — SERVFAIL Only on a Validating Resolver

The same domain works via a non-validating resolver; the validating resolver returns SERVFAIL.

**Analysis:** investigate DNSSEC validation errors, chain of trust, clocks, and upstream reachability; do not declare DNSSEC broken without validator diagnostics.

### Scenario E — Large Answer Sets TC=1

UDP DNS response has TC set; client fails to try TCP due to firewall block.

**Analysis:** DNS works partially while apps may time out. Check TCP/53 policy, EDNS buffer, fragmentation, and path MTU.

### Scenario F — Wireshark Reports Malformed Response

PCAP captured length is shorter than original length due to a 96-byte snaplen.

**Analysis:** likely capture truncation rather than server sending malformed bytes. Preserve evidence and take a properly scoped/snaplen-sized lab capture.

### Scenario G — DNS Header Begins with Strange Numbers

An analyst decoding DNS-over-TCP mistakes the 2-byte length prefix for the ID.

**Analysis:** skip the TCP length prefix after stream reassembly, then parse the 12-byte DNS header. Verify message boundaries.

### Scenario H — Pointer C0 0C Read as Corrupted Name

A DNS response uses compressed NAME `C0 0C`; a manual decoder treats octet `C0` as a label length.

**Analysis:** high bits `11` mark a pointer, low 14 bits give offset from DNS message start. Enforce bounds/cycle checks.

### Scenario I — DNS Query Arrives from Node Rather Than Pod

CoreDNS upstream capture shows node source IP; the Pod actually queried a local cache.

**Analysis:** NodeLocal DNSCache or forwarders rewrite source. Use Pod UID, CoreDNS logs, and time-aligned CNI records rather than equating node IP with client identity.

### Scenario J — Laptop Queries Many Unreadable Subdomains

After a browser update, a laptop queries long technical names; detector flags DGA.

**Analysis:** domain labels and NXDOMAIN rates are review indicators, not proof. Correlate application processes, approved vendors, and historical baselines.

### Scenario K — TXT Queries Spike Unexpectedly

A CI runner queries TXT records during release domain verification.

**Analysis:** verify change tickets and job logs; never label all TXT traffic as tunneling. If violating policy, check data access/resolver logs.

### Scenario L — DNSSEC AD=1 in Response

A resolver returns `AD=1` over plaintext UDP and an analyst concludes the client→resolver path is secure.

**Analysis:** AD is a semantic signal from the resolver, not transport security. Require protected trust boundaries or local DNSSEC validation for independent proof.

### Scenario M — UDP/53 Packets Vanish After Browser Config Change

Browser switches to DoH against a configured resolver; Wireshark port-53 filter sees nothing.

**Analysis:** do not assume DNS stopped working. Inspect endpoint/resolver policy, DoH endpoint flows, and approved logs.

### Scenario N — One Transaction Sees Two Different Responses

Capture shows two replies with identical ID at different times—one from primary resolver, one from another.

**Analysis:** check query retries, source/destination tuples, NAT, alternate resolvers, timing, and DNSSEC/trust evidence. Never treat matching IDs alone as proof of poisoning.

### Scenario O — DNS Request Succeeds, No TCP SYN Seen

Application queries DNS and cancels before connecting.

**Analysis:** DNS lookup does not guarantee the service was contacted. Correlate app traces, socket/flow logs, caches, and user cancellations.

### Scenario P — NXDOMAIN Spike After Changing `ndots`

After updating Kubernetes Pod resolver configs, a short hostname spawns many failing search-suffix queries.

**Analysis:** search domains/`ndots` and caching are likely culprits, not DGA. Compare `/etc/resolv.conf` and actual QNAME sequence.

### Scenario Q — Cloud Flow Logs Show DNS, PCAP Shows No Query

Cloud VPC logs show UDP/53 flows in another region; capture ran on only one node.

**Analysis:** missing coverage/observation point and network route. Flow logs lack DNS QNAMEs; use captures/resolver logs at authorized locations.

### Scenario R — Capturing DNS via SPAN During Congestion

PCAP holds scattered replies only; SPAN port reports drops as traffic climbs.

**Analysis:** incomplete data; do not measure server responsiveness from unmatched reply counts. Use switch drop counters, resolver metrics, and a redesigned capture.

## 38. Troubleshooting: Reading Packets by Symptom

### 38.1. No DNS Query Seen

**Possible causes:** app cache, system cache, DoH/DoT/DoQ, packets on another interface, overly narrow capture filter, VPN/tunnel, IPv6, or source never called DNS.

**Check:** app resolver config, endpoint DNS logs, protocol paths, PCAP metadata, and CNI/firewall flows. Never launch unauthorized privileged captures just to "see everything."

### 38.2. Query Seen, No Response

**Possible causes:** resolver down/timed out, UDP/53 blocked, packet loss, asymmetric route, capture drop, or reply on another interface.

**Check:** resolver health, firewall allow/deny, routes, capture drops, retry timeline, and secondary resolvers. Never call this NXDOMAIN because **NXDOMAIN is a response with RCODE=3**.

### 38.3. Response Seen Without Matching Query

**Possible causes:** capture started mid-transaction, NAT, source port rewrite, ID reuse, retries, one-way SPAN, or pre-existing TCP stream.

**Check:** full tuple/time/QNAME, sensor location, NAT logs, capture window, and protocol decoder.

### 38.4. NOERROR Response Without A Record

**Possible causes:** NODATA, CNAME chain needing further queries, different query type, policy, or metadata in Additional/Authority.

**Check:** QTYPE, Answer TYPE, Authority SOA, CNAME chain, and dual-stack app behavior.

### 38.5. NXDOMAIN Only on One Resolver

**Possible causes:** split DNS, negative cache, stale forwarder, blocking policy, or zone config.

**Check:** resolver identity, zone view, TTL, client VPN/network, and approved change tickets. Never flush enterprise-wide caches without owner/rollback.

### 38.6. SERVFAIL Spikes After DNSSEC Change

**Possible causes:** DS/DNSKEY/RRSIG chain, signature validity dates, clock skew, resolver DNSSEC policy, upstream path, or unrelated resolver outage.

**Check:** validator error logs, DNSSEC trust chain, time sync, authoritative reachability, and EDNS/TCP. Never disable DNSSEC validation globally as a first fix.

### 38.7. Large Queries Fail Only Over VPN

**Possible causes:** MTU/tunnel overhead, IP fragmentation loss, EDNS UDP buffer, or blocked TCP fallback.

**Check:** TC, OPT UDP size, fragments, ICMP/PMTUD, TCP/53 handshake, and VPN routes. Test changes in a lab or change window.

### 38.8. Wireshark Reports Malformed EDNS

**Possible causes:** invalid OPT option length, genuinely malformed packet, capture snaplen, outdated dissector, or incomplete TCP reassembly.

**Check:** raw OPT TYPE/CLASS/TTL/RDLEN, option boundaries, captured length, and Wireshark version. Never edit binary bytes to "fix" evidence.

### 38.9. DNS Traffic Appears on TCP/443

**Could be:** DoH inside HTTPS, proxy API request, or ordinary HTTPS—indistinguishable from port/5-tuple alone.

**Check:** endpoint/resolver app configs, approved proxy logs, and DNS client instrumentation. Never publish QNAMEs guessed from CDN IPs.

### 38.10. DNS Query Count Rises After Adding CoreDNS Cache

**Possible causes:** cache TTL differences, search suffixes, app retries, cache misses, upstream behavior, or double-counting across node/forwarder pipelines.

**Check:** source layer, DNS cache hit/miss, per-Pod query counts, dashboard aggregation/sampling, and version changes.

### 38.11. TShark Filter Finds No DNS Responses

**Possible causes:** wrong field name/version, mismatched QTYPE in display filter, missing TCP reassembly, or partial capture file.

**Check:** try a broad `dns` filter, verify dissector, inspect packet details/QTYPE, version, and capture metadata.

### 38.12. Negative or Excessively High Response Latency

**Possible causes:** clock skew, timestamps across different sensors, mismatched query/response IDs, duplicate packets, or delayed replies arriving after retries.

**Check:** single sensor/same clock domain, full tuples, time normalization, and retry chains. Never publish p95/RTT before pruning ambiguous transactions.

## 39. Phased DNS Incident Investigation Runbook

### Phase A — Define Objective and Evidence Sources

1. Record **UTC time, incident ticket, source client/Pod/namespace, target domain, and owner**.
2. Clarify whether the app reports **resolution failure**, latency, or post-DNS TCP/TLS/HTTP errors.
3. Place observation points near source and resolver, avoiding single-sensor cross-layer guesses.
4. Review collection authorization and data classification before reading PCAPs.
5. Verify PCAP integrity, start/end, filters, snaplen, and dropped packet counts.
6. Record tool versions, protocol dissectors, and timezone.
7. Keep originals read-only; analyze copies.

### Phase B — Decode Transactions

1. Identify outer IP/port/protocol/IPv4-IPv6 and NAT if present.
2. Read DNS ID, QR, opcode, RD/RA/AA/TC/AD/CD, RCODE.
3. Read QNAME/QTYPE/QCLASS and all RR types/TTLs.
4. Inspect EDNS OPT, advertised UDP size, DO, and extended RCODE when present.
5. Correlate query/response by full tuple/time/question.
6. Separate retries, TCP fallback, fragments, and capture truncation.
7. Compute elapsed time only for matched transactions meeting quality checks.
8. For encrypted DNS, use authorized endpoint/resolver logs.
9. Classify outcomes: NOERROR+Answer, NODATA, NXDOMAIN, SERVFAIL, REFUSED, or no response.

### Phase C — Correlate Causes

- **No response:** firewall/route/resolver/capture loss.
- **NXDOMAIN/NODATA:** zone, QTYPE, cache, split-horizon, search suffix.
- **SERVFAIL:** resolver health, forwarding, DNSSEC validator/clocks.
- **TC/fragment:** EDNS buffer, MTU, TCP fallback/ACL.
- **Conflicting answers:** resolver identity, geo/load balancing, DNSSEC, zone changes.
- **Suspicious QNAME:** app baseline, endpoint/EDR, DNS logs, and DLP.
- **DNS success yet app fails:** TCP/TLS/HTTP/authZ and cloud/mesh logs.
- **Coverage gap:** DoH/DoT/DoQ, caches, IPv6, VPN, SPAN drops.

### Phase D — Controlled Remediation

1. Target fixes at the **actual failing layer**, never opening DNS firewalls to the entire Internet carelessly.
2. For zone/cache changes, assign an owner and rollback plan.
3. For MTU/TCP fallback, verify app and network security impact.
4. For DNSSEC failures, fix chain/clocks/authoritative issues; never disable validation globally.
5. For suspected resolver compromise, follow incident response approvals without altering evidence.
6. For DNS abuse, scope policy to the source/workload rather than blocking an entire resolver unnecessarily.
7. Monitor legitimate traffic, RCODE rates, RTT, and service SLOs post-change.

### Phase E — Verification and Post-Check

- Run positive tests for required names/record types.
- Run negative tests for zone/policy/SSRF boundaries.
- Verify UDP/TCP, IPv4/IPv6, EDNS, and encrypted DNS paths per scope.
- Check capture coverage, DNSSEC validator status, and resolver caching.
- Compare timestamps/metrics with application error rates.
- Redact incident artifacts and store evidence access logs.
- Document root cause, missed signals, owner, deadline, and regression tests.

**Never close an incident solely because `nslookup` succeeded** while user-facing HTTPS still fails or security boundaries remain bypassed.

## 40. Common Mistakes When Analyzing DNS Packets

1. **Assuming DNS packets hold all application context.** DNS is just one subsystem.
2. **Assuming UDP port 53 is valid DNS without decoding.** Port alone is insufficient.
3. **Ignoring DNS over TCP/53.** Large answers fail without TCP fallback.
4. **Mistaking the 2-byte TCP length prefix for DNS ID.** Wrong offset.
5. **Assuming one TCP packet holds an entire DNS message.** Segmentation occurs.
6. **Assuming Ethernet headers are always 14 bytes.** VLANs/tunnels/link types vary.
7. **Skipping IPv6.** Misses dual-stack DNS or AAAA queries.
8. **Matching query/response solely by 16-bit ID.** Collisions/reuse occur.
9. **Treating A and AAAA for the same name as retries.** Two distinct questions.
10. **Treating an unmatched response as poisoning.** Capture may simply lack the query.
11. **Treating DNS response success as HTTP connection success.** Different layers.
12. **Assuming RCODE=0 always contains an A address.** NODATA/CNAME/other RRs exist.
13. **Equating NXDOMAIN and SERVFAIL.** Different semantics.
14. **Calling a packet timeout NXDOMAIN.** NXDOMAIN is an explicit response code.
15. **Ignoring Authority SOA on negative responses.** Misses negative caching.
16. **Assuming high TTL means domain safety.** TTL governs caching only.
17. **Treating CNAME like an HTTP redirect.** Different layer.
18. **Treating ANCOUNT as IP count.** Answers carry mixed RR types.
19. **Treating OPT as an ordinary zone RR.** It is an EDNS pseudo-RR.
20. **Reading OPT TTL as cache TTL.** It encodes extended RCODE/version/flags.
21. **Equating `DO=1` with DNSSEC validated.** It only requests DNSSEC records.
22. **Trusting `AD=1` over untrusted paths.** Requires trust boundaries.
23. **Treating RRSIG presence as valid signature.** Requires validation.
24. **Reading `C0 0C` as a 192-byte label.** It is a compression pointer.
25. **Omitting pointer bounds/cycle checks.** Parsers break or hang.
26. **Confusing DNS `TC=1` with PCAP snaplen truncation.** Distinct causes.
27. **Treating IP fragments as independent DNS packets.** Require reassembly.
28. **Ignoring EDNS UDP payload size when large replies fail.** MTU risks exist.
29. **Assuming DNS uses UDP only.** TCP is essential.
30. **Assuming DoH/DoT/DoQ are plaintext on the wire.** Payloads are encrypted.
31. **Inferring queried domain from DoH resolver SNI.** SNI names the resolver host.
32. **Labeling all encrypted DNS an attack.** Privacy and policy exist.
33. **Using Wireshark display filter syntax in tcpdump BPF.** Different languages.
34. **Running unauthorized live captures to debug.** Security/privacy violation.
35. **Treating absent queries in PCAP as zero cache hits or no DoH.** Visibility gap.
36. **Assuming SPAN captures are 100% lossless.** Drops happen.
37. **Omitting timestamps/timezones/filters/snaplens.** Breaks reproducibility.
38. **Comparing RTT across unsynchronized sensors.** Clock skew distorts results.
39. **Ignoring NIC checksum offloading.** False checksum errors.
40. **Calling long domains confirmed DNS tunneling.** False positives exist.
41. **Calling NXDOMAIN spikes confirmed DGA.** Search suffixes/misconfigs exist.
42. **Automatically calling TXT queries exfil.** SPF/DKIM/verification exist.
43. **Calling DNS responses without visible queries an attack.** Missing path capture.
44. **Trusting reverse DNS names as verified host identities.** PTR is not authentication.
45. **Binding QNAME to shared CDN IPs via recent DNS lookup.** Shared IPs/TTLs mislead.
46. **Ignoring NAT/NodeLocal DNSCache.** Misattributes source.
47. **Equating NetFlow DNS flows with QNAME contents.** Flow metadata lacks DNS payload.
48. **Failing to separate spoofing from split-horizon/CDN.** Legitimate causes exist.
49. **Opening all TCP/UDP 53 to fix one failing resolver.** Expands attack surface.
50. **Sharing raw PCAPs publicly.** Exposes internal names and identifiers.

## 41. DNS Packet Analysis Checklist

- [ ] Have investigation goal, owner, and authorized capture scope.
- [ ] Selected the right observation point, direction, and network namespace.
- [ ] Identified capture format (PCAP/PCAPNG) and link-layer type.
- [ ] Recorded UTC start/end, tool version, snaplen, filters, and packet drops.
- [ ] Preserved original file and performed analysis on working copies.
- [ ] Have authorization to handle sensitive DNS data plus a retention policy.
- [ ] Did not filter solely UDP/53 when TCP or encrypted DNS is relevant.
- [ ] Separated UDP/TCP DNS, DoH, DoT, DoQ, and tunnel visibility.
- [ ] Handled 2-byte length prefixes and stream reassembly for TCP.
- [ ] Read the 12-byte DNS header and network byte order properly.
- [ ] Correlated ID alongside tuple, QNAME/QTYPE, and time window.
- [ ] Distinguished query/response via QR.
- [ ] Interpreted RD/RA/AA/TC/AD/CD with exact semantics.
- [ ] Read RCODE and extended RCODE when EDNS is present.
- [ ] Separated NOERROR/NODATA, NXDOMAIN, SERVFAIL, and REFUSED.
- [ ] Decoded QNAME label lengths and compression pointers safely.
- [ ] Read TYPE/CLASS/TTL/RDLENGTH/RDATA per RR type.
- [ ] Avoided equating ANCOUNT with IP count.
- [ ] Distinguished referrals, glue, and authoritative answers.
- [ ] Accounted for caches, TTLs, forwarders, and split-horizon views.
- [ ] Accounted for search suffixes/`ndots` and parallel A/AAAA queries.
- [ ] Read EDNS OPT pseudo-RR, UDP size, DO bit, and options.
- [ ] Distinguished TC bit from capture truncation and IP fragmentation.
- [ ] Verified TCP fallback upon truncated UDP replies.
- [ ] Avoided claiming DNSSEC validated solely from RRSIG/AD/DO.
- [ ] Obtained DNSSEC validator logs when suspecting chain-of-trust errors.
- [ ] Checked IPv6 packets, routes, and DNS records.
- [ ] Accounted for NAT, proxies, CNI, CoreDNS/NodeLocal DNSCache.
- [ ] Computed query/response deltas within the same clock domain.
- [ ] Measured RTT only on quality-verified matched transactions.
- [ ] Flagged orphan queries/responses and retries.
- [ ] Checked capture drop counters and asymmetric paths.
- [ ] Used approved endpoint/resolver logs for encrypted DNS.
- [ ] Avoided attributing QNAME to shared CDN IPs solely by recent DNS lookups.
- [ ] Reviewed NXDOMAIN/DGA/tunneling detections against baselines and false positives.
- [ ] Correlated firewall/flow/EDR/IDS/IPS/app audits.
- [ ] Avoided declaring "exfil/C2 confirmed" from a single packet.
- [ ] Executed positive and negative tests in lab environments.
- [ ] Avoided running volumetric/reflection tests against third parties.
- [ ] Cited packet numbers/timestamps/filters and limitations in reports.
- [ ] Redacted sensitive hostnames/identifiers prior to sharing.
- [ ] Separated DNS success from TCP/TLS/HTTP success.
- [ ] Documented root cause, remediation owner, rollback, and regression plan.

## 42. Glossary

| Term | Explanation |
|---|---|
| **DNS packet/message** | DNS payload carried inside UDP/TCP or another transport |
| **QNAME/QTYPE/QCLASS** | Question name, record type, and class |
| **RR/RRset** | Resource Record / set of records sharing name, type, and class per semantics |
| **ID (TXID)** | 16-bit transaction identifier of a DNS message |
| **QR** | Query/Response bit |
| **RD/RA** | Recursion Desired / Recursion Available |
| **AA** | Authoritative Answer |
| **TC** | Truncated response flag |
| **AD/CD** | Authenticated Data / Checking Disabled |
| **RCODE** | DNS response code |
| **NODATA** | NOERROR lacking any RR of the requested type in context |
| **NXDOMAIN** | Name Error; queried name does not exist per response/view |
| **SERVFAIL** | Server processing failure |
| **SOA** | Zone authority metadata, used in negative response contexts |
| **TTL** | Time to Live for RR caching |
| **EDNS(0)** | Extension Mechanisms for DNS version 0 |
| **OPT** | EDNS pseudo-resource record TYPE 41 |
| **DO** | DNSSEC OK flag inside EDNS OPT |
| **DNSSEC** | Cryptographic DNS data integrity/authentication validation |
| **DNSKEY/DS/RRSIG** | DNSSEC key, delegation, and signature records |
| **NSEC/NSEC3** | DNSSEC authenticated denial-of-existence mechanisms |
| **Compression pointer** | Byte sequence with high bits 11 pointing to a DNS message offset |
| **Recursive resolver** | Server resolving/caching answers on behalf of clients |
| **Authoritative server** | Server authoritative for zone data |
| **Stub resolver** | Client-side component querying a resolver |
| **Referral/glue** | Delegation records and helper addresses for nameservers |
| **Negative caching** | Caching negative replies per rules |
| **DoT/DoH/DoQ** | DNS over TLS / HTTPS / QUIC |
| **PCAP/PCAPNG** | Packet capture storage formats |
| **Snaplen** | Maximum bytes recorded per packet during capture |
| **BPF capture filter** | Syntax-driven filter restricting packets saved during capture |
| **Wireshark display filter** | Post-capture filter restricting displayed packets |
| **RTT** | Round-trip time estimated at observation point |
| **SPAN/TAP** | Mechanisms for obtaining copies of network traffic |
| **NAT/NodeLocal DNSCache** | Components that can alter DNS source identity/path |
| **DNS rebinding** | Changing DNS resolution across queries to bypass trust boundaries |
| **DNS tunneling** | Carrying non-DNS data inside DNS traffic |
| **DGA** | Algorithm generating domain names systematically |
| **DNS amplification** | UDP DNS responses exceeding request sizes, tied to DDoS risks |
| **False positive** | Alert triggered by benign activity rather than the hypothesized violation |

## 43. Summary

**DNS packet analysis** starts with accurately reading the **12-byte DNS header, QR/RD/RA/AA/TC/AD/CD/RCODE flags, Question, Answer, Authority, Additional sections, QNAME/QTYPE/QCLASS, resource records, and TTLs**. Next, correlate queries and responses using **source/destination ports, IPs, timing, and capture point**. For TCP, handle **length prefixes and reassembly**; for EDNS and DNSSEC, understand **OPT/DO/AD/CD/extended RCODEs and the boundaries of validation evidence**.

A resolved DNS packet does not prove the application connected, NXDOMAIN is not SERVFAIL, NODATA is not NXDOMAIN, a long QNAME is not automatically DNS tunneling, and **no visible plaintext DNS does not prove a client skipped DNS** given caches, split resolvers, and DoH/DoT/DoQ. Accurate investigations place packets in the context of **topology, NAT, firewalls, CNI, DNS logs, endpoint telemetry, cloud/service identities, IDS/IPS, and applications**.

Within **SECURITY_NETWORK_SECURITY**, sound practice means **authorized capture, evidence preservation, accurate protocol decoding, coverage verification, uncertainty-aware interpretation, multi-layer correlation, and positive/negative testing**. These habits help diagnose DNS outages swiftly, resolve resolution-related connectivity faults, and investigate anomalous DNS signals responsibly instead of turning a single packet into an unsubstantiated security verdict.
