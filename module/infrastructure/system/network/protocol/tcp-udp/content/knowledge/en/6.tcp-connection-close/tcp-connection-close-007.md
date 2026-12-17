# Lost FIN, Lost ACK, and Retransmission

TCP closes a connection with acknowledgments. When an endpoint sends **FIN**, it signals that it has finished sending data in its direction. The peer must acknowledge FIN with an **ACK**. If FIN or ACK is lost in transit, the two endpoints may temporarily observe different states: one side thinks it sent a close request, while the other still thinks the connection is open.

TCP handles this situation through retransmission. FIN occupies one position in the sequence space just like a data byte, so FIN can be retransmitted if not yet acknowledged. When the peer receives a duplicate FIN again, TCP resends the corresponding ACK. Understanding this mechanism helps analyze why a connection stays in `FIN-WAIT-1`, `CLOSE-WAIT`, `LAST-ACK`, or `TIME-WAIT` longer than expected and identify packet loss in Wireshark.

## 1. FIN Is Control Data with a Sequence Number

TCP is a full-duplex protocol. Each transmission direction has its own sequence numbers and can be closed independently. FIN terminates the sending direction of the FIN sender; the peer can still send data in the opposite direction until that direction is also closed.

FIN occupies one sequence number position. Suppose endpoint A has sent data up to byte `5000`, and then emits FIN with `Seq=5001`. Peer B acknowledges with `ACK=5002`, meaning the next byte B expects lies after FIN.

```text
A -> B: FIN, ACK  Seq=5001
B -> A: ACK       Ack=5002
```

If FIN carries the final data, FIN's sequence number sits right after that payload. The ACK acknowledges both the contiguous data bytes before FIN and the FIN position. When FIN is retransmitted, it keeps the same logical sequence number; retransmission does not create a new FIN at a different position in the byte stream.

Key states when one side actively closes a connection:

| State | Meaning |
| --- | --- |
| `ESTABLISHED` | Connection is exchanging data bidirectionally |
| `FIN-WAIT-1` | Sent FIN and waiting for ACK for FIN or FIN from peer |
| `FIN-WAIT-2` | Own FIN has been ACKed; waiting for peer to close remaining direction |
| `CLOSE-WAIT` | Received FIN from peer and acknowledged it; local application has not closed sending direction yet |
| `LAST-ACK` | Sent FIN after receiving FIN from peer; waiting for final ACK |
| `CLOSING` | Both sides sent FIN almost simultaneously; waiting for ACK for own FIN |
| `TIME-WAIT` | Sent final ACK for peer's FIN; waiting for protection interval to expire before releasing state |

## 2. Normal Connection Close as a Baseline

Suppose A actively closes first. A sends FIN, B acknowledges FIN and may continue sending data. When B also closes, A acknowledges B's FIN and enters `TIME-WAIT`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    Note over A,B: ESTABLISHED
    A->>B: FIN, ACK
    Note over A: FIN-WAIT-1
    B->>A: ACK
    Note over A: FIN-WAIT-2
    Note over B: CLOSE-WAIT
    B->>A: FIN, ACK
    Note over B: LAST-ACK
    A->>B: ACK
    Note over A: TIME-WAIT
    Note over B: CLOSED
    Note over A: CLOSED after 2MSL
```

The ACK for the first FIN does not close the entire connection. It only confirms that A's sending direction has ended. B may need additional time to process received data before sending its own FIN.

## 3. Case 1: FIN Is Lost

Suppose A sends FIN, but the packet is lost before reaching B. A has already transitioned to `FIN-WAIT-1`, while B has not received FIN so it remains in `ESTABLISHED` and has no reason to send an ACK for that FIN.

TCP on A starts the retransmission timer. If no matching ACK is received before the timer expires, A retransmits FIN. When FIN reaches B, B processes it as an initial request to close the sending direction, sends ACK, and transitions to `CLOSE-WAIT`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A-xB: FIN, ACK (lost)
    Note over A: FIN-WAIT-1, waiting for ACK
    Note over B: Still ESTABLISHED
    Note over A: Retransmission timer expires
    A->>B: FIN, ACK (retransmitted)
    B->>A: ACK
    Note over A: FIN-WAIT-2
    Note over B: CLOSE-WAIT
```

After receiving the ACK, A knows FIN reached B's TCP stack. A transitions to `FIN-WAIT-2` and waits for B to close the remaining sending direction. If the retransmitted FIN is also lost, TCP may keep retrying according to the OS retransmission policy. The number of retries and final wait duration depend on the TCP stack and configuration; do not assume a fixed value across all operating systems.

