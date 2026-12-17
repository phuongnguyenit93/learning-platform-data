# TLS over TCP, DTLS over UDP, and QUIC Security

TCP and UDP only provide transport services; by themselves they do not encrypt payloads, authenticate peer identity, or ensure data is not modified in transit. When an application sends credentials, personal data, or control commands over a network, a security layer matching the transport model is required.

**TLS (Transport Layer Security)** commonly protects protocols running over TCP such as HTTPS. **DTLS (Datagram TLS)** brings TLS-like security mechanisms to datagram environments like UDP, where packets can be lost, arrive out of order, or be duplicated. **QUIC** is a transport protocol running over UDP that integrates the TLS 1.3 handshake for key establishment and authentication, while managing packet encryption, streams, packet loss, and congestion control itself.

All three options can provide cryptographic security, yet they differ in how handshakes operate, how packet loss is handled, data boundaries, and connection state. Choosing the right protocol protects data while fitting latency, reliability, and application model requirements.

## Objectives

After this lesson, you can:

- Explain how TLS protects TCP streams and how DTLS protects UDP datagrams.
- Distinguish TLS records, DTLS records, and QUIC packets/streams.
- Describe the roles of certificates, hostname verification, key exchange, and session keys.
- Explain why DTLS must handle datagram loss, duplication, and reordering.
- Understand that QUIC uses TLS 1.3 for handshakes without framing application data in TLS records.
- Identify risks of 0-RTT, replay, weak cryptographic configurations, and skipped certificate verification.
- Choose TLS, DTLS, or QUIC based on application characteristics.
- Inspect handshakes and security incidents using OpenSSL, tcpdump, and Wireshark.

## 1. TCP and UDP Do Not Provide Security by Themselves

TCP provides a reliable, ordered byte stream between two endpoints. UDP sends independent datagrams and does not guarantee delivery, ordering, or deduplication. Neither encrypts payloads by default.

If application data is sent directly over TCP or UDP, an observer on the network path can read the content without an encryption layer. An on-path attacker may also try to modify, inject, or spoof data depending on position and system authentication mechanisms.

A transport security layer typically requires three properties:

- **Confidentiality:** Parties without the key cannot read encrypted contents.
- **Integrity:** Tampering or forgery after protection is detected.
- **Authentication:** Verifying the peer holds the expected identity, usually based on certificates and a trust store; some systems also authenticate the client.

These properties are not uniform across all configurations. For example, encrypting without properly verifying certificates can establish an encrypted connection to the wrong server controlled by an attacker. Therefore, applications must authenticate peer identity rather than merely enabling encryption.

## 2. TLS Protects TCP Streams

TLS is typically placed between the application protocol and TCP:

~~~text
Application (HTTP, custom protocol)
              |
              v
        TLS record layer
              |
              v
          TCP stream
              |
              v
             IP
~~~

The application writes data to the TLS library. TLS splits data into records, protects records with session keys, and passes encrypted bytes down to TCP. TCP transports the byte stream; the receiving TLS side reassembles the byte stream, verifies and decrypts records, and delivers plaintext data to the application.

TLS does not turn TCP into a datagram protocol. Boundaries between `write()` calls in the application do not necessarily match `read()` boundaries at the receiver. A TLS record may span multiple TCP segments, or multiple records may fit inside a single segment. Applications still need their own framing if their protocol is message-based.

### TLS Handshake

The TLS handshake negotiates security parameters, authenticates the server, and derives session keys. For TLS 1.3, the high-level flow includes:

~~~text
Client                                      Server
  |                                           |
  |----------- ClientHello ------------------>|
  |       supported versions, key share       |
  |                                           |
  |<---------- ServerHello -------------------|
  |             selected key share            |
  |                                           |
  |<------ EncryptedExtensions ---------------|
  |<------ Certificate (if needed) -----------|
  |<------ CertificateVerify -----------------|
  |<------ Finished --------------------------|
  |                                           |
  |----------- Finished --------------------->|
  |                                           |
  |========= encrypted application data ======|
~~~

This is a simplified diagram. Some messages may be omitted in certain configurations, such as when using PSK/resumption or when the server does not require a certificate in the same authentication flow.

Key components:

