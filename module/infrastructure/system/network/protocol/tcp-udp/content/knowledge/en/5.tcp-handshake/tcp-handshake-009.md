# Simultaneous Open and Related State Transitions

In a typical TCP connection, one endpoint actively sends SYN while the other endpoint is in a listening state. TCP also supports **simultaneous open**: both endpoints actively open the connection and their SYNs cross in transit before either side receives a SYN-ACK.

This scenario is rare in traditional client/server models, but useful when studying the TCP state machine, peer-to-peer applications, and certain NAT traversal connection techniques. The key point is that both sides begin with an active open; upon receiving a SYN from the peer while waiting for a response, each side transitions state and proceeds with the handshake according to TCP rules.

## 1. What Is Simultaneous Open?

Each TCP connection is identified by the protocol and an endpoint four-tuple: source IP, source port, destination IP, and destination port. In simultaneous open, two hosts already know each other's endpoints and each actively requests opening a connection to the other endpoint.

Suppose:

- Endpoint A has address `192.0.2.10:41000`.
- Endpoint B has address `198.51.100.20:42000`.
- A initiates an active open to B, while B simultaneously initiates an active open to A.
- A picks Initial Sequence Number (ISN) `a`; B picks ISN `b`.

Neither endpoint needs to be in the `LISTEN` state for this connection. Both sockets start in the `CLOSED` state, perform an active open, and transition to `SYN-SENT` upon sending SYN.

For simultaneous open to succeed, both SYNs must belong to the same TCP connection according to the reciprocal endpoint pair. Each side needs the appropriate socket and local endpoint; routing, firewalls, and NAT devices along the path must also allow handshake packets to reach the peer. TCP supports this mechanism, though not every network or NAT configuration permits it to work.

## 2. Handshake Sequence When Two SYNs Cross

Suppose A and B send SYN at nearly the same time. Each side is in `SYN-SENT` when it receives the other side's SYN.

1. A sends `SYN` with `Seq=a`; B sends `SYN` with `Seq=b`.
2. A receives B's SYN while in `SYN-SENT`. A sends `SYN-ACK` with `Seq=a`, `Ack=b+1` and transitions to `SYN-RECEIVED`.
3. B receives A's SYN while in `SYN-SENT`. B sends `SYN-ACK` with `Seq=b`, `Ack=a+1` and transitions to `SYN-RECEIVED`.
4. A receives B's SYN-ACK, confirms B's SYN with ACK `b+1`, and transitions to `ESTABLISHED`.
5. B receives A's SYN-ACK, confirms A's SYN with ACK `a+1`, and transitions to `ESTABLISHED`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    Note over A,B: Both perform active open
    A->>B: SYN, Seq=a
    B->>A: SYN, Seq=b
    Note over A,B: Each side receives SYN while in SYN-SENT
    A->>B: SYN-ACK, Seq=a, Ack=b+1
    B->>A: SYN-ACK, Seq=b, Ack=a+1
    A->>B: ACK, Seq=a+1, Ack=b+1
    B->>A: ACK, Seq=b+1, Ack=a+1
    Note over A,B: Both in ESTABLISHED
```

Because SYN consumes one sequence number position, an ACK confirming SYN has value ISN plus one. The SYN-ACK keeps the initial sequence number of the SYN sent by that same endpoint. After the handshake, A's first data byte typically starts at `a+1`, while B's first data byte starts at `b+1`.

A simultaneous-open handshake has two initial SYNs, two SYN-ACKs, and confirming ACKs. These are not two independent connections, nor a normal handshake with an extra unrelated SYN. Both sides are completing the exact same TCP connection.

## 3. Related TCP State Transitions

TCP state depends on the current state and the received segment. In simultaneous open, the distinguishing point is an endpoint in `SYN-SENT` receiving a SYN that does not yet carry an ACK confirming its own SYN.

| Current State | Event | TCP Action | Next State |
| --- | --- | --- | --- |
| `CLOSED` | Application requests active open | Send SYN | `SYN-SENT` |
| `SYN-SENT` | Receive SYN from peer, local SYN not yet confirmed | Send SYN-ACK confirming peer SYN and continue own SYN | `SYN-RECEIVED` |
| `SYN-RECEIVED` | Receive valid SYN-ACK confirming local SYN | Send ACK confirming peer SYN | `ESTABLISHED` |
| `SYN-SENT` | Receive SYN-ACK from a normal passive opener | Send ACK | `ESTABLISHED` |
| `SYN-SENT` | Wait timeout expires | Retransmit SYN per TCP counters and timer | `SYN-SENT` |
| `SYN-RECEIVED` | Receive duplicate SYN while waiting to complete | May retransmit SYN-ACK | `SYN-RECEIVED` |

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> SYN_SENT: active open / send SYN
    SYN_SENT --> SYN_RECEIVED: receive crossing SYN / send SYN-ACK
    SYN_RECEIVED --> ESTABLISHED: receive SYN-ACK confirming local SYN
    SYN_SENT --> ESTABLISHED: receive SYN-ACK from passive opener
    SYN_SENT --> SYN_SENT: timeout / retransmit SYN
    SYN_RECEIVED --> SYN_RECEIVED: duplicate SYN / retransmit SYN-ACK
    ESTABLISHED --> [*]
```

