# Handshake Succeeds but Data Transfer Fails

## Lesson Objectives

After this lesson, you will be able to:

- Explain why a successful TCP three-way handshake does not prove that the application can exchange data.
- Distinguish an established TCP state from application-protocol readiness.
- Trace data from `send()`/`write()` calls through socket buffers, the TCP stack, the network, and the receiving socket.
- Recognize causes such as the application not sending yet, the server not calling `accept()`/reading, a zero receive window, congested queues, incomplete TLS, or middlebox interference.
- Read sequence numbers, ACKs, windows, retransmissions, FIN, and RST in packet captures.
- Use `ss`, `tcpdump`, Wireshark, and application logs to isolate the fault.
- Build a two-ended diagnostic workflow without mistaking application bugs for network link errors.

## 1. What Does a Successful TCP Handshake Prove?

The TCP three-way handshake establishes connection state between two TCP endpoints. The client sends a SYN, the server returns a SYN-ACK, and the client sends an ACK. Once the handshake completes, both TCP stacks can exchange data over the established connection.

A successful handshake shows that at that moment:

- The client was able to send a SYN to an endpoint capable of responding.
- A server-side TCP stack or a representative device replied with a SYN-ACK.
- The client received the SYN-ACK and sent the ACK completing the handshake.
- Basic TCP parameters such as initial sequence numbers, MSS, and certain TCP options were negotiated according to both sides' capabilities.

The handshake **does not prove** that:

- The server-side application process has accepted the connection or is healthy.
- The server application has read data from the socket.
- Application-layer protocols have finished their own handshakes, such as TLS or authentication.
- The request is properly formatted, targets the right logical port, or will be processed successfully.
- The network path will not drop packets after the handshake.
- The client and server can transfer data at the desired throughput.

A load balancer, proxy, or kernel can complete the TCP handshake before the request ever reaches the application backend. Therefore, you must distinguish an established TCP connection from a ready application session.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant S as TCP server / endpoint
    participant A as Server application
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: TCP connection in ESTABLISHED state
    Note over S,A: Application may still not have accepted, read, or become ready
    C->>S: Application data
    alt Application reads and processes
        S->>A: Bytes delivered via socket
        A-->>C: Application protocol response
    else Application or path issue
        Note over C,A: Data may wait, be dropped, reset, or time out
    end
~~~

## 2. Distinguishing a TCP Connection from Application Readiness

A TCP connection is a bidirectional byte stream. TCP does not know whether the bytes are an HTTP request, a control command, a game message, or a TLS record. After the handshake, both applications still have to agree on protocol, framing, encoding, and session state.

For example, an HTTPS client can complete the TCP handshake to port 443 without sending an HTTP request yet. Before HTTP, the client and server must complete the TLS handshake. If the TLS certificate is invalid, cipher suites are incompatible, or one side stops sending TLS messages, TCP can remain in the ESTABLISHED state for a period of time.

Layers to inspect in order:

| Layer | Diagnostic question |
|---|---|
| TCP handshake | Did SYN, SYN-ACK, and ACK complete? |
| TCP data transfer | Are there segments carrying payload? Do sequence/ACK numbers advance? |
| Socket API | Did the application call `send()`/`write()` and can it read bytes? |
| TLS or protocol handshake | Did TLS/STARTTLS/authentication complete? |
| Application framing | Are headers, length prefixes, delimiters, or message IDs valid? |
| Application processing | Did the request reach a worker and get processed? |

Do not conclude "the network is not transferring data" simply because the application receives no response. The client might not have sent the request, the server might be waiting for missing bytes, the parser might be waiting for a delimiter, or the application might have received it without replying yet.

## 3. Start from Both Sides of the Application

Before analyzing packets, verify that both processes actually perform I/O operations.

### Client Side

Record the following milestones with request IDs and timestamps:

1. Start of connect and when connect completes.
2. Start of TLS or application handshake, if any.
3. Timestamp when the application calls `send()`/`write()`.
4. Number of bytes accepted by the write call; handle partial writes if the API can write partially.
5. Timestamp when waiting for a response begins and the timeout applied.
6. Actual bytes read, EOF, reset, or timeout.

A successful `send()` call usually only means the data was accepted into the socket or runtime buffer; it does not prove that packets left the NIC, that the server received them, or that the business logic finished processing.

### Server Side

Check:

- Is the listener bound to the right address/port?
- Did the server `accept()` the new connection, or did only the TCP stack complete the handshake?
- Was the accepted socket handed off to a worker?
- Did the worker call `read()`/`recv()`?
- Is the parser waiting for a complete header or payload according to framing?
- Is the work queue, thread pool, or event loop blocked?
- Did the server send a response, and were all response bytes written to the socket?

Logs should record local/remote endpoints, connection ID, request ID, byte count, and close reason. Avoid logging entire sensitive payloads just for diagnostics.

## 4. Check Whether There Is TCP Payload After the Handshake

Open the packet capture and filter for the exact TCP flow. After the handshake, look for segments with payload (`tcp.len > 0`). If you see only SYN, SYN-ACK, ACK and no payload, the application may not have sent data yet, may be waiting for another protocol step, or the log/capture may have selected the wrong interface.

If you see the client sending payload:

- Check whether sequence numbers increase by the number of bytes sent.
- Check whether the server ACKs those bytes.
- Check whether ACKs advance or repeat the same value.
- Check whether the server sends payload back.
- Check for retransmissions, duplicate ACKs, zero window, and RST.

If you see the server ACKing the payload yet the application does not respond, this shows the server-side TCP stack received the data into its TCP scope. It does not prove the process read or processed the bytes. Inspect the socket receive queue, scheduling, parser, and workers.

Useful Wireshark display filters:

| Filter | Purpose |
|---|---|
| `tcp.stream == 0` | Isolate a specific TCP stream. |
| `tcp.len > 0` | Show only segments with TCP payload. |
| `tcp.flags.syn == 1` | View SYN/SYN-ACK in the handshake. |
| `tcp.analysis.retransmission` | Find retransmissions identified by Wireshark. |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs. |
| `tcp.analysis.zero_window` | Find zero receive window announcements. |
| `tcp.flags.reset == 1` | Find TCP RST. |
| `tcp.flags.fin == 1` | Find FIN when one side closes its send direction. |

Field names or analysis flags may vary across Wireshark versions. If a filter is unrecognized, select a packet and inspect the fields in the TCP dissection tree.

## 5. Cause 1: The Application Has Not Sent Data Yet

A TCP socket can be in the ESTABLISHED state while the client has not called `send()` or `write()`. This commonly happens when:

- The application is waiting for a user or another event.
- The TLS handshake or authentication has not finished.
- The client is waiting for a token, secondary DNS lookup, service discovery, or a response from another protocol.
- Application logic is deadlocked or the worker has not been scheduled.
- Data has been generated but sits in a framework buffer without being flushed per the framework's mechanism.

Check logs immediately before and after the write call. If there is no write call and the capture shows no payload, the TCP stack has no application data to transmit. Focus on the client's state machine and threads instead of investigating retransmissions.

With Java `OutputStream`, `flush()` pushes buffered stream data down to the underlying layer, which is not a TCP ACK. With async libraries, check write completion callbacks and internal queues; enqueueing a message does not guarantee the message has been written to the socket.

## 6. Cause 2: Server Has Not Accepted or Has Not Read

The TCP handshake can complete in the kernel before the server process calls `accept()`. A connection may sit in the accept queue for a while. If the server is overloaded, the backlog is full, or the process is stalled, the client may see connect succeed while the request is not processed in time.

After accepting, the server may fail to read the socket because:

- The worker pool is out of threads or the task queue is full.
- The event loop did not register or handle `OP_READ`.
- A thread is blocked on a lock, other I/O, or long-running business logic.
- The application is waiting for a complete frame while the client has not sent enough bytes.
- The socket receive buffer is full or the application reads slowly.

On Linux, inspect listeners and connections:

~~~bash
ss -ltnp
ss -tnp state established
~~~

In `ss` output, a listener can show its active accept queue and backlog limit in the respective columns; exact details depend on version. Also check server logs, thread dumps, and worker metrics. Do not infer that the process has handled a request solely because `ss` shows `ESTABLISHED`.

## 7. Cause 3: Framing Leaves One Side Waiting for Missing Bytes

TCP does not preserve message boundaries. Suppose a client sends a 4-byte length-prefix header declaring a 1,000-byte payload. If the client sends only 600 bytes and stops, the server may have ACKed all 604 bytes received so far while the parser still waits for the remaining 400 bytes.

In this case:

- The TCP handshake succeeds.
- Data packets reach the server and are ACKed.
- The TCP connection may remain in ESTABLISHED.
- The server application does not reply because the frame is incomplete.