## 4. Case 2: FIN Arrives, but ACK Is Lost

This is a scenario that easily causes confusion. B received FIN from A and sent ACK, but the ACK was lost on the return path. Consequently:

- B has acknowledged FIN at the TCP layer and transitioned to `CLOSE-WAIT`.
- The application on B can read EOF, meaning no more new data from A.
- A has not received the ACK, so it stays in `FIN-WAIT-1` and believes FIN is unacknowledged.

When A's retransmission timer expires, A resends FIN with the old sequence number. B recognizes this as a duplicate FIN that was already processed. B's TCP stack does not deliver a new EOF to the application; instead, B resends ACK to confirm FIN.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: FIN, ACK
    B-xA: ACK (lost)
    Note over A: Still FIN-WAIT-1
    Note over B: CLOSE-WAIT; FIN already received
    Note over A: Retransmission timer expires
    A->>B: FIN, ACK (duplicate FIN)
    B->>A: ACK (resent)
    Note over A: FIN-WAIT-2
```

Point to remember: receiving TCP normally does not need to spontaneously retransmit an ACK just because a previous ACK was lost. The sender detects the missing acknowledgment and retransmits FIN; this duplicate packet triggers the receiver to send ACK again. Thus, FIN gets acknowledged without altering the application's byte stream.

## 5. Case 3: Final ACK for Peer's FIN Is Lost

In the final closing phase, B sends FIN and A acknowledges with ACK. If this final ACK is lost, B in `LAST-ACK` does not know FIN has been acknowledged and will retransmit FIN when its retransmission timer expires.

A previously received FIN and is in `TIME-WAIT`. Upon receiving the duplicate FIN, A resends ACK. A continues waiting in `TIME-WAIT` and resets the corresponding wait interval to ensure old FIN copies can no longer confuse a new connection reusing the same endpoints.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    B->>A: FIN, ACK
    A->>B: ACK (lost)
    Note over A: TIME-WAIT
    Note over B: LAST-ACK, waiting for ACK
    Note over B: Retransmission timer expires
    B->>A: FIN, ACK (retransmitted)
    A->>B: ACK (resent)
    Note over A: Remain in TIME-WAIT
    Note over B: CLOSED when ACK received
```

This case explains an important behavior of `TIME-WAIT`: the endpoint in TIME-WAIT still needs to receive packets belonging to the old connection and resend ACK if FIN is repeated. TIME-WAIT is not merely an application wait state; it is part of TCP's reliability and safety.

## 6. When FINs in Both Directions Cross Each Other

Sometimes A and B decide to close nearly simultaneously. A sends FIN while B also sends FIN before receiving A's FIN. This is **simultaneous close**.

Each side has sent FIN so both may be in `FIN-WAIT-1`. Upon receiving the peer's FIN before the ACK for its own FIN arrives, the endpoint sends ACK for the peer's FIN and transitions to `CLOSING`. When the ACK for its own FIN is received, the endpoint transitions to `TIME-WAIT`.

If a FIN or ACK in this process is lost, retransmission rules still apply: unacknowledged FINs can be resent; duplicate FINs are re-ACKed. Actual packet order determines intermediate states, so do not infer simultaneous close from a single FIN alone.

## 7. Retransmission Timer and RTO

TCP does not retransmit FIN on a fixed interval set by the application. Retransmission relies on the connection's **Retransmission Timeout (RTO)**. RTO is calculated from Round-Trip Time (RTT) estimates and RTT variance; the algorithm can adjust the timeout based on network conditions.

When a segment containing FIN has not been acknowledged:

1. TCP retains the state required to retransmit FIN.
2. The retransmission timer tracks the wait time for ACK.
3. If a valid ACK arrives before timeout, TCP cancels the corresponding timer and continues close state transitions.
4. If timeout occurs, TCP retransmits the unacknowledged FIN.
5. After each timeout, RTO is typically increased via exponential backoff to avoid resending too aggressively while the network is experiencing issues.
6. If the retry limit or connection lifetime per OS policy is exceeded, the connection may be abandoned and the application receives an error.

RTO values, retry limits, and final wait durations differ by OS, version, and configuration. Packet captures show the actual retransmission timestamps; do not infer a fixed timer from a single example.

FIN can accompany ACK and final data. If FIN is retransmitted, the packet may be labeled `TCP Retransmission` or `TCP Spurious Retransmission` by Wireshark depending on capture data and analysis capability. Analysis labels are hints; inspect sequence numbers, timestamps, ACKs, and transmission direction to confirm.

