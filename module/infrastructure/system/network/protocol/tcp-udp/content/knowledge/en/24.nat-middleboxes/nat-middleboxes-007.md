# TCP-Terminating Proxies Splitting a Path into Multiple Connections

A TCP proxy can sit between a client and a server, accept a TCP connection from the client, and open another TCP connection to the backend server. The proxy is a TCP endpoint on both sides: it completes a handshake with the client, establishes its own handshake with upstream, receives bytes from the first connection, and forwards bytes over the second connection.

Consequently, a communication session that a user perceives as a single client–server path actually consists of two independent TCP connections:

1. **Client ↔ Proxy:** client-side TCP leg.
2. **Proxy ↔ Server:** upstream TCP leg.

The two legs have separate sequence numbers, ACKs, retransmissions, congestion windows, receive windows, socket buffers, and connection-closure states. An ACK on the client leg only confirms that the proxy's TCP stack accepted the bytes; it does not prove that the backend server received or processed those bytes.

This model is the foundation of reverse proxies, load balancers, API gateways, service mesh sidecars, and many middleboxes. It lets the proxy select backends, terminate TLS, enforce policies, and observe traffic. In return, the proxy becomes an additional processing point and failure domain; timeouts, buffering, retries, and forwarding client identity must be designed carefully.

## 1. One logical path, two TCP connections

When a client connects directly to a server, the two TCP endpoints are the client and the server. When a TCP-terminating proxy sits in between, the proxy creates two connected sockets:

~~~mermaid
flowchart LR
    C["Client"] <-->|"TCP leg A<br/>handshake, ACK, retransmission"| P["TCP proxy"]
    P <-->|"TCP leg B<br/>handshake, ACK, retransmission"| S["Backend server"]
~~~

The proxy performs these general tasks:

1. Create a listening socket and wait for clients.
2. Accept a TCP connection from the client.
3. Select a backend based on configuration or request information.
4. Create an upstream socket and connect to the backend.
5. Read bytes from one leg and enqueue them for sending on the other leg.
6. Monitor readiness, errors, timeouts, and closure states on both legs.
7. Close or half-close each leg according to policy.

A proxy may forward bytes without understanding application protocol content, or it may parse HTTP, TLS metadata, or custom protocols to make decisions. Deeper application awareness enables richer routing while also making the proxy dependent on protocol formats and versions.

## 2. Two independent handshakes

The client only performs a TCP handshake with the proxy. The proxy performs a separate handshake with the backend. The two handshakes may occur close together, yet they are not a single end-to-end handshake.

~~~text
Client                    Proxy                    Backend
  |                         |                         |
  |--- SYN ---------------->|                         |
  |<-- SYN-ACK -------------|                         |
  |--- ACK ---------------->|                         |
  |                         |--- SYN ---------------->|
  |                         |<-- SYN-ACK -------------|
  |                         |--- ACK ---------------->|
  |                         |                         |
  |==== TCP leg A ==========|==== TCP leg B ==========|
~~~

The proxy may accept the client first and connect upstream afterward. Between those two operations, the client-side connection already exists while the upstream connection is not yet ready. The proxy must limit connections waiting on backends and apply timeouts to avoid holding excessive resources.

If the backend connect fails, the proxy can close the client leg or return an application-layer error if the protocol allows. A successful TCP handshake on the client leg does not guarantee the backend is operational.

## 3. ACKs are no longer end-to-end confirmation

When the proxy receives data from the client, the proxy's TCP stack can ACK those bytes even before the proxy sends them to the backend. This happens because the proxy is the legitimate TCP receiver on the client leg.

~~~text
Client                  Proxy                  Backend
  |                       |                       |
  |--- request bytes ---->|                       |
  |<-- TCP ACK ------------|                       |
  |                       |--- request bytes ---->|
  |                       |                       |
  |                       |<-- backend ACK --------|
  |                       |                       |
~~~

ACKs on the two sides have separate meanings:

- ACK the client receives from the proxy: bytes were accepted by the proxy's TCP stack per TCP rules.
- ACK the proxy receives from the backend: bytes were accepted by the backend's TCP stack.
- Neither TCP ACK proves the backend application committed the transaction or finished business processing.

If business confirmation is needed, the application protocol requires its own response/acknowledgment, such as an HTTP response or a confirmation message carrying a transaction ID.

