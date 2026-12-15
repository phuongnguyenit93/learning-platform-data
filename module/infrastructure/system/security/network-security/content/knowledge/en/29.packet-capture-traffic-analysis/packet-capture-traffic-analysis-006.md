# Analyzing TLS Handshake Packets: Reading Protocol Layers, Verifying Security, and Diagnosing Connection Failures

## 1. Problem Statement: What Does a "TLS Handshake" Look Like in a Packet Capture?

When a browser connects to an **HTTPS** service, several operations occur before the application receives an HTTP response: DNS resolution (if needed), IP routing, TCP or another transport setup, TLS parameter negotiation, server identity verification, key exchange, and finally protected application data transfer. The **TLS handshake** is the process by which both endpoints agree on protocol version, cipher suite/key exchange mechanism, appropriate identity authentication, and derive session keys to protect traffic.

In the **SECURITY_NETWORK_SECURITY** course, the **Analyzing TLS Handshake Packets** lesson belongs to the **Packet Capture and Traffic Analysis** chapter. The goal is not merely to "spot HTTPS in Wireshark," but to read packets in the proper sequence and understand **what packet capture can prove, what is encrypted, and what must be verified on the endpoint or in the application**. This capability supports troubleshooting firewall/proxy, VPN, IDS/IPS, mTLS, certificate, DNS, network monitoring, and cloud ingress/egress incidents.

For example: a client reports failing to access **https://api.lab.example**. In a client-side capture, you see a successful **TCP three-way handshake** and a **TLS ClientHello** leave the host, with no **ServerHello** seen. This is evidence the client started TLS, **not sufficient** to conclude the server certificate expired. The fault could lie in the network path, a proxy, server overload, or a capture missing the return direction. Conversely, when ServerHello appears and the session fails immediately afterward, the investigation shifts accordingly.

### 1.1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Identify **capture point, TCP stream, TLS record, and handshake message**; distinguish retransmissions from a new handshake.
2. Read **ClientHello, ServerHello, Certificate, CertificateVerify, Finished, ChangeCipherSpec, and Alert** per relevant version.
3. Compare **TLS 1.2 and TLS 1.3**, especially fields remaining visible without decryption keys.
4. Explain **SNI, ALPN, supported_versions, supported_groups, signature_algorithms, key_share, PSK, resumption, 0-RTT, and ECH** without false inferences.
5. Distinguish **certificate sent**, **certificate verified**, and **identity authorized by the application**.
6. Use **Wireshark, tshark, and tcpdump** with appropriate capture/display filters for an authorized lab TLS session.
7. Diagnose **missing ServerHello, handshake failures, certificate errors, mTLS failures, protocol mismatches, handshake latency, and TLS interception** using evidence.
8. Design combined telemetry integrating **PCAP, DNS, flows, proxies, TLS logs, and application tracing**, respecting privacy and encryption visibility limits.

### 1.2. Safety Rules When Learning with Packet Capture

Packet captures can record IP addresses, hostnames, cookies, tokens, URL paths, identifying data, or internal details. Capture only **devices, resources, and traffic you are authorized to observe**, with explicit scope, duration, and purpose. This lesson uses **192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24**, and **.example** domains as documentation fixtures; they are not live endpoints to contact.

In labs, prefer **test hosts, test certificates, dummy data, and packet-limited PCAPs**. Never collect or share real **TLS session secrets, private keys, cookies, or tokens** belonging to others. TLS decryption may only be performed on **sessions you control and are authorized to inspect**, with commensurate key protection.

## 2. Before TLS: DNS, IP, TCP, and Sensor Placement

### 2.1. Protocol Stack Model

A typical HTTPS request over TCP:

~~~text
Application:   HTTP/1.1 or HTTP/2
Security:      TLS 1.2 or TLS 1.3
Transport:     TCP, e.g., port 443
Network:       IPv4/IPv6, routing, NAT, firewall
Link:          Ethernet / Wi-Fi / overlay / virtual NIC
~~~

**HTTP/3** uses **QUIC over UDP**, not TLS records over TCP as shown above. QUIC embeds TLS 1.3 handshake messages inside **CRYPTO frames**; packet reading and decryption methods differ. QUIC is covered in a separate section.

Some applications run TLS on ports other than 443: database TLS, LDAP over TLS, SMTP submission, MQTT over TLS, VPN control channels, or custom protocols. Therefore, **port 443 does not prove traffic is TLS**, and TLS can appear on other ports.

### 2.2. TCP Handshake Is Not TLS Handshake

~~~mermaid
sequenceDiagram
    participant C as TLS client
    participant S as TLS server
    C->>S: TCP SYN
    S-->>C: TCP SYN, ACK
    C->>S: TCP ACK
    Note over C,S: TCP connection established
    C->>S: TLS ClientHello
    S-->>C: TLS ServerHello and handshake messages
    C->>S: TLS handshake response/Finished
    Note over C,S: TLS handshake completes if both sides verify successfully
    C->>S: Protected application data
~~~

This diagram is conceptual and does not depict every exact message across all versions. When reading a capture:

- **SYN/SYN-ACK/ACK** confirms TCP establishment progress, not certificate validation.
- **ClientHello** initiates the TLS handshake from the client side.
- **ServerHello** represents the server's chosen TLS parameters in a normal flow.
- **Application Data** appears as encrypted records; it does not prove the inner protocol is HTTP if another protocol was negotiated.

### 2.3. Choosing the Right Capture Point

| Capture Point | What Can Be Seen | What Cannot Be Determined Alone |
| --- | --- | --- |
| **Client NIC/host** | DNS/TCP/TLS emitted/received by client on that interface | Path past firewalls/proxies and flows via other interfaces |
| **Server NIC/host** | Traffic reaching the actual server listener/endpoint | Traffic blocked before reaching the server |
| **Network TAP/SPAN** | Packets traversing the mirrored port/segment | Traffic traversing other routes/VLANs/overlays |
| **Firewall/egress gateway** | Flow verdicts and packets if capturable | Process/browser context without other telemetry |
| **Reverse proxy/WAF** | Client-to-proxy TLS, optionally the upstream leg | Direct client→origin TLS if proxy is bypassed |
| **Kubernetes Pod/Node** | Default pod networking or host packets per hook | hostNetwork, SR-IOV/secondary interfaces outside hook |
| **Cloud flow logs** | 5-tuple, bytes, allow/deny per service | Usually lacks raw TLS handshake payloads |

**Not seeing ServerHello at the client** does not prove the server failed to send it: one direction may have dropped on the path or at the sensor. Concluding requires examining **client capture, server capture, firewall verdicts, and time-aligned logs**.

### 2.4. TLS Termination Changes the Subject of Analysis

~~~mermaid
flowchart LR
    C["Client / browser"] -->|"TLS session A"| P["Reverse proxy / WAF / LB"]
    P -->|"TLS session B if re-encrypted"| O["Application origin"]
    P -. "Plaintext HTTP if architecture permits" .-> O
    F["Firewall / network sensor"] -. "Sees only session on sensor path" .-> P
~~~

TLS session A and session B can have **different certificates, protocol versions, ALPN, and handshake timings**. Measuring at the origin may show only the **proxy as the TLS client**. Never equate the origin's certificate or the proxy's upstream SNI with the certificate seen by the user's browser without verifying the exact hop.

## 3. Three Structural Levels: Packet, TLS Record, and Handshake Message

### 3.1. TCP Byte Stream Differs from Packet Boundaries

TLS uses the **record protocol** to frame data over TCP. However, TCP is a **byte stream** that does not preserve message boundaries. Consequently:

- **One TCP segment** may hold multiple TLS records.
- **One TLS record** may span multiple TCP segments.
- **One handshake message** may span multiple TLS records.
- One TLS record may hold multiple handshake messages, depending on version and state.
- **TCP retransmissions** can cause handshake bytes to appear repeatedly in a capture.
- **NIC offloading/GRO/TSO** or host captures can alter visible frame sizes compared to wire packets.

**Do not count TCP packets containing handshake bytes as the number of handshakes.** Use Wireshark's TCP stream reassembly and protocol state.

### 3.2. Traditional TLS Record Header

For TLS over TCP, the record layout before interpreting encrypted payloads:

~~~text
TLS record header:
  ContentType       1 byte
  legacy_version    2 bytes
  length            2 bytes
  fragment          length bytes

Example ContentType:
  0x14 = change_cipher_spec (20)
  0x15 = alert              (21)
  0x16 = handshake          (22)
  0x17 = application_data   (23)
~~~

In TLS 1.3, the **record header and legacy_version** serve backward compatibility. A TLS 1.3 connection can carry **legacy record version 0x0303**, matching the representation normally associated with TLS 1.2. **Never use the record version field alone to conclude a session only supports TLS 1.2.**

### 3.3. Handshake Message Header

Inside TLS handshake payloads:

~~~text
Handshake:
  msg_type          1 byte
  length            3 bytes (24-bit)
  body              length bytes
~~~

Common types:

| Value | Handshake Message Name | Context |
| ---: | --- | --- |
| **1** | ClientHello | Client proposes parameters |
| **2** | ServerHello | Server picks parameters / special HRR encoding in TLS 1.3 |
| **4** | NewSessionTicket | Ticket for session resumption, version-dependent structure |
| **8** | EncryptedExtensions | TLS 1.3, encrypted after ServerHello |
| **11** | Certificate | Certificate chain when certificate auth is used |
| **13** | CertificateRequest | Requests client certificate where applicable |
| **14** | ServerHelloDone | TLS 1.2; absent in full TLS 1.3 handshakes |
| **15** | CertificateVerify | Proves private key possession signing handshake transcript |
| **16** | ClientKeyExchange | TLS 1.2; not used in TLS 1.3 structure |
| **20** | Finished | Verifies transcript with derived secrets |
| **24** | KeyUpdate | TLS 1.3, post-handshake when triggered |

These are handshake type codes; **not every message appears in plaintext in captures**. TLS 1.3 encrypts most handshake messages after ServerHello, so without decryption you see only outer record type **application_data**.

### 3.4. Initial Bytes Do Not Always Align to Record Boundaries

If capture begins mid-TCP-stream, Wireshark may lack initial fragment alignment, displaying **TCP Previous segment not captured** or TLS decode errors. Never declare a "corrupted TLS record" solely from an unreassembled packet.

Prioritize:

1. Capturing the **start of the TCP connection** and segments carrying ClientHello.
2. Checking **capture loss, TCP reassembly, out-of-order, and retransmissions**.
3. Tracking **`tcp.stream`** or matching by 5-tuple + timestamp.
4. Using **Follow TCP Stream** understanding the stream includes binary data.

## 4. TLS 1.2 Full Handshake: What Is Visible

### 4.1. Typical Flow Using Certificates and Ephemeral Key Exchange

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello
    S-->>C: ServerHello
    S-->>C: Certificate
    S-->>C: ServerKeyExchange (e.g., ECDHE)
    S-->>C: ServerHelloDone
    C->>S: ClientKeyExchange
    C->>S: ChangeCipherSpec
    C->>S: Finished (protected)
    S-->>C: ChangeCipherSpec
    S-->>C: Finished (protected)
    Note over C,S: Application begins exchanging protected data
~~~

This is a **conceptual example for TLS 1.2 with ECDHE and server certificate authentication**; not every cipher suite uses this exact message set. For instance:

- Client or server may request/send a **client certificate** in mTLS.
- A TLS 1.2 **resumed/abbreviated handshake** has a different sequence than a full handshake.
- Legacy TLS 1.2 key-exchange methods use different messages.
- Extensions, session tickets, and status messages may add components.

### 4.2. When Does Wireshark See the Server Certificate?

In a typical **TLS 1.2 full handshake**, the server's **Certificate message** is sent before the client begins protecting the handshake under session keys. A complete passive capture can usually dissect the **certificate chain bytes** unless another protection/tunnel hides them.

In **TLS 1.3**, the server certificate normally sits **inside the encrypted handshake**, so passive captures without secrets **cannot read the certificate**. This is a critical distinction when studying PCAPs.

### 4.3. Latency and Round Trips

A full TLS 1.2 handshake over TCP typically adds exchanges before application data flows. However, actual RTT depends on:

- Whether TCP connection is new or reused.
- Whether TLS is full or abbreviated/resumed.
- Network path and proxies/tunnels.
- TCP retransmissions, server processing, and certificates/mTLS.
- Whether the client waits for verification and server Finished before sending requests.

**Never infer latency solely from protocol names.** Measure **step-by-step timestamps** at the exact capture point, separating network RTT from CPU/validation delays.

## 5. TLS 1.3 Handshake: Faster, Yet Less Visible

### 5.1. Basic Full Flow

~~~mermaid
sequenceDiagram
    participant C as TLS 1.3 client
    participant S as TLS 1.3 server
    C->>S: ClientHello + key_share + supported_versions
    S-->>C: ServerHello + key_share / selected_version
    Note over C,S: After ServerHello, handshake traffic is protected
    S-->>C: EncryptedExtensions (encrypted)
    S-->>C: Certificate (encrypted, if used)
    S-->>C: CertificateVerify (encrypted)
    S-->>C: Finished (encrypted)
    C->>S: Finished (encrypted)
    Note over C,S: Application Data protected
~~~

This diagram depicts a **full TLS 1.3 handshake with certificate authentication**, omitting PSK-only, 0-RTT, HelloRetryRequest, and client authentication variants. TLS 1.3 combines key exchange and handshake for **1-RTT full handshakes** in normal cases, compared to more steps in TLS 1.2 full handshakes.