- ClientHello advertises TLS versions, cipher suites, key shares, and extensions like SNI or ALPN.
- ServerHello selects parameters and a key share.
- Both sides perform key exchange, typically based on (EC)DHE, to derive session secrets.
- Certificate and CertificateVerify allow the client to verify server identity and the signature proving possession of the corresponding private key.
- Finished authenticates the handshake transcript and confirms both parties share the same session secret.
- After the handshake, application data is protected with symmetric keys.

TLS 1.3 removes many legacy algorithms and mechanisms that are no longer secure. For new deployments, prefer TLS 1.3; enable TLS 1.2 only when compatibility is required and with secure cipher suites configured. Do not enable SSLv3, TLS 1.0, or TLS 1.1 for new systems.

## 3. Certificates and Server Identity Verification

An X.509 certificate typically contains a public key, subject identity, validity period, and CA signature. The client uses the certificate chain to verify that the server certificate was issued by a CA trusted by the client.

Server verification must check at least:

1. Whether the certificate has a signature chain leading to a trusted trust anchor.
2. Whether the certificate is within its validity period or expired.
3. Whether the hostname the client is connecting to matches a Subject Alternative Name (SAN) in the certificate.
4. Whether Key Usage and Extended Key Usage match server authentication purposes.
5. Whether revocation policies or revocation status checks are performed as required by the system.
6. Whether the handshake proves the peer possesses the private key corresponding to the certificate.

Never disable hostname verification or accept all certificates just to "get the connection working." If a client only encrypts data without verifying the server name, it can establish an encrypted channel with an impostor endpoint.

### SNI and ALPN

**SNI (Server Name Indication)** allows the client to send the hostname in ClientHello so the server can select the right certificate or configuration when multiple domains share an IP address.

**ALPN (Application-Layer Protocol Negotiation)** allows both sides to negotiate the application protocol, such as HTTP/1.1 or HTTP/2 over TLS. ALPN prevents client and server from disagreeing on the protocol running inside the secure channel.

SNI does not replace hostname verification. The client must still compare the intended target hostname against the certificate's SAN. ALPN also does not authenticate the application itself; it only negotiates the protocol identifier within the protected handshake.

## 4. TLS Records and the Implications of TCP Streams

The TLS record layer packages data into records for encryption and authentication. In TLS 1.3, record payloads are protected using AEAD (Authenticated Encryption with Associated Data), combining encryption and integrity verification.

TCP only transports bytes. A single TLS record can be fragmented across multiple TCP segments; a single read from TCP may contain a partial record, one record, or multiple records. The TLS library is responsible for reassembling records before delivering data to the application.

Because TLS runs over TCP, losing a TCP segment can delay subsequent bytes on the same stream as TCP recovers ordering. TLS does not eliminate TCP head-of-line blocking. If a single TCP connection carries multiple application requests or streams, byte loss can still stall subsequent data on that connection.

TLS provides content confidentiality, yet does not hide all metadata. IP addresses, ports, packet sizes, timings, and certain handshake details remain observable. SNI in conventional configurations can also expose the hostname; Encrypted ClientHello (ECH) can reduce this exposure when both client and server support and deploy it properly.

## 5. DTLS Protects UDP Datagrams

DTLS is designed to bring TLS's authentication, encryption, and integrity mechanisms to datagram protocols. It is commonly used when applications must keep UDP's message/datagram model, such as real-time media or latency-sensitive control protocols.

~~~text
Datagram application
        |
        v
     DTLS layer
        |
        v
      UDP socket
        |
        v
         IP
~~~

DTLS maintains a handshake and association state between two peers. However, it does not convert UDP into a reliable byte stream like TCP. Application datagrams can still be lost, arrive out of order, or be duplicated. DTLS protects records and provides anti-replay support; the application still decides how to handle datagram loss, message ordering, and business retries.

DTLS 1.3 is defined in RFC 9147 and builds on the TLS 1.3 design. DTLS 1.2 still exists in some legacy systems; select versions according to stack support and security policy.

### Key Differences Compared to TLS

| Feature | TLS over TCP | DTLS over UDP |
|---|---|---|
| Transport service | Ordered byte stream | Independent datagrams |
| Packet loss | TCP retransmits and reorders bytes | Datagrams can be lost; DTLS does not turn application data into a reliable stream |
| Out-of-order | TCP delivers bytes in order | Records can arrive out of order |
| Duplicates | TCP handles duplicate segments at transport | DTLS uses sequence numbers and replay protection |
| Handshake | Relies on TCP's reliable stream | Must tolerate UDP loss, duplication, and reordering |
| Application | Reads bytes from TLS stream | Receives protected datagram messages |
| Head-of-line | Present in TCP stream | No identical stream blocking from a single lost app datagram, though apps may still queue or wait |