This is critical during diagnostics: a client-side packet capture may show the entire request was ACKed, while the backend has not received the request because the proxy is buffering, upstream connect is stalled, or the proxy cannot write data.

## 4. TCP state and congestion control are separated

Each leg maintains its own TCP state. For example:

| Property | Client–Proxy | Proxy–Backend |
|---|---|---|
| Source/destination tuple | Client and proxy address | Proxy address and backend |
| Initial sequence number | Separate | Separate |
| Estimated RTT | Client-to-proxy path | Proxy-to-backend path |
| Congestion window | Separate | Separate |
| Receive window | Separate | Separate |
| Retransmission timer | Separate | Separate |
| Send/receive buffers | Leg A socket | Leg B socket |
| TCP close state | Independent | Independent |

The proxy may receive data fast from the client while sending slowly to the backend. Data then accumulates in the proxy's queues. Conversely, the backend may return data fast while the client reads slowly, growing the return-direction queue.

TCP flow control on leg A does not directly control leg B. The proxy can apply application-layer backpressure: stop reading from leg A when the output queue reaches a threshold, letting leg A's receive buffer fill so TCP advertises a smaller receive window to the client. This is how pressure propagates backward through a proxy, yet it must be implemented properly with queue limits.

Congestion control is also independent. One leg may suffer packet loss and shrink its cwnd while the other leg performs fine. The proxy cannot infer end-to-end quality solely from one leg's RTT or retransmissions.

## 5. Proxy buffering and backpressure

A proxy typically has an input buffer and an output queue for each direction:

~~~text
Client -> [socket A receive]
             |
             v
        [proxy input buffer]
             |
             v
        [proxy output queue]
             |
             v
        [socket B send] -> Backend

Backend -> [socket B receive]
             |
             v
        [proxy input buffer]
             |
             v
        [proxy output queue]
             |
             v
        [socket A send] -> Client
~~~

A proxy design needs limits on:

- Bytes queued to send per connection.
- Total buffered bytes for a single client.
- Total buffer memory across the entire proxy.
- Concurrent connections and connections actively connecting upstream.
- Time a request or chunk sits waiting.

If the proxy keeps reading from the client while the backend writes slowly, the output queue can grow unboundedly. Upon reaching a high-water mark, the proxy should pause reading from the source socket. When the queue drains to a low-water mark, the proxy resumes reading.

High-water/low-water hysteresis prevents rapid toggling around a single threshold. When a proxy handles many connections on an event loop, ensure a continuously sending client cannot starve CPU or exhaust memory.

## 6. Reverse proxy and forward proxy

The two common proxy models differ in placement and who they serve:

| Model | Who Typically Configures / Uses It? | Where Does the Proxy Connect? |
|---|---|---|
| Forward proxy | Client or client-managing organization | Destinations the client wants to reach |
| Reverse proxy | Service owner | Backends managed by the service |

### Forward proxy

A forward proxy represents clients when accessing external servers. It can enforce access policies, URL filtering, caching, user authentication, or egress control.

~~~text
Client -> Forward proxy -> Internet service
~~~

Clients are usually aware of the proxy and configure its address or use organizational discovery mechanisms.

### Reverse proxy

A reverse proxy sits in front of one or more backends and represents the service:

~~~text
                   +--> Backend A
Client -> Proxy ---+--> Backend B
                   +--> Backend C
~~~

A reverse proxy can choose backends by hostname, path, headers, cookies, hashes, health check status, or load-balancing algorithms. Clients typically know only the reverse proxy's public address.

Products like Nginx, HAProxy, Envoy, and some load balancers can run in multiple modes. Distinguish a TCP-terminating proxy mode from packet-forwarding or pass-through modes.

## 7. How do TCP proxies, NAT, and packet forwarding differ?

NAT modifies addresses or ports in IP/transport headers and maintains mappings so return packets return to the right endpoint. Standard NAT does not become a TCP endpoint on both sides and does not create two independent TCP sequence spaces.

A TCP-terminating proxy creates a separate TCP socket on each side. It receives bytes on one connection and sends bytes over the other. Therefore, a proxy can:

- Change the target backend after receiving a request.
- Terminate and re-establish TLS.
- Apply application-layer timeouts or request limits.
- Log requests/responses when decryption is possible and permitted.
- Perform retries or switch backends per policy.

