# Working with Encrypted Traffic in Network Forensics

## 1. Why Does Network Forensics Increasingly Encounter Ciphertext?

During a cybersecurity incident, an investigative team may receive a PCAP containing thousands of TLS or QUIC sessions, logs of VPN-tunneled traffic, or TCP/SSH streams with nearly unreadable contents. This **does not render the investigative data useless**. Encrypted connections still leave information on *when, from where, to where, how much data moved, over which protocol, and in what chronological order*; on organization-controlled systems, investigators can also gather **endpoint, proxy, application logs, or authorized session keys** to reconstruct content within approved scope.

Conversely, **you cannot treat a PCAP of modern TLS connections as self-decrypting** merely because you know the IP address, the website's public certificate, a user's password, or the server's private key. Under configurations providing **forward secrecy**, the server's long-term private key is normally **insufficient** to recover session keys from an already captured PCAP.

The objective of this lesson is to establish a methodology for **investigating encrypted network traffic that is technically sound, properly authorized, and preserves evidence integrity**: classifying visibility tiers, choosing non-decryption observation methods when sufficient, collecting session keys when authorized, correlating evidence sources, and stating conclusion limitations.

### Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **plaintext, ciphertext, metadata, record/packet headers, and session keys**.
2. Understand the forensic implications of TLS 1.2/1.3, HTTPS, HTTP/2/3, QUIC, SSH, VPN/IPsec, WireGuard, and encrypted DNS.
3. Explain why **TLS 1.3 + (EC)DHE** cannot be decrypted from a captured PCAP using only the server's RSA private key.
4. Identify observable metadata: **5-tuples, timestamps, sizes, direction, DNS, bounded SNI, certificate logs, and flow behavior**.
5. Triage PCAPs using **Wireshark/tshark/tcpdump in file-read mode**, avoiding confusion between display filters and capture filters.
6. Build a lawful lab using **client-controlled exported session keys**, properly securing the key log file.
7. Know when to rely on **EDR, proxy logs, server access logs, DNS resolvers, identity/IdP, and cloud audits** instead of decryption.
8. Analyze limitations of **JA3/JA4, traffic fingerprinting, SNI, ECH, DoH/DoT, and QUIC**.
9. Preserve **PCAPs, key logs, memory artifacts, and decrypted outputs** using hashes, chain of custody, access controls, and retention.
10. Write findings with **appropriate certainty**, distinguishing *observed evidence* from *inferences* about exfiltration or command-and-control.

This lesson belongs to the **Network Forensics** chapter of the **SECURITY_NETWORK_SECURITY** module: applying knowledge of TLS, VPN, DNS, firewalls, IDS/IPS, segmentation, cloud traffic, and intrusion monitoring to investigate without assuming encryption means "no traces exist".

> **Safety and Legal Boundaries:** collect, read, or decrypt traffic solely for devices, accounts, applications, and environments with explicit authorization. Never access others' private keys or session tokens, never deploy unauthorized TLS interception, never bypass certificate pinning, and never use traffic analysis to assert sensitive user content without evidence. Example addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` and the domain `example.test` are strictly illustrative.

## 2. Distinguishing Encrypted Data and Still-Visible Layers

### 2.1. Four Layers of a Network Observation

| Layer | Examples | Readability with PCAP Alone |
|---|---|---|
| **Network/transport metadata** | Source/destination IP, ports, protocol, TCP flags, packet length, timestamps | Usually observable at capture point, unless tunnels/encapsulation obscure inner addresses |
| **Handshake/protocol metadata** | TLS record framing, ordinary ClientHello, supported versions, ClientHello-offered ALPN | Partially visible depending on TLS version, ECH, QUIC, and vantage point |
| **Protected application data** | HTTP method/path, cookies, JSON, payloads, file contents, SSH shell | Usually **invisible** when TLS/SSH/VPN is properly protecting traffic |
| **Endpoint/control-plane evidence** | Access logs, identity, process trees, proxy transaction logs, authorized key logs | Available from separate sources, not necessarily inside PCAP |

**Metadata does not equal content.** A flow sending 500 MiB to an external IP does not prove the inner data consisted of confidential documents. It could be a backup, update, video upload, legitimate telemetry, or exfiltration; correlate identity, process, destination ownership, application/business context, and other sources.

### 2.2. Observation Points Diagram

~~~mermaid
flowchart LR
    C["Client process / browser"] -->|"Plaintext before TLS"| E["Client TLS stack"]
    E -->|"Encrypted traffic"| N["Network sensor / PCAP"]
    N -->|"Encrypted traffic"| S["Server TLS termination"]
    S -->|"Plaintext after TLS"| A["Application"]
    C -. "Authorized client logs/key log" .-> F["Evidence repository"]
    S -. "Access logs / keys if authorized" .-> F
    N -. "PCAP / flows / metadata" .-> F
~~~

Between the Client TLS stack and Server TLS termination, sensors typically see **ciphertext and metadata**, not request bodies. After TLS terminates, the application or reverse proxy can log request details; if the reverse proxy opens a new TLS connection to a backend, that is **a separate encrypted session** with its own keys.

### 2.3. Capture Location Determines Observability

A packet sensor **outside a VPN** may see only tunnel endpoint IPs; a sensor **inside the VPN** after authorized gateway decryption can see inner flows. A sensor in front of a CDN/WAF sees a TLS session to the edge; backends behind the gateway may have a second TLS session with a different certificate and identity.

Therefore, never write "the server PCAP shows what the user said" before verifying:

- Is the sensor at the **client, edge, gateway, server, or network segment**?
- Are **NAT, TLS termination/re-encryption, QUIC, VPN, service mesh**, or proxies in the path?
- Has host/process identity been joined to the flow **in time**?
- Did snaplen, packet drops, SPAN oversubscription, or timestamp/clock skew make the capture incomplete?

### 2.4. What Does Encryption Protect and Not Protect?

| Mechanism | Primary Protection | Does Not Guarantee |
|---|---|---|
| TLS/HTTPS | Confidentiality and integrity within transport/app session | Endpoint is uncompromised, user is business-authorized, network metadata is hidden |
| SSH | Confidentiality, integrity of remote shell/tunnel, peer auth per config | Host keys are always verified, account has least-privilege permissions |
| IPsec/WireGuard | Confidentiality and integrity of tunneled traffic per config | Tunnel endpoint IPs hidden from Internet, plaintext protected after leaving tunnel |
| DoH/DoT | Protects DNS exchange between client and resolver | Resolver is blind to queries, or all DNS-related metadata vanishes |
| Disk encryption | Protects data at rest under specific conditions | Network sessions leak no data, or RAM/live endpoints hold no plaintext |

An encrypted connection can still reach a **malicious destination**, be abused using valid credentials, or leak data once decrypted on the target host.

## 3. Essential Cryptography Knowledge When Reading PCAPs

### 3.1. Plaintext, Ciphertext, Secrets, and Authentication

- **Plaintext:** data before encryption or after successful decryption.
- **Ciphertext:** data transformed by an algorithm and secret key; reading it directly yields no content meaning.
- **Symmetric session key/traffic secret:** keys used for encrypting/authenticating records/packets for a specific direction and epoch.
- **Public/private key pair:** typically serves authentication, signatures, key exchange, or related protocol roles; not itself the encryption key for every HTTP record.
- **AEAD:** authenticated encryption such as AES-GCM/ChaCha20-Poly1305; tampered data fails integrity/tag verification.
- **Nonce/IV/sequence number:** elements protecting individual records/packets; usage differs across TLS, QUIC, and SSH.

**Never attempt decryption by grabbing a website's public certificate and pasting it into Wireshark like a "password".** Public certificates primarily authenticate peers; decryption requires the exact **session secrets** or an authorized key-escrow/recovery mechanism actually deployed.

### 3.2. Forward Secrecy

With **(Elliptic Curve) Diffie–Hellman ephemeral ((EC)DHE)**, peers derive session secrets from ephemeral parameters; later compromise of the server's certificate private key **does not allow recomputing past traffic secrets**, provided implementations and ephemeral secrets were properly protected.

That is the goal of *forward secrecy*: limiting blast radius if long-term keys leak. It **does not guarantee** plaintext safety if an endpoint is compromised while handling requests, session secrets are dumped from memory, or apps/proxies log sensitive payloads.

### 3.3. Why "Having the Server Private Key" Is Usually Insufficient

In **some older TLS 1.2 sessions** using **legacy RSA key exchange without forward secrecy**, the server private key can assist decryption if the full handshake/PCAP and technical prerequisites are present. For **TLS 1.2 (EC)DHE** and **TLS 1.3**, this fails because the certificate private key is used for signing/authentication, not recreating ephemeral key-agreement secrets.

| Protocol / Connection Type | Server Private Key Enough to Decrypt PCAP? | Better Investigative Approach |
|---|---|---|
| TLS 1.2, legacy RSA key exchange with full handshake | **Possibly**, subject to conditions; not all cipher suites | Prefer endpoint logs/session secrets; strictly protect private keys |
| TLS 1.2 ECDHE/DHE | **No** via RSA private-key decryption | Authorized session key log, endpoint/server logs |
| TLS 1.3 | **No**; full handshakes always use forward-secret key agreement | Appropriate endpoint key logs, application/proxy evidence |
| HTTP/3 over QUIC | **No**; QUIC uses TLS 1.3 and its own packet protection | QUIC-aware analyzer + authorized secrets or app telemetry |
| SSH | **No** from SSH server host private key alone | SSH server audits, endpoint/session recordings, process context |
| WireGuard | **No** from knowing a public key or interface IP | Gateway/host logs, endpoint evidence, and flow metadata |

**Never recommend downgrading systems to RSA key exchange or weak TLS to "make investigation easier".** Design authorized endpoint/proxy observability instead of weakening transport security.

## 4. TLS 1.2 and TLS 1.3 from an Investigative Viewpoint

### 4.1. Basic TLS Handshake

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as TLS Server
    C->>S: ClientHello (versions, cipher suites, extensions)
    S->>C: ServerHello + key agreement data
    Note over C,S: Traffic secrets established per handshake
    S-->>C: Encrypted handshake messages (TLS 1.3)
    C-->>S: Encrypted Finished
    C->>S: Encrypted application data
    S->>C: Encrypted application data
~~~