### 5.2. Seeing "Application Data" Does Not Mean HTTP Has Started

Starting right after **ServerHello**, most TLS 1.3 handshake messages are wrapped in **encrypted TLS records** with **outer content type `application_data`**. Without decryption, Wireshark labels them **Application Data** even though the payload is actually **EncryptedExtensions, Certificate, CertificateVerify, or Finished**.

Therefore:

> Seeing the first outer **Application Data** record after ServerHello **does not prove the client or server sent an HTTP request/response**.

Inspecting hidden handshake messages requires **endpoint logs or authorized lab session secrets** paired with a capable Wireshark/TLS dissector.

### 5.3. TLS 1.3 Uses Different Cipher Suite Naming from TLS 1.2

In TLS 1.2, cipher suite names typically combine **key exchange/authentication + symmetric cipher + hash** (e.g., `ECDHE_RSA_...`). In TLS 1.3, cipher suites select mainly the **AEAD symmetric cipher and hash**, while key exchange and signature algorithms are negotiated via separate extensions.

Never look at **`TLS_AES_128_GCM_SHA256`**, see no "ECDHE," and conclude the session lacks ephemeral key exchange. Inspect **`supported_groups`, `key_share`, `signature_algorithms`**, and corresponding TLS 1.3 decisions.

### 5.4. Legacy Fields Commonly Mislead New PCAP Readers

In a **TLS 1.3 ClientHello**:

- **`legacy_version`** usually carries **`0x0303`** (TLS 1.2) for compatibility.
- Proposed versions reside in the **`supported_versions`** extension.
- **`legacy_session_id`** may hold a value for middlebox compatibility.
- Record header versions also carry compatibility values.

In **ServerHello**, TLS 1.3 selection appears in **`supported_versions`**; never look solely at `legacy_version`. Some sessions emit a **dummy ChangeCipherSpec** for middlebox compatibility; this **does not prove TLS 1.3 fell back to legacy TLS 1.2 encryption**.

### 5.5. Why Does TLS 1.3 Hide the Certificate?

TLS 1.3 protects server authentication messages once both sides derive handshake traffic secrets. A passive observer normally reads only **ClientHello, ServerHello, and outer record headers**, hiding certificate details in subsequent encrypted messages.

This improves metadata privacy without eliminating all leaks: **IPs, ports, timings, and packet sizes** remain observable; **SNI** typically remains visible in ClientHello unless ECH is used; **ALPN is sent across steps with differing visibility**. Never claim "TLS 1.3 encrypts the entire handshake" when ClientHello still exposes unencrypted fields.

## 6. Decoding ClientHello: The Most Important Questions

### 6.1. ClientHello Is a Proposal, Not a Final Decision

A ClientHello can contain:

| Component | Supplied by Client | What Can Be Concluded |
| --- | --- | --- |
| **Random** | 32-byte random field | Handshake input, not a secret key |
| **legacy_version** | Compatibility value | Does not distinguish TLS 1.3 from TLS 1.2 alone |
| **Session ID / legacy_session_id** | Session/compatibility value | Insufficient to prove resumption succeeded |
| **Cipher Suites** | List of suites client proposes | Does not prove which suite was chosen |
| **Compression Methods** | Compatibility field per version | Does not imply content compression is allowed |
| **Extensions** | SNI, ALPN, key shares, signature algorithms... | Must interpret each extension and version |

The **ClientHello–ServerHello pair** shows what the client offered and what the server selected among visible fields. You must still verify handshake completion to conclude both sides established a protected session.

### 6.2. SNI — Server Name Indication

**SNI** is an extension letting the client signal the target hostname so an IP-sharing server/proxy can pick the right certificate and virtual host. For example, a client connects to **192.0.2.20:443** while sending SNI **`api.lab.example`**.

**Avoid these inferences:**

- SNI is not necessarily an authenticated identity.
- Client-supplied SNI may mismatch HTTP `Host`/`:authority`.
- Not every TLS client sends SNI.
- SNI may be protected/hidden by **Encrypted ClientHello (ECH)** deployments.
- One IP can serve many SNIs, and one hostname can resolve to many IPs.

When troubleshooting **SNI mismatches**, inspect TLS certificate SANs, HTTP routing, and reverse proxy policies. Network devices **filtering solely on visible SNI** do not verify server identity or application authorization.

### 6.3. ALPN — Application-Layer Protocol Negotiation

**ALPN** negotiates the application protocol riding inside TLS. For instance, a client may offer **`h2`** (HTTP/2) and **`http/1.1`**.

- **ClientHello ALPN list** contains client proposals.
- In **TLS 1.2**, the server's selection can appear in ServerHello and is usually visible in captures.
- In **TLS 1.3**, the server's ALPN choice resides in **EncryptedExtensions**, usually **invisible without decryption**.
- Missing ALPN does not prove absence of HTTP; apps may use defaults or custom protocols.
- Never attribute **`h2`** just because the client offered it; confirm what the server selected when concluding.

Example test failure: client supports only **`h2`**, while upstream proxy/app lacks compatible protocol support. Correlate **offered ALPN, selected ALPN (if visible), TLS logs, and HTTP protocol logs** before blaming TCP.

### 6.4. `supported_versions` and TLS Version Negotiation

A TLS 1.3 ClientHello normally carries the **`supported_versions`** extension offering TLS 1.3 alongside TLS 1.2 (per client policy). The server picks the version and signals per version rules.

Questions to ask:

1. Which versions did the client **offer**?
2. Which version did the server **select**?
3. Does an intermediate gateway create **two TLS sessions with different versions**?
4. Was there a fallback due to versions, cipher suites, or server config?
5. Is there evidence the handshake completed?

**Never report "the server uses TLS 1.2" just because ClientHello `legacy_version` is `0x0303`.** This is a very common TLS 1.3 PCAP reading mistake.

### 6.5. `supported_groups` and `key_share`

In TLS 1.3, the client advertises **`supported_groups`** (key-exchange groups) and sends one or more **`key_share` entries**. The server selects a matching group/key share or asks the client to retry.

**A key share is not a private key.** In ephemeral Diffie–Hellman key exchange, public key share bytes are observable; seeing public shares never reveals enough secret material to decrypt the session.

When investigating **`handshake_failure`/`illegal_parameter`**, check:

- Do client and server share a compatible group?
- Did a `HelloRetryRequest` occur?
- Do key shares match the chosen group?
- Did a middlebox or policy corrupt extensions?
- Do TLS implementations support the deployed groups/algorithms?

Never infer **overall security posture** solely from a group name: signature algorithms, certificates, implementations, policies, trust, and patch status also matter.

### 6.6. `signature_algorithms` and Authentication

**`signature_algorithms`** lists signature schemes/types supported by the client for handshake/certificate validation per version. It is **not** a list of all certificate chains trusted by the client.

Failures arise when client/server lack a common signature algorithm, certificate key types mismatch, or policies reject a chain. Combine **handshake messages + client/server TLS logs + certificate details** when TLS 1.3 hides certificates.

### 6.7. GREASE and Unfamiliar Extensions

Some clients inject **GREASE** (Generate Random Extensions And Sustain Extensibility) values to test tolerance for unknown values. "Weird" values in cipher suites, extensions, or group lists **do not prove corrupted packets or an attack**.

Wireshark usually recognizes known GREASE values. Never file an incident report solely over an "unknown extension" without checking implementations, versions, and extension specs.

### 6.8. `pre_shared_key`, `psk_key_exchange_modes`, and `early_data`

When supporting **resumption**, a TLS 1.3 ClientHello may carry PSK identities/binders, **`psk_key_exchange_modes`**, and related extensions. **PSK identities/binders are not session secrets for decryption.**

When inspecting PCAPs:

- Seeing **`pre_shared_key`** only proves the **client offered** PSK/resumption.
- Inspect **ServerHello selection** and session state to know whether the server accepted it.
- Even if **`early_data`** is offered, the server may reject 0-RTT.
- TLS 1.3 PSK resumption has multiple key-establishment modes; do not expect a fresh certificate in every session.

## 7. Reading ServerHello and Identifying Actual Negotiation

### 7.1. ServerHello: The Selected Result in Normal Cases

ServerHello normally holds **server random, session ID compatibility value, selected cipher suite, and version-appropriate extensions**. Evaluate what was selected **alongside ClientHello**, never in isolation.

Hypothetical scenario:

~~~text
ClientHello:
  offered: TLS 1.3, TLS 1.2
  offered TLS 1.3 cipher suites:
    TLS_AES_128_GCM_SHA256
    TLS_AES_256_GCM_SHA384
  SNI: api.lab.example
  ALPN offered: h2, http/1.1
  key_share: supported group(s)

ServerHello:
  selected_version: TLS 1.3
  selected_cipher_suite: TLS_AES_128_GCM_SHA256
  selected_key_share: group chosen by server

After ServerHello:
  encrypted handshake records
  encrypted application traffic after completion
~~~

**All fields are illustrative.** Never state ALPN **`h2`** was selected unless decrypted EncryptedExtensions or endpoint logs confirm it; ClientHello's offered list does not determine server selection.

### 7.2. TLS 1.3 HelloRetryRequest (HRR)

TLS 1.3 uses **HelloRetryRequest** when the server needs the client to send an updated ClientHello, such as supplying a matching key share/group. HRR uses the **ServerHello wire structure with a special random value**, so analyzers may display it as ServerHello/HRR.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello #1 (lacks matching key share)
    S-->>C: HelloRetryRequest (specifies requirement)
    C->>S: ClientHello #2 (adjusted)
    S-->>C: ServerHello
    S-->>C: Encrypted handshake flight
    C->>S: Encrypted Finished
~~~

**Two ClientHellos in one TLS connection are not automatically retransmissions or two separate sessions.** Distinguish:

- **TCP retransmission:** identical bytes/sequence range resent.
- **HRR:** client sends a **new ClientHello #2** fulfilling the server's request.
- **New TCP connection:** different 5-tuple/start time or `tcp.stream`.

If HRR occurs frequently, examine **`key_share` policy/group compatibility and latency cost**. HRR itself is not a vulnerability.

### 7.3. Negotiation Failures and Downgrades

Common causes:

- No overlapping TLS protocol versions.
- No compatible cipher suites, key-exchange groups, or signature schemes.
- Server policy requires client certificate/mTLS unmet by client.
- SNI routing hits the wrong listener/certificate.
- Middlebox alters or drops packets.

**TLS downgrade** is a distinct topic: never call every TLS 1.2 connection a downgrade attack. Examine **client/server capabilities, security policies, fallback mechanisms, and concrete evidence**. TLS includes downgrade protections; TLS 1.3 embeds downgrade signals in server random when negotiating lower versions, and legacy clients may use **`TLS_FALLBACK_SCSV`** where applicable.

Observing **the server chose a valid lower version allowed by policy** differs from confirming an active version-downgrade attack. Never claim MITM solely because a TLS 1.2 handshake occurred in a system that still allows TLS 1.2.

### 7.4. Cipher Suites and Security Posture

A practical check table:

| Observation | Recommended Action |
| --- | --- |
| Server chooses policy-approved TLS 1.3 AEAD suite | Inspect handshake/identity and application |
| TLS 1.2 still used in a TLS 1.3-only environment | Check listener/proxy policy, exceptions, and tests |
| Cipher suite incompatible with client | Compare offered/selected lists and server logs |
| Legacy/obsolete protocols appear | Locate exact hop, inventory, and deprecation plan |
| ClientHello lists unfamiliar cipher suites | Distinguish GREASE, client library quirks, policy |

You do not need to retain full TLS handshake bytes for every user to assess posture; many environments use **server TLS logs, authorized scanners, and selected version/cipher telemetry** at ingress/gateways.

## 8. Certificate Handshake: Seeing a Certificate Does Not Mean Trust

### 8.1. Certificate Chains and Fields to Observe

In connections using X.509 certificates, key items include:

- **Subject and Subject Alternative Name (SAN)**: declared identities/hostnames.
- **Issuer**: signing CA or issuer identity.
- **Validity**: `notBefore`/`notAfter`.
- **Public key and signature algorithm**: supports chain/handshake verification.
- **Basic Constraints / Key Usage / Extended Key Usage**: CA role and purpose constraints.
- **Authority/Subject Key Identifiers** and path-building fields.
- **Certificate chain/intermediates** sent by the server in appropriate handshakes.
- **Client trust anchor** (usually in client trust store) and validation policy.

**A Certificate message does not validate the chain for the client.** It delivers one or more certificates; the client must execute **trust/path validation, hostname validation, validity/purpose checks**, and profile rules. A server might omit an intermediate or send a certificate mismatched with the hostname.

### 8.2. TLS 1.2 vs. TLS 1.3 Certificate Visibility

| Question | TLS 1.2 Full Handshake | TLS 1.3 Full Handshake |
| --- | --- | --- |
| Basic ClientHello/ServerHello visible? | Usually yes | Usually yes |
| Server Certificate plaintext in passive PCAP? | Usually yes in cert-auth full handshake | Usually **no**, inside encrypted handshake |
| Can SAN/`notAfter` be checked from passive PCAP alone? | Yes if cert is intact | Usually needs endpoint logs or lab session secrets |
| Can mTLS Client Certificate be read from PCAP? | Possible in normal TLS 1.2 flow | Usually encrypted |
| Does PCAP prove client **trusted** the certificate? | Does not prove on its own | Does not prove on its own |
| Certificate chain during resumption? | May be omitted | PSK-only resumption may omit cert |