Some devices broadly called load balancers or middleboxes may use NAT, direct server return, TCP proxying, or combinations. A product name alone is insufficient to know whether TCP termination happens; inspect the actual mode and configuration.

## 8. TLS termination and TLS passthrough

TCP termination and TLS termination are two separate concepts:

- **TCP termination:** the proxy terminates the client-side TCP connection and opens an upstream TCP connection.
- **TLS termination:** the proxy participates in the TLS handshake, decrypts client-side TLS data, and may open a new TLS session to the backend.

### TLS termination at the proxy

~~~text
Client == TLS session A ==> Proxy == TLS session B ==> Backend
             (TLS A)                  (TLS B)
~~~

The proxy is the TLS endpoint for session A. If the proxy re-encrypts to the backend, session B has its own keys, certificates, and handshake. The proxy can read HTTP or application data after decryption.

This creates two encryption domains and two verification points. Backend certificate verification, hostnames, trust stores, TLS versions, and cipher policies must be configured properly. If the proxy does not verify backend identity, encrypting leg B does not by itself protect against connecting to a rogue backend.

### TLS passthrough

A proxy can still terminate TCP on both sides while forwarding TLS payloads intact without decrypting:

~~~text
Client == TLS handshake/data over TCP leg A ==> Proxy
                                                |
Client <============= end-to-end TLS payload over leg B =====> Backend
~~~

In this case, the proxy is not a TLS endpoint. It simply forwards TLS bytes between two TCP connections. The proxy can inspect information outside the TLS payload, such as destination address or certain handshake metadata if configured, yet cannot read encrypted application content.

Some products offer TCP pass-through or TLS passthrough modes; determine precisely whether the proxy decrypts TLS or merely forwards bytes.

## 9. HTTP proxy headers and source address identity

When a reverse proxy opens an upstream TCP connection, the backend usually sees the proxy's IP address as the TCP-layer peer. The original client address does not automatically appear in the backend's TCP connection.

For HTTP, proxies can pass client info via headers:

- **Forwarded:** standardized header carrying pre-proxy node/host/proto information.
- **X-Forwarded-For:** common convention carrying the chain of client/proxy addresses.
- **X-Forwarded-Proto:** client-side scheme, such as http or https.
- **X-Forwarded-Host:** host requested by the client.

Backends should trust these headers only when requests arrive from trusted proxies. If a backend accepts direct connections from the Internet and trusts any X-Forwarded-For header, clients can spoof addresses. Edge proxies must strip or overwrite client-supplied headers per policy before adding the observed value.

### PROXY protocol

For non-HTTP TCP protocols, some proxies can prepend the **PROXY protocol** before the application payload to pass original source/destination addresses. The backend must be explicitly configured to parse this header.

PROXY protocol does not authenticate the proxy by itself. Only enable accepting this header on listeners where the network permits only trusted proxies to connect; if arbitrary clients can send spoofed headers, address information can be forged.

Do not inject PROXY protocol into a standard backend listener that does not support it, because header bytes will be misinterpreted as application data.

## 10. Timeouts and retries across the two legs

Proxies must manage several timeout types:

- Client connect timeout: time allowed for the client TCP handshake to finish.
- Upstream connect timeout: time the proxy waits to connect to the backend.
- Idle timeout: time without data before the proxy closes the connection.
- Read/write timeout: time waiting for data or write readiness.
- Request/response timeout: maximum duration for an application operation.
- Queue timeout: time data can sit waiting in buffers or queues.

Do not apply a single timeout to every request type. A streaming or WebSocket connection can be valid with no payload for long periods; a short API request may require a tighter deadline.

### Retries can cause duplicate execution

If a proxy sends a request to a backend and the upstream connection resets before receiving a response, the proxy may not know whether the backend processed the request. Automatically retrying to another backend can execute the operation twice.

Retries are safe only when protocol and operation semantics permit:

- The request is idempotent or carries an idempotency key properly enforced by the backend.
- The proxy knows the request was not sent yet or the backend definitely has not processed it.
- Retry limits and an overall deadline exist.
- Backoff is used to avoid amplifying backend failures.
- Operations creating transactions or side effects are not retried blindly.

TCP retransmission only repeats segments within the same TCP leg. Proxy retry is an application-layer action that can generate a new request and is not guaranteed safe by TCP.