Common framing bugs:

- Both sides use different byte orders when reading the length.
- One side counts the header in the length while the other counts only the payload.
- Wrong charset or delimiter prevents the parser from finding the end marker.
- The client sends the header but fails to send the full body.
- The parser reads once and assumes it received the entire frame.
- An invalid length causes the parser to allocate too much memory or wait forever.

Set frame size limits, read deadlines, and inspect parser state. With NIO, preserve unprocessed bytes using `compact()` or an equivalent buffer method; do not `clear()` when a frame is incomplete.

## 8. Cause 4: Receive Window Is Zero or Too Small

TCP flow control uses the receive window for the receiver to advertise how much new data it can accept. If the receiving application is slow and the receive buffer fills up, the receiver can advertise a **zero window**. The sender must pause sending new data until the receiver reopens the window, aside from probes per TCP rules.

Symptoms:

- Wireshark shows `TCP Window Full` or `ZeroWindow`/`Window Update` depending on the scenario.
- The receiver advertises a window of 0.
- The sender stops transmitting new payload or sends periodic zero-window probes.
- The receiving application does not read from the socket or reads too slowly.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: TCP data
    R-->>S: ACK, Window = 0
    Note over S: Pause sending new data
    S->>R: Zero-window probe (when needed)
    R-->>S: Window Update, Window > 0
    S->>R: Resume sending data
~~~

This usually indicates that the receiver is not consuming data fast enough and the socket buffer or receiving application is backed up. Check the receive queue, processing threads, GC pauses, CPU saturation, and backpressure. Do not simply increase socket buffers while ignoring why the application reads slowly; a larger buffer may only delay when the stall appears.

## 9. Cause 5: Congestion, Packet Loss, or Retransmission

TCP congestion control limits the amount of data in flight to avoid overloading the network path. When packets are lost or congestion signals appear, the sender may shrink its congestion window and retransmit necessary data. As a result, an established connection may transfer very slowly or temporarily make no progress.

Check:

- Retransmissions and fast retransmissions.
- Duplicate ACKs or SACK blocks if negotiated.
- Unusually high RTT or large jitter.
- Congestion window and bytes in flight if exposed by tools/endpoints.
- Packet loss on interfaces, NICs, routers, or wireless links.
- Pacing, shaping, or QoS limiting throughput.

A sender-side packet capture showing retransmissions does not by itself prove the original packet was lost on the network; the receiver capture might have missed packets due to capture drops. Compare both ends and check the capture tool's drop counters.

If the handshake succeeds but payload segments are continuously retransmitted, inspect the post-handshake network path, MTU/PMTUD, firewalls, and intermediate devices. Do not test only port reachability, since small SYN/SYN-ACK packets can pass while data packets are handled differently.

## 10. Cause 6: TLS or Application Protocol Has Not Completed

With HTTPS, the TCP handshake is only the first step. The client proceeds with the TLS handshake to authenticate the server, negotiate ciphers/keys, and establish data protection. If the TLS handshake stalls, TCP may still be established while no HTTP request is sent yet.

Possible causes include:

- The server stops sending the next TLS handshake message.
- Certificate, hostname, or trust chain is invalid.
- Client and server share no common cipher suite or TLS version.
- A middlebox blocks or corrupts TLS records.
- The server requires a client certificate that the client does not provide appropriately.
- A TLS inspection proxy or load balancer is misconfigured.
- MTU/PMTUD drops a packet carrying a large TLS handshake message, leading to retransmissions or timeout.

In Wireshark, TLS handshake metadata can be observed when packets are dissected, though TLS payloads are encrypted once keys are active. Use client/server TLS logs or TLS key logs in authorized environments to decrypt when needed. Do not conclude TLS succeeded solely from TCP ACKs.

For other protocols, there may be an application greeting, STARTTLS, authentication, protocol version negotiation, or subscription step. Pinpoint the exact bytes/messages each side is waiting for.

## 11. Cause 7: Firewall, NAT, Proxy, or Load Balancer Treats Data Differently from Handshake

Some middleboxes apply different policies to SYN packets and data packets. For example:

- A load balancer completes the TCP handshake on the frontend while the backend connection has not been established or the backend is unhealthy.
- A firewall permits connection setup, but an inspection/signature rule blocks payload based on application-layer policy.
- A NAT mapping changes or expires after an idle period.
- A proxy requires separate TLS or authentication before forwarding requests.
- MTU or fragmentation causes large data packets to be dropped even though small SYN/SYN-ACK packets pass.
- A device's state table overflows and begins dropping new or flow packets.

