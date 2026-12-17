# Plain TCP and UDP Do Not Encrypt Content

In the `NETWORK_PROTOCOL_TCP_UDP` module, we learn that TCP transmits a connection-oriented byte stream and UDP transfers independent datagrams, along with trade-offs in ordering, reliability, and latency. An important security point to remember is that **plain TCP and UDP do not automatically encrypt application data**. TCP has handshakes, sequence numbers, ACKs, retransmission, and flow/congestion control; UDP has a lightweight header and preserves datagram boundaries. These functions serve data transport; they do not provide confidentiality, cryptographic authentication, or protection against deliberate tampering.

If an application sends passwords, tokens, personal data, or control commands over plain TCP/UDP, anyone able to observe the network path can read the content. An attacker in an intermediary position can also attempt to modify, spoof, or relay traffic. To protect the communication channel, the application needs an appropriate security protocol such as **TLS over TCP**, **DTLS over UDP**, **QUIC over UDP**, or a VPN/IPsec at the network layer. This lesson distinguishes those mechanisms and guides how to identify unencrypted traffic during diagnostics.

## 1. TCP and UDP Only Provide Transport Services

TCP and UDP operate at the transport layer. They move data between sockets using IP addresses and ports, but do not encrypt content by default.

| Security Property | Plain TCP | Plain UDP |
|---|---|---|
| Payload encryption | No | No |
| Server authentication via certificate | No | No |
| User authentication | No | No |
| Cryptographic protection against tampering | No | No |
| Security-layer anti-replay | No | No |
| Random transmission error detection | TCP checksum | UDP checksum per IPv4/IPv6 rules |
| Transport characteristics | Reliable, ordered byte stream | Independent datagrams, no delivery/order guarantees |

The TCP handshake only establishes connection state and synchronizes initial sequence numbers. It does not prove the server holds the expected legitimate identity. Similarly, receiving a UDP datagram from a specific IP address does not prove the sender is a trusted user or service.

A service listening on port `443` also does not automatically mean the payload is encrypted. A port is merely an endpoint identifier; the actual application and protocol determine whether TLS, QUIC, or plaintext is used. Custom protocols can run on any port, so inspect handshakes and protocol contents rather than looking only at port numbers.

## 2. What Can Happen When Sending Plaintext Data

Suppose a client sends a login request over plain TCP:

```text
Client                                  Server
  |                                       |
  |------ TCP handshake ---------------->|
  |                                       |
  |------ username=alice ---------------->|
  |------ password=secret123 ------------>|
  |                                       |
```

TCP ensures bytes are delivered in order if the connection completes, yet the bytes `username` and `password` can still appear verbatim in a packet capture at a suitable observation point. TCP ACKs acknowledge bytes at the transport layer; they do not encrypt or hide content.

With UDP, an application might send a datagram containing a token or control data. UDP does not encrypt datagrams and has no transport handshake to verify the peer. If the payload is plaintext, anyone able to capture packets can read the content similarly.

Common risks include:

- **Eavesdropping:** Reading login credentials, tokens, communications, or business data.
- **Tampering:** Altering fields in requests or responses when positioned to intervene on the path.
- **Spoofing:** Crafting packets with a forged source address or impersonating an endpoint the application has not authenticated.
- **Man-in-the-middle (MITM):** Sitting between two ends, forwarding traffic, and potentially reading/modifying data without proper authentication and cryptographic protection.
- **Replay:** Recording a valid message and resending it later to trigger the action again, if the application lacks anti-replay mechanisms.
- **Metadata exposure:** Even when payloads are encrypted, IP addresses, ports, timestamps, packet sizes, and traffic patterns can still be observed at points along the path.

Not every network allows an arbitrary party to eavesdrop or modify packets. However, never rely on the assumption that LANs, Wi-Fi, internal networks, or provider links are always trustworthy. Channel protection should be designed even when applications run on private networks.

## 3. Checksums Are Neither Encryption Nor Authentication

TCP and UDP include a checksum field to detect some random errors during transmission. A checksum is not a cryptographic hash and does not prove data came from the right sender.

