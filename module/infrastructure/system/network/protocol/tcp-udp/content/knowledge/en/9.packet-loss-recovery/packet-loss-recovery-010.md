# Limits of Reliability When a Connection Breaks

TCP provides a reliable, ordered byte stream **within the scope of an active connection**. TCP detects lost segments, retransmits unacknowledged data, and discards duplicates before delivering the byte stream to the application. However, when a connection resets, times out, or drops, the application may not know exactly how far its last request was received or processed by the server.

This is an important limit of TCP reliability: the transport protocol can recover packet loss inside a connection, but cannot by itself guarantee a business operation completes when the connection breaks mid-flight. To recover safely over a new connection, the application must determine request state, recognize duplicate submissions, and explicitly define retry behavior.

## 1. What Does Reliable TCP Mean Within a Connection?

In an active TCP connection, both endpoints use sequence numbers, ACKs, checksums, and retransmissions to deliver a contiguous, ordered, deduplicated byte stream to the application. If a segment is lost while the connection remains viable, TCP can retransmit the unacknowledged bytes.

That does not mean TCP guarantees every byte reaches its destination under all circumstances. If the network or destination host does not recover before timers and retry policies exhaust, TCP reports an error or closes the connection. Unacknowledged data cannot continue being transmitted using the sequence space of a terminated connection.

| What TCP Can Handle Within a Connection | What TCP Does Not Automatically Guarantee When Broken |
|---|---|
| Detecting lost segments via ACKs or timeouts | Business request completed in the application |
| Retransmitting unacknowledged bytes | Data was read or durably persisted by the application |
| Reordering out-of-order bytes | A request executes exactly once across multiple connections |
| Discarding duplicate data by sequence number | Client knows the outcome when an application response is lost |
| Reporting errors when the connection cannot continue | Automatically restoring transaction state after process or server restarts |

Accordingly, TCP should be understood as conditional reliable transport scoped to a connection's lifecycle. End-to-end reliability of an application operation also depends on the application protocol, error handling, and storage.

## 2. Why Can a Broken Connection Create Indeterminate Outcomes?

When a client sends data, there are several distinct milestones: data is accepted into the local send buffer, transmitted across the network, acknowledged by server-side TCP, read by the server application, processed, and eventually committed to storage. A connection can break between any two milestones.

For example, a client sends an order-creation request. Server-side TCP receives all bytes and sends an ACK. The server application reads the request and commits the order. Immediately afterward, the confirmation response is lost when the link breaks. The client sees a timeout and does not know whether the order was created.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Server TCP
    participant A as Server Application
    participant DB as Database
    C->>T: Send order creation request bytes
    T-->>C: TCP ACK
    T->>A: Deliver data via socket
    A->>DB: Create order and commit
    DB-->>A: Commit succeeded
    A--xC: Completion response lost
    Note over C: Timeout; business outcome unknown
```

The client cannot infer the operation failed merely because no response arrived. The server may have finished the work, be mid-processing, or never read the request. If the client resends it as a brand-new operation, side effects could happen a second time.

## 3. Distinguishing Data States When a Connection Breaks

Data state at the moment of failure determines what can be concluded:

| Situation | What the Client Knows | What Remains Unknown |
|---|---|---|
| `send()` accepted zero bytes and returned an error | The send call failed locally | Cannot infer state of prior operations on the connection |
| `send()` returned fewer bytes than the application wanted to send | Only the returned byte count was accepted by the API; the rest still needs handling | Unknown whether the peer received or the application processed those bytes |
| Data sent, not yet TCP ACKed | TCP has not acknowledged that sequence space; segments may be in transit or ACKs lost | Cannot be certain the peer did not receive the data |
| TCP ACK acknowledged the bytes | The remote TCP acknowledged the corresponding sequence space | Unknown whether the application read, processed, or committed them |
| Application committed, response lost | The server may have completed the operation | Client does not know the outcome without a status query or deduplication mechanism |

One tricky case is a **lost ACK**. The server may have received the data while the ACK failed to reach the client. TCP will try retransmitting within the same connection; if the connection subsequently breaks, the client still lacks final proof of application processing state. Even when no ACK appears in a client-side capture, you cannot conclude the server never received the segment.

## 4. A Successful `send()` Does Not Mean Data Reached the Server

Calling `send()` normally returns the number of bytes accepted into the local send buffer. With non-blocking sockets, the call may accept only part of the data or return a transient error like `EAGAIN`/`EWOULDBLOCK`. The application must continue sending the remainder when the socket becomes writable.

In Python, `sendall()` attempts to send the entire buffer or raises an exception if it cannot finish. When an exception occurs, the application has no general way to know exactly how many bytes of that buffer the peer received. Part of the data may have been transmitted before the failure occurred.

Example:

```python
import socket

