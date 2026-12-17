# TCP Fast Open: Goals, Requirements, and Limitations

With standard TCP, the client must complete the three-way handshake before sending application data. On a high-latency path, the client typically must wait at least one round-trip time (RTT) after sending SYN before it can start sending a request. **TCP Fast Open (TFO)** reduces this wait by allowing the client to send part of its application data right inside the SYN, provided the client holds a valid cookie issued by the server.

TFO can help short, frequently repeated transactions to the same server save one RTT. However, this feature requires support on both ends, requires a cookie to be issued and accepted, and requires the application to safely handle data that might be replayed. TFO does not replace the TCP handshake and does not itself provide user authentication or encryption.

After this lesson, you will be able to:

- Explain the latency that TCP Fast Open aims to reduce.
- Describe the process of requesting a cookie, receiving a cookie, and sending data in SYN.
- Distinguish a normal TCP connection from a connection using TFO.
- Identify conditions that prevent TFO from being used or trigger fallback.
- Assess replay risk and choose appropriate data types to send early.
- Inspect TFO indicators in packet captures and operating system configuration.

## 1. The TCP Handshake Latency Problem

In standard TCP, the general sequence is as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: TCP connection established
    C->>S: Application request
    S->>C: Application response
```

The client sends SYN, waits for SYN-ACK, and then sends ACK. Only after the handshake completes does the client send its application request in the normal way. For a short transaction, handshake wait time can make up a substantial fraction of total response time, especially when client and server are far apart.

For example, a mobile app sends a small query to an API. If the RTT between the device and server is 80 ms, having to wait for the handshake before sending the query can add approximately one RTT to transaction start time. TFO aims to let the client send the query along with SYN so the server can start processing sooner.

TFO is particularly useful for short, repeated transactions with small request payloads. It typically brings less benefit to long-lived connections, where handshake cost is amortized over large data volumes, or applications that already must perform multiple upper-layer authentication and negotiation steps.

## 2. How TCP Fast Open Works

TFO uses the TCP Fast Open option and a server-issued **cookie**. The cookie lets the server recognize that the client has previously contacted it and may send early data inside SYN on a subsequent connection.

### 2.1. First Time: Client Requests a Cookie

When the client does not yet have a cookie, it can send SYN with a TFO option requesting the server to issue a cookie. This first time, the client usually does not send early application data because it has no cookie for the server to verify.

If the server supports TFO and decides to issue a cookie, SYN-ACK will carry the cookie in the TFO option. The client caches the cookie for use on the next connection to that server.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + TFO cookie request
    S->>C: SYN-ACK + TFO cookie
    C->>S: ACK
    Note over C,S: Handshake complete; client saves cookie
```

The server is not obligated to issue a cookie in every case. It might not support TFO, have the feature disabled, refuse the request, or omit the cookie due to policy and operational state.

### 2.2. Next Time: Client Sends Cookie and Data in SYN

Once the client has saved a cookie, it can send a subsequent SYN carrying the cookie and early application data. The server checks the cookie. If the cookie is valid and policy permits, the server can accept the data inside SYN, pass it up to the application before the handshake completes, and process the request earlier.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + cookie + request data
    Note over S: Validate cookie and process early data
    S->>C: SYN-ACK + ACK for SYN data (may include response data)
    C->>S: ACK
    Note over C,S: TCP connection in ESTABLISHED state