When a **TLS 1.3 PCAP shows no Certificate message**, never claim the server "uses no certificate." It was likely transmitted **inside encrypted `application_data` records**.

### 8.3. Distinguishing Hostname, SNI, and HTTP Host

An HTTPS client normally:

1. Extracts target hostname from the URL (or service config).
2. Optionally sends that hostname as **SNI**.
3. Verifies certificate SAN/chain against the requested name per policy.
4. Once TLS succeeds, sends HTTP with **`Host`** (HTTP/1.1) or **`:authority`** (HTTP/2), if HTTP.

**These three values can differ in certain architectures** (proxies, direct IP access, domain fronting attempts, custom SNI). Never treat SNI as proof of valid certificates or that the client executed an HTTP GET.

### 8.4. Roles of CertificateVerify and Finished

- **CertificateVerify** (in versions using it) proves the handshake participant possesses the private key bound to the certificate over the handshake transcript.
- **Finished** confirms both sides derived matching secrets and share the expected handshake transcript.

Observing these messages on the wire **does not prove the peer accepted them**. Confirming acceptance requires **handshake progression, application data, endpoint/library return codes, and TLS logs**.

### 8.5. Chain vs. Trust Store

Servers usually send leaf and intermediate certificates, while the **root CA trust anchor** resides in the client's trust store and is normally omitted from the wire chain. A passive capture holding leaf/intermediate certificates **cannot reveal which roots the client trusts** or how revocation is checked.

When investigating **`unknown_ca`, `certificate_unknown`, `bad_certificate`, `certificate_expired`**, or hostname errors:

- Identify the **exact TLS hop** and runtime/trust store (OS, JVM, container, browser, proxy).
- Compare the **client's requested hostname** against actual SANs.
- Check chain/intermediate delivery, validity dates, and EKU.
- Use **endpoint/client logs**; never guess a specific certificate error from an encrypted TLS 1.3 alert without decryption.

### 8.6. mTLS: Authenticating Client Identity in the Handshake

In **mutual TLS**, the server also requires the client to present a certificate and prove private key possession per profile/policy. Common in **service-to-service, API gateways, VPN/tunnel controls**, and admin systems.

~~~mermaid
sequenceDiagram
    participant C as mTLS client
    participant S as mTLS server
    C->>S: ClientHello
    S-->>C: ServerHello
    S-->>C: EncryptedExtensions, CertificateRequest (encrypted)
    S-->>C: Server Certificate, CertificateVerify, Finished (encrypted)
    C->>S: Client Certificate, CertificateVerify, Finished (encrypted)
    Note over C,S: TLS 1.3 example, assuming certificate authentication succeeds
~~~

This diagram shows a **TLS 1.3 mTLS example**, omitting PSK resumption and post-handshake client auth variants. Ordering and visibility differ in **TLS 1.2**; specifically, in TLS 1.3, **CertificateRequest and client Certificate** in the handshake are normally encrypted after ServerHello. If the client lacks a valid cert or is rejected, the flow terminates prematurely.

**mTLS authenticates the peer/workload**; it does not grant authorization over individual API paths, tenants, or business data. Backends/API gateways still need policies mapping certificate identity to permissions.

## 9. Resumption, Session Tickets, and 0-RTT: Not Every Session Uses a Full Handshake

### 9.1. Why Session Resumption?

When an application opens many TLS connections to the same service, running full handshakes and certificate auth every time adds latency and CPU overhead. **Session resumption** reuses prior session state per TLS version/implementation to reduce overhead.

TLS 1.2 uses **session IDs or session tickets**. TLS 1.3 uses **PSK-based resumption**, typically tied to `NewSessionTicket` and PSK identities/binders in subsequent ClientHellos.

**Never treat a TLS 1.3 ClientHello containing a session ID field as proof of resumption.** `legacy_session_id` is commonly populated for middlebox compatibility; inspect PSK offers/acceptance and session state.

### 9.2. Full vs. Resumed TLS 1.2

| Characteristic | TLS 1.2 Full Handshake | TLS 1.2 Resumed/Abbreviated |
| --- | --- | --- |
| Server Certificate | Usually sent with cert auth | May be omitted |
| ServerKeyExchange | Present in many ECDHE full handshakes | Differs from full handshake |
| Session ID/ticket | May establish state for future use | Used/proposed to resume |
| Round trips | More than resumption in typical flow | Potentially reduced |
| Readable cert in single-session capture | Possible if complete and full | May contain no new cert |

If a resumed session omits the certificate, **do not call it "unauthenticated HTTPS"** solely from PCAP. It relies on state established in an earlier session; inspect **endpoint TLS session logs** and resumption policies.

### 9.3. TLS 1.3 PSK Resumption

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C,S: Prior session authenticated and established resumption state
    S-->>C: NewSessionTicket (protected, post-handshake)
    Note over C,S: New TLS connection
    C->>S: ClientHello + pre_shared_key + binder
    S-->>C: ServerHello (PSK selection if accepted)
    S-->>C: Encrypted handshake flight
    C->>S: Finished
    Note over C,S: Application data protected
~~~

In TLS 1.3, **`NewSessionTicket` is a protected post-handshake message**; passive captures without session secrets cannot parse ticket contents. A client may offer PSK, yet the server can decline and fall back to a full handshake.

### 9.4. 0-RTT Early Data

**TLS 1.3 0-RTT** lets a client with prior resumption state send **early application data** in its first flight when supported by server/policy. It cuts latency yet **lacks the replay protection of standard 1-RTT data**.

Key distinctions:

- **ClientHello `early_data` extension / early records**: client proposes/sends early data per state.
- **Server acceptance**: server can reject early data; verify via response or endpoint logs.
- **0-RTT replay risk**: applications must restrict/protect operations—e.g., avoiding non-idempotent actions without anti-replay controls.
- **0-RTT is not unencrypted**: early data is encrypted under secrets derived from resumption state, though with distinct security properties.

**Seeing an Application Data record before ServerHello is insufficient to confirm valid 0-RTT** without verifying the TLS stream, extensions/PSK state, and capture completeness.

### 9.5. Session Tickets, Expiry, and Incident Response

When investigating a revoked certificate/identity or updated proxy policy, **resumption state and existing connections** can keep clients from immediately executing fresh certificate handshakes. Check:

1. Resumption ticket lifetime and server ticket-key rotation.
2. Whether the server re-checks authorization/identity on resumption.
3. Whether clients reuse long-lived connections instead of opening new ones.
4. How certificate/truststore changes affect existing/resumed sessions.
5. Whether sessions can be expired/revoked appropriately for business risk.

Never use "Certificate absent from PCAP" as proof the server bypassed authentication after a certificate update.

## 10. TLS Alerts, Authentication Failures, and Connection Teardown

### 10.1. What Is a TLS Alert?

The **Alert protocol** signals errors or orderly connection closure per context. Common alert descriptions:

| Alert | Hypotheses to Check | What Not to Conclude |
| --- | --- | --- |
| **`handshake_failure`** | Mismatched TLS parameters or policy | Definitely expired certificate |
| **`protocol_version`** | Unsupported/unacceptable TLS version | Definitely a downgrade attack |
| **`insufficient_security`** | Proposed security level rejected | Physical network fault |
| **`unknown_ca`** | Trust anchor/chain unaccepted by peer | Leaf certificate definitely forged |
| **`bad_certificate`** | Certificate invalid per peer logic | Specific reason without logs |
| **`certificate_expired`** | Certificate outside validity per checker | Clocks always accurate or right hop checked |
| **`certificate_required`** | Mandatory client cert missing per profile | Server certificate broken |
| **`decrypt_error`** | Cryptographic verification step failed | Someone definitely tampered with packets |
| **`illegal_parameter`** | Message field deemed invalid | Definitely client bug |
| **`unexpected_message`** | Message out of expected state | Definitely middlebox attack |
| **`close_notify`** | Peer signals orderly TLS closure per semantics | Handshake failed |

Depending on version, alert descriptions may vary or not apply. **TLS 1.3 normally encrypts alerts once keys are active**, so passive captures without secrets **cannot read the actual alert code**; rely on endpoint/server TLS library logs.

### 10.2. Alert Level and Message Are Separate

Older versions paired an alert **level** (warning/fatal) with a description. TLS 1.3 updates alert-level semantics per specification. Do not mechanically assume "warnings are always ignorable" or "every record type 21 is fatal."

**Absence of a plaintext Alert** does not prove there was no TLS error. Servers may close with TCP FIN/RST, hit a proxy socket timeout, or send an encrypted alert.

### 10.3. TCP RST/FIN Differs from TLS Alert

| Observation | What Can Be Stated | What Cannot Yet Be Stated |
| --- | --- | --- |
| **TCP RST after ClientHello** | Connection reset after client flight | Definitely cert or TLS version error |
| **TCP FIN after encrypted flight** | TCP closed the connection | Whether TLS `close_notify` occurred without decryption |
| **TCP SYN retransmissions** | TCP establishment incomplete | TLS handshake started |
| **Plaintext TLS Alert before ServerHello** | Peer emitted specific TLS notice if decoded accurately | Exact failing module without logs |
| **TLS 1.3 outer Application Data then FIN** | Encrypted records sent then TCP closed | Whether payload was HTTP or an encrypted alert |
| **No response in one capture** | Sensor saw no response at that point | Server definitely never replied |

In Wireshark, inspect **TCP flags, RTT, retransmissions, ACK progression, and TLS records** together rather than just red expert-info highlights.

### 10.4. A "Certificate Error" Requires Two Pieces of Evidence

When a client reports **`certificate verify failed`**, minimum evidence should include:

1. **Client-side TLS error/log** specifying validation failure, error code, or trust policy.
2. **Actual certificate from the right hop** plus target hostname and chain/truststore context.

A TLS 1.2 PCAP can reveal the transmitted certificate, yet **lacks the client's full truststore**. A TLS 1.3 PCAP without secrets may not even show the certificate. **Hostname mismatch, unknown CA, expired certificate, and revoked cert** require separate verification.

### 10.5. Where Did mTLS Fail?

An **HTTP 403 after handshake completion** differs from a **TLS handshake rejected over an invalid client cert**. Distinguish:

- Gateway **did not require a client cert**, while app authorization denied the user.
- Gateway **required a client cert**, and missing/invalid cert broke the handshake.
- Gateway **accepted the cert**, yet mapping cert Subject/SAN to workload entitlement denied at L7.
- Client hit the **wrong TLS hop**: ingress vs. upstream mTLS to another backend.

In TLS 1.3, outer encrypted records rarely reveal whether `CertificateRequest` was sent. Use **server-side mTLS logs and policy configs**.

## 11. Encrypted ClientHello (ECH), Privacy, and Metadata Limits

### 11.1. The Observable SNI Problem

In standard TLS, **SNI** travels unencrypted inside ClientHello, exposing target hostnames to passive observers. **Encrypted ClientHello (ECH)** protects sensitive ClientHello fields—including the true name inside **`ClientHelloInner`**—when supported by client, server, and infrastructure.

When ECH is active:

- Passive sensors may observe **`ClientHelloOuter`** with public/front-facing fields.
- The actual hostname resides inside the **encrypted `ClientHelloInner`**.
- Visible outer SNI need not be the final target service name.
- Seeing an ECH-related extension does not prove **ECH was accepted**; verify implementation/handshake outcome.
- ECH availability depends on **clients, DNS/HTTPS records/configs, servers/proxies, and environment**.

### 11.2. Do Not Replace SNI with IP→Domain Guessing

When target names are hidden:

- One public IP/CDN hosts many hostnames.
- Client DNS queries may be cached, sent over DoH, or unused lookups.
- TLS traffic may be initiated by a proxy for another app.
- **HTTP `Host`** sits inside encrypted application data unless TLS terminates at the sensor.

Thus **"IP belongs to example.com's CDN" does not prove the user visited example.com**. Conclusions need **resolver/endpoint/proxy logs with source identity and time context**.

### 11.3. ALPN, TLS Fingerprints, and Privacy

Offered ciphers, `supported_versions`, extensions, groups, and sometimes ALPN help **classify TLS clients or libraries**. However:

- Browser/OS updates, proxies/AVs/TLS libraries, and **GREASE** shift fingerprints.
- Many clients share common libraries and produce identical fingerprints.
- Actors can mimic legitimate ClientHellos.
- ECH reduces observable fields.
- Fingerprints create **device/user tracking risks** if retained long-term and tied to identity.

**JA3/JA4 or similar fingerprints are correlation signals only**, never absolute identification of malware, users, or devices. Apply **data governance standards and confidence scoring**.

### 11.4. TLS Inspection and Legal/Policy Accountability

A corporate proxy performing **TLS termination/inspection** gains plaintext visibility at its controlled hop, yet represents a **major trust-boundary change** carrying risks:

- Exposure of cookies, Authorization headers, PII, and app contents.
- High-value inspection CA certificates/keys requiring strict protection.
- Breakage of endpoint certificate pinning and specialized applications.
- Concentrating decryption/logging into a high-value target.
- Legal, contractual, and privacy constraints limiting scope.