| Mechanism | Purpose | Does Not Provide |
|---|---|---|
| TCP checksum | Detect random bit errors over pseudo-header, TCP header, and payload | Confidentiality, cryptographic source authentication, or protection against deliberate tampering |
| UDP checksum | Detect errors over pseudo-header, UDP header, and payload | Confidentiality, cryptographic source authentication, or protection against deliberate tampering |
| TLS/DTLS AEAD | Encrypt and authenticate data/channel using cryptographic keys | Does not independently authenticate end-user identity at the business layer |

An attacker can modify the payload and recalculate a standard checksum. Therefore, a packet capture showing a valid checksum does not prove the content is trustworthy.

With IPv4, the UDP checksum may be omitted under protocol rules; with IPv6, the UDP checksum is mandatory in normal usage, except for certain specifically standardized tunnel cases. Whether a checksum is present or not, it never replaces cryptographic protection.

## 4. TLS Protects Application Data Running Over TCP

**TLS (Transport Layer Security)** creates a secure channel between two application endpoints. Commonly used as HTTPS, TLS runs over TCP: the application writes data to TLS, TLS encrypts and authenticates records, and then passes them over the TCP stream.

```text
HTTP Application
     |
     v
TLS: peer authentication, encryption, integrity check
     |
     v
TCP: byte stream, ACK, retransmission, flow/congestion control
     |
     v
IP and network link
```

TLS provides key properties:

- **Confidentiality:** Path observers cannot read application content without the proper keys.
- **Integrity:** Record tampering is detected via cryptographic authentication.
- **Authentication:** Clients can verify server identity via certificates and a trust chain; mutual TLS can also authenticate clients via certificates.
- **Key establishment:** Both sides negotiate and establish session keys via the TLS handshake.

TLS does not turn TCP into a datagram protocol. TCP still provides a reliable byte stream; TLS adds a security layer on top. Because TCP is a stream, TLS records also travel over the stream, and applications must not assume one `recv()` corresponds to one TLS record or one HTTP message.

### 4.1. What Does the TLS Handshake Do?

In TLS 1.3, the handshake typically involves the client and server exchanging supported parameters, the server presenting its certificate and proving ownership of the private key, both sides deriving session keys, and then confirming the handshake. Specific messages can be protected once handshake keys are established.

A client must verify at least:

1. The certificate is valid within its validity period.
2. The hostname requested by the client matches a Subject Alternative Name in the certificate.
3. The certificate chain leads to a CA trusted by the client.
4. Additional application policies, such as requiring a client certificate or pinning if designed into the system.

If a client skips certificate verification or accepts any certificate, TLS can encrypt a connection to a spoofed endpoint. Encryption without identity verification is insufficient against MITM.

### 4.2. TLS Does Not Automatically Encrypt Everything on the Network

TLS protects data inside the TLS channel. Certain metadata remains visible, including IP addresses, ports, packet sizes, and timings. DNS lookups may also be plaintext unless the application uses encrypted DNS. Hostname information in the TLS handshake may be observable depending on version, configuration, and usage of Encrypted Client Hello (ECH).

TLS also only protects between the two TLS termination points. If TLS terminates at a reverse proxy or load balancer, traffic behind the proxy may traverse the internal network in plaintext unless further encryption exists between services. Identify TLS termination boundaries in the architecture.

## 5. Examples Using TLS in Python

### 5.1. TLS Client Verifying Server Certificate

Python's `ssl.create_default_context()` creates a client configuration with default trusted CAs and standard certificate/hostname verification. `server_hostname` provides the name to verify and is typically used for SNI.

```python
import socket
import ssl

host = "example.com"
port = 443

context = ssl.create_default_context()

with socket.create_connection((host, port), timeout=5) as raw_sock:
    with context.wrap_socket(raw_sock, server_hostname=host) as tls_sock:
        print("TLS version:", tls_sock.version())
        print("Peer certificate:", tls_sock.getpeercert().get("subject"))

        request = (
            b"GET / HTTP/1.1\r\n"
            b"Host: example.com\r\n"
            b"Connection: close\r\n\r\n"
        )
        tls_sock.sendall(request)

        response = bytearray()
        while True:
            chunk = tls_sock.recv(4096)
            if not chunk:
                break
            response.extend(chunk)

        print(response[:200])
```