In an L7 proxy model, there are two independent TCP connections: client-to-proxy and proxy-to-backend. A handshake on the client side does not prove the backend handshake succeeded. Capture/log on both frontend and backend or inspect load balancer metrics.

Check pre/post-NAT tuples, backend health, connection pools, idle timeouts, firewall counters, and reset/drop logs. When possible, capture on both sides of the suspected device to confirm whether packets pass through.

## 12. MTU, MSS, and Path MTU Discovery

SYN/SYN-ACK packets are typically small, whereas data packets can be significantly larger. Consequently, a handshake can succeed even when data packets are dropped due to MTU, tunnel overhead, or broken Path MTU Discovery (PMTUD).

Symptoms:

- Small requests work, but large payloads hang.
- Some small segments are ACKed, while larger segments are retransmitted.
- ICMP "Fragmentation Needed" in IPv4 or ICMPv6 "Packet Too Big" fails to reach the sender.
- A VPN/tunnel lowers the effective MTU, yet endpoints keep sending oversized packets.

Check the MSS negotiated in SYN, interface/tunnel MTUs, ICMP required for PMTUD, and actual packet sizes. Do not blindly block all ICMP; certain ICMP messages are essential for proper network operation.

If only large payloads fail, perform controlled tests with smaller sizes while capturing at both ends. Do not treat manually lowering MSS as the first fix before identifying the root cause.

## 13. FIN, RST, and Half-Close

A connection can be established and then one side can close its send direction before the application finishes exchanging data. TCP supports half-close: an endpoint sends FIN to signal no more bytes will be sent, while still able to receive data in the opposite direction.

- **FIN:** graceful close of one direction; the peer can read all bytes before the FIN and then receive EOF.
- **RST:** connection reset; usually causes socket operations to fail immediately or discards undelivered application-layer data.
- **EOF:** the application reads the end of the stream in the receive direction; this is an API indication that the peer closed its send direction, not necessarily that the whole connection is closed.

If the handshake succeeds and the server immediately sends FIN/RST, check server logs, policies, protocol validation, and intermediate devices. If the client sends FIN before sending a complete request, the server may terminate the parser per protocol rules or return an error.

## 14. Systematic Diagnostic Workflow

Proceed in order to avoid investigating the wrong layer:

1. **Confirm the right endpoint:** IP, port, protocol, DNS result, route, and interface.
2. **Confirm the TCP handshake:** did SYN, SYN-ACK, ACK complete? Record timestamps and tuple.
3. **Confirm the application sent data:** log write/send calls, byte counts, and flush/enqueue timestamps.
4. **Check payload in the sender capture:** are `tcp.len > 0` segments leaving the interface?
5. **Check payload in the receiver capture:** does the same sequence range arrive at the receiving point?
6. **Check ACKs:** does the receiver TCP stack ACK the data? Is the window 0 or very small?
7. **Check the server application:** accept, read, parser, worker, queue, and response logs.
8. **Check TLS/application handshake:** identify the last message each side sent/received.
9. **Check retransmissions, RST, FIN, MTU, and middleboxes:** correlate captures/logs from both sides.
10. **Run controlled small and large request tests:** helps distinguish framing, MTU, and size-limit issues.
11. **Document evidence-based conclusions:** state the last packet seen at each point, byte counts, ACK state, clock offset, and remaining unknowns.

~~~mermaid
flowchart TD
    A[TCP handshake succeeds] --> B{Payload from client?}
    B -->|No| C[Check client state, TLS/app handshake, write queue]
    B -->|Yes| D{Payload reaches receiver capture?}
    D -->|No| E[Check route, loss, firewall, NAT, MTU, and capture drops]
    D -->|Yes| F{TCP ACK advances?}
    F -->|No| G[Check receiver, loss, zero window, and retransmission]
    F -->|Yes| H{Server application reads it?}
    H -->|No| I[Check socket queue, accept, worker, event loop]
    H -->|Yes| J{Application response generated?}
    J -->|No| K[Check parser, TLS/app protocol, and business logic]
    J -->|Yes| L[Check write queue and response path]
~~~

## 15. Inspection Toolkit

### Linux

~~~bash
# TCP listeners and owning processes
ss -ltnp

# Existing TCP connections
ss -tnp state established