sock = socket.create_connection(("server.example", 9000), timeout=5)
payload = b"CREATE_ORDER product=P17 quantity=2\n"

try:
    sock.sendall(payload)
except OSError as exc:
    # Cannot assume the server received zero bytes.
    # If the request has side effects, query status or retry with request ID.
    print(f"Connection send error: {exc}")
finally:
    sock.close()
```

This snippet illustrates the failure scenario. Production applications also need framing, request IDs, per-request timeouts, and response handling. Do not automatically generate a new request ID when resending the same logical operation, because the server may have already executed the first request.

## 5. FIN, RST, and Timeouts Signal Different Things

Not all connection terminations carry the same meaning:

| Termination Type | TCP Signal | Transport-Layer Meaning | How the Application Should Interpret It |
|---|---|---|---|
| Graceful close | FIN exchanged and acknowledged | One send direction ended; data before FIN is delivered in order | Can read until EOF; still must determine whether the application protocol completed |
| Connection reset | RST | Connection aborted abnormally or cannot continue in current state | Handle error; outcome of in-flight request may be indeterminate |
| Timeout or path loss | Required response not received within limit | TCP or application cannot confirm the connection is making progress | Do not infer the server never executed the operation; query status or retry safely |

FIN indicates an orderly close at the TCP layer, not confirmation that a business operation succeeded. RST typically terminates the connection immediately and can render unread or unprocessed data unavailable in ways the application did not expect. Timeouts can happen when a network partition prevents either FIN or RST from reaching the client.

If the application receives EOF after FIN, it knows the peer closed its sending half. If it receives a reset error, it knows the connection was aborted. In both cases, business state must still be determined according to the application protocol.

## 6. Half-Open Connections and Detecting an Unresponsive Peer

A connection can remain in the local state table even after the remote process or host loses the ability to respond. For example, the server powers off abruptly or the network path breaks without any FIN/RST reaching the client. The client may only discover the failure when it sends data and receives no ACK, or when a timer expires.

TCP provides several detection and wait-bounding mechanisms:

- **Retransmission timeout (RTO):** retransmits unacknowledged data. Consecutive timeouts typically apply exponential backoff.
- **Keepalive:** sends probes on an idle connection to check whether the peer still responds, if enabled and configured. Keepalive intervals are usually long and do not replace per-request timeouts.
- **Application heartbeat:** application-layer messages verifying the service responds per protocol. Heartbeats still do not prove a specific transaction committed.
- **Application deadline:** the time budget a request is permitted to wait for a result. Once the deadline expires, the application decides to query status, retry, or report an indeterminate state.

On Linux, the `TCP_USER_TIMEOUT` option can limit how long sent-but-unacknowledged data may sit in TCP before the connection is closed. This is a TCP-layer mechanism, not a deadline for the server application to finish processing a request. Option names and support depend on the operating system.

Do not use a single timeout value for every scenario. An overly short timeout triggers retries while the server is still processing; an overly long timeout makes the application hold resources and respond slowly when the peer is truly gone.

## 7. A New Connection Does Not Resume the Old Connection's Sequence Space

Once a TCP connection ends, a new connection has fresh state and a new sequence space. Both endpoints perform a new handshake and use new ISNs. TCP does not carry over the list of business requests sent on the previous connection, nor does it splice unfinished data onto the new connection's byte stream.

For example, a client sends a long message, and the connection breaks after the server receives part of it. When a new connection is opened, TCP cannot automatically attach the missing bytes onto the old message. The application must decide whether to resend the entire message, resume from an application-acknowledged offset, or abort the operation.

If a file transfer protocol supports resumption, client and server must exchange application-layer metadata such as file identifier, size, content checksum, and persisted offset. TCP only transports bytes within individual connections; it provides no cross-connection resume capability.

## 8. Safe Retries Using Request IDs and Idempotency

For requests with side effects, the client should attach a unique identifier to the **logical operation**, and keep that exact identifier across retries. The server persists state and outcomes keyed by that identifier to recognize duplicate requests.

Recommended workflow:

1. The client generates a `request_id` when initiating a new operation.
2. The client sends the request carrying `request_id` over TCP.
3. If a final response arrives, the client processes the outcome according to the returned status.
4. If the connection breaks or times out before a final response, the client treats the outcome as indeterminate.
5. The client queries status by `request_id`, or resends the same request with the same `request_id` per the API contract.
6. The server checks the identifier. If already processed, it returns the stored result; otherwise, it executes the operation and records the result consistently with the business state change.

Example request:

```json
{
  "request_id": "order-7f31",
  "operation": "create_order",
  "payload": {
    "product_id": "P17",
    "quantity": 2
  }
}
```

Final response:

```json
{
  "request_id": "order-7f31",
  "status": "committed",
  "order_id": "O9001"
}
```

If the client resends `order-7f31`, the server can return `O9001` without creating a second order. To make this work, the idempotency record and business state change must be persisted consistently, usually within the same database transaction if they reside in the same database. If two separate systems participate in the operation, design a workflow, transactional outbox, or appropriate compensation mechanism.

Idempotency ensures multiple submissions of the same logical operation yield one equivalent business outcome. It does not automatically ensure every system component executes only once. You must define key retention TTLs, uniqueness scope, handling of concurrent duplicate requests, and behavior when the same key is sent with a different payload.

## 9. Why Can't You Rely Solely on TCP for "Exactly Once"?

TCP provides reliable byte delivery within a connection, yet does not manage the identity of business operations across connections. When a response is lost, the client cannot know whether the server never received the request, is still processing it, committed it, or sent a response that was lost.

Application-layer retry policies typically present these trade-offs:

| Policy | Behavior | Risk |
|---|---|---|
| Do not retry after timeout | Avoids resending the operation | May drop an unexecuted operation while the client remains unaware of the outcome |
| Retry as a new request | Resends with a fresh identifier | May execute side effects twice |
| Retry with the same idempotency key | Server recognizes duplicate operation and returns stored result or current status | Requires persisting key and outcome consistently |
| Query status before retrying | Asks server for known outcome | Requires a lookup API and sufficiently reliable status data |

"Exactly once" in terms of business effect is typically built using transactions, deduplication, and idempotency at the application layer. TCP alone cannot provide this guarantee across failures and reconnects.

## 10. TCP and UDP When the Link Is Disrupted

TCP manages ACKs, ordering, and retransmissions itself within a connection. UDP sends independent datagrams with no built-in ACKs or retransmissions. When a UDP datagram is lost, the application does not automatically know it was lost unless the application protocol adds responses, timeouts, or sequence numbers.

| Aspect During Link or Packet Loss | TCP | UDP |
|---|---|---|
| Detecting data loss | Sequence numbers, ACKs, and timeouts within connection | Application needs its own mechanism if detection is required |
| Retransmission | TCP automatically resends bytes within an active connection | Application or upper-layer protocol decides whether to resend datagrams |
| Ordering | TCP delivers an ordered byte stream | Datagrams may arrive out of order |
| When link breaks | Connection may time out or fail; does not continue across a new connection | Datagrams carry no TCP connection state to resume; application decides handling |
| Business state | Must be confirmed at application layer | Must also be confirmed at application layer if business logic requires |

UDP is not automatically faster or more reliable than TCP. A UDP application can implement its own retries, sequence numbers, and business confirmations, yet must itself solve duplicates, ordering, timeouts, and congestion control.

## 11. Designing Applications to Recover When Connections Break

A resilient application protocol should clearly specify:

- **Framing:** how to delimit message boundaries in a TCP byte stream, such as length prefixes or delimiters.
- **Request ID:** a unique identifier per logical operation, preserved across reconnects.
- **Request states:** distinguishing `received`, `accepted`, `processing`, `committed`, `failed`, and indeterminate states.
- **Deadlines:** application-layer wait budgets, decoupled from TCP RTO and keepalive.
- **Retry policy:** defining which operations may be retried, whether to reuse the same ID, and maximum attempt limits.
- **Deduplication:** server-side detection of duplicate requests without re-executing completed side effects.
- **Status query:** allowing clients to look up outcomes when a final response is lost.
- **Resume protocol:** for large data transfers, exchanging offsets or checkpoints at the application layer to resume after reconnect.

Upon reconnecting, the application must establish a new TCP connection, re-authenticate if required, and continue according to persisted business state. Never treat a successful TCP handshake as proof that an old request was recovered.

## 12. Diagnosing Failures with Wireshark and Logs

### Wireshark

The following filters help locate signs of retransmissions, resets, and connection closures:

```text
tcp.analysis.retransmission
tcp.analysis.lost_segment
tcp.flags.reset == 1
tcp.flags.fin == 1
tcp.flags.ack == 1
```

When inspecting packets, compare both endpoint addresses/ports, sequence numbers, acknowledgment numbers, TCP payload lengths, flags, and timestamps. If you see retransmissions, determine which data remained unacknowledged and whether the connection recovered or terminated. If you see RST, inspect preceding packets and socket states at both ends.

A one-sided capture does not always reveal where a packet was lost. A segment may have reached the server while the ACK was lost on the return path; or the ACK arrived while the application response was never sent. Whenever possible, capture packets at both client and server and correlate with logs carrying `request_id`.

### Linux

```bash
# View TCP connections and states
ss -tan

