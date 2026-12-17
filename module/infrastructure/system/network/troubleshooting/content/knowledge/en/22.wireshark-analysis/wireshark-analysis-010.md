# Defining Content Inspection Limits When Protocols Are Encrypted

## 1. Opening Scenario: PCAP Has Packets, Yet No URLs Appear

A user reports that while connected to VPN, an app calling `https://api.example.com/orders` slows down and fails with `504 Gateway Timeout`. An engineer captures traffic on the client's network interface and sees the TCP 443 handshake finish, followed by TLS `Application Data` records of varying sizes. Yet Wireshark shows no `GET /orders`, no HTTP `504` status, and no response body. One person concludes "the app never sent the HTTP request." Another suggests temporarily disabling TLS so packets become readable.

**Both conclusions are misguided.** Not seeing plaintext HTTP in an encrypted HTTPS pcap is completely normal. Wireshark can prove packets flowed in both directions, evaluate TCP handshakes and retransmissions, measure timing and encrypted record sizes, and inspect certain TLS metadata; however, it **cannot infer URLs, bodies, HTTP statuses, gRPC messages, access permissions, or business outcomes on its own**. To verify whether the application returned `504`, correlate **client logs, reverse proxy/access logs, or telemetry at the TLS termination point** within authorized boundaries.

This lesson belongs to the **Wireshark Analysis** chapter of the **NETWORK_TROUBLESHOOTING** module. Our approach remains narrowing scope by symptoms, blast radius, DNS/IP/routing, TCP/UDP, TLS, and HTTP/gRPC, then cross-checking logs and captures for evidence-backed conclusions—**without guessing changes or disabling security controls**.

After this lesson, you will be able to:

1. Identify precisely what **can** and **cannot** be seen in a pcap when traffic is protected by TLS, QUIC, SSH, VPN, or IPsec.
2. Distinguish **IP/TCP/UDP metadata**, **TLS handshake metadata**, **encrypted handshakes**, **application ciphertext**, **authorized decrypted data**, and application-only telemetry.
3. Compare TLS 1.2 and TLS 1.3 visibility for certificates, alerts, SNI, ALPN, and encrypted records; explain the role of ECH.
4. Explain why HTTPS/HTTP/2/gRPC over TLS never automatically expose HTTP methods, paths, statuses, or streams, and why HTTP/3/QUIC differs from TLS-over-TCP.
5. Apply Wireshark/TShark display filters to locate ClientHello, TCP streams, QUIC Initial, UDP 443, ICMP, and retransmissions **without over-interpreting them**.
6. Know when **TLS session secrets/key logs** are authorized in labs, and why a server's private key alone **usually cannot** decrypt modern TLS.
7. Pick client, gateway, reverse proxy, or backend capture points, aligning packet timing with access/error logs, trace IDs, TLS metrics, and gRPC statuses.
8. Write reports stating **observation levels, limits, competing hypotheses, and next verification checks**.

> **Foundational rule:** "Having packets" does not mean "reading contents." "Seeing no content in pcap" does not mean "content was never sent." "Dissecting part of a handshake" also **does not** mean "decrypting application data."