The diagram shows only transitions related to opening a connection. The full TCP state machine also includes branches handling RST, timeouts, connection closing, and other errors. A packet capture may not show internal states directly; states must be inferred from flags, sequence numbers, acknowledgment numbers, and packet order.

## 4. Comparing Simultaneous Open with a Normal Handshake

| Characteristic | Normal Open | Simultaneous Open |
| --- | --- | --- |
| Active side | One endpoint | Both endpoints |
| Other side at start | In `LISTEN` | Also in `SYN-SENT` |
| First packet | SYN from active opener | SYN from both A and B |
| Initial reply | SYN-ACK from passive opener | Each side replies to crossing SYN with SYN-ACK |
| Intermediate state | Active: `SYN-SENT`; passive: `SYN-RECEIVED` | Both can transition from `SYN-SENT` to `SYN-RECEIVED` |
| Result | Both in `ESTABLISHED` | Both in `ESTABLISHED` |

The difference lies in how the connection starts and transitions states. After entering `ESTABLISHED`, both connection types provide the exact same TCP service: reliable, ordered, full-duplex byte transfer.

## 5. Distinguishing Simultaneous Open from Two Separate Connections

Two processes both calling `connect()` does not automatically mean simultaneous open. To be simultaneous open, the SYNs must target the reciprocal endpoints of the same TCP connection. If each process connects to a different host or port, they are simply creating two independent connections.

Example of a simultaneous connection:

```text
Endpoint A                         Endpoint B
192.0.2.10:41000  <------------>  198.51.100.20:42000
      active open                       active open
```

Both directions of the endpoint tuple must match:

```text
A local  = 192.0.2.10:41000
A remote = 198.51.100.20:42000

B local  = 198.51.100.20:42000
B remote = 192.0.2.10:41000
```

If one side uses an ephemeral source port auto-selected by the OS that the other side does not know, the peer cannot send SYN to the right endpoint. Some peer-to-peer designs therefore need to exchange addresses/ports beforehand or coordinate via a rendezvous service.

## 6. Simultaneous Open in Peer-to-Peer Applications and NAT

In the client/server model, the server typically has a stable address and port, always in `LISTEN`; clients know that endpoint and perform active open. In a peer-to-peer system, both peers may wish to initiate a direct connection and neither single side acts as a permanent server.

Simultaneous open is a TCP capability for handling situations where both sides initiate actively. However, when two peers sit behind NAT or stateful firewalls, exchanging SYNs can be more complex:

- NAT may create a mapping only after an internal device sends a packet outbound.
- Firewalls may permit incoming packets only when matching state or mapping already exists.
- Both peers need to know the public endpoint or mapping the other peer can use.
- Some NATs do not support or handle this direct traversal connection pattern reliably.
- Out-of-band coordination is needed to synchronize SYN timing and endpoint details.

Therefore, simultaneous TCP open is part of the TCP protocol, whereas the ability to establish peer-to-peer connections across NAT also depends on NAT behavior, firewalls, routing, and coordination mechanisms. Do not assume that merely calling `connect()` on both sides will connect across all networks.

## 7. Example of Structuring Two Actively Connecting Peers

At the socket API level, each peer needs to create a TCP socket, bind to an agreed local endpoint, and call `connect()` to the other peer's endpoint. Both processes must coordinate timing so their SYNs have a chance to cross in transit.