```

The key point is that application data is sent with SYN rather than waiting until after the third ACK. Depending on the implementation and application, the server can process the request early and send part of the response alongside SYN-ACK. Data and acknowledgments still obey TCP sequence numbers; SYN consumes one sequence number position, while data bytes inside SYN occupy the subsequent positions.

TFO does not bypass the handshake. SYN, SYN-ACK, and ACK must still be exchanged for the connection to reach normal state. TFO changes when application data can be sent and processed.

## 3. What Role Does the TFO Cookie Play?

The cookie is generated by the server and sent to the client during cookie issuance. In standard implementations, the cookie is generated cryptographically from a server-side secret and client address information. The server can validate the cookie when the client sends it back without maintaining per-cookie state for every issued cookie.

The cookie helps the server evaluate whether the sender previously received information from the server and reduces the risk of accepting SYN data from a spoofed source address. It is an address reachability check mechanism, not login credentials.

TFO cookie properties:

- Issued by the server and stored by the client for use on subsequent connections.
- Sent back inside the TCP Fast Open option of the next SYN.
- Can be rejected if invalid, expired by policy, or no longer matching the server's current secret.
- Does not prove the user is authenticated or authorized to perform business actions.
- Does not prevent all forms of SYN data replay.

The server can rotate the secret used to generate cookies. When the secret changes, old cookies may no longer be accepted; the client may need to perform a normal connection to obtain a new cookie.

## 4. Comparing Standard TCP and TCP Fast Open

| Characteristic | Standard TCP | TCP Fast Open |
|---|---|---|
| First SYN | Only initiates connection and may carry TCP options | Can request issuance of a TFO cookie |
| Subsequent SYN | Typically carries no application data | Can carry cookie and early application data |
| When server can process request | After connection is established and data arrives | Can process SYN data after validating cookie, before handshake completes |
| TCP handshake | Three steps | Still requires three steps |
| Latency reduction potential | Does not reduce RTT to begin sending data normally | Can save roughly one RTT for early-sent data |
| Requirements | Normal TCP operation | TFO support, valid cookie, policy and path allowance |
| Application risk | Processes requests over normal TCP stream | Must consider replay and handle duplicate requests safely |

Actual benefits depend on payload size, RTT, the ratio of clients holding cookies, server support, and middleboxes along the path. One should not assume enabling TFO makes every connection faster.

## 5. Requirements for TFO to Be Used

For data in SYN to be accepted, multiple conditions must align:

1. **Client supports TFO:** the TCP stack and application must be able to request or use TFO.
2. **Client holds an appropriate cookie:** the client needs a cookie received from the server for the corresponding target.
3. **Server supports and enables TFO:** the server must have the feature enabled and be able to verify cookies.
4. **Server policy allows early data:** the server may limit the amount of data in SYN or decline early processing by policy.
5. **Intermediate network forwards options and data:** firewalls, NAT, or packet inspection devices must not corrupt or drop TFO traffic.
6. **Application accepts early-send semantics:** the operation sent in SYN must be safe if potentially resent.

If any condition is not met, the connection can fall back to standard TCP behavior. TFO is an optional optimization; applications should not depend on it for transaction correctness.

## 6. Fallback and Compatibility with Network Devices

Some older firewalls, NATs, load balancers, or packet inspection systems may not properly handle the TFO option or data accompanying SYN. Some devices allow only familiar SYN formats or drop SYNs carrying payloads. This prevents the client from receiving the expected response.

The TCP stack can detect situations where TFO does not work and retry with a standard SYN without early data. How detection and fallback work depends on the operating system and implementation version. Some systems also track problematic paths or peers to limit repeated TFO attempts.

Fallback preserves connectivity, but can make the first attempt slower due to waiting for timeout or retransmission before resending normally. During diagnostics, inspect the initial SYN, retransmissions, and subsequent handshakes to see whether the connection fell back to normal mode.

Do not conclude TFO was rejected merely because a capture shows no data in SYN. The client might not have a cookie yet, the application might not have requested TFO, the server might not have issued a cookie, or operating system policy might disallow it.

## 7. Replay Risk and Application Design Requirements

The most important caveat when using TFO is that data in SYN can be replayed. The TCP handshake is not yet complete when the server receives early data. An intermediary attacker or network condition can cause SYN to be resent; the server can also receive a duplicate copy of the early request. The cookie checks source address reachability, but does not guarantee the payload is processed only once.

Therefore, applications should send early only requests that can be handled safely if repeated. For example:

- **Generally more suitable:** data read queries, status lookup requests, or operations causing no state change if executed multiple times.
- **Requires careful design:** configuration updates, resource creation, form submissions, or operations that cause side effects if run repeatedly.
- **Should not be sent early without adequate protection:** money transfers, placing orders, recording payments, granting permissions, or non-idempotent operations.

If optimizing an operation that has side effects, the application needs duplicate-handling protection at the business layer, such as:

- A unique idempotency key for each logical request.
- Storing processing status by request ID and returning the previous result upon receiving a duplicate.
- Checking permissions and business preconditions before applying changes.
- Not treating the TFO cookie or source IP address as proof of user authentication.

Even for read requests, the server should still cap early data size, validate syntax, and avoid performing expensive work before appropriate connection state is established. TFO is a transport optimization, not an application security boundary.

## 8. TFO and TLS 1.3 0-RTT Are Two Different Mechanisms

TCP Fast Open operates at the TCP layer. It allows TCP data to be carried in SYN and optionally passed upward early when accepted by the server.

TLS 1.3 0-RTT (early data) operates at the TLS layer. It allows a client holding appropriate session state to send part of its application data protected by early-data keys during the TLS handshake, before the TLS handshake completes.

The two mechanisms address latency at two different layers:

| Mechanism | Layer | Main Requirement | Risks to Note |
|---|---|---|---|
| TCP Fast Open | TCP / transport | TFO supported and client holds valid cookie | SYN payload can be replayed; requires safe duplicate handling |
| TLS 1.3 0-RTT | TLS / security | Appropriate session state or PSK and server allows early data | Early data carries replay risk; application must restrict operations |

TFO does not replace TLS, does not encrypt the payload itself, and does not authenticate users. TLS 0-RTT does not replace the TCP handshake when running over TCP. The two mechanisms can be deployed independently; when combined, both layers and each layer's replay policy must be clearly understood.

## 9. Observing TFO with Tools

### 9.1. Checking Configuration on Linux

On Linux, you can view kernel TFO support status with:

```bash
sysctl net.ipv4.tcp_fastopen
```

The value is a bitmask representing roles or modes supported by the kernel. The exact meaning of each bit depends on the Linux version; consult the documentation for the running kernel before changing it. Having TFO in system configuration does not prove applications are using it.

Applications must also use the appropriate socket API to request TFO on the client or server side. How APIs are enabled and used varies across operating systems and frameworks. Do not change system configuration on production machines solely based on a value found in an example.

### 9.2. Observing in Wireshark

In Wireshark, select a SYN or SYN-ACK and expand TCP Options. Look for the **TCP Fast Open** option and inspect:

- Whether the initial SYN requests a cookie.
- Whether SYN-ACK returns a cookie.
- Whether SYN in a subsequent connection resends the cookie and payload.
- Whether the server ACKs the data carried in SYN.
- Whether the connection experiences retransmissions or falls back to a normal SYN.

You can start with a general display filter:

```text
tcp.flags.syn == 1
```

Then check TCP Options and payload length in Packet Details. Specific filter field names for TFO can differ by Wireshark version; use field filters suggested by Wireshark itself if you want to filter that option precisely.

### 9.3. Using tcpdump to Save a Capture

```bash
# Capture SYN and SYN-ACK to TCP port 443 service
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & (tcp-syn|tcp-ack) != 0)'