## 11. Half-close and connection teardown

TCP allows closing one direction while the other remains active. A client can finish sending a request, call shutdown(SHUT_WR) to send FIN, and keep waiting for the response.

The proxy should propagate this state sensibly:

1. Client half-closes its send direction.
2. Proxy reads all remaining bytes arriving from the client.
3. Proxy flushes all bytes remaining in the upstream output queue.
4. Proxy calls shutdown(upstream_fd, SHUT_WR) to signal EOF to the backend.
5. Proxy continues reading responses from the backend and sending them to the client.
6. Once the response direction completes, the proxy closes the remaining sockets.

If the proxy calls close() on both sockets as soon as it sees FIN from one side, valid responses can be truncated. If the proxy holds sockets indefinitely after one side closes, resources can leak. Both directions' states must be managed separately.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant B as Backend
    C->>P: Request bytes
    C-->>P: FIN (client half-close)
    P->>B: Flush request bytes
    P-->>B: FIN (upstream write shutdown)
    B->>P: Response bytes
    P->>C: Response bytes
    B-->>P: FIN
    P-->>C: FIN
~~~

## 12. Keepalive, idle timeouts, and NAT

TCP keepalive can help detect some unresponsive peers, yet it is not an application heartbeat and does not guarantee the backend is still processing requests. Proxies may also enforce separate idle timeouts on each leg.

NAT and stateful firewalls can delete mappings or state when a connection has no traffic for a long time. If the proxy keeps one leg alive while the other leg hits a middlebox timeout, the two sides can hold different views of connection state.

For long-lived connections:

- Choose keepalives/heartbeats according to requirements and middlebox limits.
- Ensure heartbeats are meaningful at the application layer if you need to know the service is still healthy.
- Align proxy idle timeouts consistently with upstream and downstream timeouts.
- When one leg is detected dead, release the other leg and report an error per protocol.
- Do not send heartbeats so frequently that they create unnecessary load.

## 13. Proxies can alter performance characteristics

Because a proxy terminates TCP, the client does not directly see the backend's RTT and congestion state. The proxy can mask some backend network fluctuations, yet can also introduce extra queueing and processing.

Performance factors:

- An extra processing hop and extra buffer copy.
- Two TCP handshakes instead of one.
- TLS termination and encryption/decryption consuming CPU.
- Buffering increasing latency if the proxy reads ahead faster than the backend processes.
- An overloaded proxy becoming a shared bottleneck for multiple backends.
- Connection pooling and multiplexing reducing upstream connection counts while adding queueing and failure correlation.

Proxies should enforce buffer limits and backpressure. When the backend is slow, the proxy should slow down client reads rather than buffering unboundedly. For large responses, limits should also apply in the backend-to-client direction.

## 14. Observing and diagnosing both TCP legs

When investigating failures through a proxy, inspect both sides:

| Observation | Client–Proxy Leg | Proxy–Backend Leg |
|---|---|---|
| TCP peers | Client and proxy | Proxy and backend |
| Handshake | Client connects to proxy | Proxy connects to backend |
| RTT | Client–proxy latency | Proxy–backend latency |
| Retransmissions | Packet loss on leg A | Packet loss on leg B |
| Window | Proxy's receive window to client | Backend's receive window to proxy |
| Close/reset | FIN/RST between client and proxy | FIN/RST between proxy and backend |
| Queues | Client-side input/output queues | Upstream-side input/output queues |

Some tools:

~~~bash
# Inspect sockets and TCP state on Linux
ss -tnpi

# Capture TCP between client and proxy on the right interface
sudo tcpdump -ni eth0 'tcp'

# Capture TCP on the backend-facing interface
sudo tcpdump -ni eth1 'tcp'
~~~

Interface names are examples. If both legs traverse the same interface, filter by address/port to distinguish them. When the proxy runs inside a container or network namespace, capture in the right namespace or corresponding host interface.

Proxy logs should record:

- Per-connection ID and end-to-end request correlation ID.
- Observed client address and selected backend.
- Timestamps for accept, upstream connect, and request start/end.
- Bytes received/sent on each leg.
- Queue occupancy and queue wait time.
- Timeouts, resets, retries, and close reasons.
- TLS handshake results if the proxy terminates TLS.

Do not log sensitive payloads without proper requirements and controls.