This lesson teaches **handshake packet analysis in authorized environments**, not breaking cryptography or unauthorized MITM. If extracting lab session secrets from controlled endpoints, restrict them strictly to the lab/session and protect them as sensitive data.

## 12. TLS Over QUIC/HTTP/3, DTLS, and Easily Confused Protocols

### 12.1. HTTP/3 Uses QUIC, Not TLS Records Over TCP

**QUIC** runs on UDP and embeds the TLS 1.3 handshake for key establishment and security negotiation, carrying **TLS handshake messages inside QUIC CRYPTO frames** rather than TCP TLS records.

~~~mermaid
flowchart TD
    H12["HTTP/1.1 or HTTP/2"] --> T["TLS records"]
    T --> TCP["TCP"]
    H3["HTTP/3"] --> QUIC["QUIC: streams + packet protection + TLS 1.3 handshake via CRYPTO frames"]
    QUIC --> UDP["UDP"]
    TCP --> IP["IPv4/IPv6"]
    UDP --> IP
~~~

For **UDP/443** captures:

- Traffic may be QUIC/HTTP/3 or another protocol—never infer from port alone.
- QUIC dissectors can decode packet types/connection IDs and TLS handshakes in **QUIC Initial packets** where supported.
- QUIC Initial secrets are derived using public connection rules, so **Initial protection does not provide the same confidentiality as later handshake/application secrets**; tools can decrypt Initial packets to read ClientHello.
- Later Handshake/1-RTT QUIC payloads require matching secrets for detailed inspection.
- **QUIC/TLS 1.3 server certificates are not exposed in plaintext** merely by decoding UDP headers or Initial ClientHello.

**Never use a Wireshark display filter built only for TCP `tls.record` to claim "no TLS handshake" in a QUIC trace.** Use the proper protocol dissector and fields.

### 12.2. DTLS Is Not TCP TLS

**Datagram Transport Layer Security (DTLS)** provides TLS-like security over datagram transports such as UDP, handling packet loss and reordering. Record/handshake structures and retransmission semantics differ from TLS over TCP.

For instance, VPNs or real-time communications may use DTLS; inspect using the **DTLS dissector, UDP flows, handshake epoch/sequence, and specific version**. Never apply **TCP stream reassembly** rules to DTLS.

### 12.3. STARTTLS and Mid-Stream TLS Upgrades

Protocols like **SMTP, IMAP, LDAP, or database protocols** may start with a plaintext greeting/negotiation and then execute **STARTTLS/upgrade** on the same TCP connection.

In PCAP:

~~~text
TCP connection established
Application protocol greeting / negotiation
STARTTLS command and acceptance (if protocol uses it)
TLS ClientHello begins mid-stream
TLS handshake and encrypted application data
~~~

Inspecting only the first TCP payload bytes and expecting ClientHello can falsely report "no TLS." Locate the **application protocol upgrade point** and set the proper dissector. Never transmit real passwords or sensitive data before TLS upgrade.

### 12.4. TLS Interception and Two Different Certificates

In legitimate proxy/WAF/load-balancer or inspection setups:

- **Client→proxy** may negotiate TLS 1.3 with a public CA or enterprise inspection CA certificate.
- **Proxy→origin** may negotiate TLS 1.2/TLS 1.3 with a separate certificate.
- **ClientHello SNI** may differ between the two legs.
- **ALPN selection** and ciphers may differ per capability/proxy policy.
- Source IP at origin is normally the proxy IP, not the real client.

Never call every "two TLS sessions" scenario an attack. Correlate **approved architecture, certificate issuers, proxy identities, network paths, and security logs**.

## 13. Workflow for Reading TLS PCAPs in Wireshark

### 13.1. Verify Capture Source and Scope Before Filtering

Every PCAP should carry a minimal profile:

~~~text
Capture source:      client, server, gateway, proxy, Pod, or TAP?
Environment:         approved lab/staging/production
Capture time:        UTC start/end, clock sync state
Interface:           physical, loopback, VPN, veth, overlay, or tunnel?
Target:              source/destination IP, TCP port, verified hostname
Expected protocol:   TLS over TCP, QUIC over UDP, DTLS, or STARTTLS
Packet loss:         capture drop rate / offloading / sampling if known
Ownership:           data custodian and retention
~~~

If the target is known only by **hostname**, remember it may resolve to multiple IPs and proxies may use different IPs from the client. Avoid overly tight capture filters that drop the handshake.

### 13.2. Capture Filter vs. Display Filter

**Capture filters** use BPF syntax to limit packets recorded during capture, e.g.:

~~~text
host 192.0.2.20 and tcp port 443
tcp port 8443
udp port 443
~~~

Wireshark **display filters** use dissector fields to filter **already-recorded** frames, e.g.:

~~~text
tcp.stream == 0
tls
tls.handshake.type == 1
tls.handshake.type == 2
tcp.flags.reset == 1
tcp.analysis.retransmission
~~~

**Never use display filter syntax with `tcpdump -f` or vice versa.** An overly narrow capture filter **loses data permanently at capture time**, whereas a display filter only hides rows in the viewer. Field names vary across Wireshark versions/dissectors; verify availability via autocomplete or field reference.

### 13.3. Step 1 — Isolate the TCP Stream

1. Confirm source/destination IPs, ports, direction, and capture time.
2. Filter **`tcp.port == 443`** or actual app port.
3. Locate the connection's SYN frame.
4. Check **`tcp.stream`** or click **Follow → TCP Stream**.
5. Return to packet details to inspect SYN, SYN-ACK, ACK, and TLS records in order.

**`tcp.stream` is a Wireshark-assigned index local to one capture file**, not a network-wide ID; never join two independent PCAPs directly by stream number. Correlate client/server captures via **5-tuple, timestamps, NAT/proxy mappings, and request/connection IDs**.

### 13.4. Step 2 — Inspect ClientHello

Wireshark display filter:

~~~text
tls.handshake.type == 1
~~~

Expand **Transport Layer Security → Handshake Protocol: Client Hello** and inspect:

- **Handshake Type** and record context.
- **`legacy_version`** vs. **`supported_versions`**.
- **Cipher Suites** and offered extensions/values.
- **SNI** if present and not hidden by ECH.
- **ALPN offered protocols**, groups, key shares, signature schemes.
- **PSK/early data** offers if present.
- Source/destination IPs, TCP stream, and frame time.

Never treat the ClientHello cipher list as the negotiated cipher: the client can offer suites the server **declines**.

### 13.5. Step 3 — Inspect ServerHello or HRR

~~~text
tls.handshake.type == 2
~~~

Verify:

1. Selected version via **`supported_versions`**.
2. Whether selected cipher suite appeared in the client's offered list.
3. Selected group/key share in TLS 1.3.
4. Whether **HelloRetryRequest** occurred.
5. Whether ServerHello belongs to the **same TCP stream** from the right peer.
6. Elapsed time from ClientHello to ServerHello.

If ServerHello is missing, do not jump to reading certificates: inspect **TCP drops, retransmissions, firewall/proxy/server logs, and capture coverage**.

### 13.6. Step 4 — Distinguish TLS 1.2 from TLS 1.3

Proceed in order:

- Read **ServerHello selected version** per version semantics.
- For TLS 1.3, inspect the **`supported_versions`** extension, not just `legacy_version`.
- Check whether messages/records **after ServerHello** are encrypted.
- Remember TLS 1.3 may emit a **dummy ChangeCipherSpec**—do not equate it to TLS 1.2.
- If a proxy terminates TLS, analyze **each hop separately** rather than merging two TLS sessions.

### 13.7. Step 5 — Check Authentication Evidence

For **TLS 1.2 full handshakes**, inspect the Certificate message if captured completely; for **TLS 1.3**, certificates sit behind encryption. Never declare a certificate valid merely because Wireshark parses Subject/SAN.

Proving chain/hostname validation succeeded requires **TLS endpoint/library logs or an owned TLS test** with the right truststore, hostname, and verification flags. Handshake progression is supporting evidence, not a substitute for client policy checks.

### 13.8. Step 6 — Follow the End of the Session

Track:

- TLS 1.2 **CCS/Finished** and encrypted records.
- TLS 1.3 **encrypted handshake flight** (outer Application Data).
- TCP ACK, FIN/RST, and retransmissions.
- Post-handshake application protocols as decryption/logs permit.

In TLS 1.3 without secrets, you cannot tell whether a given encrypted record is **Finished**, **Certificate**, or **HTTP application data** solely from outer content type.

### 13.9. Step 7 — Review Expert Information Critically

Wireshark may flag **TCP Previous segment not captured**, **Retransmission**, **Out-of-order**, **Malformed packet**, or **TLS Alert**. Remember:

- "Malformed" may stem from mid-stream capture, offloading, or an outdated parser.
- Retransmission is a **TCP event**, not automatically a TLS negotiation fault.
- Sensor packet loss differs from real network loss.
- "Encrypted Alert" hides its plaintext description without secrets.

Correlate **TCP sequence/ACK, capture loss, TLS server logs, and application outcomes**.

## 14. Using tshark, tcpdump, and OpenSSL for Structured Testing

### 14.1. Taking a Narrow PCAP in an Authorized Environment

Linux example with **`tcpdump`**, replacing example IP with a **real lab target**:

~~~bash
# Run only on authorized lab interface and target.
# Replace eth0 and 192.0.2.20 with actual lab interface / IP.
# -c 200 caps at 200 packets; -s 0 captures full snaplen.
sudo tcpdump -i eth0 -nn -s 0 -c 200 \
  -w tls_lab.pcap \
  'host 192.0.2.20 and tcp port 443'
~~~

Here, **192.0.2.20 is a documentation address**, not a live Internet capture target. For **loopback** TLS tests on Linux, use the **`lo`** interface and the lab server's port. Never leave unbounded captures running in production, as sensitive data can quickly accumulate.

Key options:

| Option | Role |
| --- | --- |
| **`-i`** | Select interface carrying traffic |
| **`-nn`** | Disable DNS/service port resolution in output |
| **`-s 0`** | Avoid truncating payloads via small default snaplen |
| **`-c 200`** | Cap number of recorded packets |
| **`-w`** | Write PCAP file for later analysis |

Capping packet count does not guarantee capturing only one TLS handshake on a busy host; verify actual flows afterward.

### 14.2. Reading Offline PCAPs with tshark

~~~bash
# Summarize ClientHellos in an authorized captured PCAP.
tshark -r tls_lab.pcap \
  -Y 'tls.handshake.type == 1' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src -e ip.dst \
  -e tcp.stream \
  -e tls.handshake.extensions_server_name
~~~

Field availability and naming vary by **Wireshark/tshark version**. Notably, for IPv6, **`ip.src`/`ip.dst`** remain empty—add **`ipv6.src`/`ipv6.dst`** accordingly.

ServerHello example:

~~~bash
tshark -r tls_lab.pcap \
  -Y 'tls.handshake.type == 2' \
  -T fields \
  -e frame.number \
  -e frame.time_epoch \
  -e tcp.stream
~~~

TCP retransmissions example:

~~~bash
tshark -r tls_lab.pcap \
  -Y 'tcp.analysis.retransmission' \
  -T fields \
  -e frame.number -e tcp.stream \
  -e ip.src -e ip.dst
~~~

**A filter returning zero rows does not prove no handshake occurred**: the capture may lack initial bytes, target the wrong port/dissector, carry TLS inside QUIC/DTLS/STARTTLS, or miss traffic on that interface.

### 14.3. Checking Field Support by Version

Verify your local `tshark` interface:

~~~bash
# Check dissector version.
tshark --version

# List protocol fields and filter TLS using lab shell tools.
tshark -G fields | grep -E 'tls.handshake|tls.record' | head -n 30
~~~

This is **read-only metadata inspection** sending zero network traffic. On Windows PowerShell, substitute **`grep`/`head`** with PowerShell equivalents; lacking `grep` does not mean `tshark` lacks TLS support.

### 14.4. Testing Negotiated TLS with OpenSSL Lab Client

Against a **real lab HTTPS service** with an authorized hostname/certificate:

~~~bash
# Replace api.lab.example:443 with a lab service you control.
# -verify_return_error aborts if certificate verification fails.
openssl s_client \
  -connect api.lab.example:443 \
  -servername api.lab.example \
  -verify_hostname api.lab.example \
  -verify_return_error \
  -tls1_3 \
  -alpn h2,http/1.1 \
  -brief < /dev/null
~~~

Output reports **protocol version, cipher, certificate verification, and ALPN** as supported by your OpenSSL version. **`-tls1_3`** tests **TLS 1.3-only** in a lab, not how every production client behaves.

With a private CA, provide the **appropriate trust anchor** via **`-CAfile`** or configured trust. Never habitually add **`-verify_quiet`** or **`-k`** and treat an unverified session as valid. Passing flags to `openssl s_client` also does not simulate every browser/application policy.

### 14.5. CLI Handshake Test vs. Real Applications

A successful `openssl s_client` proves **the CLI negotiated TLS and validated per configured flags/truststore**. It **does not prove**:

- JVMs/Android/browsers share the same truststore, cipher policy, or SNI.
- Reverse proxies route **`Host`/`:authority`** properly.
- Backend APIs authorize the user/tenant.
- Traffic traverses mTLS, SOCKS/HTTP proxies, or ZTNA tunnels identically.
- Legacy clients support TLS 1.3.
- Data succeeds simply because **`h2` ALPN** was offered when the app speaks another protocol.