# Save entire stream to inspect TCP options and payload
sudo tcpdump -nn -i any 'host 198.51.100.10 and tcp port 443' -s 0 -w tfo-check.pcap
```

Open `tfo-check.pcap` in Wireshark to inspect options and payloads. A capture at one point might not reveal all behavior due to offloading, NAT, or capture placement; when needed, compare captures on client and server.

## 10. When Should TFO Be Considered?

TFO may be suitable when an application frequently creates new connections to the same server, requests are small, and they can be handled safely if repeated. Examples include status read queries or data retrieval requests that do not mutate system state.

Before deploying, consider:

1. The fraction of clients holding cookies and the frequency of repeat connections to the same server.
2. Current RTT and the handshake share of total response time.
3. Support across operating systems, socket libraries, servers, and intermediary devices.
4. Types of requests permitted to be sent early and duplicate-protection capabilities at the application layer.
5. How fallback, retransmissions, connection errors, and actual effectiveness will be monitored.

TFO may yield no clear benefit if clients rarely return, cookies frequently become invalid, connections are long-lived and reused, or latency lies mainly in application processing. Measure against real traffic and roll out in a controlled manner.

## 11. Troubleshooting Workflow When TFO Does Not Work

When early data is expected to be sent yet captures show a standard TCP handshake, check in order:

1. **Verify client requested TFO:** check whether the first SYN has the cookie request option.
2. **Check cookie issuance:** does the server send a cookie in SYN-ACK; if not, check server support and policy.
3. **Check the next connection:** does the client resend the cookie in SYN and include early payload?
4. **Check server side:** is the cookie accepted, does the server accept early data and pass it up to the application?
5. **Check intermediary devices:** compare captures on both sides to see if SYN with payload is dropped or modified in transit.
6. **Observe fallback:** inspect retransmissions and subsequent SYNs to determine whether the TCP stack fell back to a normal connection.
7. **Evaluate application:** confirm early requests can be processed repeatedly safely and have idempotency mechanisms if needed.

| Symptom | Possibilities to Check |
|---|---|
| SYN requests cookie but SYN-ACK returns no cookie | Server lacks support, TFO disabled, or policy withholds cookies |
| Client holds cookie yet next SYN carries no cookie | Application or TCP stack did not request TFO for this connection |
| SYN has cookie and payload yet server does not ACK data portion | Cookie rejected, server declines early data, or intermediary device interfered |
| Retransmission followed by normal handshake succeeding | Fallback may have occurred; inspect path and TFO support |
| TFO works yet request is processed twice | Check replay, retries, and application idempotency mechanism |

## 12. Common Misconceptions

- **“TCP Fast Open skips the three-way handshake.”** TFO still requires SYN, SYN-ACK, and ACK; it allows sending data early inside SYN.
- **“Having a cookie means the client is logged in.”** A TFO cookie assists with checking source address reachability, not user authentication.
- **“The cookie prevents all replays.”** The cookie does not guarantee a SYN payload is processed only once.
- **“All application data should be sent in SYN.”** Send early only data that can be handled safely if repeated and within permitted limits.
- **“Enabling TFO in the kernel makes every application use it automatically.”** The application and socket API must request the feature; the server and path must also support it.
- **“TFO replaces TLS 0-RTT.”** TFO operates in TCP; TLS 0-RTT operates at the TLS layer and has its own requirements.
- **“Seeing no payload in SYN proves the network blocks TFO.”** The client might not have a cookie yet or the application might not have requested early sending.

## 13. Key Points to Remember

TCP Fast Open reduces data-sending wait time by allowing a client with a valid cookie to carry application data inside SYN. The server validates the cookie and can pass the data to the application before the handshake completes. The first connection is typically used to request and receive a cookie; subsequent connections can send early data.

TFO retains the TCP handshake and can fall back to standard connection setup when unsupported or non-functional. Cookies are not authentication credentials and do not eliminate replay risk. Use TFO only for suitable requests, design idempotency for operations with side effects, and verify effectiveness with packet captures and real latency metrics.