## 15. Real-world scenarios

### Reverse proxy accepts request yet backend does not see it

The client sends a request and receives a TCP ACK from the proxy. The proxy fails to connect to the backend due to an upstream connect timeout. Client-side packet capture shows bytes were ACKed, while the backend never sees the request. Check upstream connection state and connect timeout logs.

### Slow backend causes client to hang

The proxy reads requests quickly from the client while the backend processes slowly. The backend-facing output queue grows. Without proxy backpressure, memory climbs; with backpressure, the client may see its receive window shrink or sends block. Inspect proxy queues and backend processing times.

### TLS certificate valid at proxy yet wrong at backend

The client validates the reverse proxy's TLS certificate successfully. The proxy connects over TLS to the backend without properly verifying hostname/certificate. A secure client-facing connection does not automatically guarantee secure upstream TLS. Configure trust and hostname verification for leg B.

### Client IP in backend logs is always the proxy IP

This is normal behavior when the proxy opens a new TCP connection. If the backend needs the client address, use HTTP headers or PROXY protocol under trusted configuration. Do not treat headers sent by untrusted sources as verified identity.

### Request processed twice after timeout

The proxy sends a request, the backend executes side effects, and the response is lost or the upstream connection resets. The proxy retries the request to another backend and repeats the operation. Idempotency keys, method/semantics-aware retry policies, and overall deadlines are needed.

## 16. Common misconceptions

- **A TCP proxy merely forwards the same TCP connection:** incorrect for a TCP-terminating proxy; it creates two independent TCP connections.
- **An ACK from the proxy proves the backend received the request:** incorrect. That ACK belongs to the client–proxy leg.
- **Client and backend use the same sequence numbers:** incorrect. Each leg has its own sequence space.
- **Congestion windows on the two legs are identical:** incorrect. Each TCP connection has separate congestion control state.
- **TCP termination implies TLS termination:** incorrect. A proxy can terminate TCP yet pass TLS payloads through intact.
- **NAT is always a TCP proxy:** incorrect. Standard NAT rewrites tuples and maintains mappings; a TCP proxy is a TCP endpoint on both sides.
- **The backend automatically knows the original client IP:** incorrect when the proxy opens an upstream connection; the backend usually sees the proxy's address.
- **Upstream retries are always safe:** incorrect. The backend may have already executed side effects before the response was lost.
- **FIN from the client means closing both sockets immediately:** incorrect. FIN closes only one direction; the proxy may need to half-close upstream and keep forwarding responses.
- **Client-side RTT represents RTT to the backend:** incorrect. The two legs have independent RTTs and congestion states.
- **Successful client-to-proxy TLS ensures the proxy verifies the backend:** incorrect. Upstream TLS requires separate trust and hostname verification.

## 17. Key takeaways

- A TCP-terminating proxy acts as a TCP endpoint on both sides and creates two independent TCP connections.
- Both legs have separate handshakes, sequence numbers, ACKs, retransmissions, RTTs, congestion windows, receive windows, and buffers.
- An ACK the client receives from the proxy only confirms the proxy received bytes on the client-facing TCP leg; it does not confirm backend processing.
- Proxies transfer bytes between sockets using input buffers and output queues; memory bounds and backpressure are required.
- Reverse proxies represent backends/services; forward proxies represent clients.
- TCP termination and TLS termination are distinct concepts. TLS passthrough can preserve encrypted payloads even while TCP is terminated at the proxy.
- Backends usually see the proxy's IP; HTTP forwarding headers or PROXY protocol must be configured and trusted properly.
- Timeouts and retries across the two legs are proxy policies; retries can cause duplicate side effects.
- Half-close must be propagated in the right direction; FIN from one side does not automatically mean closing both legs.
- NAT, packet forwarding, and TCP proxies are distinct mechanisms; identify the middlebox's actual operating mode.
- Diagnostics must inspect both client–proxy and proxy–backend legs, including handshakes, RTT, retransmissions, queues, timeouts, and FIN/RST.

When an application traverses a TCP proxy, treat client-facing and upstream legs as two separate connections. Read ACKs, RTTs, retransmissions, and errors per leg; inspect proxy queues and backpressure; verify TLS and client identity at each boundary. This mindset separates client–proxy network issues, proxy issues, proxy–backend issues, and backend business logic errors.