In production incidents, supplement independent CLI checks with **client/application-specific logs**.

## 15. Self-Contained Lab: TLS 1.2 and TLS 1.3 on Loopback

### 15.1. Objective and Scope

This lab runs a **TLS server on 127.0.0.1** and connects with **your own client** to generate handshakes, sending zero traffic to the Internet. Run only on a lab machine with authorized OpenSSL and tcpdump/Wireshark. You will create a **test private key**: protect it during the lab and delete it per policy afterward.

Never use lab private keys in production, and never paste key files or decryption secrets into chats, issue trackers, or repos.

### 15.2. Generate a Self-Signed Test Certificate

In an **isolated lab directory**, using an OpenSSL build supporting **`-addext`**:

~~~bash
openssl req -x509 -newkey rsa:2048 -sha256 -days 1 \
  -nodes -keyout lab.key -out lab.crt \
  -subj '/CN=localhost' \
  -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1'
~~~

This is a **self-signed certificate strictly for lab use**. Never install it in the OS-wide trust store or use it as an official internal CA. The lab client explicitly uses **`-CAfile lab.crt`** for scoped trust during testing—not proof of public CA issuance.

### 15.3. Terminal A — Run the TLS 1.3 Server

~~~bash
# Bind loopback only; never expose to external networks.
openssl s_server \
  -accept 127.0.0.1:8443 \
  -cert lab.crt -key lab.key \
  -tls1_3 -www
~~~

**`-www`** serves a tiny OpenSSL status page. Keep the lab session brief. If your OpenSSL lacks that bind/flag syntax, check **`openssl s_server -help`** for your installed version.

### 15.4. Terminal B — Capture Loopback Traffic

~~~bash
# On Linux labs, use loopback interface lo.
# Other OSes have their own loopback capture interfaces/mechanisms.
sudo tcpdump -i lo -nn -s 0 -c 100 \
  -w tls13_loopback.pcap \
  'tcp port 8443 and host 127.0.0.1'
~~~

This stops after at most **100 packets**; if fewer arrive, stop with Ctrl+C once the session finishes. Never generate extra out-of-scope traffic just to hit the packet count.

### 15.5. Terminal C — Connect Client with Hostname Verification

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername localhost \
  -verify_hostname localhost \
  -CAfile lab.crt \
  -verify_return_error \
  -tls1_3 \
  -brief
~~~

Only after the handshake succeeds should you optionally send a tiny lab HTTP request per your OpenSSL version, or open another connection via an HTTPS test client. With `s_client`, connecting and exiting immediately produces **no HTTP request/response**, yet captures the full TLS handshake for study.

### 15.6. Expected Observations in Wireshark

| Inspection Point | TLS 1.3 Loopback |
| --- | --- |
| TCP SYN/SYN-ACK/ACK | Present in a complete TCP capture |
| ClientHello | Visible; proposals readable |
| ServerHello | Visible; selected TLS 1.3 / AEAD suite |
| Plaintext Server Certificate | **Absent** in the traditional TLS 1.2 Certificate form |
| EncryptedExtensions/Certificate/Finished | Outer encrypted records; needs matching secrets to inspect |
| Server CA trust | Provided by lab client via **`-CAfile lab.crt`**, invisible in PCAP |
| TLS Alert on exit | Depends on close path/version; do not guess alert codes |

### 15.7. Intentionally Repeat with TLS 1.2

Stop the lab server, restart on the same port with **`-tls1_2`** instead of **`-tls1_3`**, and switch the client to **`-tls1_2`**. Capture into a **separate** file to avoid mixing TCP streams.

Compare:

- Server Certificate message becomes readable in a TLS 1.2 full handshake.
- TLS 1.2 full handshake includes messages like **ServerKeyExchange/ClientKeyExchange/ServerHelloDone** depending on cipher suite.
- ChangeCipherSpec/Finished differ visually from TLS 1.3.
- Compare ClientHello–ServerHello–Finished timings and TCP latency under identical lab conditions.

This is a **structural comparison**, not a performance benchmark: loopback RTT is artificially tiny and CPU/scheduling differ drastically from real networks.

### 15.8. Never Introduce Legacy Cipher Suites to Production

Never enable **SSLv2/SSLv3/TLS 1.0/TLS 1.1, weak ciphers, or disabled verification** on live systems just to "demonstrate differences." If studying legacy protocols in a safe lab, keep them strictly isolated per organizational rules without public listeners.

## 16. When Encrypted Handshakes Must Be Read: Session Secrets in Authorized Labs

### 16.1. TLS Encryption Is Designed to Stop Passive Observers

Normal packet captures **do not contain session secrets**. With TLS 1.3 and forward-secret TLS 1.2 key exchanges, **server certificate public keys plus captured packets** cannot decrypt traffic. This is an **intended security property**, not a Wireshark flaw.

When studying TLS 1.3 EncryptedExtensions/Certificate/Finished in **sessions you control**:

- Prefer **TLS endpoint logs** if you only need protocol, cipher, or certificate/trust errors.
- Only use **TLS key logs** exported from controlled test endpoints within authorization—never extract secrets belonging to others.
- Store secret files privately with strict permissions, bounded retention, and never attach them to shared reports.
- Never use real production server private keys just to "unlock a PCAP."

### 16.2. `SSLKEYLOGFILE` and Lab Key Logging

Some TLS clients/libraries support exporting **NSS key log format** via authorized configuration. Activation varies by app/OS/runtime/version; not every application honors the **`SSLKEYLOGFILE`** environment variable.

In supporting **`openssl s_client`** versions, use **`-keylogfile`** in loopback tests:

~~~bash
# Use only with test client/server and PCAPs you control.
# lab.keys holds TLS traffic secrets and must be protected.
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername localhost \
  -verify_hostname localhost \
  -CAfile lab.crt \
  -verify_return_error \
  -tls1_3 \
  -keylogfile lab.keys \
  -brief
~~~

**This command writes a secret-bearing file strictly for lab use.** Check `openssl s_client -help` if your build lacks that flag, or use another test TLS client you control. Never enable bulk key logging on production servers or employee endpoints.

### 16.3. Wireshark TLS Key Log Workflow

In Wireshark's **TLS protocol** preferences, configure **(Pre)-Master-Secret log filename** (or equivalent label in your version), then open the **matching PCAP for that logged session**.

When secrets match the session, Wireshark can:

- Decrypt encrypted TLS records and display hidden handshake messages.
- Display TLS 1.3 Certificate/EncryptedExtensions/Finished where supported.
- Dissect decrypted application data if dissectors match.

Decryption failures can stem from **mismatched session, empty key log, wrong secret type, missing handshake packets, unsupported algorithms, or dissector version**. Never switch TLS to plaintext or disable certificate verification just because Wireshark couldn't decrypt.

### 16.4. Watch Out for PCAPNG Decryption Secrets Blocks

Some tools/formats can **embed decryption secrets directly inside capture files** or exports. Always:

1. Check whether files contain embedded session secrets before sharing.
2. Never upload PCAP/PCAPNG files holding secrets to unauthorized locations.
3. Produce **sanitized/redacted versions** if reports only need metadata/diagrams.
4. Delete or expire secret files per lab/incident policy.
5. Never reuse a **lab private key** as a credential for another service.

### 16.5. Does a Server Private Key Decrypt Every Session?

**No.** **(EC)DHE** forward secrecy prevents decrypting recorded traffic solely with the **server certificate's private key**. TLS 1.3 mandates forward-secret key establishment in standard full handshakes. Legacy TLS 1.2 **static RSA key exchange** behaved differently, yet **obsolete algorithms must never be re-enabled just for passive visibility**.

For production sessions, rely on **authorized server/client/proxy TLS logs, metrics, request tracing, and endpoint diagnostics** rather than seeking key material.

### 16.6. Limitations of Key Logs

Even when Wireshark decrypts cleanly:

- Applications may send binary/gRPC/WebSocket payloads rather than readable HTTP text.
- Proxied traffic spans **multiple TLS sessions**, needing separate secrets per hop.
- Client key logs lack secrets for **proxy→origin sessions**.
- Mid-stream captures still lack context to decrypt.
- **Application authentication/authorization** is not proven merely by decrypting payloads.

**Decrypting to study handshakes** is a narrowly scoped technical activity in authorized environments, never the default goal of network telemetry.

## 17. Measuring TLS Handshake Latency from Packet Timestamps

### 17.1. Components of Connection Setup Time

An HTTPS client request incurs multiple phases:

~~~text
DNS lookup / cache                      (not TLS)
TCP three-way handshake                 (not TLS)
TLS ClientHello → ServerHello           (part of TLS flight)
TLS encrypted handshake exchanges       (TLS)
Certificate chain/path validation       (client CPU / crypto / possible extra fetches)
HTTP request → response                 (application + network)
~~~

Never label **HTTP time-to-first-byte (TTFB)** as TLS handshake time. TTFB encompasses DNS, TCP, TLS, proxies, authentication, app processing, and server/network queues.

### 17.2. Key Timestamps to Record

| Symbol | Event | Meaning |
| --- | --- | --- |
| **t0** | Client TCP SYN | TCP connection attempt starts |
| **t1** | Client ACK completing TCP setup at capture point | TCP established at observer |
| **t2** | ClientHello leaves client | TLS flight begins |
| **t3** | ServerHello reaches client | First server TLS response |
| **t4** | Server's final handshake flight reaches client (when visible) | Server handshake milestone |
| **t5** | Client Finished sent (when visible) | Client confirms handshake |
| **t6** | First application request sent (when identifiable) | Proves app started using channel |

In **TLS 1.3 passive captures without secrets**, **t4/t5** message types cannot be positively distinguished among outer encrypted records. Use **endpoint TLS event timestamps** when exact completion latency is needed.

### 17.3. Simple Time Delta

\[
\Delta_{\text{serverhello}} = t_3 - t_2
\]

This interval covers **network RTT components, server processing, and intermediaries** between ClientHello and ServerHello. It is not total TLS handshake time, and cannot be decomposed into pure wire delay from a client-side PCAP alone.

Hypothetical data example:

~~~text
t0  12:00:00.000  TCP SYN
t1  12:00:00.042  TCP established (client observation)
t2  12:00:00.043  TLS ClientHello
t3  12:00:00.088  TLS ServerHello
Δ   45 milliseconds from ClientHello to ServerHello
~~~

**45 ms** applies only to this example's capture point. Never treat it as a universal SLO across all TLS connections; geography, clients, proxies, TLS versions, server CPU, and handshake modes all vary.

### 17.4. Network Jitter and Packet Loss

A ClientHello may appear multiple times due to **TCP retransmission**, or TCP setup may suffer SYN retries. When measuring latency:

- Identify the **first unique ClientHello bytes** in a TCP stream.
- Do not count retransmitted packets as fresh handshakes.
- Inspect **TCP RTT estimates, ACK timing, out-of-order packets, and capture loss**.
- If server replies appear in the **server PCAP** yet miss the client, investigate intermediary paths.
- Through proxies, measure **both client→proxy and proxy→origin legs**.

### 17.5. Completed Handshake Does Not Mean Healthy App

TLS can succeed while HTTP returns:

- **401/403** from authentication/authorization.
- **429** from quotas/rate limits.
- **502/503/504** from upstream faults or timeouts.
- **404** from route/Host mismatches.

Correlate **TLS negotiation logs** with **proxy/application statuses/traces** rather than blaming every 5xx on certificates.

## 18. Diagnosing Common Handshake Failure Patterns

### 18.1. TCP SYN Sent, No SYN-ACK

**TLS handshake has not started.** Possibilities:

- Host/port unreachable, route/NACL/SG/firewall drop.
- Server listener closed or service unready.
- Wrong target IP/port from DNS/NAT.
- Client capture misses reply due to asymmetric routing.

**Evidence:** routes, SYN retransmissions, firewall verdicts, server listener logs, endpoint state. **Do not start by renewing certificates.**

### 18.2. TCP Connects, No ClientHello

Possibilities:

- Client waiting for application greeting/STARTTLS.
- Client connected then idled or closed itself.
- Traffic is not TLS despite an HTTPS-like port.
- Capture missed initial bytes, misleading dissectors.
- A proxy/tunnel attempt rather than direct app connection.

**Evidence:** TCP payloads and app protocols, client logs, SNI/proxy settings. Never force-decode non-TLS traffic as TLS and claim malformed packets.

### 18.3. ClientHello Sent, No ServerHello

Hypotheses:

| Layer | What to Inspect |
| --- | --- |
| **Network** | TCP retransmissions, RST/FIN, firewall/IDS/IPS drop, asymmetric routing |
| **Server** | Listener, process crash, overload, TLS config/version/ciphers |
| **Proxy/WAF** | SNI routing, ACLs, max connections, timeouts |
| **Protocol** | Malformed/truncated ClientHello, unsupported extension, HRR/fragmentation |
| **Capture quality** | Missing packets/wrong interface/one-way mirror |

If a **plaintext Alert** arrives before ServerHello, read the **alert description**, yet still check server logs for root cause. If only TCP RST appears, do not assume **`handshake_failure`** by default.

### 18.4. ServerHello Arrives, Connection Resets Immediately

Possibilities:

- Client rejected certificate/trust policy or algorithm (check client logs).
- Server hit an encrypted handshake error/timeout.
- Middlebox mishandled TLS records or blocked by policy.
- MTU/PMTUD, fragmentation, or TCP loss impacted the larger handshake flight.
- Client/server closed over authentication/mTLS failure.