The example opens a TCP connection and wraps it with TLS. The client verifies the certificate against the Python/OS environment trust store. In real systems, manage trusted CAs, hostnames, timeouts, TLS versions, and verification errors; never disable `check_hostname` or `CERT_REQUIRED` just to bypass certificate errors.

### 5.2. TLS Server

The server requires a certificate and private key matching the service name. The private key must be access-protected and never placed in public repositories.

```python
import socket
import ssl

HOST = "0.0.0.0"
PORT = 8443

context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(
    certfile="server-fullchain.pem",
    keyfile="server-private-key.pem",
)

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(64)

    while True:
        raw_conn, peer = listener.accept()
        try:
            with context.wrap_socket(raw_conn, server_side=True) as tls_conn:
                data = tls_conn.recv(4096)
                if data:
                    tls_conn.sendall(b"TLS OK: " + data)
        except (ssl.SSLError, OSError) as exc:
            print("TLS connection failed:", peer, exc)
```

This is a minimal example of wrapping a TCP socket with TLS. A production server must handle multiple concurrent clients, framing, handshake timeouts, resource limits, secret-free logging, and certificate issuance/rotation/revocation workflows. If client authentication is required, configure `verify_mode`, client CAs, and an appropriate identity policy.

## 6. Plain UDP and How to Protect Datagrams

UDP has no built-in encryption layer. If an application needs to send datagrams with confidentiality, integrity, and authentication, it can choose a security protocol designed for datagrams or protect traffic at the network layer.

### 6.1. DTLS

**DTLS (Datagram Transport Layer Security)** provides TLS-like security designed to operate over datagrams, typically UDP. DTLS preserves the datagram model and handles characteristics such as packet loss, reordering, and handshake retransmission according to DTLS rules.

DTLS fits when an application needs to keep the UDP model while protecting payloads and authenticating peers. The application must still handle datagram size limits, timeouts, packet loss, and business logic. DTLS does not turn UDP into an ordered byte stream like TCP.

### 6.2. QUIC

**QUIC** runs over UDP, integrating TLS 1.3 for security while providing reliable data streams, congestion control, and its own transport mechanisms. HTTP/3 uses QUIC.

Do not call QUIC plain UDP. Applications using QUIC receive transport and security features implemented by QUIC; the underlying UDP primarily provides the capability to send IP datagrams over a socket.

### 6.3. IPsec or VPN

IPsec protects traffic at the IP layer according to configured policies and deployment modes. VPNs like WireGuard create encrypted tunnels between peers or gateways; TCP and UDP traffic inside the tunnel is protected along the segment between tunnel endpoints.

A VPN does not automatically protect data after it leaves the tunnel. If packets travel from a client to a VPN gateway and then continue to a service across an untrusted network, determine whether the segment after the gateway requires TLS/DTLS or another tunnel.

### Choosing a Protection Layer

| Need | Common Options to Consider |
|---|---|
| HTTP/APIs over TCP | HTTPS using TLS |
| UDP datagram protocol needing security | DTLS |
| Modern web/APIs needing streams over UDP | HTTP/3 over QUIC |
| Protecting multiple traffic types between two networks or hosts | IPsec or a VPN like WireGuard |
| Service-to-service authentication between microservices | TLS or mutual TLS per identity model |

Use widely deployed and well-tested protocols and libraries. Do not design custom encryption algorithms, key exchanges, or nonce generation schemes for a custom protocol.

## 7. Authentication, Encryption, and Anti-Replay Are Distinct Requirements

These concepts are often lumped together as "security," yet they solve distinct problems:

| Requirement | Question | Typical Mechanism |
|---|---|---|
| Confidentiality | Can outsiders read the content? | Encryption using session keys. |
| Integrity | Can tampering go undetected? | AEAD or cryptographic MAC. |
| Authentication | Does the peer match the expected identity? | Certificates, signatures, PSKs, or appropriate credentials. |
| Anti-replay | Can an old message be resent to trigger an action? | Sequence numbers, nonces, replay windows, and session state. |
| Authorization | Is the authenticated peer allowed to perform the action? | Application-layer permission checks. |