## 6. How Does DTLS Handle Loss and Out-of-Order Packets?

Because UDP does not guarantee delivery, the DTLS handshake must recover when messages are lost. DTLS uses a retransmission mechanism for handshake flights when no response arrives within the expected timeframe. Timers adapt to conditions; applications should not assume the handshake completes in a single round trip.

DTLS records carry epoch and sequence number fields so the receiver knows which key phase a record belongs to and can detect duplicates. Replay protection typically uses a sequence number window to reject stale or previously received records. Out-of-order records falling within the valid window can be processed per implementation policy.

These mechanisms do not mean DTLS automatically retransmits every application datagram. If an application data datagram is lost, DTLS typically does not resend it like a reliable stream transport. If the application requires acknowledgments, retries, or business ordering, it must define sequence numbers, ACKs, timeouts, and deduplication at the application layer.

### Cookies and DoS Mitigation During Handshake

A DTLS server can receive a ClientHello from a spoofed source address. If the server sends large response data before verifying that the client can actually receive packets at that address, an attacker can exploit the server to amplify traffic.

DTLS provides cookie exchange / HelloVerifyRequest mechanisms in respective versions so the server can test whether the client receives responses at the source address before committing significant state or resources to the handshake. Details differ between DTLS 1.2 and DTLS 1.3, but the principle is verifying return routability and limiting amplification.

Cookies do not replace certificate or key authentication. They help mitigate certain address spoofing and DoS vectors during initialization.

## 7. QUIC: Integrated TLS 1.3 Security Over UDP

QUIC is a transport protocol running over UDP designed to support streams, reliability, congestion control, loss recovery, and security. QUIC uses TLS 1.3 as its handshake and key derivation mechanism, but does not run the TLS record layer in the manner of TLS-over-TCP.

~~~text
Application (e.g., HTTP/3)
          |
          v
       QUIC streams
          |
          +---- QUIC transport
          |       - packet protection
          |       - ACK and loss recovery
          |       - congestion control
          |       - connection IDs
          |
          +---- TLS 1.3 handshake via CRYPTO frames
          |
          v
         UDP
          |
          v
          IP
~~~

TLS handshake messages are carried in QUIC CRYPTO frames. QUIC uses the handshake results to derive keys that protect QUIC packets. Application data travels in QUIC STREAM frames or other transport frames rather than being wrapped inside TLS application-data records.

QUIC integrates:

- Packet encryption and authentication using AEAD.
- Packet numbers and ACKs to track packet reception.
- Loss detection, retransmission of reliable data, and congestion control.
- Multiple independent streams within a single connection.
- Connection IDs allowing a connection to persist when IP addresses or ports change, if migration is permitted.
- TLS 1.3 handshake for peer authentication and key establishment.

QUIC protects sensitive header fields via header protection; some fields must remain exposed for routing and packet processing. UDP/IP headers and network metadata are not encrypted by QUIC.

### How Does QUIC Reduce Head-of-Line Blocking?

In TCP, losing a byte early in the stream can block delivery of later bytes on the same connection. QUIC multiplexes multiple streams and tracks data per stream. If a packet carrying stream A data is lost, fully received data for stream B can be delivered to the application without waiting for stream A to recover.

This does not mean QUIC eliminates head-of-line blocking everywhere:

- Within a single reliable QUIC stream, data is still delivered in order; losing an earlier portion can block later portions of that same stream.
- Streams still share congestion control and connection resources.
- If multiple streams depend on the same application data, application logic can still create dependency stalls.
- QUIC still retransmits reliable data and remains affected by packet loss, RTT, and congestion.

## 8. 0-RTT and Replay Risks

TLS 1.3 and QUIC can support 0-RTT data when a client resumes a previous session using a PSK/resumption ticket. The client can send some early application data before the new handshake finishes, reducing latency.

In return, 0-RTT data can be replayed under certain attack models. An attacker can record valid early data and replay it under conditions where the server accepts it. Therefore:

- Only allow 0-RTT for operations safe under replay, such as certain side-effect-free GET requests.
- Do not use early data for money transfers, order creation, password changes, or non-idempotent actions.
- The server needs an appropriate anti-replay policy and must not assume each early request arrives only once.
- Clients and servers must clearly distinguish early data from data arriving after handshake completion.