# View detailed TCP info such as RTT, retransmissions, and queues
ss -tinm

# Capture a TCP flow; substitute interface, host, and port for your environment
sudo tcpdump -i eth0 -nn -s 0 'host 203.0.113.20 and tcp port 443' -w flow.pcap
~~~

`ss` displays socket state on the host where the command runs; it does not show state on a NAT or load balancer elsewhere. `tcpdump` only records packets observed by the interface/filter/capture engine. Check packet drop statistics when stopping the capture.

### Windows PowerShell

~~~powershell
Get-NetTCPConnection
Get-NetTCPConnection -State Established
Get-NetTCPConnection -State Listen
~~~

Correlate `LocalAddress`, `LocalPort`, `RemoteAddress`, `RemotePort`, `State`, and `OwningProcess`. Then use the PID to identify the process and check application logs/threads.

### Quick Application-Tool Checks

- `curl -v` helps observe DNS, connect, TLS, and HTTP at the client level; with HTTPS, note which stage stalls.
- `openssl s_client -connect host:port -servername host` can verify the TLS handshake and certificate; use only when the endpoint actually speaks TLS.
- `nc`/`ncat` can test basic TCP connectivity, but does not prove the application protocol works.
- Application logs should record request ID, endpoint, byte count, timeout, and exceptions to correlate with packet captures.

Do not use a single probe command to conclude that the entire path is healthy. For instance, a successful `nc` connect only confirms the TCP handshake, not that the server understands HTTP, TLS, or a custom protocol.

## 16. Example Reading a Timeline

Suppose captures and logs show:

| Relative time | Observation |
|---:|---|
| 0 ms | Client sends SYN. |
| 12 ms | Server returns SYN-ACK. |
| 13 ms | Client sends ACK; TCP connection is established. |
| 14 ms | Client sends 200 bytes of payload. |
| 26 ms | Server returns ACK for 200 bytes. |
| 27 ms | No response payload from server. |
| 5,000 ms | Client reports request timeout. |

Reasonable conclusion from the timeline: the server-side TCP stack ACKed 200 bytes, so the data reached the server TCP endpoint. However, there is no evidence yet that the application process read or processed the request. Inspect the server socket queue, read/parser logs, workers, and application protocol. You cannot conclude an outbound network drop merely from the lack of a response.

Another timeline has SYN/SYN-ACK/ACK, the client sends payload and retransmits multiple times, yet the server does not ACK. In that case, prioritize investigating data packets in transit, firewalls, MTU, capture points, and the receiver host. Both scenarios present the same client symptom, but their root causes lie in different layers.

## 17. Common Misconceptions

- **"Connect succeeded means the service works."** The TCP stack can accept a connection even when the application has not accepted, has not read, or an upper-layer protocol is not ready.
- **"`send()` returning a byte count means the server received it."** It usually only confirms the bytes were accepted into the sender's buffer.
- **"ACK means the application processed the request."** A TCP ACK confirms bytes at the transport layer, not business-logic completion.
- **"No response means the request never reached the server."** The server may have ACKed it while the application hung, the parser waited for a frame, or the worker queue backed up.
- **"Small handshake succeeding proves MTU is right."** Large payloads can hit MTU/PMTUD failures that the handshake avoids.
- **"TCP ESTABLISHED proves NAT/firewall still holds state."** A middlebox may have evicted state while endpoints remain unaware.
- **"Looking only at the client capture is enough."** You need server-side capture or telemetry to know whether packets arrived and were ACKed.
- **"One read receives the full request."** TCP is a byte stream; parsers must handle partial reads and framing.
- **"Zero window is an external network error."** It usually indicates the receiver is not consuming data fast enough; check the application and socket buffers.
- **"`nc` connect succeeding finishes testing the service."** It only tests TCP connect, not TLS or the application protocol.

## Key Takeaways

A successful TCP three-way handshake only proves that two TCP endpoints established connection state at that moment. To find why data cannot flow, trace layer by layer: did the client call write, did payload leave the sender, did the receiver see and ACK it, did the application accept/read/parse it, did TLS or the application handshake complete, and was the response written out? Inspect sequence/ACK numbers, retransmissions, receive window, FIN/RST, MTU, and middleboxes using captures at both ends. Combine packets with socket state, byte counts, request IDs, worker/queue metrics, and application logs. Do not equate TCP ACK with application request processing; draw conclusions strictly up to the last observation point with evidence.