TLS/DTLS authenticates the channel per configuration, yet the application still needs user authentication and business authorization checks. A client with a valid certificate is not necessarily permitted to read every resource.

With UDP, if building an application protocol with IDs and ACKs, do not treat a plain ID as anti-replay. IDs must be bound to an authenticated session/key, have clear scope and lifetime, and the receiver must maintain sufficient state to reject stale or duplicate messages. A safer approach is using DTLS, QUIC, or a standardized security protocol rather than retrofitting cryptography onto datagrams.

Another note is that TLS 1.3 supports a 0-RTT mode in certain session resumption scenarios. 0-RTT data can be replayed at the protocol layer; do not use it for non-idempotent operations unless the application has an appropriate anti-replay mechanism.

## 8. Identifying Plaintext vs. Encrypted Data with Wireshark

Packet captures help verify which protocol is actually running. They do not by themselves prove the entire architecture is secure, but can catch applications accidentally sending plaintext.

### 8.1. Plain TCP

If an application protocol transmits plaintext, Wireshark can display the payload in ASCII or dissect its fields. You can filter a connection by port:

```text
tcp.port == 8080
```

Select a packet with a payload and expand **Transmission Control Protocol → TCP payload**. If the application sends a test string such as `plain-test-123`, you can search for that string in packet bytes or use Follow TCP Stream to view the reassembled stream.

### 8.2. TLS Over TCP

You can filter TLS handshakes:

```text
tls.handshake
```

Or filter a common TLS service TCP port:

```text
tcp.port == 443
```

After the handshake, application payloads normally appear as TLS Application Data rather than plaintext HTTP. A normal capture without session keys cannot decrypt TLS contents.

### 8.3. UDP and DTLS/QUIC

Filter UDP:

```text
udp
```

Filter DTLS or QUIC if Wireshark recognizes them:

```text
dtls
quic
```

Not all UDP traffic is plaintext. UDP can carry DTLS, QUIC, custom encrypted protocols, or non-sensitive payloads. Conversely, not all UDP datagrams are protected. Identify the application-layer protocol and inspect its corresponding handshake/security.

### 8.4. Packet Capture Limitations

Captures on a sending machine may show checksums not yet computed by hardware offload. Captures behind a VPN or after TLS termination may show decrypted data. Capturing at one network point does not indicate every other hop is protected. When assessing security, always note the capture location and encryption termination points.

## 9. Checking TLS with OpenSSL

`openssl s_client` can test a TCP TLS endpoint. Example:

```bash
openssl s_client \
  -connect example.com:443 \
  -servername example.com \
  -verify_return_error
```

Key options:

- `-connect`: Address and TCP port to connect to.
- `-servername`: Hostname sent in SNI when applicable.
- `-verify_return_error`: Causes the command to fail with an error when certificate verification fails instead of merely continuing to display info.

Depending on the OpenSSL version and environment, configure the CA store or pass `-CAfile` to specify trusted CAs. When inspecting, check the TLS version, cipher suite, certificate chain, hostname, and verification result. A handshake that succeeds while ignoring verification errors does not prove the endpoint was properly authenticated.

## 10. Common Security Misconfigurations

| Mistake | Risk | Remediation |
|---|---|---|
| Sending tokens or passwords over plain TCP/UDP | Content can be read when captured at an appropriate point. | Use TLS/DTLS/QUIC or an appropriate secure tunnel; avoid exposing secrets in logs. |
| TLS client skipping certificate verification | Prone to accepting a spoofed endpoint and MITM attacks. | Enable CA and hostname verification; manage trust stores properly. |
| Checking only port `443` | Port does not prove the payload is TLS. | Verify the actual handshake and protocol configuration. |
| Using UDP checksum as anti-tamper proof | Checksum is not a cryptographic MAC; it can be recomputed. | Use DTLS, QUIC, or standardized AEAD mechanisms. |
| Adding encryption without authentication | Data can be modified or substituted undetected. | Use standard AEAD protocols; never roll custom crypto. |
| Using IP/port as identity | NAT, DHCP, roaming, or spoofing breaks the assumption. | Authenticate via certificates, tokens, or cryptographic identity. |
| No anti-replay for UDP commands | An old datagram can trigger the action again. | Use sessions, sequence/nonces, and replay windows; prefer DTLS/QUIC. |
| Terminating TLS at a proxy and forwarding plaintext internally | The hop after the proxy can still be eavesdropped/tampered with. | Re-encrypt between services or protect via an appropriate tunnel. |
| Using TLS 0-RTT for non-idempotent actions without anti-replay | Requests can be processed repeatedly. | Disable 0-RTT for those operations or design application anti-replay. |