0-RTT does not mean the entire connection is unauthenticated; it is early data relying on a prior session secret and has specific security limitations. If there is no clear latency requirement, 0-RTT can be disabled to simplify policy.

## 9. Comparing TLS, DTLS, and QUIC

| Criterion | TLS over TCP | DTLS over UDP | QUIC over UDP |
|---|---|---|---|
| Security | TLS 1.2/1.3 | DTLS 1.2/1.3 | TLS 1.3 handshake + QUIC packet protection |
| Transport | TCP | UDP | UDP |
| Data model | Byte stream | Datagram | Multiple streams and datagram frames depending on features |
| Reliability | TCP provides reliable, ordered bytes | Does not inherently provide reliable app streams | Reliable delivery for streams; optional unreliable datagram data |
| Handshake | TLS over TCP | DTLS handshake handles loss/reordering | TLS 1.3 messages via QUIC CRYPTO frames |
| Anti-replay | TLS record sequence and nonce; 0-RTT needs care | DTLS record sequence and replay window | Packet number/AEAD; 0-RTT needs care |
| Multiplexing | Application-protocol dependent; TCP HOL at transport | Application manages messages/channels itself | Multiple independent streams per connection |

Do not choose a protocol solely because one is "faster." Base the decision on data boundaries, loss tolerance, ordering requirements, firewall infrastructure, available libraries, deployability, and operational policies.

## 10. Choosing a Protocol by Application

### Choose TLS over TCP When

- The application requires a reliable, ordered byte stream.
- The existing protocol runs over TCP, such as HTTPS or a custom client-server protocol.
- Integration with common proxies, load balancers, and TLS infrastructure is required.
- Latency from TCP retransmission and head-of-line blocking is acceptable.

Examples: management APIs, file transfers, logins, transactions, and protocols requiring complete ordered data.

### Choose DTLS When

- The application is already UDP-based and needs to preserve datagram boundaries.
- Messages are independent and can handle loss or reordering at the application layer.
- Datagram encryption and authentication are needed without switching to a TCP stream.
- A supported DTLS library is available and handshakes, MTU, timeouts, and peer state can be managed.

Examples: certain real-time control protocols, telemetry apps, or datagram communications needing cryptographic protection.

### Choose QUIC When

- Reliable streams over UDP are needed while avoiding transport-level HOL across independent streams.
- Built-in secure handshake, connection migration, or multiplexing is required.
- Application and infrastructure support QUIC, such as HTTP/3.
- Operations, monitoring, and UDP handling are feasible on the target network.

QUIC is not an automatic solution to bypass every firewall. Some networks block or throttle UDP; applications may need a policy-driven fallback to HTTPS/TLS over TCP.

## 11. TLS Client Example in Python

Python includes the `ssl` module to protect TCP sockets with TLS. The following example uses the default trust store, enables certificate and hostname verification, and sends a simple HTTP request:

~~~python
import socket
import ssl

hostname = "www.example.com"
port = 443

context = ssl.create_default_context()

with socket.create_connection((hostname, port), timeout=5.0) as tcp_socket:
    with context.wrap_socket(tcp_socket, server_hostname=hostname) as tls_socket:
        print("TLS version:", tls_socket.version())
        print("Cipher:", tls_socket.cipher())

        request = (
            "GET / HTTP/1.1\r\n"
            f"Host: {hostname}\r\n"
            "Connection: close\r\n"
            "\r\n"
        )
        tls_socket.sendall(request.encode("ascii"))

        response = bytearray()
        while True:
            chunk = tls_socket.recv(4096)
            if not chunk:
                break
            response.extend(chunk)

        print(response[:200].decode("iso-8859-1", errors="replace"))
~~~

`ssl.create_default_context()` configures safe client defaults, including certificate and hostname verification. `server_hostname` is used for SNI and hostname verification. In production, manage trust stores, timeouts, HTTP framing, proxies, and TLS policies according to the system.

Never set `CERT_NONE` or `check_hostname = False` merely to skip certificate errors. When encountering errors, check the hostname, SANs, certificate validity dates, CA chain, system clock, and proxy TLS inspection.

### Testing a TLS Server with OpenSSL

You can inspect the handshake and certificate chain via:

~~~bash
openssl s_client -connect www.example.com:443 \
  -servername www.example.com -verify_return_error
~~~

Depending on the OpenSSL version, you can specify a TLS version to check compatibility:

~~~bash
openssl s_client -connect www.example.com:443 \
  -servername www.example.com -tls1_3 -verify_return_error
~~~

Test commands help inspect certificates, negotiated protocols, and ciphers. Do not conclude the entire production configuration is safe from a single ad-hoc check; review cipher policies, trust stores, certificate renewal, and actual access paths.

## 12. DTLS and QUIC in Code: Choosing the Right Library

The Python standard library provides TLS via the `ssl` module, but does not provide an equivalent universal DTLS API. Do not substitute DTLS by calling `ssl.wrap_socket()` on a UDP socket; TLS stream APIs and DTLS datagram APIs have different record, handshake, and I/O models.

When implementing DTLS, pick a library or stack supporting the required DTLS version. Explicitly check:

- Supported DTLS versions.
- How certificates and hostname/peer identities are verified.
- How trust stores and mutual authentication are configured.
- How handshake retransmission and timeouts are handled.
- MTU, fragmentation, and datagram size limits.
- Replay protection and how the application manages sequence numbers.
- Association closing and session cleanup policies.

Similarly, do not implement QUIC by sending TLS records over UDP. QUIC requires an implementation covering packet protection, packet numbers, ACKs, loss recovery, congestion control, stream state, connection IDs, and TLS 1.3 integration. Use a maintained QUIC library, verify the protocol version, and configure certificate verification.

## 13. Mutual TLS and Two-Way Authentication

In standard TLS, the client verifies the server. With **mutual TLS (mTLS)**, the server also requires the client to present a certificate to verify client identity.

mTLS is useful in service-to-service communication, IoT devices, or internal networks with managed device identities. However, mTLS requires a clear certificate lifecycle:

- Provision certificates for the right service/device identity.
- Protect private keys, preferably using hardware or a suitable secret manager.
- Renew before expiration.
- Revoke certificates if a device or service is compromised.
- Map certificate identity to application permissions.
- Never assume a valid certificate authorizes access to every API.

Certificate authentication proves the peer owns the corresponding private key and is accepted by the trust policy. Authorization remains a separate decision based on identity, role, tenant, and action.

DTLS and QUIC can also use certificate-based authentication or PSK depending on stack capabilities. Authentication policies must align consistently with provisioning and key management systems.

## 14. Security Risks to Control

### Skipping Certificate Verification

If a client accepts any certificate, an attacker can impersonate the server. Encryption still happens, yet the peer is untrusted. Always enable chain validation and hostname verification.

### Using Weak Versions or Cipher Suites

Outdated protocols, obsolete cipher suites, or insecure configurations weaken protection. Prefer TLS 1.3/DTLS 1.3 when supported by the stack; keep older versions only for controlled compatibility needs.

### Replaying Application Requests

Record protection can detect replay at the record/packet layer within protocol scope, but does not replace business idempotency. A valid request can be resent by a client, proxy, or retry logic. For operations with side effects, use request IDs and deduplication.

### 0-RTT Replay

Do not send non-idempotent operations in early data. If 0-RTT is needed, design server-side anti-replay and restrict allowed APIs.

### Handshake DoS

Handshakes consume CPU, memory, and state. DTLS/QUIC over UDP require return-routability verification, pre-authentication resource limits, and rate limiting. TLS over TCP also requires connection limits, handshake concurrency bounds, and timeouts.

### Metadata Exposure

TLS, DTLS, and QUIC protect content but do not hide all metadata. IPs/ports, timings, sizes, and packet frequencies can still reveal communication patterns. SNI can expose hostnames in configurations without ECH.

### Poor Key Management

Never hardcode private keys or PSKs in source code, container images, or logs. Restrict key read permissions, rotate periodically, revoke during incidents, and avoid writing secrets to packet dumps or debug logs.

## 15. Diagnostics with tcpdump and Wireshark

When TLS/DTLS/QUIC fails, separate the issue into layers: transport reachability, handshake, certificate validation, negotiated protocol, and application processing.

### TLS over TCP

Capture traffic to the HTTPS port:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w tls-session.pcap \
  'host 198.51.100.20 and tcp port 443'
~~~

Useful Wireshark display filters:

| Filter | Purpose |
|---|---|
| `tls` | Show dissected TLS messages/records. |
| `tls.handshake` | Filter TLS handshakes. |
| `tls.alert_message` | Find TLS alerts if Wireshark can decode them. |
| `tcp.flags.syn == 1` | Inspect the TCP handshake preceding TLS. |
| `tcp.analysis.retransmission` | Look for TCP retransmission signs. |

Check the sequence: did the TCP handshake succeed, did ClientHello reach the server, did the server return ServerHello/certificate, did the client send an alert, and did the handshake finish? Some TLS 1.3 contents after ServerHello are encrypted; standard packet captures may not display full messages without TLS session secrets.

### DTLS over UDP

Capture UDP to the service port:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w dtls-session.pcap \
  'udp port 5684'
~~~

Port 5684 is commonly used for CoAP over DTLS, though applications may use other ports. Wireshark provides `dtls` or `udp.port == 5684` filters depending on dissection capability and decode-as settings.

Observe ClientHello, cookie exchange if present, handshake retransmissions, record sequence/epoch, and alerts. If repeated handshakes appear, check packet loss, NAT timeouts, MTU, firewalls, and the return path. If the handshake finishes yet the application loses messages, inspect datagram sequences, replay windows, and application-layer ACK/retry logic.

### QUIC

QUIC typically uses UDP port 443 for HTTP/3. Capture traffic:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w quic-session.pcap \
  'udp port 443'
~~~

In Wireshark, the `quic` filter finds QUIC packets when the dissector identifies them. QUIC Initial packets may allow inspecting some initial handshake details, while most subsequent data is protected. Deep inspection requires a key log or compatible decryption tooling configured securely.

Do not expect to see TLS application-data records in a QUIC capture. QUIC carries TLS handshake messages in CRYPTO frames and protects QUIC packets itself.

### Diagnostic Workflow

1. Confirm DNS resolves to the expected endpoint and routing reaches the destination IP.
2. Check whether TCP or UDP is blocked by firewalls or middleboxes.
3. Determine whether the handshake starts and receives responses.
4. Check the certificate chain, hostname, validity period, and trust store.
5. Confirm the negotiated TLS/DTLS/QUIC version and ALPN.
6. For DTLS/QUIC, check packet loss, reordering, MTU, and NAT mapping timeouts.
7. Cross-reference two-sided packet captures with TLS/DTLS/QUIC library logs.
8. Do not log or share session key logs, private keys, or sensitive payloads outside controlled environments.

A packet capture shows that packets appeared at the observation point, but does not by itself prove the application authenticated the peer or succeeded in processing the request. Combine handshake logs with application outcomes.

## 16. Common Misconceptions

- **TCP has a connection so payloads are automatically encrypted.** False; TCP provides neither encryption nor authentication.
- **TLS is just encryption.** Insufficient; TLS also provides integrity and peer authentication mechanisms.
- **Enabling TLS while disabling hostname verification is still safe.** False; the client may encrypt traffic to a spoofed server.
- **DTLS turns UDP into reliable TCP.** False; DTLS protects datagrams but does not create a reliable byte stream.
- **DTLS automatically retransmits every lost application datagram.** False; handshake retransmission does not mean application data is automatically resent.
- **QUIC is TLS records running inside UDP.** False; QUIC carries TLS handshakes via CRYPTO frames and protects packets itself.
- **QUIC has no retransmission because it uses UDP.** False; QUIC implements ACKs, loss recovery, and retransmission of reliable data.
- **0-RTT is safe for every request.** False; early data carries replay risk and is unsuitable for state-changing operations.
- **A valid certificate means the client is allowed to call every API.** False; authentication and authorization are two separate decisions.
- **Encryption hides all traffic.** False; addresses, timings, sizes, and some metadata remain observable.
- **Seeing a TLS handshake in a capture means the application works properly.** False; verify certificate validation, ALPN, application data, and business outcomes.

## Conclusion

TLS protects TCP byte streams via encryption, integrity, and peer authentication. DTLS brings similar security properties to UDP datagrams while handling loss, duplicates, and reordering; it does not create a reliable stream for application data. QUIC runs over UDP, uses TLS 1.3 for handshakes, and manages packet encryption, streams, ACKs, loss recovery, and congestion control itself. Choose the protocol matching your data model and application requirements, always verify certificates/identities, manage keys safely, restrict 0-RTT to replay-safe operations, and combine packet captures with handshake logs for diagnostics.