Inspect **TCP sequence progression, packet sizes, retransmissions, client/server library errors, and dual-sided captures**.

In TLS 1.3, since certificates follow ServerHello under encryption, **seeing encrypted records + RST cannot diagnose a certificate mismatch on its own**.

### 18.5. TLS 1.2 Shows Certificate, Then Client Closes

Could be:

- Hostname/SAN mismatch.
- Missing intermediate in chain or untrusted CA.
- Expired or not-yet-valid certificate.
- EKU/signature algorithm rejected by client policy.
- Client revocation/status/constraint failure.
- An unrelated non-certificate error.

**Seeing Certificate before client close is only temporal correlation.** Obtain the **client verification result** to prove a certificate failure.

### 18.6. TLS 1.3 Client/Server Share Ciphers, Yet `handshake_failure`

Do not stop at cipher suites. TLS 1.3 also requires compatibility across:

- `supported_versions`.
- `supported_groups`/`key_share` selection.
- `signature_algorithms` and certificate/key types.
- SNI routing/certificate selection.
- PSK identities/binders and HRR behavior.
- mTLS policies and server/client authentication.
- Middlebox interoperability.

One overlapping cipher suite does not guarantee **all remaining parameters align**.

### 18.7. TLS Handshake Succeeds, Browser Shows Certificate Warning

The cryptographic handshake may complete while the browser **rejects the identity per policy**, or a different hop/session was observed. Never dismiss browser warnings from packet completion. Inspect **hostname, SANs, CA store, HSTS/trust policies, browser certificate details**, and whether an inspection proxy intervened.

### 18.8. mTLS Works on Host A, Fails on Host B

Compare:

- Client certificate issuance/expiry/identity mapping.
- Private key availability and client certificate selection.
- Trusted client CAs on the server vs. client chain.
- Signature schemes/TLS policies.
- TLS hop differences and proxy client-cert forwarding/termination.
- Runtime truststore/keystore differences.

Never test by **disabling client certificate enforcement** in production; isolate and test using a dedicated lab config.

### 18.9. Handshake Fails Only Through Firewall/Proxy

Compare two **controlled, authorized** paths:

~~~text
Client -> server direct through permitted test path
Client -> approved proxy -> server
~~~

Compare SNI, ALPN, client cert behavior, TLS versions, proxy termination, firewall logs, TCP MSS/MTU, fragment sizes, and backend cert trust. **Never bypass production security gateways on your own** to test; obtain owner/change approval and clear lab routing.

### 18.10. Failures Happen Only in Specific Regions/Nodes

Possible causes:

- Load balancer picks a backend with stale TLS configs or certificates.
- Unsynchronized truststores.
- Differing regional proxy/ingress versions.
- Differing CNI/network paths/MTUs.
- Anycast/CDN serving different IPs.

Tag events with **destination IP, SNI, backend identity, region, pod/node, and deployment revision**. A PCAP from one node does not speak for the entire fleet.

### 18.11. TLS 1.3 Capture Shows "No Certificate," Yet App Works

This is normally **expected observation behavior**: the server cert resides in the encrypted handshake or the session used PSK resumption. Verify actual protocol selection, endpoint TLS logs, and session mode instead of assuming unauthenticated traffic.

## 19. Decision Tree for Investigating TLS Handshake Packets

~~~mermaid
flowchart TD
    A["Application cannot establish protected session"] --> B{"Captured the right flow/network path?"}
    B -->|Unsure| C["Check capture point, 5-tuple, TCP vs QUIC, time/flow logs"]
    B -->|Yes| D{"TCP established / transport ready?"}
    D -->|No| E["Routing, firewall, SYN/ACK, listener, NAT/MTU"]
    D -->|Yes| F{"ClientHello / TLS Initial present?"}
    F -->|No| G["STARTTLS, proxy protocol, wrong port, capture gap"]
    F -->|Yes| H{"ServerHello / retry / alert present?"}
    H -->|No| I["TCP drops/RST, proxy routing, server logs, policy"]
    H -->|Yes| J{"Session negotiated / completed?"}
    J -->|No| K["TLS version/ciphers, key_share, HRR, cert/mTLS, endpoint errors"]
    J -->|Yes| L{"Application request succeeded?"}
    L -->|No| M["ALPN, HTTP route, app auth, backend 4xx/5xx"]
    L -->|Yes| N["Record negotiated state and baseline"]
    C --> O["Correlate evidence, scope, and owner"]
    E --> O
    G --> O
    I --> O
    K --> O
    M --> O
    N --> O
~~~

**This decision tree does not decrypt encrypted TLS messages.** In TLS 1.3 after ServerHello, several checks must rely on **client/server/proxy TLS logs** rather than Wireshark packet colors.

### 19.1. Supported vs. Overstated Conclusions from One Capture

| Actual Evidence | Supported Phrasing | Overstated Phrasing |
| --- | --- | --- |
| TCP SYN retransmits, no SYN-ACK at client | "Client did not receive a TCP handshake response in this capture." | "Server is definitely down." |
| ClientHello carries SNI X | "Client proposed SNI X on the measured path." | "User sent an HTTP request to website X." |
| ServerHello selects TLS 1.3 | "Server selected TLS 1.3 on this connection." | "Client trusted the certificate." |
| TLS 1.2 Certificate visible | "Server sent a certificate chain with observed SAN/issuer." | "Every client trusts this chain." |
| TLS 1.3 outer Application Data | "Encrypted TLS records follow ServerHello." | "This is definitely an HTTP POST with zero handshake errors." |
| TCP RST after handshake flight | "One side reset the connection after that flight." | "Error is definitely an expired cert." |
| HTTP 403 in app log | "Application/gateway denied the operation per logs." | "TLS failed to handshake." |

### 19.2. Build a Complete Timeline Instead of One Screenshot

An effective incident report includes:

~~~text
UTC timestamp | source/destination/hop | packet/TLS event
Observed facts | source of evidence | confidence
TLS mode: 1.2 full / 1.3 / resumed / QUIC / unknown
Selected version and cipher if visible
SNI and ALPN: offered vs selected, visibility constraints
Certificate/trust verification: endpoint result or unknown
TCP: loss/retransmission/RST/FIN
Application: success/error code and server-side logs if available
Unanswered questions and next safe verification step
~~~

Do not dump raw secrets, tokens, or full decrypted HTTP bodies into tickets when metadata and TLS logs suffice.

## 20. Case Studies: Three Similar-Looking Failures Across Different Layers

### 20.1. Case A — "Website Timeout" Because SYN Never Crossed Firewall

**Hypothetical scenario:** a partner-network client calls **`https://admin.lab.example`**, timing out.

~~~text
13:00:00.000 Client -> 192.0.2.20 TCP SYN
13:00:01.000 Client -> 192.0.2.20 TCP SYN retransmission
13:00:03.000 Client -> 192.0.2.20 TCP SYN retransmission
13:00:03.010 Firewall log: egress rule DENY TCP/443
No SYN-ACK and no TLS ClientHello observed at client
~~~

**Interpretation:** earlier DNS/IP lookup may have worked, yet TCP never established; **TLS certificates never entered play**. Inspect network policies and client permissions along the approved path. Do not "renew certificates" for this failure.

**Action:** verify client authorization to the app, choose the proper VPN/ZTNA/ACL path, and **re-test against an authorized lab host/port**. Retain firewall change audits.

### 20.2. Case B — TLS Parameter Negotiation Succeeds, Certificate Validation Fails

**Hypothetical scenario:** client receives TLS 1.2 ServerHello and Certificate, then app throws **hostname mismatch**.

~~~text
13:10:00.000 TCP established
13:10:00.005 ClientHello: SNI api.lab.example
13:10:00.038 ServerHello: TLS 1.2 selected
13:10:00.039 Certificate: SAN = DNS:backend.lab.example
13:10:00.050 Client-side TLS library: hostname mismatch for api.lab.example
13:10:00.051 TCP connection closed
~~~

**Interpretation:** the certificate lacks a SAN matching the verified hostname, and the **client library log** confirms the exact error. Differing SNI/SAN alone is not conclusive in every architecture, since profiles may specify another expected name, yet here direct client evidence exists.

**Action:** fix **certificate/SNI virtual-host routing or requested hostname** via the proper owner—never disable hostname verification or enable trust-all.

### 20.3. Case C — TLS 1.3 Shows "Application Data Only," Backend Returns 403

**Hypothetical scenario:** a user accesses a web app through an identity-aware proxy.

~~~text
13:20:00.000 TCP established
13:20:00.006 ClientHello: TLS 1.3 offered, SNI portal.lab.example
13:20:00.041 ServerHello: TLS 1.3 selected
13:20:00.043 ... outer TLS Application Data records ...
13:20:00.091 Client HTTP stack: 403 Forbidden
13:20:00.093 Proxy app log: user has no permission for /admin
~~~

**Interpretation:** PCAP cannot show Certificate/Finished/HTTP contents due to encryption; however, **the client HTTP stack received a valid 403 and proxy logs** show authorization denial. **Neither changing cipher suites nor opening network firewalls fixes this.**

**Action:** inspect application entitlements, route authorization, and identity propagation; TLS completed fine while L7 policy denied access. Cite the logs proving this rather than pretending PCAP decoded 403 inside TLS.

### 20.4. Case D — Upstream mTLS Fails Despite Working Public HTTPS

**Hypothetical scenario:** browser→ingress succeeds, yet ingress→private backend over mTLS fails.

~~~text
Client -> Ingress:
  TLS 1.3 handshake completed
  HTTP request accepted by ingress

Ingress -> Backend:
  New TCP and TLS session
  Backend requires client certificate
  Ingress TLS log: no configured client certificate for backend identity
  Backend TLS log: client certificate required

Client receives:
  HTTP 502 from ingress
~~~

**Interpretation:** these are **two separate TLS sessions**. Browser certificates and SNI pertain only to client→ingress; the fault sits in **ingress→backend mTLS client identity**. A browser-side PCAP alone cannot explain the upstream handshake.

**Action:** check backend trusted client CAs, ingress mTLS key/cert config, workload identity mappings, and routing. Never strip mTLS in production as a "quick fix."

### 20.5. Case E — HRR Adds an Extra Round Trip

**Hypothetical scenario:** initial ClientHello supplies a key share not preferred by server policy; server requests retry.

~~~text
13:30:00.000  ClientHello #1 (supported groups list, offered key share)
13:30:00.030  HelloRetryRequest
13:30:00.031  ClientHello #2 with requested key share
13:30:00.062  ServerHello
13:30:00.090  Encrypted handshake continues
~~~

**Interpretation:** standard HRR is not a security bug, though it adds negotiation latency. If frequent, check offered groups, server preferences, and client compatibility rather than claiming two separate handshakes occurred.

## 21. TLS Handshake Metadata in IDS/IPS, Proxies, and SIEM

### 21.1. Why Packet Capture Is Rarely the Sole Monitoring Source

PCAP preserves rich detail, yet:

- Consumes heavy storage and compute at high throughput.
- Risks capturing sensitive data/metadata.
- Suffers packet drops or missed links/routes.
- Cannot always see encrypted handshakes/certificates.
- Lacks complete process/workload/user identity.

Operationally, **flow telemetry + TLS handshake metadata + endpoint/server logs + targeted incident PCAPs** is far more practical than continuous unbounded full capture.

### 21.2. Recommended Metadata Fields

| Field | Benefit | Inference Risk |
| --- | --- | --- |
| **`event_time_utc`** | Correlation/timeouts | Clock skew distorts precision |
| **`src/dst IP, port, protocol`** | Identifies network connection | NAT/proxies obscure original workload |
| **`sensor/hop ID`** | Separates client→proxy from proxy→origin | One hop does not represent all |
| **`TLS selected version`** | Verifies protocol policy | Must read ServerHello, not ClientHello `legacy_version` |
| **`Cipher suite selected`** | Evaluates negotiation | Does not verify trust |
| **`SNI`** | Client-proposed hostname when visible | ECH/absence/mismatch and privacy |
| **`ALPN offered/selected`** | Tracks HTTP/2 vs. HTTP/1.1, gRPC | TLS 1.3 selected ALPN may be encrypted |
| **`Client fingerprint`** | Spots shifts in client behavior | Not reliable identity |
| **`HelloRetryRequest count`** | Measures extra handshake flight | Not automatically an error |
| **`Resumption/PSK signal`** | Separates full vs. resumed connections | Offer differs from selection |
| **`TLS Alert code`** | Hints at errors when visible/decrypted | TLS 1.3 alerts may be encrypted |
| **`TCP RTT/retransmission`** | Captures network latency/loss | Sensor capture drops / host offloads |
| **`Handshake result from endpoint`** | True success/failure from TLS library | Still distinct from app authorization |
| **`Certificate validation result`** | Shows trust policy reason | Absent from passive PCAP |
| **`Session/correlation ID`** | Links events across hops | Never log actual session secrets |
| **`Telemetry loss/coverage`** | Confirms completeness | Missing logs do not mean safe |

### 21.3. Illustrative Normalized Event