## 8. Summary Table of Packet Loss Scenarios

| Incident | Sender State | Receiver State | Recovery Mechanism |
| --- | --- | --- | --- |
| First FIN lost | `FIN-WAIT-1` | Still `ESTABLISHED` | Sender times out and retransmits FIN; receiver receives FIN and ACKs |
| FIN arrives, FIN's ACK lost | `FIN-WAIT-1` | Usually `CLOSE-WAIT` | Sender retransmits FIN; receiver receives duplicate FIN and resends ACK |
| Peer's FIN arrives, final ACK lost | Usually `TIME-WAIT` | `LAST-ACK` | Receiver retransmits FIN; TIME-WAIT endpoint resends ACK |
| FIN and FIN cross each other | May be `FIN-WAIT-1`, then `CLOSING` | Similar in opposite direction | Each side ACKs peer's FIN and waits for ACK for its own FIN |

The states in the table describe common paths. If another ACK or FIN also arrives during that interval, states may transition faster or follow another branch of the TCP state machine.

## 9. Analyzing FIN Retransmission with Wireshark and tcpdump

When inspecting a connection that closes slowly or stays stuck in a wait state, filter by the exact IP and port pair and follow FIN and ACK over time.

Useful Wireshark display filters:

```text
# Segments with FIN
tcp.flags.fin == 1

# Segments with ACK
tcp.flags.ack == 1

# TCP retransmissions detected by Wireshark
tcp.analysis.retransmission

# FIN and retransmissions for a specific stream
tcp.port == 443 && (tcp.flags.fin == 1 || tcp.analysis.retransmission)
```

On Linux:

```bash
# Capture FIN, RST, and TCP packets on port 443
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & (tcp-fin|tcp-rst) != 0)'

# View TCP connections with timers if kernel provides info
ss -tanop
```

When reading a capture, answer these questions:

1. Which endpoint sent FIN first? Record the tuple, sequence number, and timestamp.
2. Did FIN reach the capture on the other end?
3. Is there an ACK acknowledging FIN? Does the ACK carry `FIN Seq + 1` (plus payload length if FIN carried data)?
4. If FIN appears again, does it have the same sequence number and the same transmission direction?
5. Did the receiver resend ACK after the duplicate FIN?
6. Did the connection end with FIN/ACK or RST? Do socket states at both ends match the capture progression?

A capture at only the sender can show FIN being emitted but cannot prove the packet reached the peer. A capture at only the receiver can see FIN but cannot tell whether the reply ACK made it back to the sender. When precise isolation is needed, capture at both ends or at intermediate network points.

## 10. Distinguishing Retransmission from Other Phenomena

Not every repeated FIN means the application called `close()` multiple times. The TCP stack can automatically retransmit FIN because it has not received an ACK. Also do not confuse retransmission with RST:

- **Retransmitted FIN** retains the logical sequence number of the unacknowledged FIN; its goal is reliable connection close completion.
- **Duplicate FIN** is a FIN copy the receiver already processed earlier; the receiver usually re-ACKs without delivering another EOF to the application.
- **RST** aborts the connection in an abortive manner or rejects a segment; it is not a FIN retransmission mechanism.
- **Application timeout** may close the socket or report an error while TCP is still attempting retransmission; examine application logs alongside kernel state.

Additionally, if an endpoint stays in `FIN-WAIT-2` too long, it usually means its FIN was ACKed, but the peer has not sent FIN in the opposite direction yet. This may be because the peer application has not closed the socket after receiving EOF. This issue differs from a lost FIN or a lost ACK for FIN.

## 11. Key Points to Remember

- FIN consumes one sequence number position; ACK confirms FIN with the next sequence number.
- If FIN is lost, the sender in `FIN-WAIT-1` retransmits FIN after RTO; the receiver only processes the close request when FIN arrives.
- If FIN's ACK is lost, the sender retransmits FIN; the receiver sees a duplicate FIN and resends ACK.
- If the final ACK for the peer's FIN is lost, the peer can retransmit FIN; the endpoint in `TIME-WAIT` resends ACK.
- The TCP retransmission timer relies on RTO computed from RTT and RTT variance; timeouts typically increase via exponential backoff.
- `FIN-WAIT-1`, `FIN-WAIT-2`, `CLOSE-WAIT`, `LAST-ACK`, `CLOSING`, and `TIME-WAIT` describe distinct stages of the closing process.
- When diagnosing, correlate FIN, ACK, sequence numbers, retransmission timestamps, socket states, and packet captures at both ends.