IP ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` used below are documentation blocks. `api.example.com` is an illustrative hostname. Never capture, decrypt, or store live user session data without explicit authorization and purpose.

## 2. Packets Have Multiple Layers—Not Every Layer Is Encrypted

**Encryption protects bytes inside its encapsulation boundary**, not necessarily every header on the wire. In a typical TCP/TLS HTTPS connection:

~~~text
Ethernet / L2:
  [MAC src | MAC dst | EtherType | ...]
                        |
IPv4 / IPv6:
  [IP src | IP dst | IP header / extension headers]
                        |
TCP:
  [src port | dst port | seq/ack | flags | window]
                        |
TLS over TCP:
  [TLS record header | encrypted record payload]
                        |
HTTP:
  method, path, authority, headers, body, status ...
  (inside TLS protection)
~~~

Captured at a standard NIC, Wireshark still sees **IPs, ports, TCP flags, sequence/ACKs, timestamps, directions, lengths, and certain TLS record/handshake fields**. It cannot automatically expose plaintext HTTP inside TLS ciphertext.

For VPNs or QUIC, the layout changes:

~~~text
HTTPS/TLS over TCP:
  Outer IP ─ TCP ─ TLS records ─ encrypted HTTP

HTTP/3 over QUIC:
  Outer IP ─ UDP ─ QUIC packets ─ protected HTTP/3 streams
                  (not TLS record layer over TCP)

WireGuard VPN:
  Outer IP ─ UDP ─ encrypted tunnel packet [inner IP ...]

IPsec ESP tunnel:
  Outer IP ─ ESP (or UDP NAT-T + ESP) ─ encrypted inner traffic
~~~

Hence **"encrypted" alone is too vague** to know what Wireshark shows. Answer two questions first: **at which layer does encryption begin?** And **was the packet captured before or after the encryption/decryption point?**

### 2.1. Four Information Tiers

| Tier | Examples | How Observable? | Interpretation Trap |
| --- | --- | --- | --- |
| **Network metadata outside encryption** | IP:port, TCP flags, UDP length, timing | Visible in capture headers unless hidden by an outer tunnel | Reveals nothing about app contents |
| **Unencrypted protocol metadata** | Standard TLS ClientHello, dissectable QUIC Initial, SSH version banner | Wireshark dissectors when packets are complete and supported | Does not mean the whole session is readable |
| **Ciphertext** | TLS application records, QUIC 1-RTT, WireGuard data, ESP payload | Byte lengths, packet counts, timing only—no plaintext | Cannot infer URL, status, or user action |
| **Plaintext at authorized endpoint** | HTTP request in access logs, decrypted gRPC frames, app traces | Logs/telemetry or authorized decryption where protection ends | Does not mean network middleboxes see plaintext |

**"Seeing ciphertext" is not "seeing nothing."** Packet sizes, sequence/ACKs, throughput, retransmissions, RTT, and idle gaps remain vital transport evidence—proving **delivery and exchange progress**, not business semantics.

## 3. Visibility Matrix by Protocol

| Protocol and Capture Point | Typically Visible | Unreadable Without Proper Keys, Rights, or Vantage Point |
| --- | --- | --- |
| TCP/TLS HTTPS on client NIC | IP:port, SYN/ACK/RST/FIN, timing, typical TLS ClientHello, sizes | URL, HTTP headers/body/status inside TLS |
| Typical TLS 1.2 full handshake | Most handshake prior to ChangeCipherSpec, often server certificate | Encrypted application data; business outcome |
| Typical TLS 1.3 full handshake | ClientHello and initial handshake info; ServerHello | Certificate, most post-ServerHello handshake messages, application data |
| TLS 1.3 with active ECH | ClientHelloOuter and metadata outside the ECH envelope | Real SNI/ClientHelloInner hostname protected by ECH |
| HTTP/2 or gRPC over TLS | TCP/TLS flow metadata and transport events | HTTP/2 stream IDs, gRPC method/status/trailers without decryption |
| HTTP/3 / QUIC | UDP metadata, supported QUIC headers, Initial often dissectable | 1-RTT HTTP/3 frames, path, body, status without secrets |
| Plaintext DNS UDP/TCP 53 | Query name/type/ID, response code, A/AAAA if captured properly | DNS over DoH/DoT/DoQ from plaintext DNS filters alone |
| DoT, DoH, DoQ | Endpoint IP, port, timing, select TLS/QUIC metadata | Encrypted DNS query names and answers |
| SSH after key exchange | IP/TCP, packet sizes/timing, initial banner/KEX | Username/password, shell commands, terminal content, file transfers |
| WireGuard on underlay | Outer peer IP:UDP port, lengths/timing, select message metadata | Inner IP/port, DNS/HTTP/SSH inside the tunnel |
| IPsec ESP on underlay | Outer IP, ESP SPI/sequence and sizes per mode, UDP 4500 if NAT-T | Encrypted inner IP/port and payload in tunnel mode |
| Reverse proxy after TLS termination | Upstream connection metadata, possibly plaintext if upstream is unencrypted | Cannot see content re-encrypted toward upstream TLS |

These rows describe typical behavior, not guarantees across every cipher/version, ECH rollout, NIC, VPN mode, capture link type, or dissector. Outer-layer encryption hides even inner IPs on the underlay.

## 4. What TLS Looks Like to Wireshark

TLS protects data above the underlying transport. Over **traditional TCP**, Wireshark dissects TLS records and handshake messages when complete bytes exist and dissectors are active. Over **QUIC**, TLS 1.3 handles handshake and key establishment inside **QUIC CRYPTO frames** rather than TCP TLS records.

A hypothetical TCP HTTPS sequence:

~~~text
Client                                   Server
  | SYN                                     |
  |---------------------------------------->|
  | SYN-ACK                                 |
  |<----------------------------------------|
  | ACK                                     |
  |---------------------------------------->|
  | TLS ClientHello                         |
  |---------------------------------------->|
  | TLS ServerHello ...                     |
  |<----------------------------------------|
  | [handshake continuation may be encrypted]|
  |<=======================================>|
  | TLS protected application data          |
  |<=======================================>|
  | FIN/RST, close events (session-dependent)|
~~~

Wireshark confirms **whether a ClientHello reached the capture point**, **whether ServerHello appeared**, visible alerts, and **subsequent protected records**. Those records alone **do not prove** the application accepted the handshake, trusted the certificate, authenticated the user, or completed the HTTP response.

### 4.1. TCP Port 443 Does Not Guarantee TLS

Port 443 commonly carries HTTPS over TCP or QUIC over UDP. Yet another protocol may run on 443, TLS can run on arbitrary ports, and HTTP proxies use `CONNECT` tunnels. When Wireshark fails to auto-dissect TLS:

- Verify server IP, destination port, and **actual application protocol**.
- Look for ClientHello or protocol signatures given complete packets.
- Consider **Analyze → Decode As** only when the real protocol is **known**, rather than forcing expectations.
- Check for truncation, wrong interface, or tunneling encapsulation.

`tcp.port == 443` is strictly a **transport metadata** filter, not confirmation of TLS or HTTPS.

## 5. TLS 1.2 vs. TLS 1.3: Differences in Handshake Visibility

TLS 1.2 and TLS 1.3 encrypt handshakes at **different boundaries**, changing what PCAPs reveal.

### 5.1. Typical TLS 1.2 Full Handshake

~~~text
TLS 1.2 full handshake (simplified; varies by cipher):
  ClientHello          usually plaintext
  ServerHello          usually plaintext
  Certificate          usually plaintext in full handshake
  Key exchange messages...
  ChangeCipherSpec
  Finished             protected
  Application Data     protected
~~~

Because the server certificate typically appears in plaintext during a TLS 1.2 full handshake, a complete pcap **can** expose the certificate chain. Still:

- Session resumption/handshake variants omit sending a new certificate.
- Certain extensions or fields may be absent or protected elsewhere.
- Seeing a server certificate sent **does not mean** the client trusted the chain.
- A valid server certificate **does not** prove user authentication succeeded.
- With forward-secret ciphersuites (e.g., ECDHE), the **server's private key cannot decrypt** the session traffic.

### 5.2. Typical TLS 1.3 Full Handshake

~~~text
TLS 1.3 full handshake (simplified):
  ClientHello                        usually unencrypted
  ServerHello                        initial unencrypted fields
  [Handshake keys established]
  EncryptedExtensions                encrypted
  Certificate                        encrypted
  CertificateVerify                  encrypted
  Finished                           encrypted
  Application Data                   encrypted
~~~

TLS 1.3 supports session resumption/PSK, 0-RTT, and varied authentication flows; not every session sends a certificate message anyway. In captures **lacking session secrets**, never conclude "the server sent no certificate" merely because Certificate is invisible after ServerHello.

### 5.3. Transparent Comparison

| Item | Common TLS 1.2 Full Handshake | Common TLS 1.3 Full Handshake |
| --- | --- | --- |
| ClientHello | Usually readable | Outer ClientHello usually readable |
| ServerHello | Usually readable | Initial ServerHello fields readable |
| Server certificate | Usually plaintext in full handshake | Encrypted after ServerHello |
| Selected ALPN | Often in ServerHello, readable | Usually in EncryptedExtensions, encrypted |
| Post-handshake/application data | Encrypted | Encrypted |
| Alerts | Visible before keys; protected after | Many alerts encrypted; alert type often hidden |
| Decrypt using server private key only | Only in legacy RSA-key-exchange TLS 1.2 cases | Cannot decrypt modern TLS 1.3 sessions |

**Classic trap:** `legacy_version` or TLS record version `0x0303` in TLS 1.3 stays set for TLS 1.2 backward compatibility. Never conclude the negotiated TLS version from **one** record header alone; inspect version-negotiation extensions supported by the dissector and endpoint logs.

### 5.4. TLS 1.3 "Application Data" Does Not Equal HTTP Data

Past a certain stage in TLS 1.3, records carrying **outer content type `application_data` (23)** can wrap **encrypted handshake messages, encrypted alerts, or actual application data**. Seeing "Application Data" alone does not imply an HTTP request started in that record.

Confirming actual HTTP transmission requires client instrumentation, TLS-endpoint logs, or **authorized decryption**. Packet timing can only frame hypotheses.

## 6. ClientHello, SNI, ALPN, and ECH: Visible Metadata With Caveats

### 6.1. SNI

In a standard TLS ClientHello, the **Server Name Indication (SNI)** extension often displays the target hostname:

~~~text
tls.handshake.type == 1
tls.handshake.extensions_server_name == "api.example.com"
~~~

Exact field names vary by Wireshark version; verify via Packet Details/autocomplete or `tshark -G fields`. Reasons SNI may be absent:

- Client connected via literal IP, different TLS/protocol flow, or omitted SNI.
- Active ECH hid the real hostname inside the protected `ClientHelloInner`.
- Capture started after ClientHello passed, or snaplen/fragmentation cut it.
- ClientHello crossed another interface/tunnel, or wasn't dissected as TLS.
- Traffic uses QUIC or non-standard ports requiring appropriate dissection.

**SNI does not prove the HTTP Host or URL path.** An SNI can point to a shared CDN/LB while the encrypted HTTP authority/path differs. With ECH, outer SNI can be a cover/placeholder name.

### 6.2. ALPN

**Application-Layer Protocol Negotiation (ALPN)** negotiates application protocols like `h2` or `http/1.1`. In an unencrypted ClientHello without ECH, Wireshark reads the **client-offered list**, not the server's final choice. In TLS 1.3, selected ALPN sits inside **EncryptedExtensions**, hidden without secrets or endpoint logs.

Example:

~~~text
ClientHello offered ALPN: h2, http/1.1

Supported: the client offered both protocols.
NOT supported: HTTP/2 was definitely negotiated.
~~~

In TLS 1.2, negotiated ALPN can appear in ServerHello if captured. In TLS 1.3, confirm via endpoint telemetry or authorized decryption—never assume HTTP/2 just from port 443.

### 6.3. ECH (Encrypted Client Hello)

**ECH** protects sensitive extensions inside `ClientHelloInner`, including the real hostname. Network captures still observe **ClientHelloOuter**, server IP, packet sizes/timing, and public outer extensions—yet **do not automatically know the inner hostname**.

~~~text
Without ECH (common case):
  Outer ClientHello exposes SNI api.example.com

With ECH active and accepted:
  ClientHelloOuter may carry a public cover name
  Encrypted ClientHelloInner carries the real hostname/metadata
~~~

**Never check for an ECH extension alone and declare the ECH handshake succeeded.** Account for version, support, retry/fallback, and endpoint telemetry. Outer SNI **need not match** the real app target; conversely, ECH **does not hide destination IP, port, or timing** from network observers.

### 6.4. Certificates in TLS 1.3

Absence of `tls.handshake.certificate` in a normal TLS 1.3 pcap **does not mean the server has no certificate**. It sits inside the **encrypted handshake**; to inspect trust, expiry, SANs, chain, or mTLS client certificates, consult **endpoint logs/diagnostics** or run an authorized active TLS check. Note that a check from another host/CA store does not guarantee the production client trusts the same chain.

## 7. What Wireshark Can Still Diagnose Without Plaintext

Encryption hides **content**, not transport behavior.

### 7.1. Over TCP

| PCAP Fact | What You Can State | What You Cannot Infer |
| --- | --- | --- |
| SYN, SYN-ACK, ACK | TCP handshake completed at the capture point | TLS and HTTP succeeded |
| Missing SYN-ACK in window | No reply seen at this observation point | Firewall definitely blocked it (could be interface/filter/return path) |
| TCP RST | One peer or middlebox sent a reset on the flow | Which specific application component is root cause |
| TCP retransmission (Wireshark analysis) | Retransmission heuristics matched captured packets | Definite wire loss if capture missed packets or saw reordering |
| TCP zero-window | Peer advertised tiny/zero receive window | MTU or firewall failure |
| TCP ACK, bytes over time | Data progression occurred at TCP layer | Server committed transaction or client parsed HTTP body |
| Many encrypted TLS records | Protected traffic carried bytes both ways | Number of HTTP requests, paths, statuses, or payload |
| FIN close | TCP peer signaled protocol close | HTTP/gRPC request succeeded |

Wireshark analyses like `tcp.analysis.retransmission` are **inferences from captured packets**, not wire flags. SPAN drops, clock skew, offloads, or missing directions distort them.

### 7.2. Over UDP/QUIC

- Shows UDP datagrams to/from peer IP:port, counts, lengths, and timing.
- Identifies QUIC long headers, versions, Connection IDs, or Initial when supported.
- Cannot read ciphertext QUIC 1-RTT STREAM/HTTP3 payloads, HTTP statuses, or gRPC semantics by default.
- UDP lacks TCP ACK/sequence/retransmission fields.
- A logical QUIC session can change 5-tuples via NAT rebinding/migration; tracking only one `IP:port` pair can miss the rest of the connection.

### 7.3. Bidirectional Traffic Does Not Prove Business Success

~~~text
Observed:
  TCP established
  TLS ClientHello/ServerHello
  8 KB encrypted data client→server
  2 KB encrypted data server→client
  Normal FIN

Unknown from PCAP alone:
  How many HTTP requests?
  Which URL/method/path?
  Did server return 200, 401, 403, 502, or 504?
  Did POST commit to the database?
  Did gRPC stream finish with OK status?
~~~

This marks the boundary between **protocol evidence and business outcome**. An HTTP 500 travels over clean TCP/TLS; minor TCP retransmissions do not necessarily break requests.

## 8. HTTP/1.1, HTTP/2, and gRPC Inside TLS

### 8.1. HTTP/1.1 Over HTTPS

In plaintext HTTP, Wireshark shows:

~~~text
GET /health HTTP/1.1
Host: api.example.com
...
HTTP/1.1 200 OK
~~~

Inside TLS, **method, path, Host/authority, headers, body, and status** reside in ciphertext. Display filters like:

~~~text
http.request.method == "GET"
http.request.uri contains "/health"
http.response.code >= 500
~~~

work only when HTTP is **decrypted/dissected**. Zero matches in an encrypted HTTPS file **never prove** the client sent no GET or the server returned no 5xx.

### 8.2. HTTP/2 Multiplexing

HTTP/2 carries multiple concurrent streams inside **one TCP connection**:

~~~text
TCP conversation #C1 ─ TLS
    ├── HTTP/2 stream ID 1: GET /health
    ├── HTTP/2 stream ID 3: POST /orders
    └── HTTP/2 stream ID 5: gRPC request
~~~

Without TLS secrets, `tcp.stream == 3` isolates the **whole TCP connection**, hiding individual **HTTP/2 stream IDs** and frames inside. Thus:

~~~text
tcp.stream == 3
tcp.stream == 3 && http2.streamid == 5
~~~

behave very differently: the second matches only if HTTP/2 was dissected. Zero results on `http2.streamid == 5` **do not prove HTTP/2 wasn't used** over undecrypted TLS.

### 8.3. gRPC

gRPC typically rides over TLS-protected HTTP/2, keeping methods, metadata, message frames, trailers, and `grpc-status` encrypted. With only TCP/TLS visible:

- You cannot verify the RPC method merely from `tcp.port == 443`.
- You cannot check `grpc-status = 0` vs. `UNAVAILABLE` inside encrypted trailers.
- You cannot separate one **gRPC bidirectional stream** from several unary RPCs just by counting TLS records.
- You cannot infer client deadlines or backend commits from FIN/RST.

Diagnose gRPC using `RPC method`, `deadline`, `grpc-status`, `trace ID`, `connection reset/GOAWAY`, and backend metrics in client/gateway/service logs. Only with authorized endpoint decryption should you inspect HTTP/2 frames and stream IDs in Wireshark.

### 8.4. Ciphertext Size Cannot Reveal Final HTTP Status

A 200-byte encrypted response could be a small 200 body, a redirect, a JSON error, or a TLS alert/handshake message depending on context. Never invent rules like "200-byte packet = HTTP 403." Size/timing **traffic analysis** produces fallible statistical hypotheses, never a substitute for application logs.

## 9. HTTP/3 and QUIC: No TLS Records Over TCP

QUIC runs over **UDP**, embedding the TLS 1.3 handshake directly inside the transport. HTTP/3 streams sit encrypted inside QUIC. You cannot filter HTTP/3 with `tcp.stream`, nor treat it as "TLS over UDP using TCP-like record framing."

~~~text
HTTP/2 over TLS/TCP:
  IP → TCP → TLS records → HTTP/2 frames

HTTP/3 over QUIC:
  IP → UDP → QUIC Initial/Handshake/1-RTT packets
                  → encrypted HTTP/3 streams
~~~

### 9.1. Different Visibility Across QUIC Packet Levels

| QUIC Packet Type | Visible / Dissectable? | Limits |
| --- | --- | --- |
| Version Negotiation/Retry (if any) | Version/connection header metadata per version | Reveals no application status |
| **Initial** | QUIC Initial protection uses keys derivable from public inputs per version rules; supported Wireshark builds can read Initial/CRYPTO/TLS ClientHello | Does not grant Handshake or 1-RTT secrets |
| **Handshake** | Protocol-exposed header metadata | Payload encrypted with negotiated handshake keys; unreadable without secrets |
| **0-RTT** | Select metadata/lengths | Protected early app data; cannot read payload or confirm server acceptance |
| **1-RTT** | Outer IP/UDP, visible QUIC header/CID, timing/lengths | HTTP/3 frames, stream IDs, statuses, bodies unreadable without authorized decryption |

**Important note:** QUIC **Initial** uses different protection than 1-RTT; analyzers can often decrypt Initial **without private session secrets** because Initial keys derive from the QUIC version and original Destination Connection ID. That aids handshake visibility **without breaking application encryption**. Exact decryption depends on QUIC version, complete packet capture, and Wireshark version.

### 9.2. Avoid Over-Interpreting QUIC Initial

~~~text
Observed QUIC Initial and TLS ClientHello:
  Proves client attempted a QUIC handshake at this capture point.

Cannot yet claim:
  QUIC handshake completed.
  HTTP/3 request was sent and processed.
  Server returned HTTP 200/503.
  ECH was accepted.
~~~

Verifying HTTP/3 outcomes requires endpoint telemetry, authorized qlogs, gateway/CDN logs, QUIC path metrics, and possibly authorized decryption. Seeing Initial at the client with zero reply can stem from blocked UDP, alternate paths, capture drops, or timeouts—do not automatically blame a firewall.

### 9.3. Connection IDs and NAT Rebinding

QUIC Connection IDs preserve logical connections even when network 5-tuples shift under protocol migration rules. CIDs can rotate or vary in length; pcap-only correlation has limits. Never treat **one `udp.stream == N` or one IP:port pair** as proof of the entire QUIC session lifecycle if NAT rebinding/migration occurs.

### 9.4. UDP 443 Does Not Automatically Prove QUIC

~~~text
udp.port == 443
quic
~~~

`udp.port == 443` only identifies UDP port 443—it might be QUIC or another protocol. `quic` matches only when dissected; zero matches **do not rule out QUIC** if encrypted, incomplete, unsupported version, or missing Initial packets. Combine with endpoint logs and matching UDP path checks.

## 10. DNS: Plaintext, DoT, DoH, and DoQ

Not every DNS lookup shows up under the `dns` display filter.

### 10.1. Traditional Plaintext DNS

DNS over UDP/TCP 53 is normally unencrypted between client and resolver, making these filters work at the right vantage point:

~~~text
dns
dns.qry.name == "api.example.com"
dns.flags.rcode == 3
~~~

With complete packets, query name, type, response codes (e.g., NXDOMAIN), and A/AAAA records are readable. Local loopback stubs, caches, split-DNS VPNs, or DoH/DoT alter visibility.

### 10.2. DNS-over-TLS (DoT)

DoT typically uses TLS on TCP 853, though ports vary by design. Network observers see `TCP 853` and TLS metadata; **DNS queries/answers inside TLS are no longer plaintext**. Never guess queried domains from record lengths or merely from a DNS server IP.

### 10.3. DNS-over-HTTPS (DoH)

DoH sends DNS inside HTTPS over TCP/TLS 443 or appropriate transports. Client captures typically show only:

~~~text
Client → resolver.example:443/TCP
TLS records / application data
~~~

`dns.qry.name` **will not populate** under encrypted HTTPS. Local caches and proxies also mean "zero UDP 53" never proves "no DNS resolution."

### 10.4. DNS-over-QUIC (DoQ)

DoQ rides over QUIC (with a standard designated port, though deployments vary). UDP/QUIC metadata is visible while DNS messages remain protected. Dissecting QUIC Initial metadata **does not** expose the inner DNS query/answer.

### 10.5. Safe DNS Inference Table

| Observation | Supported Statement | Unsupported Conclusion |
| --- | --- | --- |
| Plaintext `dns.qry.name` and reply | That DNS message crossed this capture point | It was the app's sole lookup |
| TCP 853/TLS to resolver | Traffic matches a DoT candidate | Which hostname was queried |
| HTTPS 443 to DoH resolver | Connection to resolver endpoint occurred | DNS query contents were read |
| No UDP 53 seen | Plaintext UDP 53 DNS absent in capture set | Client performed zero name resolution |
| QUIC Initial to DNS server | QUIC handshake attempt occurred | DNS answer received and IP used by app |

## 11. SSH, VPN, and IPsec: Limits Across Other Layers

### 11.1. SSH

SSH starts with a version banner and key-exchange metadata dissectable in supported captures. Once session keys establish, authentication messages, commands, terminal output, file transfers, and internal metadata are **protected**.

~~~text
Typically observable:
  TCP 22 or custom port, SYN/ACK/FIN/RST
  SSH version banner, select KEX metadata
  Encrypted packet lengths/timing

Unreadable from post-encryption PCAP:
  Real username/password, executed shell commands,
  File contents, command exit outcome, user privileges
~~~

Many bytes on an SSH connection never prove login succeeded: failures, retries, or KEX still generate traffic. Check authorized SSH daemon/client logs for authentication and session lifecycle.

### 11.2. WireGuard

On the underlay, WireGuard sends UDP encrypted tunnel messages. Captures observe **outer peer IP/UDP ports, datagram lengths, timing, and select message types**, while remaining blind to **inner IPs, ports, and payloads**.

~~~text
Outer capture on physical eth0:
  198.51.100.10:51820 ↔ 203.0.113.10:51820/UDP
  WireGuard encrypted data

Inner capture on endpoint wg0 (when authorized):
  192.0.2.10:53124 ↔ 198.51.100.20:443/TCP
  Still TLS-encrypted inside if app uses HTTPS
~~~

**Decapsulating one VPN layer does not decrypt application TLS.** Capturing `wg0` exposes inner TCP, yet HTTP remains inside TLS ciphertext. Never conflate "VPN visibility" with "HTTPS plaintext."

### 11.3. IPsec ESP and NAT-T

ESP protects IP payloads/inner packets according to transport or tunnel mode. On the underlay:

- Outer IP, ESP SPI/sequence numbers (depending on encapsulation/capture), packet lengths, and timing are visible.
- NAT-T commonly wraps ESP inside UDP 4500 (verify actual port/mode).
- **Tunnel-mode inner IP/port and app payloads** are unreadable.
- IKE control packets transition encryption across exchanges; do not assume all IKE traffic is plaintext or data payload.

Filtering `tcp.port == 443` on an underlay NIC **misses inner HTTPS** wrapped inside ESP/UDP. Behind the IPsec decapsulation gateway or on protected hosts, inner TCP/TLS becomes visible while HTTP stays encrypted by TLS.

### 11.4. Layered VPNs and Reverse Proxies

~~~text
Client HTTPS over VPN
      |
      v
Physical NIC:
  Outer WireGuard/IPsec ciphertext
      |
      v
VPN tunnel interface post-decapsulation:
  Inner IP + TCP + TLS ciphertext
      |
      v
Reverse proxy after TLS termination:
  HTTP metadata may appear in access logs
      |
      v
Proxy→backend (potentially separate mTLS):
  New TCP + TLS ciphertext, separate session keys
~~~

**No single capture point reveals the whole request by default.** Each security boundary starts/stops at its own layer; match vantage points to authorized diagnostic needs.

## 12. Pick the Right Observation Point Before Launching Wireshark

### 12.1. Observation Point Matrix

| Capture Point | Commonly Visible | Do Not Expect |
| --- | --- | --- |
| Client physical NIC without VPN | IP/TCP/UDP, TLS/QUIC ciphertext, handshake metadata | Plaintext HTTP inside HTTPS |
| Client physical NIC with full-tunnel VPN | Outer VPN peer UDP or ESP | Inner destination IP/HTTPS flow in outer headers |
| Client VPN interface | Inner IP/TCP/UDP and TLS/QUIC inside | Plaintext HTTP when app uses TLS |
| Reverse proxy frontend NIC | Client↔proxy TLS sessions | Plaintext backend HTTP just because proxy terminates TLS |
| Proxy application/access log | Authorized method/path/status/latency per config | Raw user secrets (should stay scrubbed) |
| Proxy→backend NIC | Separate TCP/TLS leg or plaintext per architecture | Client TLS session secrets applying to upstream leg |
| Backend host | Upstream connections and app telemetry | Original client IP across SNAT/proxy without metadata |
| Kubernetes pod veth | Inner pod IP/port/TLS | Outer node overlay tunnel |
| Node underlay NIC | VXLAN/Geneve/ESP/WireGuard outer traffic | Inner plaintext hidden by encryption/encapsulation |

In containers, pod `eth0` differs from node `eth0`. On tunnels, `wg0` or `tun0` exposes inner flows while physical NICs show encrypted outer flows. Across load balancers, IPs, ports, and TCP connections change—so **client-leg filters do not match backend-leg traces**.

### 12.2. Why Recording the Exact Endpoint Matters

DNS can return multiple A/AAAA records, CDN edges, or proxy VIPs. Capturing `198.51.100.20:443` only proves traffic hit that IP, not the whole request topology. On site-to-site VPNs, underlay IP:ports belong to VPN peers, not the API server.

Always log:

~~~text
Capture point: client physical / VPN interface / proxy frontend / backend
Interface: ...
IP family: IPv4/IPv6
Observed 5-tuple: src IP:port → dst IP:port, protocol
Possible NAT/proxy/tunnel translation: ...
Start/end time + timezone: ...
Capture filter and snaplen: ...
Payload protection layers: VPN? TLS? QUIC?
~~~

## 13. Wireshark Workflow Without Overstepping Bounds

### Step 1 — Verify File Quality and Completeness

Open the pcap/pcapng in Wireshark and **clear Display Filters** before reading the packet list. Record packet counts, time span, and interface. Check for truncation (`cap_len < len`), collector drops, SPAN oversubscription, offloads, and clock drift.

If recorded with capture filter `tcp port 443`, DNS/ICMP/UDP packets were **dropped at capture time**. Clearing display filters will not recover them. Missing the start of a stream also forbids claiming "no ClientHello occurred."

### Step 2 — Locate the Right Conversation

Use **Statistics → Endpoints**, **Statistics → Conversations**, or Packet Details to select the **exact endpoint pair and ports** during the failure window. For TCP, isolate `tcp.stream == N`; for UDP, use `udp.stream == N` if supported.

~~~text
ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20
tcp.port == 443
tcp.stream == 3
udp.port == 443
~~~

**`tcp.stream` is a per-file index, not an on-wire protocol field.** One TCP connection can multiplex many HTTP/2/gRPC streams; under undecrypted TLS you are strictly viewing **transport behavior**.

### Step 3 — Separate TCP/TLS vs. UDP/QUIC

Choose the matching branch:

~~~text
TCP candidate:
  TCP SYN/SYN-ACK/ACK → TLS handshake → encrypted records

UDP/QUIC candidate:
  UDP flow → QUIC long-header/Initial (when recognized)
           → protected Handshake/1-RTT packets
~~~

Do not look for `tcp.stream` in HTTP/3. Never call every UDP 443 flow QUIC. For unusual ports, verify protocol/Decode As within authorized rules rather than assuming blank data.

### Step 4 — Inspect Available TLS Handshake Metadata

~~~text
tls
tls.handshake.type == 1
tls.handshake.type == 2
tls.handshake.extensions_server_name == "api.example.com"
~~~

Matches can be absent due to capture gaps, ECH, QUIC transport, or encrypted TLS 1.3 handshakes. Do not force a **Certificate** filter on undecrypted TLS 1.3 captures.

### Step 5 — Measure Timing, Sizes, and Transport Events

~~~text
tcp.stream == 3 && tcp.flags.reset == 1
tcp.stream == 3 && tcp.flags.fin == 1
tcp.stream == 3 && tcp.analysis.retransmission
tcp.stream == 3 && tcp.analysis.duplicate_ack
tcp.stream == 3 && tcp.analysis.zero_window
tcp.stream == 3 && tcp.len > 0
~~~

Always read neighboring packets after filtering; Expert flags are **heuristics**. A TCP RST alone does not identify user logout, backend 502, TLS alert, or who emitted the reset. ACKed TCP data does not confirm the application persisted an HTTP request.

### Step 6 — Look Outside the TLS Stream

When suspecting MTU/PMTUD, DNS, VPN, or proxy issues, clear stream filters and inspect:

~~~text
dns
icmp
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
udp.port == 443
~~~

ICMP PTB may land at the **VPN gateway** rather than the client inner interface. DoH/DoT DNS will not match plaintext DNS filters. A TCP-only capture already excluded all of these.

### Step 7 — Explicitly Separate "Observed" from "Unobserved"

Instead of stating "Client sent POST and server never replied" on an encrypted pcap:

> Observed completed TCP handshake with edge IP, TLS ClientHello, and bidirectional encrypted records. Within the failure window, retransmissions occurred and no server TCP response bytes arrived for 4.2 seconds at this capture point. HTTP method, path, and status cannot be determined from ciphertext; request IDs and proxy/backend logs are needed to distinguish upstream timeout from application latency.

This is a **bounded, actionable finding**. It drives the next test without fabricating application data.

## 14. Key Display Filters and How to Interpret Them

| Target | Example Display Filter | Conditions / Limitations |
| --- | --- | --- |
| TCP port 443 | `tcp.port == 443` | Does not prove TLS/HTTPS |
| UDP 443 | `udp.port == 443` | Does not prove QUIC |
| Recognized TLS | `tls` | Requires complete packets and dissection |
| TLS ClientHello | `tls.handshake.type == 1` | ClientHello need not run on TCP port 443 |
| TLS ServerHello | `tls.handshake.type == 2` | Does not prove full handshake success |
| Decoded SNI | `tls.handshake.extensions_server_name == "api.example.com"` | Hidden/masked under ECH |
| TLS outer Application Data | `tls.record.content_type == 23` | In TLS 1.3 may wrap encrypted handshake/alerts |
| Decoded TLS alerts | `tls.alert_message` | Encrypted alerts may remain hidden |
| TCP RST | `tcp.flags.reset == 1` | Does not identify root cause |
| TCP retransmission candidate | `tcp.analysis.retransmission` | Sensitive to capture quality |
| Zero-window | `tcp.analysis.zero_window` | Receiver backpressure, not automatically MTU |
| Recognized QUIC | `quic` | Dissector/version support and complete packets |
| ICMPv4 PMTU | `icmp.type == 3 && icmp.code == 4` | Must capture ICMP at the right hop |
| ICMPv6 PMTU | `icmpv6.type == 2` | Not all ICMP is captured |
| Decoded HTTP 5xx | `http.response.code >= 500` | Encrypted HTTPS hides statuses |
| Decoded HTTP/2 stream | `http2.streamid == 5` | Absent while TLS stays encrypted |
| Single TCP connection | `tcp.stream == 3` | Per-file local index only |
| Client plaintext DNS | `dns.qry.name == "api.example.com"` | Misses DoH/DoT/DoQ |

Field names shift across Wireshark versions. If a filter warns of an unknown field, check **Packet Details/autocomplete** or `tshark -G fields` for your version rather than assuming the protocol was absent.

### 14.1. Do Not Confuse `tls.record.content_type` With Inner Content Type

In TLS 1.3, post-key messages ride inside outer Application Data (23) records regardless of whether the **inner plaintext type** is handshake, alert, or application data. Without decryption, Wireshark sees only the outer wrapper:

~~~text
tls.record.content_type == 23

Safe inference: An outer TLS record of content type 23 was seen.
Invalid inference: An HTTP POST body was sent.
~~~

### 14.2. Follow TCP Stream Does Not Automatically Decrypt TLS

Follow TCP Stream reassembles ordered bytes per direction. On HTTPS, that byte view remains **TLS ciphertext**, hiding HTTP methods and statuses. When authorized decryption is configured, Wireshark dissects the recovered upper layers; otherwise, consult logs at the TLS terminator.

## 15. Safe Read-Only `tshark` and `tcpdump` Commands

### 15.1. Bounded TCP/UDP Metadata Capture

~~~bash
# Linux example on eth0 for an authorized endpoint only.
# -nn: skip name/port resolution; -c: packet cap;
# -s 160: max bytes retained per packet.
sudo tcpdump -ni eth0 -nn -tttt -s 160 -c 120 \
  'host 192.0.2.10 and (tcp port 443 or udp port 443)'
~~~

**Note:** A snaplen of 160 can cut off TLS ClientHello, QUIC Initial, or inner headers across deep tunnels. It reduces payload exposure when only IP/TCP/UDP metadata is needed, yet is unsuitable when deep handshake fields matter. Pick snaplen to balance technical need **and privacy**. Oversized packets from TSO/GSO/GRO do not mean jumbo frames on the wire.

### 15.2. TShark: Reading TCP Flags and Timestamps from a PCAP

~~~bash
# Read an authorized existing file without capturing live traffic.
tshark -r /secure/approved/incident.pcapng \
  -Y 'tcp.stream == 3' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.flags -e tcp.len

# Retransmission candidates (heuristic only)
tshark -r /secure/approved/incident.pcapng \
  -Y 'tcp.stream == 3 && tcp.analysis.retransmission' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e ip.dst -e tcp.seq
~~~

`frame.time_relative` normally anchors at the start of the **capture**, not the start of a stream; display filters also hide intervening frames. For IPv6 traffic, `ip.src`/`ip.dst` remain blank—use `ipv6.src`/`ipv6.dst`.

### 15.3. TShark: Inspecting Dissected TLS Metadata

~~~bash
tshark -r /secure/approved/incident.pcapng \
  -Y 'tls.handshake.type == 1' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e ip.dst \
  -e tls.handshake.extensions_server_name

tshark -r /secure/approved/incident.pcapng \
  -Y 'tls.record.content_type == 23' \
  -T fields -e frame.number -e frame.len \
  -e ip.src -e ip.dst
~~~

SNI may appear empty under ECH, SNI-less ClientHello, truncation, IPv6/QUIC paths, or version differences. In TLS 1.3, record type 23 **does not equal plaintext application data**. Never paste secrets or TLS key logs into shell commands or reports.

### 15.4. TShark: Checking UDP/QUIC and ICMP

~~~bash
# UDP 443 is a QUIC candidate; does not prove all packets are QUIC
tshark -r /secure/approved/incident.pcapng \
  -Y 'udp.port == 443' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e udp.srcport -e ip.dst -e udp.dstport \
  -e frame.len

# Recognized QUIC when supported by the dissector
tshark -r /secure/approved/incident.pcapng \
  -Y 'quic' \
  -T fields -e frame.number -e frame.time_relative \
  -e udp.srcport -e udp.dstport -e frame.len

# Captured ICMP PTB / Fragmentation Needed
tshark -r /secure/approved/incident.pcapng \
  -Y '(icmp.type == 3 && icmp.code == 4) || icmpv6.type == 2' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e ip.dst -e ipv6.src -e ipv6.dst
~~~

If any command returns **0 rows**, check capture filters, interface, time window, decoder rules, IPv4/v6, encapsulation, and version before concluding the packets never occurred.

### 15.5. Checking Field Names

~~~bash
# Read-only: list fields supported by your Wireshark/TShark build.
# Output is extensive; filter locally if permitted.
tshark -G fields
~~~

Field names and dissection of QUIC Initial, HTTP/2, and TLS extensions shift across releases. Always record **Wireshark/TShark version**, especially when collaborating across analysts.

## 16. Should You Decrypt TLS Just to Read HTTP?

**Decrypt only in authorized environments/sessions** when technical root cause strictly requires plaintext inspection. Most network incidents **never need decryption**: TCP/TLS metadata, access logs, metrics, and distributed tracing already pinpoint the failing hop. Decryption risks exposing PII, tokens, cookies, business payloads, and sensitive secrets.

### 16.1. Minimum Prerequisites Before Considering Decryption

1. **Explicit authorization** covering the endpoint, session, and target data.
2. Clear technical scope: which HTTP request/status matters, for how long, in which environment?
3. Minimal data footprint: prefer **labs, synthetic traffic, and masked fixtures**, never arbitrary production user traffic.
4. Secure lifecycle handling for **session secrets**: generation, restricted storage, RBAC, short TTL, deletion, and audit trails.
5. Prior evaluation of less sensitive alternatives: access logs, tracing, endpoint debug telemetry, and request IDs.
6. Zero security degradation: never disable TLS validation, downgrade crypto, or export unauthorized private keys.

### 16.2. What Is a TLS Session Key Log?

Certain clients/runtimes in **authorized labs** can export **per-session TLS traffic secrets** in a key-log format that Wireshark consumes to decrypt matching sessions when complete handshakes and packets are captured.

~~~text
Lab client creates TLS session
      |
      +-- pcap/pcapng captured within lab scope
      |
      +-- TLS session secrets exported by client
          into restricted storage (if runtime supports it)
      |
      v
Wireshark TLS preferences:
  (Pre)-Master-Secret log filename
      |
      v
Wireshark decodes inner TLS/HTTP bytes
  for matching sessions with complete packets and secrets.
~~~

This is a **conceptual flow**, not a suggestion to enable key logging in production. Some runtimes honor `SSLKEYLOGFILE`, while **many libraries/applications ignore or restrict it**. Never enable it on multi-user systems or paste key-log files into chats/tickets—session secrets expose the full protected contents of matching pcap sessions.

### 16.3. Why Server Private Keys Alone Rarely Suffice

Modern TLS uses (EC)DHE with **forward secrecy**. Traffic secrets derive from ephemeral key agreement; **a server's certificate private key cannot recompute session keys**. TLS 1.3 omits legacy "RSA key exchange" decryption altogether—a feature limited to outdated, restricted TLS 1.2 setups.

Even with an authorized key log, Wireshark fails to fully decode if handshakes are missing, snaplen cut frames, key updates lack matching secrets, protocols are unsupported, or an **outer layer** (like VPN) still hides the traffic.

### 16.4. Decryption Does Not Guarantee Business Answers

Even after decoding an HTTP POST and `200` response, you still cannot observe backend database commits from the wire. **HTTP 200** confirms an application-layer reply was sent; side effects, idempotency, and durability require business logs and DB telemetry. Even in decrypted gRPC bidirectional streams, DATA/trailers alone cannot prove downstream consumers finished processing events.

### 16.5. QUIC Decryption

QUIC Initial can be partially dissected **without session secrets** via public Initial-key derivation; Handshake and 1-RTT traffic require negotiated keys and compatible tool support. In authorized labs, endpoint key logs enable deeper QUIC/HTTP3 dissection. Never confuse publicly derived Initial keys with **session traffic secrets protecting HTTP/3**.

## 17. Combining Wireshark with Logs and Telemetry to Isolate Faults

### 17.1. Evidence Matrix by Diagnostic Question

| Question | Where Wireshark Helps | Stronger Content Source |
| --- | --- | --- |
| Did client send TCP SYN? | TCP flags in client/edge capture | Client OS socket logs if needed |
| Did SYN-ACK reach client? | Bidirectional capture + TCP seq | Server/firewall capture if return loss suspected |
| Was TLS ClientHello sent? | TLS dissector / packet timing | Client TLS logs |
| Did client trust the certificate? | Cannot prove from encrypted TLS 1.3 | Client trust/certificate validation logs |
| What HTTP path/method ran? | Only if plaintext or authorized decryption | Access logs at TLS terminator |
| Did proxy or backend generate 502? | Not directly visible in client ciphertext | Proxy upstream status/attempt logs |
| What gRPC method/status returned? | When HTTP/2 is cleanly decrypted | Client/server gRPC tracing |
| Did QUIC/HTTP3 handshake succeed? | Initial and UDP stats, header metadata | QUIC qlog, endpoint logs, HTTP/3 metrics |
| Is there an MTU/PMTUD issue? | Packet sizes, TCP retransmits, captured ICMP PTB | Tunnel gateway route/MTU counters/logs |
| Did VPN carry inner payload? | Outer sizes/timing; authorized inner capture | VPN endpoint counters/inner interface |

### 17.2. Correlating Across Hops via Request ID

~~~text
Client request (trace_id=a1)
   |
   | client pcap: TCP/TLS ciphertext, timing
   v
Edge proxy log:
  trace_id=a1, method=GET, path=/orders,
  status=504, upstream=backend-2, upstream_time=10.0s
   |
   | separate edge→backend TCP/TLS leg
   v
Backend log:
  trace_id=a1, DB timeout at 10.0s
~~~

Viewing only the client pcap leaves `504` and the DB timeout invisible. Joining logs via `trace_id` separates network TCP retransmissions from slow backend queries, retries, and timeouts. **This is a hypothetical example**, not live data.

### 17.3. Time Alignment and Separating Correlation from Causation

A retransmission burst coinciding with HTTP 504 does not prove retransmissions caused the timeout: backend overload, proxy retries, capture drops, or a shared upstream incident could explain both. Record:

- Absolute timestamps and timezone for each source.
- Estimated clock offset/skew (check NTP/time sync health).
- Exact 5-tuple per hop and NAT/proxy mappings.
- Request/trace ID, upstream attempt index, and backend instance identity.
- p95/p99 latency, connect time, TLS handshake time, and upstream response time.
- **Counter-evidence**: did sibling requests on the same connection succeed, or did calls to other backends also fail?

**Never collapse** multiple upstream proxy retries into one conversation just because the client got a single final HTTP response—one client request can open multiple backend TCP connections during retries.

## 18. Decision Workflow: Where to Investigate Next

~~~text
Client reports API/TLS/HTTP/gRPC/QUIC error
                       |
                       v
       Are packets present at the right point?
          | No → check capture point/filter,
          |      NAT/tunnel/routing/drops
          | Yes
          v
       Isolated the right TCP/UDP conversation?
          | No → check endpoint IP/port/time,
          |      Statistics → Conversations
          | Yes
          v
       Is transport setup anomalous?
          | Yes → SYN/SYN-ACK/RST, ACK,
          |       retransmits, routes, firewall
          | No / Unclear
          v
       Is handshake metadata readable?
          | Yes → ClientHello, offered ALPN,
          |       outer SNI / ECH caveats
          | No → TLS/QUIC decoder,
          |      snaplen, capture window
          v
       Is application content encrypted?
          | Yes → don't guess URL/status from ciphertext
          |     → app/proxy/endpoint telemetry
          | No, or authorized lab decryption
          |     → inspect HTTP/h2/gRPC fields
          v
       Cross-checked independent sources + clocks?
          | Not yet → logs, trace IDs, second capture
          | Yes
          v
       Bounded conclusion + falsifying test
~~~

### Eight Operational Steps

1. **Confirm symptom:** Which client, app/URL, transport, timestamp/timezone, exact error, user/site scope, failure magnitude/rate.
2. **Map the path:** Client → DNS/proxy/VPN/LB → TLS terminator → backend. Mark where TLS/QUIC/VPN/SSH/IPsec encryption begins and ends.
3. **Verify capture scope:** Interface, real IPs/ports, pre/post NAT, inner/outer tunnel, capture filter, snaplen, drops/offloads/clock.
4. **Pick conversation:** `Statistics → Conversations`, bidirectional 5-tuple, `tcp.stream/udp.stream`; never equate connection with one RPC.
5. **Read reliable metadata:** SYN/ACK/RST, direction, TCP loss candidates, lengths/timing, TLS ClientHello, QUIC Initial/UDP, ICMP PMTU.
6. **Document limits:** TLS 1.3 certificate encrypted? ECH? Selected ALPN hidden? HTTP/2/gRPC/HTTP/3 opaque? List exact unobservable fields and why.
7. **Gather alternative proof:** Client TLS logs, proxy access/error logs, trace IDs, backend metrics, QUIC qlog, or authorized lab decryption when strictly necessary.
8. **Conclude and hand off:** State one supported hypothesis, one competing hypothesis, a safe discriminating test, and never downgrade TLS, collect unauthorized secrets, or apply speculative network-wide edits.

## 19. Twelve Worked Diagnostic Scenarios

### Scenario A — Missing Certificate in TLS 1.3

**Hypothetical context:** Wireshark sees TLS ClientHello and ServerHello with no `tls.handshake.certificate` field. Client still accesses HTTPS smoothly.

**Evidence:** TLS 1.3 full handshake encrypts post-ServerHello handshake messages; pcap lacks session secrets. Client TLS logs show certificate verification passed.

**Assessment:** **Absence of Certificate in the pcap does not prove the server omitted it.** That is a standard TLS 1.3 inspection limit. For real trust errors, rely on logs and authorized endpoint probes rather than disabling TLS or requesting the server private key.

### Scenario B — No HTTP 504 in PCAP Yet User Saw 504

**Context:** Client pcap shows numerous TLS Application Data records, while `http.response.code == 504` matches zero frames.

**Evidence:** Traffic uses encrypted HTTPS/TLS; reverse proxy access logs for the matching request ID log status 504 due to upstream timeout.

**Assessment:** Zero HTTP matches are **expected when TLS stays undecrypted**, not proof the user misreported. Use proxy upstream timing/statuses and backend logs to separate network transport from app timeouts.

### Scenario C — SNI Shows a Different Name Than URL Due to ECH

**Context:** Client accesses an app hostname; pcap shows an outer ClientHello carrying a cover SNI rather than the true hostname.

**Evidence:** Endpoint logs confirm ECH was negotiated and accepted; pcap sees only `ClientHelloOuter`, server IP, and timing.

**Assessment:** Outer SNI **is not necessarily the real application hostname** under active ECH. Never claim the user visited another app solely from outer SNI; verify metadata from authorized endpoints/terminators.

### Scenario D — ClientHello ALPN Includes `h2`, Yet Connection Uses HTTP/1.1

**Context:** Wireshark displays offered ALPN `h2,http/1.1`. Engineer concludes the connection definitely used HTTP/2.

**Evidence:** In TLS 1.3, negotiated ALPN travels inside EncryptedExtensions; endpoint logs show the server selected `http/1.1`.

**Assessment:** Offered protocols **do not equal the selected protocol**. Confirm actual HTTP/2 usage from endpoint telemetry or authorized decryption, never ClientHello alone.

### Scenario E — HTTP/3 Initial Readable, 1-RTT Unreadable

**Context:** Wireshark dissects QUIC Initial and TLS ClientHello, yet `http3` filters show zero HTTP statuses or bodies.

**Evidence:** Analyzers decrypt Initial protection via public derivation rules, whereas 1-RTT frames are encrypted with session traffic secrets.

**Assessment:** **Dissecting Initial does not decrypt HTTP/3.** Use qlogs, endpoint HTTP/3 metrics, or authorized lab key logs when plaintext HTTP/3 inspection is truly needed.

### Scenario F — DoH Hides DNS Query Names from PCAP

**Context:** Client capture shows zero `dns.qry.name` frames even though the client resolves names and reaches the HTTPS API.

**Evidence:** Client DNS configuration uses DoH over HTTPS to its resolver. Zero plaintext UDP 53 packets appear in the capture window.

**Assessment:** Missing DNS queries **do not prove zero name resolution**. Inspect client resolver/DoH telemetry and authorized DNS caches instead of forcing DNS filters or disabling encrypted DNS blindly.

### Scenario G — WireGuard Outer Capture Shows No Backend IP

**Context:** On the physical NIC, Wireshark sees only UDP between VPN peers; `ip.addr == 203.0.113.20` yields zero matches despite app access over VPN.

**Evidence:** Inner packets are encrypted by WireGuard; authorized capture on `wg0` exposes inner IP/TCP 443, though TLS still hides HTTP.

**Assessment:** Keep two boundaries separate: **outer VPN ciphertext** and **inner HTTPS ciphertext**. Missing backend IPs on the underlay is normal; pick the right interface for inner routing visibility without touching HTTPS payloads.

### Scenario H — TLS 1.3 Outer Application Data Does Not Prove POST Was Sent

**Context:** Right after ServerHello, TLS records of content type 23 appear. An engineer claims that proves the POST request went to the backend.

**Evidence:** TLS 1.3 wraps encrypted handshake messages inside outer Application Data records. App instrumentation recorded no POST during that timestamp.

**Assessment:** **Outer type 23 cannot distinguish handshakes, alerts, and application data.** Check state/timing and client/proxy logs rather than claiming an HTTP method from a TLS record label.

### Scenario I — SSH Authentication Failed Despite Heavy Encrypted Byte Flow

**Context:** Capture records TCP 22, SSH banner, key exchange, and bidirectional encrypted bytes. Operations assumes "SSH login succeeded."

**Evidence:** SSH daemon logs report authentication rejected; pcap cannot read post-KEX payloads.

**Assessment:** Encrypted SSH traffic never proves authentication success. Consult authorized auth logs; never collect passwords or bypass encryption to read user input.

### Scenario J — 502 Caused by Proxy Upstream mTLS, Not Client TLS

**Context:** Client↔proxy TLS succeeds, yet client gets 502. With only a client pcap, an analyst blames a bad client certificate.

**Evidence:** Proxy logs show an upstream mTLS handshake failure toward the backend due to backend trust policy—a **second TLS session** separate from client↔proxy.

**Assessment:** Always distinguish the **client→proxy TLS leg** from the **proxy→backend TLS leg**. Client pcaps cannot see upstream certificate checks. Inspect authorized proxy upstream logs and backend mTLS logs; never disable mTLS to test.

### Scenario K — TCP Retransmissions Yet HTTP Succeeded

**Context:** PCAP flags several `tcp.analysis.retransmission` frames, while the app receives HTTP 200 within SLO latency.

**Evidence:** Client/proxy request logs confirm success; the SPAN capture experienced light packet drops. Retransmissions reflect Wireshark heuristics.

**Assessment:** While transport may not be spotless, **retransmission ≠ HTTP failure**, and capture quality may skew flags. Evaluate ratios, RTT, counters, and user impact before tweaking TCP timeouts.

### Scenario L — Handshake Stalled With No Visible Alert

**Context:** ClientHello/ServerHello complete, followed by brief ciphertext then FIN or timeout. Engineer concludes "server sent no TLS alert because no Alert message appeared."

**Evidence:** TLS 1.3 encrypts alerts; the pcap lacks session secrets and may miss packets. Client logs report certificate validation failure or handshake alert after encrypted handshake flight.

**Assessment:** Absence of plaintext alerts **does not prove no alert occurred**. Collect client/server TLS diagnostics and align timestamps; packets only confirm where exchange stopped and how it closed.

## 20. Reasoning Errors to Avoid

1. **Reading `TLS Application Data` as an HTTP body.** TLS 1.3 reuses outer type 23 for encrypted handshakes and alerts.
2. **No HTTP 500 in HTTPS pcap means the API returned no 500.** HTTP statuses live inside ciphertext.
3. **No TLS 1.3 Certificate means the server sent none.** Certificates are normally encrypted.
4. **Offered ALPN in ClientHello equals the negotiated protocol.** Always verify the selected protocol.
5. **Outer SNI always equals the real app hostname.** ECH may protect `ClientHelloInner`.
6. **One TLS record equals one HTTP request.** Record boundaries do not align 1:1 with HTTP messages.
7. **TCP ACK proves application commit.** ACKs only measure TCP byte receipt.
8. **Dissecting QUIC Initial means HTTP/3 1-RTT is decrypted.** Protection keys differ completely.
9. **UDP 443 guarantees QUIC.** Require dissector and endpoint confirmation.
10. **Using `tcp.stream` to find HTTP/3.** HTTP/3 runs on QUIC/UDP.
11. **Using `http2.streamid` in undecrypted TLS to claim no HTTP/2 exists.** The field stays empty simply because payload is unreadable.
12. **No UDP 53 DNS means zero DNS lookups.** Check DoH/DoT/DoQ, caches, and stub resolvers.
13. **Searching for backend IPs inside outer WireGuard/ESP captures.** Inner headers sit encrypted inside the tunnel.
14. **Inferring proxy/backend traffic from one single capture point.** TLS termination creates a separate connection leg.
15. **Ignoring capture filters and snaplen.** Key packets or bytes may have been stripped before Wireshark saw them.
16. **Ignoring TSO/GSO/GRO, capture drops, and clock drift.** Timing, sizing, and analysis flags skew easily.
17. **Blaming the application server for every TCP RST.** Trace which hop generated it.
18. **Asking for the server private key to decrypt TLS 1.3.** Useless against forward secrecy and risky to security.
19. **Turning on TLS session key logging for live user traffic without authorization.** Session secrets are highly sensitive.
20. **Disabling TLS, ECH, VPN, mTLS, or verification just to read a pcap.** Raises risk and alters the failing behavior.
21. **Using ciphertext packet size as proof of URL/status.** Metadata hints are not plaintext evidence.
22. **Skipping TLS-terminator logs.** Upstream 502/504 errors hide there even when client TCP looks clean.

## 21. Investigation Handoff Template

~~~text
Incident / impact / severity: ...
Time window + timezone + estimated clock offset: ...
Client app, URL, expected protocol vs. observed protocol: ...
Capture point, interface, namespace, inner/outer tunnel: ...
PCAP file ID/hash if required by process: ...
Capture filter/snaplen/window/packet drops: ...
5-tuple, TCP stream or UDP/QUIC conversation: ...
NAT, LB/proxy, TLS termination, and correlated legs: ...
Observed TLS version & handshake fields: ...
Outer SNI / offered ALPN / ECH caveats: ...
Are TLS certificate/selected ALPN/HTTP status readable?: ...
If no: encrypted, missing packets, undecoded, or wrong vantage point?: ...
TCP SYN/ACK/RST/FIN, retransmits, window, RTT candidates: ...
UDP/QUIC Initial/1-RTT and packet lengths: ...
ICMP/PTB/DNS/external-connection evidence: ...
Server/client/proxy logs, request/trace IDs, upstream attempts: ...
Positive evidence supporting conclusion: ...
What CANNOT be concluded from the PCAP: ...
Competing hypotheses and discriminating test: ...
Authorized decryption used? Session secret handling? (if applicable): ...
Owner, lowest-risk next step, rollback, retention/data hygiene: ...
~~~

Never paste certificate private keys, TLS key logs, WireGuard keys, IPsec secrets, authorization headers, session cookies, or raw user payloads into tickets/chats. Even Wireshark screenshots can leak sensitive endpoints, IPs, and hostnames. **Display filters only hide packets in the UI—they do not strip data from the underlying pcap file.**

## 22. Self-Check Questions

**Question 1.** Wireshark sees TCP SYN/SYN-ACK and bidirectional TLS records. Can you conclude the HTTP request succeeded?

**Answer:** No. That only confirms TCP/TLS exchange at the capture point; HTTP methods, statuses, and commits sit inside encrypted application data.

**Question 2.** Why does `http.response.code == 504` return zero matches in an undecrypted HTTPS pcap?

**Answer:** HTTP response codes reside inside TLS ciphertext, unreadable to Wireshark. Use TLS-terminator logs or authorized decryption.

**Question 3.** A TLS 1.3 full handshake shows no Certificate after ServerHello. Is the server broken?

**Answer:** Not necessarily. Certificates and post-ServerHello handshake flights are encrypted; pcaps lacking session secrets do not expose plaintext.

**Question 4.** Can a standard TLS 1.2 full handshake show the server certificate?

**Answer:** Often yes, because pre-encryption handshake messages are usually plaintext—subject to resumption variants, cipher choice, and complete captures.

**Question 5.** Does `tls.record.content_type == 23` in TLS 1.3 prove that record is an HTTP POST?

**Answer:** No. Outer Application Data records carry encrypted handshakes, alerts, or application data; inner content types remain hidden without decryption.

**Question 6.** ClientHello offered ALPN `h2,http/1.1`—does that prove the server picked `h2`?

**Answer:** No. Offered list differs from negotiated ALPN; TLS 1.3 places the chosen protocol inside protected EncryptedExtensions.

**Question 7.** If ECH is active, can you treat outer SNI as the true application hostname?

**Answer:** Not by default. The true hostname sits inside protected `ClientHelloInner`; outer SNI may simply be a public cover name.

**Question 8.** Does ECH hide destination IP and packet timing at the IP layer?

**Answer:** No. ECH protects `ClientHelloInner` details, not network-layer metadata.

**Question 9.** `tls.handshake.type == 1` finds zero matches. Does that mean the client never sent ClientHello?

**Answer:** Insufficient. Capture could be late-start, misfiltered, truncated, inside a tunnel, QUIC-encapsulated, or unrecognized as TLS.

**Question 10.** Why can QUIC Initial often be partially dissected without private session secrets?

**Answer:** Initial protection keys in supported QUIC versions derive from public inputs per protocol spec. This does not decrypt 1-RTT application data.

**Question 11.** Can HTTP/3 over QUIC be isolated with `tcp.stream == N`?

**Answer:** No. HTTP/3 uses QUIC/UDP. Analyze UDP/QUIC conversations, Connection IDs, and endpoint telemetry.

**Question 12.** Is `udp.port == 443` guaranteed to be QUIC?

**Answer:** No. It only matches UDP on port 443; dissector confirmation and protocol evidence are still required.

**Question 13.** Can one TCP stream carry multiple gRPC RPCs?

**Answer:** Yes. HTTP/2 multiplexes concurrent streams on one TCP connection, though without secrets/HTTP2 dissection you cannot see individual streams, methods, or statuses.

**Question 14.** Zero `dns.qry.name` packets in a client capture proves the client did zero DNS lookups?

**Answer:** No. Caches, local resolvers, DoH/DoT/DoQ, narrow capture filters, or pre-capture timing can explain it.

**Question 15.** WireGuard underlay captures omit inner backend IPs; can you conclude the VPN dropped traffic?

**Answer:** No. Inner IPs are encrypted inside tunnel packets; inspect authorized inner endpoint interfaces and VPN counters/logs.

**Question 16.** An authorized capture on `wg0` shows inner TCP 443; can it read the HTTP body?

**Answer:** Not automatically. WireGuard encapsulation is stripped, yet HTTPS traffic remains encrypted by TLS.

**Question 17.** Is a server private key sufficient to decrypt TLS 1.3 with ECDHE?

**Answer:** No. TLS 1.3 enforces forward-secret key exchange; the certificate's private key cannot derive session traffic secrets.

**Question 18.** Is a TLS session key log file sensitive?

**Answer:** Extremely sensitive: anyone holding it can decrypt captured sessions. Generate/use only within authorized boundaries and protect like secrets.

**Question 19.** Wireshark flags retransmissions; does that guarantee a firewall dropped packets?

**Answer:** No. Wireshark retransmissions are heuristics affected by loss, reordering, capture drops, and placement. Corroborate with peer captures, logs, and counters.

**Question 20.** Does a TCP FIN or ACK confirm the application committed to a database?

**Answer:** No. Those are transport signals; business outcomes require application/database telemetry.

**Question 21.** TLS 1.3 shows no plaintext TLS alert after handshake. Does that prove no alert occurred?

**Answer:** No. Alerts can be encrypted, or packets dropped by capture; check TLS endpoint logs alongside close/timeout events.

**Question 22.** When is decryption justified during troubleshooting?

**Answer:** Only when plaintext fields are strictly required to separate competing hypotheses, backed by authorization, minimal data scope, secret protection, and lab/approved fixtures. Prefer logs/metrics/tracing first.

**Question 23.** Does Wireshark's Follow TCP Stream turn ciphertext into plaintext?

**Answer:** No. It reassembles raw bytes of the TCP stream; encrypted TLS remains unreadable without authorized decryption.

**Question 24.** Why must you identify the TLS termination point when investigating HTTP 502?

**Answer:** Client↔proxy and proxy↔backend can be two distinct TLS sessions, TCP streams, and policy domains. Upstream failures and HTTP statuses are verified in proxy or backend logs.

## 23. Comprehensive Practice Exercise: Investigating HTTPS/QUIC Without Unauthorized Decryption

Use an **authorized lab or sanitized pcap/pcapng**. Prepare the following dataset components (or build a simulated packet timeline if no live capture is available):

- A client HTTPS call over TCP 443 using TLS 1.3: ClientHello, ServerHello, encrypted records, a brief retransmission, and a proxy access log showing `504`.
- A QUIC/HTTP/3 test over UDP 443 containing QUIC Initial and 1-RTT packets: only Initial handshake metadata dissects.
- One plaintext DNS lookup and one DoH lookup where the query name stays hidden in the pcap.
- A WireGuard tunnel with **outer peer UDP** capture and authorized endpoint **inner TCP/TLS** capture.
- A correlated proxy/backend log extract sharing a trace ID with upstream connect/response timings.

### Task A — Record Exact Observation Tiers

Build a table for each packet group: **IP/port/timing visible? ClientHello/SNI/offered ALPN visible? TLS 1.3 Certificate readable? HTTP path/status readable?** Mark yes/no evidence and explain why **unseen** differs from **non-existent**.

### Task B — Apply Layer-Appropriate Filters

Filter `tcp.port == 443`, `tls.handshake.type == 1`, `tcp.analysis.retransmission`, `udp.port == 443`, `quic`, and ICMP PTB across the matching capture subsets. Never apply HTTP display filters onto ciphertext and claim 0 rows means HTTP was idle.

### Task C — Explain QUIC Initial and ECH Limits

Explain why dissecting Initial **does not decrypt HTTP/3**, why offered ALPN does not equal selected ALPN, and why outer SNI need not match the real application hostname under ECH.

### Task D — Correlate Packets With Logs

Given a TCP stream showing a 5-second pause in response bytes, use `trace_id` and proxy/backend logs to separate **network loss** from **upstream application delay**. State exactly which hypothesis the pcap supports and what remains outside its scope.

### Task E — Security-Aware Reporting

Never collect live production TLS secrets or disable TLS/DoH/VPN/mTLS. When modeling a hypothetical lab key log, document only its purpose and secret hygiene without submitting key logs or sensitive plaintext. Propose follow-up tests that **preserve security posture**, naming the accountable owner for each step.

**Completion criteria:** Submit a table documenting **capture point, protection boundaries, display filters, observable metadata, unreadable content, matching log evidence, competing hypotheses, and safe follow-up tests**. Conclusions must cleanly distinguish **packet capture**, **handshake recognition**, **application decryption**, and **business outcome verification**—four tiers that must never be conflated.