~~~json
{
  "event_time_utc": "2026-11-28T08:05:10.050Z",
  "sensor": {
    "id": "edge-lab-01",
    "observation_point": "client_to_edge"
  },
  "flow": {
    "source_ip": "198.51.100.15",
    "source_port": 52100,
    "destination_ip": "192.0.2.20",
    "destination_port": 443,
    "transport": "TCP"
  },
  "tls": {
    "client_hello_seen": true,
    "server_hello_seen": true,
    "selected_version": "TLSv1.3",
    "selected_cipher_suite": "TLS_AES_128_GCM_SHA256",
    "sni_observed": "api.lab.example",
    "alpn_offered": ["h2", "http/1.1"],
    "alpn_selected": null,
    "alpn_selected_visibility": "encrypted_tls13_no_keylog",
    "certificate_validation_result": "unknown_from_packet_sensor",
    "handshake_result": "unknown_from_packet_sensor"
  },
  "capture": {
    "truncated": false,
    "packet_loss_status": "unknown"
  }
}
~~~

**This is a custom illustrative schema**, not mandatory output from Wireshark, Zeek, Suricata, or cloud logs. **`alpn_selected=null`** reflects missing verified data, not that the server picked no ALPN. Addresses are documentation examples.

### 21.4. Applicable Network Monitoring Rules

~~~text
Rule 1: TLS version downgrade in a protected environment
  Source: endpoint/server or negotiated ServerHello metadata
  Trigger: app requiring TLS 1.3 negotiates TLS 1.2 unexpectedly
  Correlate: allowed exceptions, LB hops, change records

Rule 2: Handshake failures above baseline
  Source: server TLS library logs + TCP metadata
  Trigger: high failure rate across a service/region
  Correlate: deploy, certificate rotation, client distribution

Rule 3: Unapproved client TLS behavior
  Source: ClientHello fingerprint metadata + workload identity
  Trigger: source has new characteristics outside its approved software role
  Correlate: EDR process and deployment

Rule 4: Certificate validation failure
  Source: client endpoint verification logs
  Trigger: unexpected unknown_ca / hostname / expiry errors
  Correlate: cert inventory, truststore changes, TLS hop

Rule 5: Missing TLS telemetry coverage
  Source: sensors/collectors and independent flow counters
  Trigger: flows continue but handshake events disappear
  Correlate: ECH/QUIC migration, parser upgrade, sensor health
~~~

Never treat a **new fingerprint, a selected TLS 1.2 session, or a single `handshake_failure`** as proof of an attack. Across diverse clients, versions, proxies, and controls, these are **context-dependent triage signals**.

### 21.5. Alignment with Network Security Controls

- **Firewalls/segmentation:** block unauthorized IPs/ports/zones, without verifying certificates.
- **IDS/IPS/NDR:** analyze metadata/anomalies at sensors, constrained by TLS encryption.
- **WAF/reverse proxies:** inspect HTTP when terminating TLS, while requiring direct-to-origin protection.
- **VPN/ZTNA:** may add TLS/DTLS/QUIC tunnels; inner/outer TLS must be separated by hop.
- **DNS security:** resolved names add context without proving app connections.
- **mTLS/PKI:** provides peer authentication when validated cleanly; app authorization stays separate.
- **Cloud monitoring:** flow logs and identity audits tie handshakes to workloads/VMs/services.

**Secure networks coordinate layers**, never relying solely on SNI or a ClientHello fingerprint to authenticate identity and grant access.

## 22. Protecting PCAPs, Privacy, and Conclusion Reliability

### 22.1. What Can Capture Files Contain?

A **PCAP/PCAPNG** file can hold:

- IP/MAC addresses, ports, network topology, and device metadata.
- **SNI, DNS hostnames**, ALPN, TLS client fingerprints, and certificates where visible.
- Plaintext traffic from unencrypted protocols if filters are broad.
- Cookies, Authorization headers, passwords, or business data **if plaintext/decrypted traffic is present**.
- TLS **Decryption Secrets Blocks** or embedded sensitive data.

Thus **"it's just packet metadata"** is often false. Apply classification, access controls, retention, and evidence handling.

### 22.2. Collect Only What Is Needed

Recommended workflow:

1. Restrict **capture interface, host/port, and duration** to the incident.
2. Apply **snaplen/packet count limits** where feasible.
3. Never paste unsanitized PCAPs into **public tickets, wide group chats, or repositories**.
4. Never enable TLS key logging on employee endpoints by default.
5. Prefer **structured TLS logs** over raw PCAP when sufficient for diagnosis.
6. When payloads are required, enforce approvals, retention, and restricted access.
7. Preserve **raw evidence** for incidents and create policy-compliant redacted copies for sharing.

### 22.3. Sanitizing PCAPs Without Corrupting Evidence

When illustrating handshakes in reports:

- Use **lab PCAPs** or extracted TLS metadata tables instead of live user bytes.
- Mask IPs/user identities in report tables, while keeping documented mappings/originals in authorized vaults.
- Never alter the sole raw PCAP and claim it remains untouched.
- When converting formats or stripping secrets, verify **timestamps, packet counts, and field integrity** still support the goal.
- Ensure **no TLS secrets or private keys** remain in shared exports.

### 22.4. Capture Loss and Clock Drift

A PCAP can miss bytes due to:

- Mirror port oversubscription.
- Host capture drops.
- NIC offloading and buffer limits.
- Wrong interface selected or traffic taking another tunnel.
- Capture started after connection establishment.
- File quota exhaustion, disk I/O stalls, or sampling.

Client and server PCAPs may use differing clocks. **Never infer one-way network latency by subtracting timestamps across unsynchronized hosts.** Correlate using clock sync status, TCP sequence/ACKs, and verified timelines.

### 22.5. Maintaining Chain of Custody in Incidents

When a PCAP serves as incident evidence:

~~~text
Evidence ID:
Capture owner / authorized scope:
Capture device/interface:
Start/end UTC and clock sync:
Original filename and size:
Integrity digest:
Storage location and access policy:
Packet loss indication:
Transformations / display filters used:
Decryption secrets involved? yes/no and authorization reference:
Analyst conclusions and uncertainty:
~~~

This is a **practical template**, not a rigid legal standard. Reports must separate **facts, hypotheses, and limitations** for each finding.

## 23. Acceptance Checklist for TLS Handshake Packet Labs

### 23.1. Packet and Protocol Technical Checks

| Item | Acceptance Question | Evidence |
| --- | --- | --- |
| **Capture authorization** | Approved owner, scope, time, and purpose? | Lab plan/capture approval |
| **Capture point** | Known whether sensor sits at client, server, proxy, or overlay? | Interface/topology and time |
| **Flow selection** | TCP stream matched by exact 5-tuple/hop? | SYN/ACK + stream tracking |
| **Packet completeness** | Connection start captured; loss/retransmissions checked? | Capture health/TCP analysis |
| **Record framing** | Distinguished TLS record from TCP segment? | Reassembled record details |
| **TLS version** | Read selected version accurately, not `legacy_version` alone? | ClientHello/ServerHello |
| **Cipher suite** | Distinguished offered vs. selected? | ServerHello selection |
| **Key exchange** | Read `supported_groups`/`key_share`/HRR properly? | Extensions/HRR record |
| **SNI** | Recorded observed vs. absent/ECH-hidden? | ClientHello/endpoint context |
| **ALPN** | Separated offered vs. selected and TLS 1.3 visibility? | ClientHello/EncryptedExtensions if available |
| **Certificate** | Accounted for TLS 1.2 plaintext vs. TLS 1.3 encrypted? | Protocol + record analysis |
| **Certificate verification** | Obtained endpoint trust/hostname result rather than just viewing cert? | TLS client/server logs |
| **mTLS** | Separated client certificate from app authorization? | Gateway/backend mTLS/authz logs |
| **Resumption** | Avoided treating PSK offer as accepted resumption? | Handshake selection/endpoint evidence |
| **Early data** | Accounted for 0-RTT replay considerations? | Endpoint logs/policy/traffic context |
| **Encrypted alerts** | Avoided guessing alert reasons in un-decrypted TLS 1.3? | Logs or plaintext alert if visible |
| **QUIC/DTLS** | Avoided TCP TLS record filters on UDP security protocols? | Proper QUIC/DTLS dissector |
| **STARTTLS** | Located mid-stream upgrade point? | App greeting/command + ClientHello |

### 23.2. Investigation and Operational Checks

| Item | Acceptance Question | Evidence |
| --- | --- | --- |
| **Error classification** | Separated TCP, TLS, certificate, and HTTP? | Timeline + multiple logs |
| **Proxy/ingress hops** | Avoided mixing client→edge with edge→origin? | Per-hop captures/requests |
| **Latency** | Computed time deltas within the same capture point? | Clear timestamp method |
| **Clock sync** | Accounted for drift across captures? | Sync status/time reference |
| **Identity correlation** | Mapped NAT, proxy, Pod UID/client session accurately by time? | Temporal inventory |
| **Traffic decryption** | Used secrets solely from authorized lab sessions? | Authorization/key log inventory |
| **Data minimization** | Protected PCAPs and key logs? | Retention/access control |
| **SIEM fields** | Version/cipher/SNI/ALPN semantics accurate? | Schema tests |
| **Telemetry coverage** | Detected sensor/gateway log drops? | Heartbeat/loss metrics |
| **Investigation quality** | Separated fact/hypothesis/unknown? | Incident case report |
| **Negative test** | Safely tested unsupported TLS/certificate mismatch? | Lab and endpoint errors |
| **Application** | Avoided equating handshake success with app success? | HTTP status/authz traces |
| **Rollback** | Can faulty TLS/certificate changes be reverted? | Versioned change/runbook |

### 23.3. End-of-Session Quick Checklist

~~~text
[ ] Right service, right TLS hop, and right source/destination.
[ ] Captured complete TCP/QUIC handshake, with packet loss status.
[ ] Identified ClientHello/ServerHello and selected version/cipher.
[ ] Recorded SNI/ALPN accurately as offered/selected/unknown.
[ ] Avoided claiming certificate/trust success solely from passive PCAP.
[ ] Checked client/server/proxy logs when TLS 1.3 handshake is encrypted.
[ ] Ruled out or documented TCP/transport errors.
[ ] Evaluated resumption/HRR/0-RTT per protocol version.
[ ] Evaluated application status separately.
[ ] No raw secrets, PII, or key logs in shared reports.
[ ] Conclusion states evidence, uncertainty, and valid next actions.
~~~

## 24. Self-Check Questions and Suggested Answers

**1. How do a TCP three-way handshake and a TLS handshake differ?**

TCP establishes a byte-stream connection and manages delivery; TLS negotiates security, authentication, and keys over an appropriate transport. TCP SYN/SYN-ACK/ACK does not prove TLS succeeded.

**2. Does one TCP segment always contain exactly one TLS record?**

No. TLS records can span multiple TCP segments, and multiple records can fit inside one segment. TCP stream reassembly is required.

**3. Can a single handshake message span multiple TLS records?**

Yes; inspect exact record/handshake boundaries and reassembly rather than counting packets as individual messages.

**4. Why does a TLS 1.3 ClientHello usually carry `legacy_version` `0x0303`?**

For backward compatibility with legacy middleboxes; proposed/selected versions reside in **`supported_versions`**. `0x0303` does not indicate TLS 1.2.

**5. How do TLS 1.2 and TLS 1.3 differ in passive PCAP certificate visibility?**

TLS 1.2 full handshakes typically send the server Certificate in plaintext; TLS 1.3 encrypts Certificate after ServerHello. TLS 1.3 requires session secrets or endpoint logs for inspection.

**6. Why doesn't "Application Data" after a TLS 1.3 ServerHello prove HTTP has begun?**

Because encrypted handshake messages also use **outer `application_data` records**. Inner content cannot be distinguished without decryption.

**7. Does an offered cipher suite in ClientHello prove the server used it?**

No. Inspect what the server chose in ServerHello and confirm handshake completion.

**8. Is SNI proof that the user accessed a website's content?**

No. SNI is client-proposed, may differ from HTTP Host, may be hidden by ECH, and the handshake may fail before HTTP.

**9. How do offered and selected ALPN differ?**

The client offers a protocol list; the server selects one. In TLS 1.3, the selection sits inside encrypted EncryptedExtensions and is invisible in passive PCAPs without secrets.

**10. Do `supported_groups` and `key_share` contain private keys?**

No; `key_share` carries public shares and group info for key establishment, not private keys or session secrets.

**11. Can HelloRetryRequest explain two ClientHellos in one connection?**

Yes. HRR asks the client to send ClientHello #2, distinct from TCP retransmission. Check HRR and stream context.

**12. Does seeing a GREASE extension prove a faulty TLS client?**

No. GREASE intentionally tests extensibility tolerance; unfamiliar values are normal behavior.

**13. Is a Certificate message enough to prove the client trusted the server?**

No. The client still validates chain, trust anchor, hostname, validity, and policy; passive PCAPs lack internal client validation results.

**14. Where does a TLS certificate normally assert hostnames?**

In SAN entries matching the requested identity; CN is legacy/profile-dependent and does not replace modern SAN validation.

**15. Why is the root CA usually absent from the server's wire certificate chain?**

The root is normally pre-installed in the client's trust store; omitting it on the wire is not a broken chain.

**16. What purposes do `CertificateVerify` and `Finished` serve?**

`CertificateVerify` proves possession of the corresponding private key over the handshake transcript; `Finished` confirms both peers hold matching secrets and transcripts per TLS version.

**17. Does mTLS guarantee a user can call any API?**

No. mTLS authenticates the peer/workload; API authorization and tenant/resource policies remain necessary.