Pseudocode for peer A:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.bind(("192.0.2.10", 41000))
# Wait for coordination signal so both peers start nearly simultaneously.
sock.connect(("198.51.100.20", 42000))
```

Pseudocode for peer B:

```python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.bind(("198.51.100.20", 42000))
# Receive the same coordination signal as peer A.
sock.connect(("192.0.2.10", 41000))
```

This is a structural illustration, not a complete program to run verbatim: real endpoints must replace the addresses, alongside error handling, timeouts, socket closing, and synchronization between the two processes. In practical experiments, run both peers on two machines or an isolated, controllable network environment, capture packets at both ends, and verify that SYNs actually reach the peer.

Do not call `listen()` on the same socket if the goal is to demonstrate active open on both sides. `listen()` creates a passive open; simultaneous open requires both endpoints to initiate connections actively.

## 8. Reading Simultaneous Open in a Packet Capture

Suppose A has ISN `1000` and B has ISN `7000`. An ideal capture might display:

| Order | Direction | Flags | Seq | Ack | Meaning |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | A → B | SYN | 1000 | — | A actively opens |
| 2 | B → A | SYN | 7000 | — | B also actively opens |
| 3 | A → B | SYN, ACK | 1000 | 7001 | A acknowledges B's SYN |
| 4 | B → A | SYN, ACK | 7000 | 1001 | B acknowledges A's SYN |
| 5 | A → B | ACK | 1001 | 7001 | A acknowledges B's SYN-ACK |
| 6 | B → A | ACK | 7001 | 1001 | B acknowledges A's SYN-ACK |

Packets may arrive in a different order than shown in the table if one-way latencies differ. For instance, A might receive SYN-ACK before the capture records SYN-ACK in the reverse direction. Rely on sequence/ACK numbers and each endpoint's state rather than requiring timestamps to match a fixed ordering.

Useful Wireshark filters:

```text
# SYN without ACK: includes initiating SYNs from both sides
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK
tcp.flags.syn == 1 && tcp.flags.ack == 1

# A specific address/port pair
tcp.port == 41000 || tcp.port == 42000
```

On Linux, you can use:

```bash
# Capture all packets for the test port pair
sudo tcpdump -nn -i any 'tcp port 41000 or tcp port 42000'

# Check TCP socket states
ss -nto
```

To confirm simultaneous open, look for two initiating SYNs from the reciprocal endpoints, then verify whether each side sends a SYN-ACK confirming the peer's ISN and finally exchanges ACKs to reach `ESTABLISHED`.

## 9. Common Issues and How to Isolate Them

| Observation | Possibility | Investigation Direction |
| --- | --- | --- |
| Only SYN from A seen; B does not see SYN from A | Wrong route, firewall, or endpoint B | Capture at B, check routes and destination port |
| Both send SYN but neither receives peer's SYN | Packets filtered or NAT fails to create matching mapping | Capture at both ends and inspect NAT/firewalls |
| One side receives SYN yet replies with RST | Destination socket not in appropriate `SYN-SENT`/`LISTEN` or endpoint does not exist | Check socket bind, TCP state, and exchanged endpoints |
| SYN retransmitted multiple times | No response or response does not return | Check return path, ACLs, NAT mappings, and timeouts |
| One side stays in `SYN-RECEIVED` long | SYN-ACK or final ACK lost | Inspect bidirectional capture and SYN-ACK retransmissions |
| Handshake completes but application exchanges no data | Issue in socket or application protocol | Check socket handle, application lifecycle, and framing |

Simultaneous open is hard to diagnose when capturing on only one end. Whenever possible, collect captures simultaneously at both endpoints to see which packets actually left the host, which reached the peer, and where visibility was lost.

## 10. Simultaneous Open Differs from Simultaneous Close

The two terms describe two different phases:

- **Simultaneous open** occurs when both endpoints actively open a connection with SYN. Characteristic state transitions lie in `SYN-SENT` and `SYN-RECEIVED`.
- **Simultaneous close** occurs when both endpoints send FIN before receiving the other side's FIN. Both sides may pass through `FIN-WAIT-1`, `CLOSING`, and `TIME-WAIT` depending on when ACKs and FINs arrive.

Do not confuse these two situations. Simultaneous open relates to connection establishment; simultaneous close relates to bidirectional termination of an established connection. Both are valid cases in the TCP state machine.

## 11. Key Points to Remember

- Simultaneous open happens when both endpoints perform active open and their SYNs cross each other.
- When an endpoint in `SYN-SENT` receives a SYN from the peer, it sends SYN-ACK and transitions to `SYN-RECEIVED`.
- After receiving a SYN-ACK confirming its local SYN, the endpoint sends ACK and transitions to `ESTABLISHED`.
- The two initial SYNs belong to the same TCP connection over reciprocal endpoints, not two separate connections.
- Simultaneous open requires no `LISTEN` socket for that connection; each side uses active open via `connect()`.
- TCP supports simultaneous open, though NAT, firewalls, routing, and endpoint exchange can cause peer-to-peer connections to fail.
- Simultaneous close is a different case, occurring when both sides initiate closing an established connection at the same time.
- During diagnostics, correlate bidirectional SYNs, SYN-ACKs, ACKs, sequence numbers, socket states, and packet captures at both ends.