## 11. Investigation Workflow When Suspecting Plaintext Transmission

Suppose an application transmits login credentials over TCP or UDP and the operations team wants to verify the channel is encrypted:

1. **Identify the flow:** Record source/destination IP, ports, transport protocol, and socket-owning process.
2. **Identify the application protocol:** Check whether TLS, DTLS, QUIC, VPN, or another security protocol is present; do not conclude from port numbers alone.
3. **Capture at appropriate points:** Capture at client/server or intermediaries, explicitly noting whether the capture is before or after TLS/VPN termination.
4. **Search for non-sensitive test data:** Use dummy test strings; never put real passwords/tokens into packet captures solely for testing.
5. **Inspect handshake and verification:** For TLS/DTLS/QUIC, confirm version, certificates, hostname, CA, and verification status using appropriate tools.
6. **Inspect hops after termination:** If a proxy or gateway decrypts traffic, determine whether proxy-to-backend traffic remains protected.
7. **Check logs and configs:** Ensure the application does not log secrets in plaintext logs, URLs, headers, or error messages.
8. **Evaluate metadata and replay:** Identify what remains exposed via IP/port/timing; for commands with side effects, verify anti-replay and idempotency policies.

If a capture shows plaintext payload at a point between two endpoints where end-to-end TLS was expected, inspect client/server configs, proxies, port mappings, and the actual path. If captured on the backend side after TLS termination, plaintext payload may be expected by architecture; evaluate the risk of that internal segment accordingly.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| TCP is reliable so data is confidential. | TCP guarantees ordered byte delivery; it does not encrypt or authenticate peers. |
| UDP checksum protects payload from attackers. | Checksums detect some random errors, not cryptographic tampering. |
| Port 443 always means TLS. | Ports do not dictate the protocol; verify handshake and configuration. |
| TLS only encrypts so certificates don't need checking. | Peer identity verification is critical to prevent MITM. |
| UDP cannot be encrypted. | DTLS, QUIC, or VPN/IPsec can protect UDP traffic. |
| QUIC is plain UDP. | QUIC runs over UDP but provides built-in security and transport features. |
| VPN protects data along the entire path. | VPN protects between tunnel endpoints; hops beyond the tunnel require separate evaluation. |
| TLS protects user identity and access rights. | TLS authenticates channels/peers per configuration; apps still need authentication and authorization. |
| No plaintext in a capture means the whole system is safe. | Captures reflect only the observation point; inspect all hops and encryption termination points. |

## 13. Takeaways

- Plain TCP and UDP do not automatically encrypt payloads, authenticate peers, or prevent deliberate tampering.
- TCP ACKs, sequence numbers, and retransmissions serve byte-delivery reliability, not security.
- TCP/UDP checksums detect random errors; they do not replace cryptographic MACs or AEAD.
- TLS protects applications running on TCP; clients must verify CA and hostname to prevent MITM.
- DTLS protects UDP datagrams; QUIC runs over UDP while integrating TLS 1.3 and its own transport features.
- IPsec/VPN can protect diverse traffic between tunnel endpoints; segments past the tunnel still need assessment.
- Encryption, integrity, authentication, anti-replay, and authorization are distinct requirements.
- Port `443` does not prove traffic is encrypted; identify the actual protocol.
- Wireshark, tcpdump, and OpenSSL help observe handshakes and test endpoints; capture placement determines what is visible.
- Never design custom cryptographic algorithms or disable certificate verification just to make connections "work."

When an application sends data over the network, clearly identify which layer is responsible for encryption and authentication. Using plain TCP or UDP only solves transport; TLS, DTLS, QUIC, or VPN provides the appropriate protection layer. Verify the handshake, identity validation, encryption termination points, and internal network segments behind proxies to avoid mistaking a data transport connection for a secure channel.