**18. Can resumption omit the Certificate message from a session?**

Yes. TLS 1.2 abbreviated and TLS 1.3 PSK resumptions can omit sending a fresh certificate, relying on valid prior session state.

**19. Does a TLS 1.3 `pre_shared_key` extension mean the server accepted PSK?**

No. It is an offer. Inspect ServerHello selection and session state.

**20. What security risk stands out with 0-RTT?**

Early data carries **replay risk** unless applications are designed appropriately; encryption alone does not eliminate replay risk.

**21. Why might a TLS 1.3 Alert code be unreadable in a passive PCAP?**

Alerts sent after keys are established are normally encrypted; beyond the outer packet type, you need endpoint TLS logs or authorized lab decryption.

**22. Is a TCP RST after ClientHello always an expired certificate?**

No. Causes include network/proxy/server/timeouts or policy; inspect server logs and certificate verification evidence.

**23. Which layer carries the HTTP/3 TLS handshake?**

TLS 1.3 handshake messages travel inside QUIC CRYPTO frames over UDP, not TCP TLS records.

**24. Why don't QUIC Initial packets provide the same confidentiality as QUIC 1-RTT traffic?**

Initial protection keys derive from public connection info, allowing dissectors to decode Initial payloads. Later handshake/1-RTT secrets provide stronger confidentiality.

**25. How does STARTTLS affect finding ClientHello?**

ClientHello may appear mid-stream after an application greeting/STARTTLS command rather than in the first application packet.

**26. Should `SSLKEYLOGFILE` be enabled by default on production endpoints for monitoring?**

No. TLS traffic secrets are highly sensitive; enable only in labs or specifically approved scenarios with strict access and retention controls.

**27. Can a server private key decrypt every TLS 1.3 PCAP?**

No. Forward-secret key exchanges cannot be decrypted from the certificate private key alone; authorized session secrets or endpoint logs are required.

**28. Why isn't missing ServerHello at one sensor proof the server stayed silent?**

Capture could be one-way, on the wrong interface, dropping packets, or blocked by a firewall on the return path. Correlate client/server captures and network logs.

**29. Does ClientHello-to-ServerHello duration equal total TLS handshake latency?**

No. That is only one interval, excluding the server flight, client verification, Finished, and application processing.

**30. Is a TLS fingerprint an unforgeable malware signature?**

No. Fingerprints shift across libraries/versions/GREASE, overlap across benign clients, and can be mimicked.

**31. If TLS handshake succeeds yet HTTP returns 403, is TLS broken?**

Not normally. HTTP 403 typically stems from authorization, WAF/proxy, or app policies operating over the established secure channel.

**32. Why can a proxy emit two distinct sets of TLS events for one request?**

Because it can terminate client TLS and initiate a separate upstream TLS session to the origin with different ciphers, SNIs, certificates, and ALPNs.

**33. In TLS 1.3, does seeing no certificate mean the server skipped certificate auth?**

No. Certificates are usually encrypted or sessions resumed via PSK; check endpoint/session context.

**34. What makes a handshake packet report trustworthy?**

Explicit capture point, timestamps, TCP/QUIC stream, packet loss status, TLS version/mode, offered/selected/unknown fields, supporting endpoint logs, trust validation evidence, and clear limitations.

**35. What evidence is needed to state a user was denied due to a certificate?**

Verification outcomes from **TLS client/server library logs**, certificate/hostname/truststore details on the exact hop, and timeline—not merely a packet with Alert or TCP RST.

## 25. Common Misconceptions

| Wrong Claim | Correct Understanding |
| --- | --- |
| "TCP SYN-ACK means TLS succeeded." | TCP and TLS are two separate handshakes. |
| "TCP port 443 always means TLS." | Ports do not verify protocols; traffic can be QUIC on UDP or another service. |
| "One TCP packet equals one TLS record." | TCP is a byte stream; records can be split or coalesced. |
| "One TLS record always holds one handshake message." | Handshake messages and records lack a 1:1 mapping. |
| "Counting handshake packets counts TLS connections." | Retransmissions, fragmentation, and multi-record segments skew counts. |
| "Wireshark showing TLSv1.2 record means session isn't TLS 1.3." | TLS 1.3 uses compatibility `legacy_version`/record versions. |
| "ClientHello offering TLS 1.3 means server chose TLS 1.3." | Actual version requires checking ServerHello/`supported_versions`. |
| "First cipher suite in ClientHello is the one used." | Server selects an allowed suite from the list. |
| "`TLS_AES_128_GCM_SHA256` lacks ECDHE so has no key exchange." | TLS 1.3 group/`key_share` negotiation is separate from cipher suite names. |
| "Public key share is a secret decryption key." | Public shares alone cannot derive traffic secrets. |
| "GREASE is a malicious extension." | GREASE is legitimate extensibility testing behavior. |
| "Two ClientHellos definitely mean two sessions." | May be HRR within one connection or retransmitted bytes. |
| "Every TLS 1.3 connection exposes full certs in PCAP." | Certificates are normally encrypted and resumption may skip them. |
| "Seeing TLS 1.2 Certificate means client trusted server." | Packet holds certs, not client trust/hostname validation results. |
| "Missing root CA in wire chain is a bug." | Roots belong in client trust stores and are normally omitted on the wire. |
| "SNI is user identity." | SNI is a client-proposed hostname, not user authentication. |
| "SNI always matches HTTP Host." | Proxies, routing, and custom clients can diverge. |
| "ECH outer SNI is always the real hostname." | `ClientHelloInner` protects the true name; outer metadata is unreliable for attribution. |
| "No SNI means no TLS." | TLS can proceed without the SNI extension. |
| "ALPN `h2` offered means server picked HTTP/2." | Client offer differs from server selection; TLS 1.3 selection is encrypted. |
| "First TLS 1.3 Application Data definitely holds HTTP." | It can hold encrypted handshake messages. |
| "ChangeCipherSpec appearing means TLS 1.2." | TLS 1.3 can send dummy CCS for middlebox compatibility. |
| "No plaintext TLS alert means zero TLS errors." | TLS 1.3 alerts can be encrypted, or connections close at TCP. |
| "TCP RST after TLS record proves `bad_certificate`." | RST has many causes; check client/server logs. |
| "`handshake_failure` alert is always a certificate error." | Could be protocol, cipher, group, policy, or other mismatches. |
| "ServerHello seen means certificate verified." | Verification occurs after or outside ServerHello depending on flow. |
| "CertificateVerify means backend authorized the user." | Cryptographic proof differs from application authorization. |
| "mTLS certificate equals an app user role." | Certificate/workload identity must still map to entitlements/authorization. |
| "No Certificate message in resumed TLS 1.2 means unauthenticated." | Session may resume a valid prior security context. |
| "ClientHello `pre_shared_key` means resumption was accepted." | Check ServerHello selection and endpoint state. |
| "0-RTT is plaintext because it's sent early." | Early data is encrypted, yet carries distinct replay risks. |
| "Server private key decrypts every TLS 1.3 PCAP." | Forward-secret key exchange blocks decryption from cert private keys alone. |
| "Browser key log decrypts proxy upstream TLS." | Separate hops hold separate secrets and handshakes. |
| "PCAPNG never contains session secrets." | Some exports embed decryption secrets; check before sharing. |
| "QUIC uses TLS record layer over TCP." | QUIC uses UDP and carries TLS handshakes via CRYPTO frames. |
| "UDP/443 is always HTTP/3." | Other protocols can use it; decode properly. |
| "No TLS ClientHello at TCP start means unencrypted." | STARTTLS and upgrades can begin mid-stream. |
| "Wireshark packet loss warning proves network packet loss." | Can reflect sensor drops, offloads, or mirror limits. |
| "Handshake latency equals ClientHello→ServerHello." | That is only a subset, omitting client Finished and validation. |
| "TLS handshake success means valid HTTP/API access." | App auth/authz, WAF, rate limits, and backends can still reject. |
| "Client PCAP alone explains all origin failures." | Proxies, firewalls, servers, and upstream mTLS have distinct legs/logs. |
| "TLS fingerprint is an unforgeable malware signature." | Fingerprints collide, shift, and can be spoofed; corroborate elsewhere. |
| "Full PCAP + keylogs in production are always best for SOC." | Elevates secret/PII exposure and cost; minimize and authorize strictly. |

## 26. Summary

**Analyzing TLS handshake packets** requires separating **transport/network events** from the **cryptographic handshake**, and separating **completed handshakes** from **application authorization and business transactions**. A PCAP captures **packets observed at one point and time**, never complete truth across every hop or internal TLS library decisions.

Core principles:

1. **Capture the right datapath and session:** track sensor/hop, TCP stream, timing, 5-tuple, packet loss, and proxies/NAT.
2. **Understand reassembly:** TLS records differ from TCP segments; handshake messages can split/coalesce; retransmissions do not create new sessions.
3. **Read negotiation directionally:** ClientHello is an **offer**, ServerHello is a **selection**, and completion requires corroborating evidence.
4. **Respect TLS 1.2/TLS 1.3 differences:** TLS 1.3 encrypts certificates and many handshake messages; `legacy_version` does not identify the chosen version.
5. **Separate metadata from identity:** SNI/ALPN/`key_share` are protocol signals; certificate validation and app authorization are separate checks.
6. **Account for variants:** HRR, PSK resumption, 0-RTT, ECH, mTLS, STARTTLS, QUIC, and DTLS prevent handshakes from always matching textbook TCP TLS diagrams.
7. **Diagnose by layer:** TCP SYN/RST, TLS Alerts, client cert errors, proxy ingress, origin mTLS, and HTTP 4xx/5xx have distinct causes.
8. **Use tools safely:** run Wireshark/tshark/tcpdump/OpenSSL in authorized labs/incidents without disabling TLS verification for "quick debugging."
9. **Combine observability:** PCAP + TLS endpoint logs + DNS/flow/firewall + proxy/app traces, tagged with confidence and coverage.
10. **Protect secrets:** bound PCAPs and avoid collecting or leaking TLS traffic secrets, certificate private keys, or decrypted application data.

In **SECURITY_NETWORK_SECURITY**, handshake analysis underpins verifying boundaries across **firewalls, VPN/ZTNA, IDS/IPS, WAFs, reverse proxies, network PKI, Kubernetes networking, DNS, and cloud telemetry**. A strong analyst not only reads **ClientHello, ServerHello, Certificate, and Finished**, but also knows when a field **is hidden by encryption**, when a packet **is missing due to a capture gap**, and when **to turn to another evidence source** rather than guessing.

### References and Further Reading

- **RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3:** TLS 1.3 records/handshakes, key schedule, extensions, resumption, early data, HRR, and alerts.
- **RFC 5246 — The Transport Layer Security (TLS) Protocol Version 1.2:** TLS 1.2 full/abbreviated handshakes and certificate/exchange message structures.
- **RFC 6066 — TLS Extensions:** SNI and related standard TLS extensions.
- **RFC 7301 — Transport Layer Security (TLS) Application-Layer Protocol Negotiation Extension:** ALPN offer/selection.
- **RFC 8701 — Applying GREASE to TLS Extensibility:** GREASE values and TLS implementation compatibility.
- **RFC 5077 — Transport Layer Security (TLS) Session Resumption without Server-Side State:** TLS 1.2 session tickets.
- **RFC 7507 — TLS Fallback Signaling Cipher Suite Value (SCSV):** downgrade fallback protection mechanism.
- **RFC 9325 — Recommendations for Secure Use of Transport Layer Security (TLS) and Datagram Transport Layer Security (DTLS):** secure TLS/DTLS version/cipher selection and operations.
- **RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport:** QUIC connections, packet types, and stream design.
- **RFC 9001 — Using TLS to Secure QUIC:** TLS handshakes in QUIC CRYPTO frames and secret derivation.
- **RFC 9147 — The Datagram Transport Layer Security (DTLS) Protocol Version 1.3:** TLS/DTLS differences over datagrams.
- **RFC 9110 — HTTP Semantics**, **RFC 9113 — HTTP/2**, **RFC 9114 — HTTP/3:** semantics and corresponding protocol/application transports.
- **RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile:** certificate path validation, KeyUsage, EKU, and chains.
- **RFC 6960 — Online Certificate Status Protocol (OCSP):** certificate status and profile requirements.
- **RFC 9460 — SVCB and HTTPS Resource Records:** DNS records assisting modern service/parameter selection.
- **Wireshark User's Guide and Display Filter Reference (TLS, TCP, QUIC, DTLS):** UI, field names, and version-specific dissector capabilities.
- **tcpdump and libpcap documentation:** capture scope limits, BPF capture filters, snaplen, packet drops, and interface behavior.
- **OpenSSL `s_client`/`s_server` manual:** TLS test harnesses, certificate verification, and key-logging options per version.
- **NIST SP 800-52 Rev. 2 — Guidelines for the Selection, Configuration, and Use of Transport Layer Security (TLS) Implementations:** baseline TLS configuration and verification policies.
- **NIST SP 800-207 — Zero Trust Architecture:** connection authentication and access policy by resource/trust boundary.
- **OWASP Transport Layer Security Cheat Sheet:** certificate validation, TLS hardening, and implementation considerations.
- **Vendor documentation for your firewall/IDS/IPS/WAF/ingress/cloud provider and TLS libraries:** verify TLS termination points, metadata visibility, packet loss, selected ciphers/versions, client auth, and alert handling in your exact deployment.