# View detailed TCP info, including timers and counters when supported
ss -ti

# Capture TCP packets for analysis
sudo tcpdump -ni eth0 -s 0 -w connection-failure.pcap 'tcp'
```

### Windows

```powershell
# View TCP connections and states
Get-NetTCPConnection

# View connections awaiting responses or reset/closed per observed state
Get-NetTCPConnection -State SynSent
Get-NetTCPConnection -State Established
```

These commands show state at the moment of query. To determine business outcomes, correlate server logs, request ID records, and storage state; TCP state tables hold no application transaction information.

## 13. Handling Procedure When a Connection Breaks Mid-Request

When a client times out or receives a connection error after sending a request, follow this sequence:

1. **Identify the operation:** retrieve the `request_id`, operation type, and send timestamp.
2. **Determine transport status:** check how many bytes `send()` returned, how far TCP ACKs advanced, and whether the connection ended via FIN, RST, or timeout.
3. **Do not infer business outcome from ACKs:** record the outcome as indeterminate if no final application response arrived.
4. **Query status:** ask the server using `request_id` if supported by the API.
5. **Controlled retry:** if resending is needed, preserve the idempotency key and respect API deadlines/backoff.
6. **Correlate server side:** inspect logs for receipt, processing, commit, and response transmission.
7. **Close or recreate connection:** open a new TCP connection once the old one cannot continue; use the application protocol to resume unfinished work.

Never retry an operation with side effects using a fresh ID just because the client received no response. Determine whether the API guarantees idempotency or provides a status-lookup endpoint before deciding.

## 14. Self-Check

1. **The client calls `sendall()` successfully, then the connection breaks.** You can conclude the API accepted the buffer for sending; you cannot conclude the server received or processed the entire request.
2. **The client sees no TCP ACK.** The segment may have been lost, the ACK may have been lost, or the capture may not have observed the return direction. You cannot conclude with certainty that the server never received the data.
3. **The client receives a TCP ACK, yet no application response.** Server-side TCP acknowledged the bytes; the business outcome remains unknown.
4. **The server commits an order, then the connection breaks before the response reaches the client.** The client must query status or retry with the same idempotency key to avoid creating a duplicate order.
5. **The client reconnects successfully.** A new TCP connection does not automatically resume the old sequence space or recover the prior request; the application must use a request ID or checkpoint.
6. **A UDP application needs to recover lost datagrams.** It must define its own ACKs, timeouts, retries, and duplicate-datagram filtering if business logic requires those guarantees.

When a connection breaks, clearly separate what TCP acknowledged, what the application received, and what the business logic completed. TCP provides reliable byte transport within an active connection; request IDs, idempotency, status queries, and checkpoints are what enable safe recovery across new connections.