In TLS 1.3, after ServerHello, most remaining handshake messages (including the server's normal Certificate message) are protected with handshake traffic keys. In TLS 1.2, many handshake fields like certificates can normally be observed before application data encryption begins.

### 4.2. Fields Observable in PCAP

| Component | Common TLS 1.2 | Common TLS 1.3 |
|---|---|---|
| Outer IP/port/transport | Visible at vantage points not masked by tunnels | Similar |
| ClientHello | Normally visible | Normally visible unless ECH is active |
| SNI | Present when client sends plaintext SNI | Outer SNI visible; inner SNI protected when ECH is active |
| Client-offered ALPN | Usually visible in ClientHello | Outer ClientHello ALPN may reflect only outer cover and not guarantee real app under ECH |
| Server certificate | Usually plaintext in TLS 1.2 full handshake | Normally inside encrypted handshake portion |
| HTTP path, cookies, body | Encrypted under proper HTTPS | Encrypted under proper HTTPS |
| TLS record sizes/timing | Observable | Observable, though TLS 1.3 encrypted records hide inner content types better |

**SNI is not an authenticated application identifier in PCAP.** It is client-supplied and may be omitted, set to a default name, or hidden by ECH. Connecting to a shared CDN/IP does not prove the true hostname.

### 4.3. TLS Resumption, Session Tickets, and 0-RTT

Session resumption can shorten handshakes; TLS 1.3 PSK resumption uses secrets derived from a prior session or external PSKs per protocol. **0-RTT early data** has distinct semantics and replay risks; inspecting a lone PCAP may lack the original session context and inner contents.

When using key logs to decrypt traffic, ensure secrets match the **exact connection/epoch/direction** and analyzer support. A key log file lacking the matching traffic secrets will not decrypt all sessions merely because hostnames match.

### 4.4. Multi-Hop TLS Termination

~~~text
Browser  --TLS session A-->  CDN/WAF
CDN/WAF  --TLS session B-->  Ingress proxy
Ingress  --mTLS session C--> Application service
~~~

Each session can have **different certificates, peer identities, keys, and timing**. Browser key logs cover only session A; they will not open sessions B or C. Investigations must specify **which segment** was decrypted rather than claiming "decrypted the entire path" when only one hop was covered.

## 5. QUIC and HTTP/3: When TLS Moves Off TCP

**QUIC** is a UDP-based transport protocol integrating TLS 1.3 handshakes and packet protection. **HTTP/3** uses QUIC instead of HTTP/2 over TCP. Investigators must not label all UDP/443 traffic "DNS" or assume all HTTPS uses TCP/443.

### 5.1. What Metadata Can QUIC Provide?

- Outer IP/UDP ports, packet lengths, timestamps, and traffic direction.
- QUIC long/short packet headers **to the extent permitted by packet protection**, version, and relevant Connection IDs.
- Version Negotiation and certain handshake/transport events visible at the vantage point.
- Packet counts, bursts, flow duration, sizes, and path/NAT changes.

**A QUIC Connection ID is not a user identifier.** It preserves connections across certain network path changes and reduces reliance on 5-tuples; CIDs may rotate, be randomly/implementation-generated, and cause misattribution if treated as user IDs.

### 5.2. QUIC Initial vs. Encrypted Payloads

In QUIC v1, **Initial packet protection derives initial secrets from public fields in the packet per specification**. Supporting analyzers can decrypt the Initial layer to read eligible handshake contents within that scope. However, this **does not decrypt application data** or open 1-RTT traffic keys.

Once normal traffic secrets take effect, HTTP/3 frames/headers/bodies are protected. Moreover, **QUIC version, key phase, packet number reconstruction, capture completeness, and key log support** affect analysis capability.

### 5.3. Forensic Differences: QUIC vs. TCP

| Topic | HTTPS over TCP/TLS | HTTP/3 over QUIC |
|---|---|---|
| Transport | TCP | UDP |
| Reconnect/path migration | TCP flows usually tied to 4-tuple/5-tuple | QUIC supports Connection IDs and migration depending on endpoints |
| Retransmission metrics | TCP retransmissions, ACK/SACK, RTT | QUIC loss recovery; ACK frames protected across packet spaces |
| HTTP method/path | TLS-encrypted | QUIC/TLS-encrypted |
| Network middlebox visibility | TCP flags, window, handshake | No TCP flags; QUIC packet protection hides transport details |
| Decryption | Matching TLS session secrets | Matching QUIC/TLS secrets + QUIC-aware dissector |

A long UDP flow to a CDN IP may carry QUIC, VPN, media streaming, or another protocol. **Port 443/UDP is a hint**, not standalone proof.

### 5.4. Investigating When TCP/443 Behaves Differently from UDP/443

If clients fail on HTTP/3 while HTTP/2 succeeds, compare **DNS/HTTPS records, client protocol negotiation, QUIC UDP paths, firewall policies, loss/MTU, proxy capabilities, and application logs**. Never conclude an attack occurred merely because UDP packets dropped; many firewalls/network policies intentionally restrict QUIC.

## 6. ECH, SNI, and Limits of Domain-Based Inference

### 6.1. What Is Server Name Indication?

In a standard TLS ClientHello, **Server Name Indication (SNI)** states the hostname the client wishes to reach. SNI helps servers/CDNs select certificates and virtual hosts. Without ECH, passive observers can see hostnames in ClientHello when clients send SNI.

However:

- Clients may omit SNI or send a hostname not representing the final application.
- A domain may use **shared hosting/CDN/anycast**; IPs do not map 1-to-1 to domains.
- SNI is client-supplied, **not server-verified proof**.
- DNS queries may have hit a different resolver, cache, DoH/DoT, or occurred before the PCAP window.
- HTTP `Host`/`:authority` is protected inside HTTPS and does not always match SNI.

### 6.2. Encrypted ClientHello (ECH)

**ECH**, when successfully deployed and negotiated, protects the sensitive inner ClientHello (*inner ClientHello*), including the real target hostname. Passive observers may see an **outer ClientHello/public name**, which is not the true application hostname.

Avoid sweeping claims like "SNI has vanished everywhere on the Internet" or "outer SNI is the real website". ECH support, DNS HTTPS/SVCB discovery, client/server/CDN policies, and rollout status vary by system.

### 6.3. Mis-Inference Scenario

~~~text
Observed:
  Destination IP: shared CDN address
  Outer server name: public-cover.example.test
  UDP/443 / QUIC traffic

Invalid conclusion:
  "The user definitely visited public-cover.example.test,
   and the payload contained data X."

Permissible conclusion:
  "Observed QUIC traffic to a CDN IP, with an outer name visible;
   the inner website/application cannot be determined from these fields."
~~~

When confirming a hostname within authorized legal scope, prefer **browser/app history, DNS resolver logs, CDN/proxy request logs, or endpoint process telemetry** with timestamps and provenance rather than guessing from IPs/outer SNI.

## 7. Encrypted DNS: DoH, DoT, DoQ, and DNS Metadata

**DNS** is normally a rich forensic source: query names, responses, TTLs, rcodes, resolvers, and timestamps. However, users/applications may use **DNS over HTTPS (DoH)**, **DNS over TLS (DoT)**, or **DNS over QUIC (DoQ)**.

### 7.1. Differing Observation Points

| Protocol | Typical Transport | What a Passive Middlebox Sensor Sees |
|---|---|---|
| Classic DNS | UDP/TCP 53 | Plaintext queries/responses unless wrapped in another protective layer |
| DoT | TLS over TCP, typically port 853 | IP/port, TLS metadata, sizes/timing; no QNAME inside TLS payload |
| DoH | HTTPS over TCP/443 or HTTP/3/QUIC | Outer HTTPS/QUIC metadata; DNS messages reside inside encrypted content |
| DoQ | QUIC over UDP, typically port 853 | QUIC metadata; DNS messages inside protected streams |

**Port is not absolute proof:** DoH uses regular HTTPS, can run on CDN infrastructure or custom ports, and a single resolver may support multiple transports.

### 7.2. Alternative Evidence Sources

1. **Client resolver configuration:** OS, browser DNS mode, corporate MDM settings.
2. **Managed resolver logs:** queries/rcodes/timestamps if the resolver is organization-owned with logging enabled.
3. **Endpoint process telemetry:** which process opened sessions to the resolver, and when.
4. **Proxy/egress logs:** destination/IP and hostname metadata where policy permits visibility.
5. **Cloud DNS telemetry:** VPC/VNet DNS query logs when provider-supported and queries traverse that resolver.

If a browser uses DoH to an external resolver, internal resolver DNS logs **may contain zero queries from that browser**. Conversely, absence of QNAMEs at a sensor does not prove "DNS tunneling occurred".

### 7.3. Indicators of Incomplete DNS Data

- Client caching or OS/browser prefetching.
- Split-horizon DNS, internal zones, or differing VPN DNS routing.
- NAT/shared resolvers aggregating many users behind one IP.
- DNS requests routed to unmonitored encrypted resolvers.
- Log sampling, rate-limiting, retention expiry, collector loss, or clock skew.
- Applications using IP literals or cached endpoints from prior sessions.

Thus DNS queries represent evidence **within the scope of the observation point**, not a complete website visit history.

## 8. SSH: Encrypted Shells and Passive Packet Capture Limits

**SSH** protects login sessions, remote commands, SFTP, SCP, and port forwarding depending on configuration. A network sensor typically sees:

- TCP connections to the SSH port (default 22, though configurable).
- Protocol identification/banners prior to encryption depending on version/implementation.
- Packet sizes, timing, direction, session duration, and TCP resets/retransmissions.
- Handshake/algorithm negotiation attributes prior to or inside protected phases depending on protocol/version.

**An SSH host private key is not a master decryption key for sessions** in modern handshakes using ephemeral key exchange. Determining commands run or files transferred requires **endpoint process/audit logs, authorized session recordings, file logs, SSH bastion/PAM records**, and related sources.

### 8.1. Port Forwarding Is Forensically Sensitive

One SSH connection can multiplex multiple logical channels, port forwarding, and file transfers within **the same encrypted tunnel**. Seeing TCP/22 from a workstation to a bastion does not prove activity was "just an interactive shell" or "definitely exfiltration". During investigation:

- Inspect `AllowTcpForwarding` policies, `authorized_keys` restrictions, and broker session logs.
- Correlate user identity, source host, UTC timestamps, and destinations opened through bastions where audited.
- Distinguish **approved port forwarding** from unauthorized pivoting using business context.
- Never use packet-size heuristics to claim the exact commands a user typed.

### 8.2. Never Weaken SSH to Log Content

Never disable host-key checking, downgrade to plaintext protocols, or force obsolete ciphers just for investigative convenience. When session-level visibility is required, deploy **audited bastions with recording, OS command auditing, JIT/PAM, and retention** under proper authorization beforehand.

## 9. IPsec, WireGuard, OpenVPN, and Tunneled Traffic

### 9.1. Outer and Inner Addresses

~~~mermaid
flowchart LR
    C["Workstation / Site A"] -->|"Inner 10.x traffic"| V1["VPN Gateway A"]
    V1 -->|"Encrypted tunnel: outer IP A -> outer IP B"| NET["Internet sensor"]
    NET --> V2["VPN Gateway B"]
    V2 -->|"Decrypted inner flow"| APP["Private service"]
    V1 -. "Tunnel state / SA logs" .-> E["Forensic timeline"]
    V2 -. "VPN auth/flow logs" .-> E
~~~

In **IPsec tunnel mode**, the inner packet (including inner tunnel addresses) is protected inside an outer IP packet per configuration. Passive Internet sensors see outer tunnel endpoints, ESP/NAT-T metadata, and packet sizes/timing—not inner user service flows.

With **WireGuard**, UDP transport protects inner IP packets per its key agreement and session semantics; inner HTTP/DNS payloads cannot be inferred from outer UDP flows alone. **OpenVPN** can use UDP or TCP with a TLS-based control channel; data-channel ciphers/keys differ from IPsec/WireGuard.

### 9.2. IKE and ESP Differ from TLS

**IPsec/IKEv2** uses security associations, key exchange, and ESP/AH per configuration. Never load a browser's `SSLKEYLOGFILE` expecting Wireshark to decrypt VPN ESP traffic; they are **different key schedules and protocols**. Some tools can decrypt ESP if exact **SA parameters/keys/algorithms** are lawfully supplied and supported.

Values like SPI, outer IPs, ESP packet lengths, and IKE session metadata help identify tunnels, yet **explain nothing about inner packet payloads** without correlation at a tunnel endpoint.

### 9.3. High-Value Gateway Events

| Source | Questions Answered |
|---|---|
| VPN user authentication | Which identity established the tunnel, from which device/address? |
| Tunnel connection records | When did it start/end, and which internal IP was assigned? |
| Gateway inner flow logs | Which private services did the client contact post-decryption? |
| Firewall policy/routing | Which flows were blocked, across which zones? |
| Endpoint EDR/OS | Which process initiated activity through the VPN? |
| Service application logs | Which user actions/business outcomes actually occurred? |

A VPN tunnel status of `UP` does not prove every application request succeeded; likewise, a large ESP flow **does not automatically prove exfiltration**.

### 9.4. Site-to-Site Tunnels and Shared Identity

In site-to-site VPNs, many hosts traverse **one pair of gateway outer IPs**. With outer flow records alone, investigators cannot tell which internal host generated the traffic. Correlate **VPN gateway inner-flow telemetry, DHCP/NAC/NAT mappings, and app logs** over time.

## 10. Investigative Reasoning When Decryption Is Unavailable

### 10.1. Lack of Plaintext Does Not Mean Lack of Conclusions

Separate questions into two groups:

1. **Network questions:** did the host communicate with the destination, what are timing/byte counts/duration, did firewalls block it or did it reach the server, and which protocol/transport was used?
2. **Content/business questions:** URL path, user action, which document was sent, which credentials were in the payload, and whether the transaction succeeded?

The first group is often answered **reasonably well** from packet/flow metadata and logs. The second requires **evidence from endpoints, servers, authorized proxies, or lawful decryption**. Never blend the two to claim "data X was sent" from traffic size alone.

### 10.2. Network-Only Triage Workflow

~~~mermaid
flowchart TD
    A["Receive PCAP / flow alerts"] --> B["Validate source, scope, hash, time"]
    B --> C["Classify outer transport & tunnel"]
    C --> D["Build 5-tuple/connection timeline"]
    D --> E["Extract observable handshake/metadata"]
    E --> F["Correlate asset, DNS, NAT, proxy, identity"]
    F --> G{"Investigative question answered?"}
    G -- "Yes" --> R["Report facts + limits"]
    G -- "No" --> H["Request lawful endpoint/server evidence"]
    H --> I{"Authorized decryption possible?"}
    I -- "Yes" --> J["Key log + controlled analysis"]
    I -- "No" --> R
    J --> R
~~~

Document **provenance and observation limits** at every step: sensor location, packet loss, capture window, NAT/identity mapping confidence, ingestion delay, and encryption boundaries.

### 10.3. Signals Worth Checking in Encrypted Flows

| Observation | Testable Hypothesis | Must Not Conclude Immediately |
|---|---|---|
| Periodic TLS/QUIC connections every 60s | Scheduled job, telemetry, or beacon | Confirmed C2 |
| Sudden spike in outbound bytes | Backup, valid upload, or exfiltration | Content is a database dump |
| Unfamiliar process opens new TLS session | Updater, remote tool, or malware | Process is definitely malicious |
| New destination contacts many endpoints | CDN/platform service, analytics, or compromise | All endpoints are compromised |
| Repeated TLS handshake failures | Cert/clock/policy issue, scanning, malware | Password brute force |
| QUIC/UDP443 surge | HTTP/3 rollout, media traffic, or covert channel | NetworkPolicy was bypassed |
| DNS volume drops after browser update | DoH/DoT, cache, no traffic, or collector drop | DNS tunneling occurred |
| Upload to new IP right before incident | Legitimate SaaS sync or exfil | Customer data leaked |

**Base rates and business context** matter enormously. A single feature commonly produces false positives; conclusions require checking software rollouts, business hours, approved SaaS, network zones, user identities, and baselines.

## 11. Useful Metadata from Encrypted PCAPs

### 11.1. 5-Tuples and Timestamps

A flow is described by:

~~~text
Source IP:      192.0.2.42
Source port:    51432
Destination IP: 203.0.113.50
Destination port: 443
Transport:      TCP
Start UTC:      2026-11-28T03:00:00Z
End UTC:        2026-11-28T03:04:30Z
Observed bytes: sensor-scope-specific
~~~

5-tuples aid correlation with firewalls/NAT/EDR, **not as lifelong unique IDs**. Source ports get reused; NAT changes addresses/ports; DHCP reassigns IPs; sessions can overlap across devices/regions.

### 11.2. Traffic Direction and Symmetry

If PCAP shows 800 MiB outbound from client and 4 MiB inbound, that is an **outbound-heavy session** per sensor accounting. Still:

- It may include **retransmissions, protocol overhead, or duplicate mirror frames**.
- A network tap may not see both directions identically due to asymmetric routing.
- If the sensor sits behind NAT/proxy, the observed peer may be a **gateway** rather than the original endpoint.
- Payloads are encrypted; filenames or business records cannot be inferred from byte counts alone.

### 11.3. TCP Flags and Transport Signals

In TCP captures:

- `SYN`, `SYN-ACK`, `ACK` track connection establishment.
- `FIN`/`RST` show teardown/resets; they do not explain application reasons.
- Retransmissions and RTT estimates suggest congestion/loss affecting capture analysis.
- Zero window / receive window context indicates flow control.

**An established TCP stream does not prove a TLS handshake succeeded or an HTTP request was valid.** Separate TCP, TLS, and application layers.

### 11.4. Packet Sizes and Timing

Traffic shapes can reflect **interactive SSH**, bulk transfers, streaming, or keepalives, yet identical patterns appear in benign apps. Compression, padding, multiplexing, traffic shaping, CDN/proxies, VPN encapsulation, and retransmissions make **inferring content from sizes unreliable**.

If traffic fingerprinting is used, report only **validated probabilities/confidence**, never asserting specific personal content or documents.

## 12. TLS Fingerprints: JA3, JA4, and Misidentification Risks

### 12.1. Fingerprints Are Not User Identities

**JA3** creates a fingerprint from specific legacy TLS ClientHello attributes—version, cipher suites, extensions, supported groups, and EC point formats—per its specification. **JA4** is a newer family of fingerprinting methods with its own features and canonicalization; availability depends on sensor/vendor/tooling.

**Never treat JA3/JA4 as a unique ID for malware or a user.** Many applications share TLS libraries, browser engines, load balancers, or middleboxes; identical fingerprints arise from many sources, and clients can alter configurations.

### 12.2. Reasons Fingerprints Change

- TLS library/browser/client version updates.
- Extension ordering or GREASE values driven by client behavior.
- HTTP proxy/VPN/CDN/antivirus interception creating a separate TLS connection.
- TLS 1.2 vs. TLS 1.3, ALPN, QUIC/HTTP3 support.
- ECH altering what observers can see.
- Network security middleboxes normalizing or rewriting ClientHello.

### 12.3. Appropriate Usage

~~~text
Observation:
  New TLS ClientHello fingerprint appears on 12 workstations.
  Endpoints share a recently installed app version.
  All connect to the same approved software update service.

Appropriate assessment:
  Fingerprint change aligns with authorized software rollout.
  No incident conclusion from fingerprint alone.
~~~

In real investigations, fingerprints help **cluster sessions, spot outliers, and find hosts sharing behavior**. Combine with EDR process names/hashes, signers, command lines, DNS, cloud logs, firewall rules, identity, and provenance-backed threat intel; avoid using a fingerprint hash alone as a "block everywhere" trigger.

### 12.4. ECH/QUIC and Fingerprint Quality

When ClientHello visibility is constrained or QUIC transport changes handshake framing, legacy JA3 tooling may **lack required fields or not apply**. Use protocol/version-capable analyzers and document **fingerprint method/version/scope** in evidence; never treat "no JA3" as suspicious.

## 13. Choosing Alternative Data Sources Over Decryption

### 13.1. When Logs Beat Plaintext PCAP

If the question is "which account downloaded object X", **cloud object storage audit/access logs** answer far more accurately than guessing from encrypted network flows. If the question is "which process connected to a new domain", **EDR socket/process telemetry** matters more than decrypting HTTP. If the question is "did the transaction succeed", **server application logs with request IDs** are most direct.

| Investigative Question | Priority Sources | Pitfalls |
|---|---|---|
| Which host connected to IP/port? | Firewall/NAT logs, EDR, flow + DHCP | Shared public IP, NAT port mapping |
| Which process opened the connection? | Endpoint EDR/socket telemetry | PID reuse, delayed capture, agent tampering |
| Which user identity? | IdP/SSO, VPN, PAM, app auth logs | Shared accounts, bearer token delegation |
| Which URL/method was called? | Server/reverse proxy/CDN access logs | TLS termination hop, route rewriting, logging gaps |
| Which data was uploaded? | Application/object storage audits, DLP, server logs | Multipart uploads, pre-TLS app encryption, partial logs |
| Was there a DNS lookup? | Managed resolver, client logs, DNS flows | DoH/DoT, caching, VPN split DNS |
| Which internal service did VPN user hit? | VPN gateway inner flows + app logs | Site-to-site shared identity, missing flow logs |
| Which commands ran in SSH? | Authorized bastion/PAM recordings, OS audits | Recording coverage gaps, port forwarding |
| Was cloud IAM altered? | Cloud control-plane audits | Actor identity vs. role/session chaining |
| Did malware use C2? | EDR process tree + flow timing + TI | Beacon-like cadence also occurs in valid software |

### 13.2. Correlating by IDs and Timeframes

~~~mermaid
flowchart LR
    E["EDR: process and device ID"] --> C["Investigation correlation"]
    N["NAT/VPN: address and port mapping"] --> C
    F["Firewall: 5-tuple and action"] --> C
    D["DNS/proxy: hostname/URL if visible"] --> C
    A["Server audit: request and user"] --> C
    C --> R["Timeline + evidence links + confidence"]
~~~

In cloud/Kubernetes, cross-check **VM instance IDs, Pod UIDs, namespaces, nodes, service accounts, and VPC network interfaces**. A Pod IP reused after an old Pod terminates causes wrong attribution if creation/deletion timestamps are ignored.

### 13.3. Negative Evidence Does Not Prove Non-Occurrence

If the server has no request log, the request may not have arrived, logging may be off, sampling may have skipped it, traffic may have hit another region, or ingress blocked it. If DNS logs lack a domain, the client may have used cache/DoH. **Never infer "event did not happen" from empty logs** without verifying coverage, retention, sampling, vantage, and logging config.

## 14. PCAP Acquisition and Forensic Readiness

### 14.1. Where You Capture Determines What You Can Prove

| Vantage | Visible | Limitations |
|---|---|---|
| Client host NIC | Outer traffic, local interface context | Process attribution needs EDR/OS; traffic is TLS-encrypted |
| Switch SPAN/TAP | Packets crossing that segment | Port mirroring may drop/duplicate; asymmetric paths |
| Firewall pre/post NAT | Flow tuples, boundary policy actions | Addresses translated; may miss one direction |
| CDN/reverse proxy | Client edge traffic + logs | Origin TLS segment differs from client segment |
| VPN gateway outside NIC | Encrypted tunnel packets | Inner endpoints obscured |
| VPN gateway inside NIC | Inner traffic post-tunnel termination | May still carry end-to-end TLS encryption |
| Cloud VPC/VNet flow logs | Aggregated flow/action metadata per provider | Not packet-level PCAP; sampling/aggregation |
| Application server | Network flow to service, app logs | Does not prove original client IP behind proxies |

### 14.2. Captures Require Full Metadata

~~~yaml
# EVIDENCE PRESERVATION TEMPLATE, not actual collected data.
case_id: NF-LAB-2026-010
evidence_id: PCAP-0001
sensor_id: sensor-branch-a
sensor_location: egress-firewall-outside-interface
interface: interface-id-from-inventory
acquisition_start_utc: pending
acquisition_end_utc: pending
sensor_clock_offset: pending
capture_format: pcapng
snap_length: pending
capture_filter: documented-and-reviewed
packet_drop_count: pending
file_size_bytes: pending
sha256: pending
collector_and_tool_version: pending
storage: restricted-encrypted-evidence-vault
chain_of_custody: pending
~~~

**An unhashed/unsealed PCAP is not worthless**, but gaps in chain of custody must be documented. Preserve the **original capture** and analyze on copies; never overwrite the original when filtering or slicing.

### 14.3. Packet Loss and Truncation

If snaplen truncates packets, handshake/application bytes needed for reassembly or decryption may be missing. If sensors drop packets under load, captures may miss TLS records/QUIC packets; an analyzer reporting **decryption failed** does not prove the key is wrong.

For high-rate links, plan **capture filters, rolling PCAPs, storage budgets, loss monitoring, and retention** before incidents occur; avoid capturing organization-wide traffic without scope and authorization.

### 14.4. Time Correlation Is Part of the Evidence

Preserve **event time, capture timestamp, ingest time, UTC offset, and NTP/clock uncertainty**. A sensor clock off by two minutes can link a TLS session to the wrong process. Never alter raw timestamps; build normalized timelines with explicit assumptions.

## 15. Analyzing Encrypted PCAPs with Read-Only Tools

The commands below **only read authorized PCAP/PCAPNG files** in an analysis environment—never sniffing live production systems or altering firewalls. Certain commands may still generate local logs, caches, or shell history on the **analysis host**; use a dedicated forensic workstation and working copies.

### 15.1. Inspecting Capture Metadata

~~~bash
# Read only authorized PCAP files.
capinfos capture-lab.pcapng

# Print at most 20 packet summaries, avoiding dumping sensitive payloads to terminal.
tcpdump -nn -r capture-lab.pcapng -c 20
~~~

`capinfos` displays capture size, packet count, time range, interface metadata, and related fields depending on file format/tool version. Do not equate capture duration with true session length if start/end packets fell outside the capture window.

### 15.2. TCP/UDP Conversation Statistics

~~~bash
# Read-only conversation summary on a lab file.
tshark -r capture-lab.pcapng -q -z conv,tcp
tshark -r capture-lab.pcapng -q -z conv,udp
~~~

Conversation stats report **bytes/frames at the capture point**, not confirmed application-layer delivery. NAT/tunnels can merge multiple internal endpoints into one conversation.

### 15.3. Filtering TLS ClientHello

~~~bash
# -Y is a display filter applied after reading the file; not a -f capture filter.
tshark -r capture-lab.pcapng \
  -Y "tls.handshake.type == 1" \
  -T fields \
  -e frame.time_epoch \
  -e ip.src \
  -e ip.dst \
  -e tcp.stream \
  -e tls.handshake.extensions_server_name
~~~

In TLS 1.3/QUIC/ECH, displayed data or field availability varies and parts of ClientHello may not be observable as expected. `tcp.stream` does not apply to QUIC/UDP; use UDP/QUIC dissectors and field names **verified for your tshark version**.

### 15.4. Filtering Traffic for an Authorized Host

~~~bash
# Replace 192.0.2.42 with an IP from an approved sample/lab.
tshark -r capture-lab.pcapng \
  -Y "ip.addr == 192.0.2.42 && (tls || quic)" \
  -T fields \
  -e frame.time_epoch \
  -e ip.src \
  -e ip.dst \
  -e frame.len
~~~

Clarify the **observation point** before summing bytes; `frame.len` is frame size as understood by the dissector, not application payload bytes. For IPv6, add `ipv6.addr` filters/fields; `ip.addr` alone misses dual-stack traffic.

### 15.5. Checking Retransmissions and Resets

~~~bash
tshark -r capture-lab.pcapng \
  -Y "tcp.analysis.retransmission || tcp.flags.reset == 1" \
  -T fields \
  -e frame.time_epoch \
  -e ip.src \
  -e ip.dst \
  -e tcp.stream \
  -e frame.number
~~~

**Wireshark TCP analysis flags are heuristics** over observed packet sequences. Under capture drops, reordering, or asymmetric routing, warnings may not reflect actual connection errors. Never infer "attacker intentionally sent reset" from an isolated `RST`.

### 15.6. Wireshark GUI Investigation Steps

1. Work on a **working copy**; record original hash and tool version.
2. Open with a controlled profile, avoiding untrusted plugins.
3. Inspect **Statistics → Protocol Hierarchy** and **Conversations/Endpoints**.
4. Check **Statistics → I/O Graphs** over time; remember counts reflect only the capture.
5. Filter `tls`, `quic`, `tcp.stream eq N`, `ip.addr == ...`, or equivalent fields.
6. Inspect **TLS handshake details**, SNI/ALPN if visible and unprotected.
7. Cross-check **EDR process/identity, DNS, firewall NAT** with session timestamps.
8. Record limits: missing handshakes, ECH, incomplete capture, unknown payloads.

### 15.7. Display Filters vs. Capture Filters

| Concept | Example | When Used |
|---|---|---|
| **Capture filter** (BPF-like) | `host 192.0.2.42 and port 443` | Filters during capture; can **permanently drop** out-of-filter packets |
| **Display filter** (Wireshark syntax) | `ip.addr == 192.0.2.42 && tls` | Filters display **after capture** |

Do not pass `ip.addr == ...` to BPF capture options expecting valid syntax, nor use `host ...` as a Wireshark display filter. When collecting evidence, **overly narrow capture filters** can drop handshakes, DNS, return paths, or alternate-port traffic, complicating investigation.

## 16. Lawful TLS Decryption Lab Using Session Key Logs

### 16.1. Purpose and Boundaries

This lab demonstrates **why key logs from your own controlled client in an owned environment** allow Wireshark to decrypt a TLS session and inspect requests/responses, whereas certificate private keys normally fail. It **does not teach stealing keys or breaking others' encryption**.

Prerequisites:

- An HTTPS test endpoint you manage, e.g., `https://api.lab.example.test/health`; this domain is illustrative and **will not work verbatim unless configured**.
- A browser/HTTP client build supporting **NSS-compatible TLS key logging** (e.g., `SSLKEYLOGFILE` environment variable in supported browsers and TLS backends).
- Authorization to capture **your test client's own traffic** and store key logs.
- An encrypted, access-restricted workspace; **never use real user cookies/tokens or production credentials**.

### 16.2. Experiment Flow

~~~mermaid
flowchart TD
    A["Own test client + own HTTPS endpoint"] --> B["Create restricted key-log destination"]
    B --> C["Enable client-supported session key logging"]
    C --> D["Capture only authorized lab connection"]
    D --> E["Generate benign HTTPS GET"]
    E --> F["Preserve original PCAP + key log separately"]
    F --> G["Load working copy into Wireshark"]
    G --> H["Configure TLS (Pre)-Master-Secret log filename"]
    H --> I["Confirm decrypted HTTP or supported protocol"]
    I --> J["Document tool/version, limitations, hashes and custody"]
~~~

**Order matters:** the client environment must normally be set **before establishing the session**, and browsers may require a fresh process start. Enabling a key log after a connection opens **does not guarantee** capturing prior session secrets.

### 16.3. Configuring Key Logging on a Lab Machine

~~~bash
# ILLUSTRATIVE on a Linux/macOS lab host with a client supporting SSLKEYLOGFILE.
# The directory must be created/protected per test system policy.
# DO NOT run on a browser profile holding production accounts.
export SSLKEYLOGFILE="$HOME/forensic-lab/session-keys.log"

# After setting filesystem permissions, launch a compatible browser/test client
# in an isolated lab session and visit your managed HTTPS endpoint.
# How browsers honor this variable varies by OS/browser/version.
~~~

On Windows, an equivalent workflow can set the environment variable for the **lab browser process**, though enterprise policies, TLS backends, or sandboxes may ignore it. Never set it globally for production apps or real user profiles.

### 16.4. Decrypting a Capture with Authorized Keys

In Wireshark (where supported):

1. Open the **working copy of the PCAP**.
2. Go to Preferences → Protocols → TLS.
3. Set **(Pre)-Master-Secret log filename** to the lab key log file.
4. Re-dissect packets if needed and inspect `tls`/`http`/`http2` per protocol/dissector support.
5. Record exactly **which TLS segments and traffic** decrypted and which remained encrypted.

With tshark/Wireshark CLI (options vary by version):

~~~bash
# Read-only lab input files; key log contains session secrets.
# DO NOT paste key log paths/contents into public tickets.
tshark -r capture-lab.pcapng \
  -o "tls.keylog_file:/restricted/forensic-lab/session-keys.log" \
  -Y "http || http2" \
  -T fields \
  -e frame.time_epoch \
  -e frame.number \
  -e _ws.col.Protocol \
  -e _ws.col.Info
~~~

Field names and `tls.keylog_file` preferences must be **verified on your exact Wireshark/tshark version**. For QUIC/HTTP3, matching dissector/secret support is required; do not expect `http2` filters to show HTTP/3.

### 16.5. Common NSS Key Log Labels

~~~text
# Labels below illustrate format only, NOT real secrets.
# CLIENT_RANDOM <client_random> <master_secret> (applicable TLS versions/modes)
# CLIENT_HANDSHAKE_TRAFFIC_SECRET <client_random> <secret>
# SERVER_HANDSHAKE_TRAFFIC_SECRET <client_random> <secret>
# CLIENT_TRAFFIC_SECRET_0 <client_random> <secret>
# SERVER_TRAFFIC_SECRET_0 <client_random> <secret>
~~~

**Never share real key logs** merely to prove results. These files can decrypt captured session traffic while secrets apply; protect them like **high-sensitivity credentials/secrets**.

### 16.6. Why Decryption May Still Fail Despite Having a Key Log

| Symptom | Possible Cause | Safe Check |
|---|---|---|
| Key log file is empty | TLS stack/client unsupported, env var didn't reach process | Verify backend/version and lab launch workflow |
| PCAP lacks full handshake | Capture started late, sensor drops, traffic took another gateway | Check time range/packet loss/vantage |
| Keys don't match connection | Multiple profiles/sessions, reused IP/port, wrong run's key log | Correlate connection start/random/secret labels |
| Client used proxy/CDN | Session A's key log does not decrypt Session B | Identify TLS termination/re-encryption hops |
| HTTP/3/QUIC missing under HTTP2 | Dissector/protocol filter mismatch | Check QUIC/HTTP3 support and keys |
| One direction stays encrypted | Missing traffic secret for that direction/key epoch | Inspect which secrets/packets exist in lab |
| Data post-decryption still ciphertext | App added end-to-end encryption inside TLS | Note app-layer encryption; do not attempt unauthorized cracking |
| Decryption errors after packet loss | Missing packet numbers/records/reassembly | Document capture completeness and tool limits |

### 16.7. When Lacking Authority to Export Keys

**Never attempt to dump keys from another person's machine memory or perform unauthorized TLS interception.** Pivot to **endpoint/server logs, authorized reverse proxy telemetry, EDR process evidence, and network metadata**. Inability to decrypt is an acceptable forensic limitation and must be stated honestly in reports.

## 17. TLS Interception/Decryption at Proxies: Benefits and Trade-Offs

Some organizations operate an **enterprise TLS inspection proxy** on authorized traffic per policy. The proxy **terminates one TLS session from the client** and opens a separate session to the server, giving visibility into HTTP plaintext at that control point.

### 17.1. Legal and Trust Prerequisites

- Established **legal basis, disclosed policy, and authorization scope** for monitored traffic/user groups.
- Properly managed client trust stores; never covertly install root CAs on out-of-scope personal devices.
- Never weaken upstream server TLS certificate validation.
- Policy-enforced **decryption bypasses** for regulated sensitive categories; audited exemptions.
- Strong proxy access controls, HSM/CA protection, key rotation, auditing, and retention.
- Account for certificate pinning, mTLS, ECH, QUIC, and apps requiring end-to-end encryption.
- Capacity planning for performance/availability and transparent fail-open/closed behavior.

### 17.2. Interception Is Not "Passive Decryption of the Whole Internet"

~~~mermaid
flowchart LR
    C["Managed enterprise client"] -->|"TLS A"| P["Authorized inspection proxy"]
    P -->|"TLS B"| S["External HTTPS server"]
    P -. "Policy-controlled transaction logs" .-> E["Evidence store"]
    N["Passive sensor outside proxy"] -. "Ciphertext/metadata" .-> P
~~~

PCAPs outside the proxy still see only ciphertext for sessions A or B. **Plaintext visibility** exists only at the proxy if logged within scope; it does not extend to external VPNs, pinned mobile apps, E2E-encrypted payloads, or traffic bypassing the proxy.

### 17.3. Avoiding Side Effects

A compromised inspection proxy CA creates massive risk for **every client trusting that CA**. Controls must balance detection capability against **privacy, trust chains, availability, and central-point-of-compromise risks**. Never propose "disable pinning" or "install an unvetted CA" as standard forensic practice.

## 18. Preserving Key Logs and Ciphertext as Sensitive Evidence

### 18.1. Three Artifact Types to Keep Separate

| Artifact | Content | Sensitivity | Preservation |
|---|---|---|---|
| **Original encrypted PCAP** | Ciphertext, metadata, occasional handshake/protocol plaintext | May contain PII/network intelligence | Read-only/immutable master when feasible, hashed and access-restricted |
| **TLS session key log** | Secrets for one or more scoped sessions | **Highly sensitive**; can decrypt matching sessions | Encrypted, separated permissions, never pasted in tickets/chat, destroyed per retention |
| **Decrypted working artifact** | HTTP content, headers, cookies, auth tokens, business data | Often **more sensitive than raw PCAP** | Need-to-know access, redaction, auditing, never on public dashboards |

A session key log can **elevate the sensitivity of the entire associated PCAP**. Evidence repositories must enforce credential-grade protections even though key logs look like plain hex lines.

### 18.2. Chain of Custody

**Chain of custody** tracks who, when, where, and how evidence was collected, transferred, stored, viewed, and disposed. Example:

~~~yaml
case_id: NF-LAB-2026-010
evidence_id: TLS-KEYLOG-0002
source: authorized-test-client
collection_method: client-supported-key-log
authorization_reference: lab-approval-002
collector: responder-lab-01
collection_time_utc: pending
file_name: client-session-keys.log
byte_size: pending
sha256: pending
encryption: restricted-vault
retention: case-specific
related_pcap_evidence_id: PCAP-0001
working_copy_id: pending
access_control:
  - authorized-forensic-analyst-role
transfers: []
limitations:
  - may-cover-only-supported-client-sessions
~~~

Never populate fake values for `sha256`/byte size and treat them as real evidence; measure from actual artifacts. If a key log is **continuously appended while a client runs**, hashes will change; document snapshot timing and sealing steps before verifying the master copy.

### 18.3. What Does File Hashing Prove?

~~~bash
# Run only on authorized, closed/sealed evidence copies
# inside an access-restricted analysis environment.
sha256sum /evidence/working/capture-lab.pcapng
sha256sum /evidence/working/client-session-keys.log
~~~

SHA-256 verifies **byte identity of the hashed file**, not that data originated from the claimed device, is complete, or was unaltered **before capture/export**. Provenance requires asset identity, collector logs, event timestamps, tool versions, and cross-source corroboration.

### 18.4. Original, Master, and Working Copy

~~~text
Original sensor / source client
        |
        v
Evidence master (verified hash + restricted + preserve)
        |
        +-- Working copy 1: metadata-only analysis
        |
        +-- Working copy 2: controlled decryption
        |
        +-- Derived report: sanitized indicators and findings
~~~

**Never overwrite the original PCAP with a "decrypted" copy.** When exporting decrypted HTTP objects or filtered PCAPs, assign a **derived evidence ID** and document the method, filters, dropped packets, and separate access rights.

### 18.5. Data Minimization

Many questions are answered using metadata and flow counts alone. If you only need to prove a client connected to a destination at 03:04 UTC, **do not expose all cookies, Authorization headers, and user payloads**. Prefer the least invasive data level needed to test hypotheses, obtaining legal/privacy approvals when deeper access is required.

## 19. Correlation: From Encrypted Flows to Exact Process, User, and Service

### 19.1. Why One IP Is Not Enough

An observed network flow:

~~~text
Sensor: FW-EGRESS-A
UTC: 2026-11-28T03:10:15Z
Post-NAT source: 198.51.100.7:51001
Destination: 203.0.113.60:443
Protocol: TCP/TLS
Transferred: 120 MiB outbound within observation window
~~~

Suppose the NAT gateway serves **multiple Pods and VMs**. Identifying the source host requires corresponding mappings:

~~~text
Firewall/NAT record:
  pre-NAT IP:port   -> post-NAT IP:port
  start/end UTC and device/policy context

Kubernetes/cloud record:
  pre-NAT IP at event time -> Pod UID / NIC ID / VM instance ID

EDR/OS record:
  host and socket time -> PID/process/signature/user

Identity/application:
  session/token context -> actual actor/business action
~~~

If NAT mappings or process telemetry are missing, reports must say **"the post-NAT address had a flow to..."** rather than blaming a specific employee.

### 19.2. Joining Records by Bounded Time Windows, Not Exact Equality

Sources exhibit **clock skew, ingestion lag, and sampling**. Joins demanding exact millisecond alignment miss valid evidence. Use **justified bounded time windows**, sequence/event IDs, direction/ports, and independent sources to raise confidence.

### 19.3. Identifying Individual TLS Sessions

An endpoint may open multiple concurrent TCP sessions to the same server IP:443. During analysis:

1. Separate **`tcp.stream`**, 5-tuple, and start/end timestamps.
2. Correlate ClientHello/TLS handshakes if capture is complete.
3. Watch for TLS **session resumption**, HTTP/2 multiplexing, and proxy pooling.
4. For QUIC, use **connection IDs and session context** per dissector, not UDP 5-tuple alone.
5. Apply session key logs only to **matching traffic secrets** to avoid mis-decrypting streams.
6. For user attribution, check application/session request logs; an HTTP connection does not always map to one single user.

### 19.4. Milestones in a Well-Built Timeline

~~~text
03:00:01Z  EDR process A started                     [host evidence]
03:00:03Z  DNS resolver answered domain D            [resolver evidence]
03:00:04Z  NAT translation created                   [network evidence]
03:00:05Z  TLS ClientHello observed                  [PCAP evidence]
03:00:05Z  Encrypted application data observed       [PCAP evidence]
03:00:09Z  Server audit: accepted upload request     [server evidence]
03:00:12Z  Firewall byte counters increased          [flow evidence]
03:00:40Z  Endpoint EDR containment requested        [EDR audit]
03:00:43Z  Egress network policy blocked new flows   [PEP log]
~~~

This is a **hypothetical timeline**, not real incident events. Every row in a real report needs **source record ID, time confidence, device clock/offset, and inference level**. Temporal proximity does not prove causation.

### 19.5. What Constitutes Evidence of a Successful Upload?

- **Outbound network bytes:** proves only that the sensor saw bytes pass, not that the server saved an object.
- **TLS encrypted response:** shows a reply occurred, without revealing HTTP status/body unless decrypted.
- **Proxy/server application access log:** can provide status, request ID, `bytes_received`, and object path if configured.
- **Object storage audit:** can provide operation success, object version/size, and principal.
- **Data-loss prevention alert:** suggests content/rule match; check confidence, scope, and false positives.

Concluding specific exfiltration requires **linking asset, process, destination, successful operation, and data classification**, explicitly documenting gaps if missing.

## 20. Anomaly Detection on Encrypted Traffic Without Reading Content

### 20.1. Building a Behavioral Baseline

A useful baseline covers:

- Destination domains/IPs/ASNs aligned with approved services and update mechanisms.
- Flow durations, packet/byte distributions, and upstream/downstream ratios.
- Periodicity, time-of-day patterns, first-seen destinations, and cross-region variations.
- DNS behavior per resolver, plus DoH/DoT adoption where part of enterprise policy.
- TLS/QUIC handshake failures, version/ALPN shifts, and uncommon fingerprints in context.
- Process lineage, binary signer/hash, user sessions, and host security posture.
- Security policy events: firewall denies, WAF blocks, proxy allows, VPN identities.

Never treat baselines as absolute allowlists: **malware can abuse CDNs/legitimate SaaS**, and benign software changes domains/traffic patterns after updates.

### 20.2. Analyzing Periodicity

Suppose a sensor observes 30 TLS sessions starting roughly 60 seconds apart over 30 minutes. This can resemble a **beaconing pattern**, yet can also be:

- Monitoring heartbeats or device management check-ins.
- Cloud SDK refreshes, proxy health polling, or software updaters.
- Browser background syncs, analytics, or endpoint protection agents.

Elevate suspicion only with **process context, destination ownership from trusted sources, user/host behavior, unexpected changes, and corroborating evidence**.

### 20.3. Outbound-Heavy Spikes and Transfer Anomalies

A host uploading large byte volumes in 10 minutes warrants investigation when:

- The host has no business reason to transfer data to that region.
- A new/unsigned process opened the connection after a suspicious execution event.
- The new destination belongs to infrastructure with no business relationship.
- Object/API logs confirm successful transfers matching sensitive data.
- It correlates with privilege changes, data staging, or unusual file access.

However, **an outbound byte spike alone is insufficient**. Backups, video conferences, legitimate file sync, or container image pushes also generate heavy traffic.

### 20.4. Detection Rules Must Be Probabilistic and Evidence-Backed

~~~yaml
# PSEUDOCODE POLICY-AS-INTENT, not verbatim production deployment.
rule: unusual-encrypted-egress-investigate
window: 15m
conditions:
  - first_seen_destination_for_asset
  - outbound_bytes_exceed_asset_baseline
  - process_not_in_approved_inventory
corroboration:
  - dns_or_proxy_resolution
  - cloud_nat_mapping_and_process_identity
  - endpoint_file_or_object_access_context
severity: analyst-triage-not-automatic-guilt
actions:
  - open-case-with-evidence-references
  - verify-asset-and-destination-ownership
  - preserve-external-network-and-identity-logs
  - escalate-containment-only-per-approved-playbook
~~~

This is a model for **investigative triage prioritization**, not a deterministic malware-family signature. Automated containment can disrupt operations; weigh policy, confidence, and impact.

### 20.5. Privacy Boundaries of Traffic Analysis

Even without decryption, traffic patterns can reveal personal behavior. Apply **purpose limitation, minimization, retention, transparency, and access controls** per policy/law. Never use traffic-shape inference algorithms to make definitive personal claims without validation.

## 21. Case Study 1 — Large HTTPS Upload Suspected as Exfiltration

### 21.1. Hypothetical Scenario

A research workstation exhibits a 12-minute outbound HTTPS flow to a cloud/CDN IP absent from its baseline. The egress sensor records **1.2 GiB of network bytes outbound from the client**. EDR logs a new process launched around the same time. An automated alert labels it **possible data exfiltration**.

~~~text
03:00:00Z  Process creation event on workstation      [EDR]
03:00:10Z  DNS lookup to a previously unseen domain   [resolver logs]
03:00:12Z  TLS ClientHello and handshake observed     [PCAP]
03:00:14Z  Outbound application-data records begin    [PCAP]
03:12:15Z  Flow ends, high outbound bytes recorded    [firewall]
03:15:00Z  SOC analyst opens investigation case       [case management]
~~~

All timestamps, byte counts, and entities are **training assumptions**, not real incident evidence.

### 21.2. What Is Confirmed Immediately?

| Observation | Supported Conclusion | Unknown |
|---|---|---|
| Firewall flow 1.2 GiB outbound | That byte volume crossed the sensor per log semantics | How much actual app payload vs. retransmissions? |
| TLS ClientHello | Client initiated a TLS handshake with observed metadata | Which files were sent over HTTPS? |
| Prior DNS query | Resolver logged a lookup around that time | Did that process actually use that DNS answer? |
| EDR new process | Host spawned a process near session start | Did that process actually own the socket? |
| CDN destination | Traffic went to shared/cloud infrastructure | Malicious or legitimate SaaS? |

**Do not write "1.2 GiB of documents were stolen"** from flow counts. This is only a **high-volume upload lead** requiring structured investigation.

### 21.3. Investigation Methodology

1. Record **host/agent/asset ID**, IP/MAC, and session times; verify NAT mappings.
2. Identify exact **PID/process image/hash/signature, parent process, and user session** via EDR.
3. Check change/approved software inventory: backup clients, storage sync, or software updaters?
4. Verify DNS/HTTPS metadata where not hidden by ECH/DoH; do not rely solely on SNI/CDN IP.
5. Collect **proxy logs and server/cloud object storage audits** if systems/partners fall within authorized scope and logging is valid.
6. Cross-check **application file activity** under legal/policy authority, avoiding arbitrary inspection of unrelated personal data.
7. Where authorized server/app logs exist, inspect **request outcome, content length, object key, and user identity**.
8. Assess risk and decide on **endpoint/network containment** per playbook if ongoing harm is suspected.
9. Clearly separate `observed`, `inferred`, `confirmed`, and refuted hypotheses.

### 21.4. Two Divergent Outcomes

~~~text
Branch A — Legitimate explanation:
  EDR process matches approved backup sync client.
  Job ID corresponds to scheduled encrypted backup.
  Server audit shows an authorized backup object.
  Conclusion: high outbound encrypted traffic was expected.

Branch B — Suspicious explanation:
  Process hash/signature is unrecognized.
  Identity accessed sensitive local objects outside expected role.
  Server/object audit confirms upload to an unauthorized destination.
  Conclusion: probable or confirmed exfiltration based on combined evidence.
~~~

Without app/server evidence, report **"suspected encrypted egress with high outbound volume; exact content/outcome not established"** rather than inflating certainty.

### 21.5. Lesson Learned

**Traffic metadata helps detect and scope**, while independent sources are needed to assign actors and identify data. Using HTTPS makes traffic neither trustworthy nor malicious; **context and evidence** decide.

## 22. Case Study 2 — Having a TLS 1.3 PCAP Without Session Keys

### 22.1. Hypothetical Context

An IR team obtains a PCAP of an internal API using TLS 1.3 from 02:00–02:30 UTC. They want to know whether a request called `/admin/export` or `/v1/health`. The sensor sits **outside the ingress gateway**, capturing full TCP handshakes without NSS session key logs. The team holds the public certificate and matching server private key from the ops vault.

**Common mistake:** "Just load the server's RSA private key into Wireshark to open HTTPS." For TLS 1.3, old RSA key-transport decryption does not apply.

### 22.2. Correct Handling Workflow

~~~mermaid
flowchart TD
    PC["TLS 1.3 PCAP"] --> META["Read ClientHello/flow metadata"]
    META --> ASK{"Need exact HTTP path?"}
    ASK -- "No" --> REPORT["Report metadata + limitations"]
    ASK -- "Yes" --> LOG["Obtain authorized ingress/app access logs"]
    LOG --> COVER{"Logs sufficiently complete?"}
    COVER -- "Yes" --> MATCH["Correlate request ID/time/identity"]
    COVER -- "No" --> K{"Authorized matching session secrets available?"}
    K -- "Yes" --> DEC["Decrypt working copy in controlled lab"]
    K -- "No" --> GAP["Document evidence gap"]
    MATCH --> REPORT
    DEC --> REPORT
    GAP --> REPORT
~~~

### 22.3. Realities of PFS

- The server certificate's public key **does not encrypt HTTP records directly**.
- TLS 1.3 uses traffic secrets from its key schedule; the server certificate private key **cannot reconstruct** session secrets from a PCAP.
- If an organization-controlled **test client** logged session keys for that exact session, supported analyzers can decrypt it.
- Lacking session secrets does not justify "brute-forcing TLS"; pivot to **ingress access logs, app traces, and identity/audit logs**.
- If a reverse proxy terminates TLS before calling the backend, proxy request logs can supply path/status without touching raw cryptographic keys.

### 22.4. When Logs Are Missing

Suppose ingress logs record only request counts **without method/path**, and session keys were not captured. Valid conclusion:

~~~text
Confirmed:
  Client IP 192.0.2.42 opened TLS 1.3 connection to ingress.
  Application data was exchanged during observed window.
  No reliable plaintext request path was observed in PCAP.

Not established:
  Whether /admin/export was called.
  Whether export action succeeded.
  Which object, if any, was transferred.

Next evidence needed:
  Server/application audit, authorized client telemetry,
  request tracing, object storage access logs, IAM events.
~~~

Never "decrypt by guessing" paths from packet lengths. If all other sources are also missing, record an **unresolved finding**.

### 22.5. Architectural Improvements

- Ensure ingress/APIs emit **privacy-aware structured access logs** with request IDs and method/route/status.
- Bind client/service identity, UTC timestamps, and TLS termination points.
- Maintain sufficient retention for IR and protect logs from attacker deletion.
- Avoid logging Authorization headers, cookies, bearer tokens, or bulk user data.
- For organization-owned lab/testing, enable **controlled client session key logs** under change approval to test dissectors—never maintain fleet-wide user key logs.

### 22.6. Lesson Learned

**Forward secrecy is a security property worth preserving**, not an obstacle to disable. Sustainable investigative capability comes from **forensic readiness and well-placed telemetry**, never weakening production TLS.

## 23. Case Study 3 — QUIC and DoH Causing Missing DNS/HTTP Logs

### 23.1. Hypothetical Context

Network ops observes rising UDP/443 traffic to a CDN IP across many laptops after a browser update, while internal DNS resolver query volume drops 30%. An analyst hypothesizes **"all hosts switched to DNS tunneling or malware covert channels"**.

Initial observations **do not support** that conclusion:

- HTTP/3 adoption naturally increases QUIC traffic share.
- Browsers/OSes may enable DoH by policy or rely more on caching.
- Resolver logs may be missing due to collector/sampling issues.
- UDP/443 does not prove DoH; QUIC carries many application types.

### 23.2. Hypothesis Breakdown

| Hypothesis | Required Evidence | Responsible Test |
|---|---|---|
| Browser update enabled HTTP/3 | Browser/version rollout, ALPN/protocol metrics | Compare baselines pre/post update |
| DoH configured legitimately | Managed browser/OS resolver policies | Read managed configs and logs; do not force decryption |
| DNS collector dropping data | Scrape/ingest/retention metrics | Inspect coverage, lag, sampling |
| Malicious encrypted DNS traffic | Endpoint process evidence, domains/identities, anomalous behavior | Correlate EDR and policy; never infer from port alone |
| Legitimate CDN traffic growth | App inventory, user load, CDN IP/hostname context | Confirm service ownership |
| UDP fallback affecting connectivity | Firewall/QUIC support, HTTP/2 comparison | Controlled test on owned endpoint |

### 23.3. Minimizing Content Access

Verifying a browser DoH/HTTP3 rollout **does not require decrypting all user HTTPS payloads**. Rely on managed client configurations, software inventory, OS/browser protocol metrics, synthetic tests, and scoped egress logs.

If a few endpoints also exhibit anomalous process behavior, open targeted cases with evidence rather than pulling all users into an incident based solely on traffic volume shifts.

### 23.4. Lesson Learned

**Partial loss of visibility does not equal an attack.** As encrypted protocols evolve, security teams must adapt **measurement points, endpoint telemetry, and detection logic** while respecting privacy.

## 24. Troubleshooting Encrypted Data and Decryption Outcomes

### 24.1. Symptom and Testable-Cause Matrix

| Symptom | Hypothesis | Safe Verification |
|---|---|---|
| Wireshark shows only `Application Data` | Normal encrypted TLS/QUIC payload | Check protocol/session and whether valid keys exist |
| Have server certificate but TLS 1.3 won't decrypt | Server private key cannot derive traffic secrets | Seek authorized session key log or app/proxy logs |
| TLS 1.2 won't decrypt with RSA private key | ECDHE handshake, incomplete capture, wrong key | Check cipher suite/key exchange; never downgrade TLS |
| Key log is empty | Client/TLS backend unsupported, env var missed process | Check client build/profile and when logging was enabled |
| Key log has entries yet requests stay encrypted | Wrong session, wrong direction/epoch, proxy, missing packets | Correlate secrets/handshakes/timestamps and tool version |
| HTTP/2 absent after "decryption" | Analyzer missing ALPN/dissector config, incomplete data | Inspect protocol negotiation and dissector |
| QUIC present yet `http2` shows nothing | HTTP/3 runs on QUIC, not HTTP/2 | Use supported QUIC/HTTP3 dissectors/filters |
| UDP/443 not recognized as QUIC | Different protocol, non-standard traffic, dissector/version | Check signatures/handshakes/endpoint telemetry |
| QUIC Initial readable yet content encrypted | Initial protection differs from 1-RTT/application keys | Do not confuse Initial decryption with HTTP/3 decryption |
| SNI missing or shows cover name | ECH, no SNI, QUIC client mode, or incomplete capture | Check ECH/client/app/proxy logs per authority |
| DNS query logs vanished | DoH/DoT, cache, split DNS, collector outage | Check client resolver config and coverage metrics |
| JA3 fingerprint changed fleet-wide | Browser update, GREASE/ordering, TLS library | Compare change timeline and TLS/endpoint versions |
| JA3 matches malware TI on benign app | Shared TLS library, false positive | Check process/signer/destination context and TI provenance |
| PCAP shows only outer VPN endpoints | Sensor sits outside IPsec/WireGuard tunnel | Check gateway inner-flow logs or authorized inside sensor |
| Flow bytes mismatch application bytes | Headers, retransmissions, sampling, NAT, bidirectional capture | Document measurement semantics, vantage, and units |
| Server lacks request logs despite TLS in PCAP | TLS terminated before server, ingress/CDN, log gap | Correlate termination point and edge/proxy logs |
| One IP maps to many hosts | NAT/DHCP/VPN/CDN/shared resolver | Gather exact 5-tuple and UTC-bounded mappings |
| `tcp.stream` shifts across captures/restarts | Index is file/dissector-local ID | Never use `tcp.stream` as a global identifier |
| Decrypted artifact has multiple requests in one stream | HTTP/2 multiplexing or keepalive | Use stream/request IDs and app logs |
| Data inside TLS still looks random | App-layer encryption/compression/custom protocol | Check app contract before guessing |
| PCAP opens without full handshake | Capture started late, packet drops, snaplen cutoff | Check capture metadata, logs, and handshake presence |
| Only one traffic direction visible | Asymmetric routing, SPAN config, filter | Check topology, counters, and second vantage |
| TLS handshake errors spike post-deploy | Certificate/SAN, SNI, trust, clock, TLS policy | Check client/server TLS logs and certificate inventory |
| PCAP timestamps differ from EDR | Sensor NTP/clock skew, timezone, ingest delay | Keep raw UTC offsets; normalize on working copy |
| Artifact hash changes after transfer | File still appending, copy error, wrong version | Compare size, snapshot/sealing, and custody history |
| Packet timestamps differ from flow logs | Flow aggregation/start/end semantics, export lag | Compare source clocks/windows and sampling |
| HTTP object export misses specific file | TLS still encrypted, app compression/chunking/multipart | Check server/application audits and transaction IDs |
| IDS flags encrypted packet "suspicious" | Rule matched metadata/TLS handshake or heuristic | Inspect rule fields/detection logic; do not assume payload inspection |
| Proxy has plaintext while outside PCAP stays encrypted | TLS termination/re-encryption splits sessions | Model TLS A/B and capture locations |
| Analysis evidence contains bearer token | Decrypted content exposed credentials | Halt distribution; restrict/redact/audit per procedure |

### 24.2. Sequence When Decryption Fails

1. **Identify the actual protocol:** TLS/TCP, QUIC, SSH, VPN, or app-layer encryption?
2. **Check PCAP completeness:** capture window, handshakes, dropped packets, snaplen.
3. **Determine sensor placement:** pre- or post-proxy/NAT/VPN/TLS termination?
4. **Classify key exchange and version:** legacy TLS 1.2 RSA vs. (EC)DHE/TLS 1.3?
5. **Verify lawful secret sources:** controlled client key log, authorized app/proxy logs.
6. **Verify key log coverage:** session, direction, time/epoch, client/TLS backend.
7. **Check tool/dissector:** Wireshark/tshark version, field filters, HTTP2/3 support.
8. **If still undecryptable:** continue with metadata, endpoint, IAM, DNS, flow, and application logs.
9. **Document limits:** unknown content/responses, attribution confidence, and root cause gaps.
10. **Preserve results:** hash masters, maintain custody, and sanitize reports.

### 24.3. Error Codes Are Not Proof of an Attacker

A TLS `handshake_failure` alert can stem from **cipher/version mismatch or certificate issues**, not necessarily intrusion. A TCP `RST` can stem from app closure, firewall policy, idle timeout, middleboxes, or network errors. QUIC connection migration can reflect normal mobile roaming. Security verdicts require context and multi-source evidence.

## 25. Matrix of 40 Tests for Encrypted Traffic Forensics

The matrix below provides **recommended tests for authorized labs and process evaluations**, not executed test results. Tests touching keys/HTTP content apply solely to **team-owned clients and endpoints** using non-sensitive test data. When decryption authorization is absent, **PASS** means accurately reporting limits and finding alternative sources—not forcing plaintext extraction.

| Test ID | Verification Target | Method / Source | PASS Criteria |
|---|---|---|---|
| **CAP-01** | Correct asset and sensor location | Asset inventory + PCAP metadata | Source/vantage/time clearly documented |
| **CAP-02** | Capture includes full handshake | Inspect first packets and time range | Present or missing portions explicitly noted |
| **CAP-03** | Snaplen/packet drops checked | `capinfos`, sensor counters | No overclaiming on incomplete captures |
| **CAP-04** | RX/TX flow direction clear | TCP/UDP conversations + topology | No double-counting across tunnels/NAT |
| **CAP-05** | Packet vs. flow semantics separated | Compare PCAP and cloud flow logs | Accounts for sampling/aggregation/overhead |
| **CAP-06** | Both IPv4 and IPv6 evaluated | Display filters + interface inventory | No blind spots on IPv6 traffic |
| **TLS-01** | TLS 1.2 vs. TLS 1.3 distinguished | ClientHello/ServerHello, dissector | Protocol and handshake version recorded |
| **TLS-02** | TLS 1.3 not assumed decryptable via cert key | Lab PCAP test | Does not claim server private key suffices |
| **TLS-03** | TLS 1.2 ECDHE not confused with RSA key exchange | Cipher suite inspection | Correctly explains forward secrecy |
| **TLS-04** | Key log matches controlled session | Client-controlled lab test | Decrypts exact session without cross-talk |
| **TLS-05** | Missing key log handled properly | Lab test without key logging | Metadata-only; no HTTP content claims |
| **TLS-06** | TLS A/B segments separated across proxy | Topology + proxy/server logs | Segment A keys not expected to open Segment B |
| **TLS-07** | Cert identity not inferred from IP/SNI alone | Validated client/server TLS records | Hostname/cert validation separated |
| **TLS-08** | Resumption/PSK/0-RTT considered | Controlled lab resumption test | Does not assume full handshake always appears |
| **TLS-09** | Decrypted HTTP content protected | Key log/working copy access review | Raw tokens/bodies restricted and redacted |
| **ENC-01** | QUIC distinguished from TCP/TLS | UDP/443 samples + QUIC dissector | Does not use `tcp.stream` for QUIC |
| **ENC-02** | QUIC Initial separated from app secrets | QUIC lab capture | Does not equate Initial decrypt with HTTP/3 decrypt |
| **ENC-03** | ECH inner hostname protected | ECH-capable controlled test if supported | Outer SNI not treated as real site |
| **ENC-04** | DoH/DoT queries unreadable from middlebox | Controlled resolver traffic | QNAME not guessed from ciphertext |
| **ENC-05** | DoH vs. DNS logging gaps explained | Browser/resolver configuration | Missing logs explained via coverage |
| **ENC-06** | SSH commands not inferred from packet sizes | SSH lab + authorized OS audit | Command evidence drawn only from content logs |
| **ENC-07** | VPN outer/inner addresses separated | Tunnel topology + inside/outside logs | Outer gateway IP not blamed on one host |
| **ENC-08** | JA3/JA4 not treated as unique identity | Browser rollout/fingerprint test | False-positive review and corroboration applied |
| **COR-01** | NAT source mapping accurate | Pre/post NAT 5-tuple + UTC | Host not misattributed via public IP |
| **COR-02** | DHCP/Pod IP reuse handled | Lease/Pod UID creation timestamps | Endpoint not attributed using current IP |
| **COR-03** | Process attribution time-bounded | EDR socket/PID/process creation | Does not rely blindly on reusable PIDs |
| **COR-04** | DNS/flow correlation accurate | Resolver logs, UTC, cache context | Hostname not asserted when data lacks it |
| **COR-05** | Application success separated from bytes | Server audit + flow evidence | Uploaded bytes not called confirmed exfil |
| **COR-06** | Missing request log not "didn't happen" | Log coverage/ingest/retention | Blind spots and uncertainty stated |
| **COR-07** | Multi-source timeline consistent | EDR, FW, proxy, cloud events | Original timestamps + uncertainty kept |
| **EVD-01** | PCAP master preserved | Evidence vault, hash, permissions | Master untouched outside procedure |
| **EVD-02** | Key log protected as secret | Encryption, access audit, retention | Secrets unexposed beyond forensic role |
| **EVD-03** | Working copy separated from original | Master/workcopy evidence IDs | Derived outputs trace back to source |
| **EVD-04** | Chain of custody complete | Collector/transfers/UTC/receipts | Every handoff traceable |
| **EVD-05** | Hash and byte size verified | SHA-256 pre/post transfer | Transferred bytes verified or explained |
| **EVD-06** | Privacy/data minimization enforced | Decrypted report review | No out-of-scope credentials/PII |
| **IR-01** | Right evidence chosen without decryption | Tabletop encrypted incident | Endpoint/server logs identified rationally |
| **IR-02** | Suspected exfil not overstated | Case study review | Separates observed/inferred/confirmed |
| **IR-03** | Sound containment decisions made | Approved IR decision tree | Does not delay containment waiting for decryption |
| **IR-04** | Report shows reproducibility/limitations | Independent analyst review | Methods/versions/coverage/unknowns explicit |

### 25.1. How Are Tests Graded?

**PASS:** uses appropriate tools/protocols/vantage, preserves evidence provenance and timing, protects data within scope, and meets evidentiary criteria. For "TLS 1.3 cannot be decrypted via private key", accurately reporting the limitation **is a PASS in knowledge and process**.

**FAIL:** fabricating unobserved content, misattributing domain from ECH outer SNI, expanding collection beyond authority, leaking key logs, or misattributing sources due to NAT/DHCP.

**INCONCLUSIVE:** PCAP missed handshake, wrong capture point, missing session secrets, lacking corroborating logs, unmeasured clock skew, or uncertain tool protocol support. Never turn missing evidence into "no intrusion occurred".

### 25.2. Sample Test Record

~~~yaml
test_id: TLS-05
environment: approved-encrypted-traffic-lab
time_utc: pending
case_id: NF-LAB-2026-010
protocol: TLS1.3-over-TCP
sensor_location: outside-of-lab-server
client_identity: test-client-01
key_log_present: false
expected:
  read_visible_handshake_metadata: true
  plaintext_http_available: false
  no_private_key_bruteforce_or_weakened_tls: true
  record_limitations: true
evidence_required:
  - original-pcap-hash-and-size
  - sensor-location-and-time-window
  - handshake-version-analysis
  - analyzer-version-and-display-filters
  - log-source-correlation-plan
result: pending-execution
~~~

This is a **learning template**, not output from an executed test. Never set `result: pass` before actually verifying.

## 26. Runbook for Investigating Encrypted Network Traffic

This runbook serves **SOC/CSIRT/DFIR, network/security operations, and application/platform owners**. Adapt steps to actual incidents, legal/privacy policies, and **which points the organization controls**. Decryption is not required to produce a valuable report.

### Step 1 — State a Specific Investigative Question

Avoid vague requests like "decrypt the PCAP". Instead ask:

- Did an endpoint connect to the suspected destination within the 10-minute window?
- How many data bytes moved per **capture point** and direction?
- Which exact **process/identity** opened the connection?
- Which website/domain or service can be verified, and from which source?
- Are HTTP methods/routes available in **app/proxy logs**?
- Was data actually uploaded/downloaded and successfully written?
- Was traffic blocked, did TLS handshakes fail, or did the app return errors?

Tag each question as **metadata sufficient** vs. **requires authorized content/keys**. This curbs over-collection.

### Step 2 — Check Authorization and Privacy Scope

~~~text
Incident ID and investigator role:      documented
Assets and network segments allowed:   documented
Purpose and time range:                 limited
Required approval for TLS key logs:     documented
Expected personal/secret data exposure: assessed
Evidence storage and retention:         approved
Oversight/escalation contacts:          identified
~~~

Never upload private keys or decrypted PCAPs to unapproved online analyzers. In multi-tenant organizations, sensor admin rights **do not automatically authorize reading all tenants' contents**.

### Step 3 — Preserve the Original

1. Record source sensor, interface, location/topology, UTC time range, and acquisition method.
2. Copy PCAP into an access-restricted evidence repository; hash and record file size.
3. Preserve the **original**, creating separate working copies for filtering, parsing, or decryption.
4. Preserve DNS, firewall/NAT, VPN, IdP, EDR, cloud, and proxy/app logs within the same incident window.
5. Record sampling, packet loss, snaplen, collector lag, and clock offset; never "edit" originals to fit theory.

### Step 4 — Classify Protocols and Encryption Points

~~~mermaid
flowchart TD
    A["Preserved encrypted capture"] --> B["Identify transport and tunnel"]
    B --> TLS{"TLS TCP?"}
    B --> QUIC{"QUIC UDP?"}
    B --> VPN{"SSH/VPN/other?"}
    TLS -- "Yes" --> TM["TLS handshake/metadata + PFS assessment"]
    QUIC -- "Yes" --> QM["QUIC version/IDs/packet protection"]
    VPN -- "Yes" --> VM["Outer/inner mapping and gateway logs"]
    TM --> COR["Correlate with endpoint, server, identity, DNS"]
    QM --> COR
    VM --> COR
~~~

When multiple encryption layers exist (outer WireGuard, inner HTTPS; TLS A to CDN then TLS B to backend), map **each layer and key domain** before requesting additional evidence.

### Step 5 — Build a Metadata-Only Timeline

- Separate sessions by 5-tuple/timestamps and local TCP stream IDs; QUIC uses its own connection ID logic.
- Extract first/last observed packets, directional bytes/packets, and packet-loss indicators.
- Record visible handshake fields **noting ECH/TLS 1.3/QUIC limits**.
- Correlate DNS/NAT/IdP/EDR to bind source assets and processes.
- Check software rollout/change history and authorized user activity context.
- Formulate testable hypotheses; never label "stolen" solely from upload bytes.

### Step 6 — Decide Whether Decryption Is Necessary

~~~mermaid
flowchart TD
    C["Investigation question not yet answered"] --> Q{"Can endpoint/server logs answer it?"}
    Q -- "Yes" --> L["Collect approved structured logs"]
    Q -- "No" --> K{"Matching session secrets available lawfully?"}
    K -- "Yes" --> D["Controlled decryption of working copy"]
    K -- "No" --> N["Document limitation and alternatives"]
    D --> P["Protect/redact decrypted results"]
    L --> P
    N --> P
    P --> R["Evidence-based findings"]
~~~

**Never weaken TLS, strip certificate pinning without authority, or use out-of-scope tokens/keys.** If an active threat is causing harm, containment per IR playbook must not wait for decryption to finish.

### Step 7 — When Authorized Key Logs Are Available

1. Verify key log source/client, session scope, and authorization reference.
2. Store the key log in **separate restricted storage**, recording hash/size/chain of custody.
3. Use a working copy of the PCAP and a recorded Wireshark/tshark version.
4. Load the session key log via analyzer preferences; examine only **traffic actually decrypted**.
5. Do not extrapolate from one session to other sessions or other TLS segments.
6. Extract only **fields required for the question**, redacting credentials/PII per policy.
7. If data inside TLS has additional app-level encryption, document the next encryption layer.
8. Confirm against **application/server audits** when possible and state confidence.

### Step 8 — Report and Handoff

A strong report covers:

| Section | Requirements |
|---|---|
| **Question and scope** | Objectives, assets, data/time scope, authorization |
| **Evidence inventory** | IDs, sources, hashes, sizes, timestamps, custody |
| **Observation point** | Where PCAP was taken, pre/post NAT/VPN/CDN/TLS termination |
| **Protocol assessment** | TLS/QUIC/SSH/VPN versions, visible metadata, encryption limits |
| **Timeline** | Original UTC times, clock offsets, confidence |
| **Correlation** | EDR processes, IP mappings, DNS, identity, app audits |
| **Decryption status** | None / partial / authorized full; exact sessions covered |
| **Findings** | Observed facts, inferences, alternatives, uncertainty |
| **Response recommendations** | Containment/revocation/patching/monitoring per policy |
| **Privacy and retention** | Protected sensitive material, retention, and access owners |

### Step 9 — Review and Improve Forensic Readiness

Post-incident review:

- Do endpoint, proxy, and application logs record request IDs/actors **without logging raw tokens**?
- Do DNS/VPN/flow logs have sufficient retention for detection lead times?
- Are NAT/Cloud/Kubernetes identity mappings accurate at event time?
- Are QUIC/DoH/ECH visibility gaps **documented in the threat model**?
- Do Wireshark/tshark/collector tools have tracked versions and validation tests?
- Did hashing/chain-of-custody, encryption, secure sharing, and evidence permissions work smoothly?
- Do encrypted-traffic detection rules manage false positives with feedback loops?
- When protocols evolve, is there a plan to upgrade instrumentation rather than weaken encryption?

**Forensic readiness** is built ahead of time: structured logs, synchronized clocks, endpoint identities, and lawful telemetry hooks. That preserves investigative capability while protecting user transport confidentiality.

## 27. Practical Exercises and Suggested Answers

### Exercise 1 — Ciphertext or Plaintext?

A PCAP contains many TLS Application Data records. An analyst claims to have seen JSON contents inside despite having no decryption or proxy/app logs. Is that claim valid?

*Answer:* No. The PCAP shows only encrypted records and metadata within the capture scope; JSON contents are unverified.

### Exercise 2 — TLS 1.3 and Server Private Key

An IR team has a TLS 1.3 PCAP, public certificate, and server private key. Can they decrypt all HTTPS requests using the RSA private key like legacy TLS 1.2 RSA key exchange?

*Answer:* No. TLS 1.3 derives traffic secrets from its key schedule; certificate private keys do not reconstruct session secrets. Matching authorized session keys or endpoint/proxy logs are required.

### Exercise 3 — Forward Secrecy

Why does a server private key leak one year later not automatically make all prior TLS 1.3 sessions decryptable?

*Hint:* With proper ephemeral key agreement / forward secrecy, traffic secrets are not derived from the long-term certificate private key; however, if endpoints stored keys/traffic logs, confidentiality could still be exposed.

### Exercise 4 — Legacy RSA Key Exchange

For an older TLS 1.2 session using legacy RSA key exchange, can passive decryption succeed from PCAP plus server private key?

*Hint:* **Potentially yes** under the right conditions—matching key exchange, complete handshake, exact key, and analyzer support; do not generalize this to TLS 1.2 ECDHE/DHE.

### Exercise 5 — TLS A/B

A client connects via TLS to a CDN, which opens a new TLS session to ingress. Does the client's key log automatically decrypt traffic between the CDN and ingress?

*Answer:* No. The two sessions have independent secrets. Identify segments and evidence sources for each session separately.

### Exercise 6 — SNI and ECH

A QUIC ClientHello shows outer SNI `public-cover.example.test`. Can we conclude the user actually visited that website?

*Answer:* No. ECH may protect the inner ClientHello and true hostname; outer SNI is not verified user intent.

### Exercise 7 — Encrypted DNS Resolver

Internal DNS logs miss queries when browsers enable DoH. Can we conclude the browser resolved no domains or is performing exfiltration?

*Hint:* No. Inspect browser/MDM resolver policies, caches, traffic to resolvers, logging coverage, and process context.

### Exercise 8 — QUIC Initial

Wireshark parses QUIC Initial packets. Does that let it read all HTTP/3 requests without matching secrets?

*Answer:* No. Initial packet protection differs from 1-RTT application traffic protection.

### Exercise 9 — SSH Host Private Key

Given an SSH host private key and a shell session PCAP, can you decrypt commands typed by the user in modern SSH?

*Hint:* Not from the host key alone. You need authorized OS auditing, bastion/session recordings, or endpoint forensic evidence.

### Exercise 10 — IPsec Outer/Inner Flows

An Internet sensor sees ESP flows between two VPN gateways. Can it identify which internal workstation accessed a database?

*Hint:* Not directly. Collect gateway inner-flow logs, VPN session/user identities, DHCP/NAT mappings, and timestamped application audits.

### Exercise 11 — JA3 Fingerprint

A JA3 hash matches a line in malware threat intelligence. Should the host be automatically wiped or declared infected?

*Answer:* No. Fingerprints are non-unique; corroborate with process, signer, behavior, destination, and TI provenance.

### Exercise 12 — Throughput vs. Content

The firewall logs 600 MiB outbound to a new IP. Can we report that 600 MiB of confidential documents were stolen?

*Answer:* No. That is observed traffic volume at a measurement point; verify application bytes, object/data classification, transfer success, actor, and policy.

### Exercise 13 — NAT Mapping

Two VMs share a public NAT IP. How do you distinguish which VM initiated a TLS connection?

*Hint:* Use pre/post NAT source port mappings, UTC time windows, cloud NIC/instance IDs, and endpoint logs.

### Exercise 14 — DHCP/Pod IP Reuse

Pod `A` was deleted at 10:00 and Pod `B` received its IP at 10:03; which Pod owned a flow at 09:58?

*Hint:* Check Pod UIDs, creation/deletion events, CNI flow logs, and timestamps. Never attribute the flow to Pod B merely because B currently holds the IP.

### Exercise 15 — Packet Loss in Capture

Wireshark decrypts some packets then stops decoding subsequent records. Besides wrong keys, what can cause this?

*Hint:* Missing packets, capture drops, snaplen truncation, QUIC packet-number context, key updates/epochs, or tool limitations.

### Exercise 16 — Key Logs and Confidentiality

Why must browser session key logs never be attached to public tickets, even if the PCAP is already attached?

*Answer:* Matching session secrets turn PCAP ciphertext into plaintext exposing credentials/PII. Enforce restricted encrypted storage and custody.

### Exercise 17 — Hashing

A PCAP has a matching SHA-256 after copying. Does this prove the sensor missed zero packets and the attacker did not tamper prior to capture?

*Answer:* No. Hashing verifies bytes post-collection; provenance and completeness require metadata, sensor health, drop counters, and corroborating sources.

### Exercise 18 — Display Filters

What is the difference between `host 192.0.2.42 and port 443` and `ip.addr == 192.0.2.42 && tls` in Wireshark?

*Hint:* The first is capture/BPF filter syntax that can drop packets at capture time; the second is display filter syntax filtering visibility on already captured data.

### Exercise 19 — Unseen TTFB/Errors

A client completes a TLS handshake, yet the server has no application access log. Does that prove the client sent no HTTP request?

*Answer:* No. Requests may be blocked at ingress, logging may be off/incomplete, traffic may hit another region, or capture may be partial. Check path and telemetry coverage.

### Exercise 20 — Periodicity Anomalies

An endpoint initiates TLS connections every 60 seconds. Name at least three benign explanations and three evidence sources to distinguish them from C2.

*Hint:* EDR heartbeat, sync agent, cloud API polling; check EDR process lineage, approved software inventory, destination ownership/proxy logs, change schedules, and identity/context.

### Exercise 21 — CDN Traffic

A PCAP shows a CDN IP without clear SNI. Why shouldn't you report the exact URL visited?

*Hint:* Shared IP hosting, ECH, TLS-encrypted HTTP Host/path, and routing/connection reuse; authorized proxy/app/browser logs are needed.

### Exercise 22 — Incident Response

A host is actively exfiltrating sensitive data. Analysts want to keep the connection open an extra hour trying to obtain key logs. How should you handle this?

*Hint:* Coordinate with the incident commander, prioritize stopping ongoing harm per playbook, preserve EDR/network/identity evidence, and never delay containment indefinitely just to get plaintext.

### Exercise 23 — Reporting Uncertainty

A PCAP and firewall logs prove only an **attempted encrypted connection** with no server outcome. Write two conclusion sentences: one permissible and one lacking evidence.

*Hint:* Permissible: "Sensors observed a TLS connection attempt to 203.0.113.50:443 during window X." Insufficient: "The server received and saved data file Y" without application/object logs.

### Exercise 24 — Designing Forensic Readiness

Design a minimal logging stack for **browser → CDN/WAF → ingress → microservices → cloud database** to investigate TLS 1.3 without capturing session keys for all users.

*Hint:* CDN request IDs/edge results, ingress routes/statuses/latency, application authn/authz events, service-to-service trace IDs, cloud DB audits, EDR process/socket context, IdP events, network flow and NAT mappings, UTC time sync, privacy-safe retention.

### Exercise 25 — Comprehensive Design

For an enterprise running **DoH browsers, QUIC/HTTP3, SSH bastions, site-to-site IPsec, endpoint EDR, and cloud VPC flow logs**, design:

- **Four observable streams** requiring no decryption, with each stream's limits.
- **Three scenarios requiring application/endpoint logs** to determine user actions.
- **Two cases allowing lawful decryption** and how secrets are protected.
- **Five negative tests** preventing over-inference, IP misattribution, key-log leaks, and scope violations.

*Hint:* TLS/QUIC metadata, VPN outer flows, firewall denied connections, and approved DNS resolver logs are four streams needing no ciphertext decryption; URLs/objects/commands require logs; controlled lab session keys and authorized proxy termination are two conditional decryption cases; test ECH outer names, NAT shared IPs, incomplete PCAPs, unauthorized key access, and beacon false positives.

## 28. Checklist for Safe and Accurate Work with Encrypted Traffic

### 28.1. Scope, Authority, and Investigative Questions

- [ ] Established **incident/case ID, owner, investigator identity, and authorization** for assets/time range.
- [ ] Defined the question: need **flow metadata, process identity, or HTTP/business content**?
- [ ] Treated decryption not as a goal in itself; applied **minimum data needed to answer**.
- [ ] Evaluated **PII, secrets, compliance, multi-tenant boundaries, and privacy notices** before collection.
- [ ] Obtained legal/privacy approval before handling plaintext or enabling TLS inspection.
- [ ] Avoided collecting keys/session traffic for unauthorized accounts or devices.
- [ ] Never proposed downgrading TLS/SSH/VPN, stripping pinning, or installing unauthorized root CAs.

### 28.2. Capture and Protocol Awareness

- [ ] Documented exact **sensor location**, pre/post NAT, VPN, CDN, proxy, and TLS termination.
- [ ] Recorded capture start/end UTC, interface, link direction, filter, snaplen, and packet drops.
- [ ] Distinguished **TCP/TLS 1.2/1.3, UDP/QUIC, SSH, IPsec/WireGuard, and encrypted DNS protocols**.
- [ ] Avoided assuming all HTTPS uses TCP/443 or all UDP/443 is QUIC.
- [ ] Checked **TLS key exchange/PFS** before assessing decryption feasibility.
- [ ] Recognized server certificates/private keys are **insufficient** for TLS 1.3/modern ECDHE PCAP decryption.
- [ ] Avoided equating QUIC Initial parsing with full HTTP/3 decryption.
- [ ] Considered **TLS resumption/0-RTT, sessions, and key epochs** where relevant.
- [ ] Accounted for **ECH outer SNI vs. inner hostname**, missing SNI, and shared CDN IPs.
- [ ] Distinguished DoH/DoT/DoQ from plaintext DNS and checked resolver logging coverage.
- [ ] Separated **outer vs. inner flows**, gateway identity, and endpoint identity in VPNs.
- [ ] Recognized `tcp.stream`/QUIC dissector streams are **file/tool-local IDs**, not global identities.
- [ ] Accounted for **IPv4/IPv6, QUIC migration, proxy pooling, HTTP/2 multiplexing**, and asymmetric routing.

### 28.3. Evidence Sources and Inference

- [ ] Correlated **EDR process/socket, DNS, firewall/NAT, VPN/IdP, proxy, cloud, and application logs** where authorized.
- [ ] Mapped IP/port at the **exact timeframe** using DHCP/NAT/Pod UID/VM ID as needed.
- [ ] Avoided equating **shared public IPs, CDN IPs, SNI, or JA3/JA4** with certain user identity.
- [ ] Checked **packet loss, retransmissions, flow sampling, collector outages, and retention gaps**.
- [ ] Never inferred HTTP URLs, SSH commands, documents, or credentials from ciphertext alone.
- [ ] Never treated **outbound bytes** as exfiltrated bytes or proof the server stored an object.
- [ ] Never treated missing DNS logs as proof the user visited no domain or used DNS tunneling.
- [ ] Never labeled periodic connections or new fingerprints as malware without context.
- [ ] Separated **observed facts, inferred behaviors, confirmed outcomes, and unresolved evidence gaps**.
- [ ] Required independent evidence when asserting **user impact, account abuse, content transfer, or exfil**.
- [ ] Recorded threat intelligence sources, rule versions, false positives, and certainty levels.

### 28.4. Key Logs and Decryption

- [ ] When decryption is required, confirmed **matching authorized session secrets** actually exist.
- [ ] Enabled lab key logs solely on **owned and authorized test clients/endpoints**, never production browsing.
- [ ] Recorded browser/TLS backend and Wireshark/tshark versions, plus resumption/QUIC support.
- [ ] Never used server RSA private keys to try decrypting TLS 1.3 without session secrets.
- [ ] Stored key logs **encrypted, access-separated, audited, and under retention/destruction policy**.
- [ ] Never posted key logs, cookies, Authorization headers, or bearer tokens in public chats/tickets.
- [ ] Assigned separate IDs/permissions to **original PCAP, key log, decrypted working copy, and derived report**.
- [ ] Restricted decrypted outputs to needed fields with redaction and sensitive-data review.
- [ ] Never claimed all sessions were decrypted when only one TLS segment was decrypted.
- [ ] When keys/authority are lacking, relied on **metadata and endpoint/server evidence**, stating limits clearly.

### 28.5. Integrity, Timeline, and Reporting

- [ ] Evidence includes **source, time, acquisition method/tool version, byte size, hash, and evidence ID**.
- [ ] Maintained chain of custody for all transfers, accesses, and derived artifacts.
- [ ] Preserved master, analyzed working copies, and never altered raw PCAPs to fit a hypothesis.
- [ ] Preserved original timestamps alongside UTC normalization, clock offsets, and uncertainty bounds.
- [ ] Every report states **sensor vantage, NAT/termination context, and encryption/protocol limitations**.
- [ ] Sensitive conclusions on data/personnel cite supporting sources, scope, and confidence.
- [ ] Defined evidence disposition, retention, restricted access, and post-incident review.
- [ ] Improved monitoring/forensic readiness **without weakening encryption protecting users**.

**Conclusion:** When investigating encrypted network traffic, the task is not "crack the ciphertext at all costs". A sound approach **precisely identifies what is visible, pairs metadata with endpoint/network/application evidence, and decrypts only at authorized points with matching session secrets**. TLS 1.3, QUIC, SSH, VPNs, DoH/DoT, and ECH alter observable fields, yet **do not erase all traces**. A report has forensic value when it protects privacy, preserves chain of custody, and cleanly separates **observed flows**, **inferred behavior**, and **verified content/transactions**.

### References and Further Reading

- [NIST SP 800-86 — Guide to Integrating Forensic Techniques into Incident Response](https://csrc.nist.gov/pubs/sp/800/86/final): acquisition, collection, preservation, analysis, and reporting.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident response, coordination, and risk management.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): log collection, retention, and integrity.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshake, key schedule, traffic secrets, and record protection.
- [RFC 5246 — TLS 1.2](https://www.rfc-editor.org/rfc/rfc5246): historical TLS 1.2 handshake and cipher suites.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000): QUIC connection IDs, packet structure, and migration.
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001): QUIC key protection and TLS 1.3 integration.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC.
- [RFC 8484 — DNS Queries over HTTPS](https://www.rfc-editor.org/rfc/rfc8484): DoH.
- [RFC 7858 — Specification for DNS over TLS](https://www.rfc-editor.org/rfc/rfc7858): DoT.
- [RFC 9250 — DNS over Dedicated QUIC Connections](https://www.rfc-editor.org/rfc/rfc9250): DoQ.
- [RFC 4253 — SSH Transport Layer Protocol](https://www.rfc-editor.org/rfc/rfc4253): SSH transport/security mechanisms.
- [RFC 7296 — Internet Key Exchange Protocol Version 2](https://www.rfc-editor.org/rfc/rfc7296): IPsec IKEv2 control plane.
- [RFC 4303 — IP Encapsulating Security Payload](https://www.rfc-editor.org/rfc/rfc4303): ESP packet and tunnel protection.
- [WireGuard — Protocol & Cryptography](https://www.wireguard.com/protocol/): WireGuard tunnel and handshake overview.
- [RFC 7011 — IP Flow Information Export](https://www.rfc-editor.org/rfc/rfc7011): IPFIX flow data.
- [Wireshark User's Guide](https://www.wireshark.org/docs/wsug_html_chunked/): Wireshark display filters, statistics, and protocol analysis.
- [Wireshark Wiki — TLS](https://wiki.wireshark.org/TLS): TLS dissection and key-log-based decryption.
- [Wireshark — tshark manual](https://www.wireshark.org/docs/man-pages/tshark.html): command-line offline packet analysis.
- [Salesforce — JA3](https://github.com/salesforce/ja3): TLS ClientHello fingerprinting method and usage limitations.
- [MITRE ATT&CK — Exfiltration Over Web Service](https://attack.mitre.org/techniques/T1567/): modeling exfiltration behaviors, not a substitute for real incident evidence.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log structure, sensitive data, and storage limits.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting session secrets, keys, and token-related artifacts.
