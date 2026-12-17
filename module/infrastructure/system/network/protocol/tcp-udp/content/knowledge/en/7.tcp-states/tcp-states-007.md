# CLOSING

`CLOSING` is a TCP state that appears when both ends **close the connection simultaneously** and their `FIN` segments cross on the wire. Each side has sent its own FIN, yet receives the peer's FIN before receiving the ACK acknowledging the FIN it sent. TCP must acknowledge the peer's FIN while continuing to wait for the ACK to its own FIN. Once that ACK arrives, the connection transitions to `TIME_WAIT`.

This state is usually short-lived. It accurately captures a scenario different from a normal active close (`FIN_WAIT_1` → `FIN_WAIT_2` → `TIME_WAIT`) and a passive close (`CLOSE_WAIT` → `LAST_ACK`). Understanding the entry conditions for `CLOSING`, the meaning of ACKs, and segment ordering helps you read packet captures without confusing `CLOSING` with `CLOSE_WAIT` or `LAST_ACK`.

## 1. Why Does TCP Need the CLOSING State?

TCP is a full-duplex protocol. Each data direction can terminate independently with a FIN. In the common case, one side sends FIN first; the other receives FIN, sends ACK, continues sending any remaining data, and then sends its own FIN. This is active close and passive close.

However, both applications may finish their work at nearly the same time. A sends FIN to close direction A → B. Before receiving A's FIN, B also sends FIN to close direction B → A. Two FINs are in flight in opposite directions. When each side receives the peer's FIN, it has already sent its own FIN and is still waiting for the ACK to that FIN. This situation leads to `CLOSING`.

The core conditions for one side to enter `CLOSING` are:

- That side is currently in `FIN_WAIT_1`, meaning it has sent FIN and has not yet received an ACK acknowledging its own FIN.
- That side receives a FIN from the peer.
- The received FIN does not simultaneously acknowledge that side's own FIN.

Upon receiving the peer's FIN, TCP must send an ACK to acknowledge that FIN. However, sending this ACK does not automatically acknowledge the FIN the local side sent earlier. Therefore, it enters `CLOSING` and continues waiting for the ACK to its own FIN.

## 2. Simultaneous Close Sequence and FIN/ACK Packets

Suppose A and B are in `ESTABLISHED`. Each side decides to close its sending direction before receiving FIN from the other:

1. A sends `FIN_A` and transitions to `FIN_WAIT_1`.
2. B sends `FIN_B` and also transitions to `FIN_WAIT_1`.
3. A receives `FIN_B` and sends an ACK acknowledging B's FIN. Because A has not received an ACK for `FIN_A`, A transitions to `CLOSING`.
4. B receives `FIN_A` and sends an ACK acknowledging A's FIN. Because B has not received an ACK for `FIN_B`, B transitions to `CLOSING`.
5. A receives the ACK from B acknowledging `FIN_A`, and transitions to `TIME_WAIT`.
6. B receives the ACK from A acknowledging `FIN_B`, and transitions to `TIME_WAIT`.
7. After `2MSL`, each side leaves `TIME_WAIT` and transitions to `CLOSED`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: FIN_A (A: ESTABLISHED → FIN_WAIT_1)
    B->>A: FIN_B (B: ESTABLISHED → FIN_WAIT_1)
    Note over A: Receives FIN_B before ACK for FIN_A
    Note over A,B: Each side receives peer FIN before ACK for its own FIN, sends ACK and enters CLOSING
    par ACK acknowledging FIN_B
        A->>B: ACK_B (B receives ACK for FIN_B → TIME_WAIT)
    and ACK acknowledging FIN_A
        B->>A: ACK_A (A receives ACK for FIN_A → TIME_WAIT)
    end
    Note over A,B: Wait 2MSL then transition to CLOSED
```

The diagram shows two crossing FINs and two separate ACKs. In practice, TCP may combine ACK with data or with FIN in the reverse direction. If the received FIN segment already carries an ACK acknowledging the local side's FIN, the receiver can go straight from `FIN_WAIT_1` to `TIME_WAIT` without entering `CLOSING`. Therefore, not every case where two applications close close together produces an observable `CLOSING` state.

## 3. How Does ACK Acknowledge FIN?

FIN consumes one TCP sequence number, just like one byte in the sequence number space. If a FIN carries no data and has sequence number `x`, the ACK acknowledging that FIN will have acknowledgment number `x + 1` (modulo `2^32`). If the segment contains `n` bytes of data starting at `x` followed by FIN, the ACK will acknowledge up to `x + n + 1`.

Simple example:

| Segment | Sequence Number | Data | Flags | Meaning |
|---|---:|---:|---|---|
| A → B | 5000 | 0 bytes | FIN | A ends sending direction; FIN occupies sequence number 5000 |
| B → A | 9000 | 0 bytes | FIN | B ends sending direction; FIN occupies sequence number 9000 |
| A → B | 5001 | 0 bytes | ACK | ACK number 9001 acknowledges B's FIN |
| B → A | 9001 | 0 bytes | ACK | ACK number 5001 acknowledges A's FIN |

These values merely illustrate sequence and ACK numbers; an ACK segment may carry its own sequence number according to its sending stream state. What matters is distinguishing which ACK acknowledges the peer's FIN and which ACK acknowledges the FIN sent by the local endpoint.

When A sends ACK number 9001, A acknowledges B's FIN. This ACK does not necessarily acknowledge `FIN_A`. Only when A receives a segment whose acknowledgment number covers `FIN_A`'s sequence number does A know its own FIN was received by the peer. That is why A can be in `CLOSING` after already ACKing B's FIN.

## 4. Transitions Into and Out of CLOSING

`CLOSING` is a transitional state between `FIN_WAIT_1` and `TIME_WAIT` during a simultaneous close. Basic flow:

```mermaid
stateDiagram-v2
    ESTABLISHED --> FIN_WAIT_1: Send own FIN
    FIN_WAIT_1 --> FIN_WAIT_2: Receive ACK acknowledging own FIN
    FIN_WAIT_1 --> CLOSING: Receive peer FIN before ACK for own FIN
    FIN_WAIT_1 --> TIME_WAIT: Receive peer FIN with ACK acknowledging own FIN
    CLOSING --> TIME_WAIT: Receive ACK acknowledging own FIN
    FIN_WAIT_2 --> TIME_WAIT: Receive peer FIN / send ACK
    TIME_WAIT --> CLOSED: 2MSL expires
```

In `CLOSING`, TCP has received the peer's FIN and sent an ACK to acknowledge it. The connection cannot finish yet because its own FIN has not been acknowledged. When the ACK for its own FIN arrives, TCP transitions to `TIME_WAIT`. If the ACK was lost, the peer may retransmit FIN; the endpoint in `CLOSING` will re-ACK the duplicate FIN. If its own FIN has not been ACKed, TCP can also retransmit its FIN according to TCP retransmission mechanisms and timers.

Reset and timeout branches can end the connection differently. If a valid RST is received, TCP processes the reset instead of continuing the normal closing sequence. Retransmission timings and timeout handling depend on TCP algorithms and OS implementation; there is no single fixed `CLOSING` duration across all platforms.

## 5. Distinguishing CLOSING from Similar Closing States

All the following states can appear around connection termination, but they represent different events:

| State | Local FIN Sent? | Peer FIN Received? | What Is Being Awaited? |
|---|---|---|---|
| `FIN_WAIT_1` | Yes | No | ACK for own FIN or FIN from peer |
| `FIN_WAIT_2` | Yes | Possibly not yet | FIN from peer; own FIN has been ACKed |
| `CLOSE_WAIT` | No | Yes | Local application to finish and close sending direction |
| `CLOSING` | Yes | Yes | ACK acknowledging own FIN |
| `LAST_ACK` | Yes | Yes | ACK for the final FIN sent by the passive-closing side |
| `TIME_WAIT` | Yes | Yes | Expiration of 2MSL after final ACK |

### CLOSING vs. CLOSE_WAIT

`CLOSE_WAIT` occurs when the local endpoint receives FIN before sending its own FIN. TCP ACKs the peer's FIN, notifies the application that the peer ended its sending direction, and waits for the application to close the local sending direction. If `CLOSE_WAIT` persists, you usually need to check whether the application forgot to call `close()` or `shutdown()`.

`CLOSING` occurs after the local endpoint has sent FIN without yet receiving an ACK for it, and then receives FIN from the peer. It is not waiting for the application to decide to send FIN; the local FIN has already been sent. It is waiting for the ACK acknowledging the local FIN.

### CLOSING vs. LAST_ACK

`LAST_ACK` is the state of the passive-closing side after the application closed its sending direction and TCP sent the final FIN. The peer's FIN was ACKed earlier, and the local FIN is awaiting ACK. `CLOSING` also waits for an ACK to the local FIN, but the peer's FIN arrived while the local FIN was still unACKed, creating a crossing-FIN situation.

### CLOSING vs. TIME_WAIT

In `CLOSING`, one's own FIN has not been ACKed yet. In `TIME_WAIT`, one's own FIN has been acknowledged, the peer's FIN has been received, and the final ACK has been sent. `TIME_WAIT` keeps state to handle retransmitted FINs and prevent old segments from affecting a new connection reusing the same endpoints.

## 6. Why Is the CLOSING State Usually Short-Lived?

When FINs cross, each side sends an ACK for the peer's FIN. These ACKs acknowledge the pending FIN at the other end. Once the ACK arrives, the side in `CLOSING` can transition to `TIME_WAIT`. If the network is operating normally with no packet loss, this duration is usually brief.

Prolonged `CLOSING` or repeated retransmissions can suggest:

- The ACK acknowledging FIN was lost in transit.
- FIN or ACK is filtered by a firewall, NAT, or middlebox.
- Asymmetric routing causes one traffic direction to fail.
- The peer stopped, lost connectivity, or is no longer processing segments.
- Packet capture was taken on only one side, so it cannot observe whether the ACK reached the other side.

Do not conclude there is an error from seeing `CLOSING` once. Check start time, duration, FIN/ACK segments, and retransmission counts. A transient socket in `CLOSING` can be the normal outcome of a simultaneous close.

## 7. Observing CLOSING on Linux and Windows

On Linux, `ss` can filter sockets by TCP state:

```bash
# List TCP sockets in CLOSING state
ss -tan state closing

# View other TCP states for comparison
ss -tan
```

Local and peer address/port columns help identify which connection is in this state. If you need to know the owning process, run `ss -tanp state closing` with appropriate privileges.

On Windows PowerShell, filter connections by the `State` property:

```powershell
Get-NetTCPConnection |
    Where-Object { $_.State -eq 'Closing' } |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

If an OS or tool version does not display this state in its listing, rely on packet captures to determine the FIN/ACK sequence. You can use `netstat -ano` to correlate endpoints and PIDs, then inspect the related process.

## 8. Analyzing FIN and ACK in Wireshark

To understand why a socket entered `CLOSING`, capture packets starting before the two sides close the connection. In Wireshark, locate the right TCP stream and trace sequence numbers, acknowledgment numbers, and FIN/ACK flags.

| Display Filter | Purpose |
|---|---|
| `tcp.stream eq 0` | Restrict to one TCP stream (replace `0` with the stream number to inspect) |
| `tcp.flags.fin == 1` | Find segments carrying FIN |
| `tcp.flags.ack == 1` | Find segments with ACK |
| `tcp.flags.reset == 1` | Find segments carrying RST |
| `tcp.analysis.retransmission` | Find segments identified by Wireshark as retransmissions |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs identified by Wireshark |

A practical reading workflow:

1. Find A's first FIN and record its sequence number.
2. Find B's FIN and confirm it was sent before B received A's FIN (if observable from both sides).
3. Inspect A's ACK acknowledging `FIN_B`; the ACK number must cover B's FIN byte.
4. Inspect B's ACK acknowledging `FIN_A`; the ACK number must cover A's FIN byte.
5. Check whether FIN or ACK is retransmitted, lost, or replaced by RST.

For example, if A sends FIN with sequence number 5000 and B sends FIN with sequence number 9000, the ACK from A acknowledging `FIN_B` normally has acknowledgment number 9001; the ACK from B acknowledging `FIN_A` normally has acknowledgment number 5001 if neither FIN carries data. If payload precedes FIN, include those payload bytes.

You can capture termination segments with `tcpdump`:

```bash
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & (tcp-fin|tcp-rst) != 0)'
```

This command finds FIN or RST on TCP port 443. To fully analyze ACKs acknowledging FINs, capture the entire TCP stream during connection closing, because ACKs may not carry FIN or RST.

## 9. Practical Scenarios and How to Handle Them

### Two Services Actively Closing at the Same Time

A client application and a server each have their own timeouts. When timeouts align closely, both may invoke close operations and send FIN before receiving FIN from the peer. If the FINs cross before their corresponding ACKs, both TCP stacks can pass through `CLOSING`. This is normal protocol behavior. You do not need to modify the application simply because this state appears transiently.

### ACK for FIN Is Lost

Suppose A receives `FIN_B` and sends ACK, but the ACK is lost. B does not know `FIN_B` was received by A and may retransmit `FIN_B`. A still keeps enough state to re-ACK the duplicate FIN. Only once the ACK reaches B and the ACK for `FIN_A` is also exchanged properly do the sides advance to `TIME_WAIT` or close completely according to their respective states.

### Only One Side Observed in CLOSING

Both machines do not have to be observed in `CLOSING` simultaneously. Packets may arrive in a different order, ACKs may be coalesced with another segment, or one endpoint may receive FIN together with an ACK acknowledging its own FIN and jump straight to `TIME_WAIT`. Evaluate each endpoint's state independently based on actual segments.

### Application Reports Connection Closed While Kernel Still Holds State

The application may have called `shutdown()` or `close()`, yet TCP still needs to handle ACKs, retransmissions, or TIME_WAIT. Socket state in the kernel does not necessarily vanish the moment the application's close function returns. Distinguish the file descriptor lifecycle from the TCP state lifecycle.

## 10. Misconceptions to Avoid

**"CLOSING means the application is currently closing the socket."** Inaccurate. This is a state of the TCP stack, defined by specific FIN/ACK events; the state name does not directly reflect a running command inside the application.

**"CLOSING is the same as CLOSE_WAIT."** Incorrect. `CLOSE_WAIT` means the peer's FIN was received but the local FIN has not been sent. `CLOSING` means the local FIN was sent, the peer's FIN has also arrived, and the local FIN has not yet been ACKed.

**"Both sides sending FIN guarantees seeing CLOSING."** Not always. If the received FIN simultaneously carries an ACK acknowledging the local FIN, the state can transition directly to `TIME_WAIT`. The arrival order of FIN and ACK determines the transition branch.

**"Prolonged CLOSING is always an application bug."** Not necessarily. It could be due to a lost ACK or FIN, asymmetric routing, or timeouts. Inspect packet captures and states at both ends before concluding.

**"ACK for the peer's FIN also acknowledges my own FIN."** Incorrect unless the acknowledgment number in that segment actually covers the sequence number of the local FIN. You must read the direction and ACK number accurately.

## 11. Workflow for Recording a CLOSING Incident

When encountering a socket in `CLOSING`, record the IP addresses and ports of both endpoints, the PID/process owning the socket, start time, and duration. Collect packet captures containing FIN, ACK, sequence numbers, acknowledgment numbers, and retransmissions. If possible, capture simultaneously at both ends to determine whether ACKs leave one end, reach the other, and get processed.

Verify in order: whether each side sent FIN; whether the peer's FIN arrived before or after the ACK for the local FIN; which ACK number acknowledges which FIN; whether there are retransmissions or RSTs; and whether the state transitions to `TIME_WAIT`. Then correlate with application logs to see whether both applications actively terminated nearly simultaneously or whether a transmission error occurred.

`CLOSING` is a short-lived state typically associated with simultaneous close. It indicates that TCP is acknowledging the peer's FIN while still waiting for the ACK to its own FIN. By reading the FIN/ACK sequence and sequence numbers accurately, you can distinguish this state from `CLOSE_WAIT`, `LAST_ACK`, and `TIME_WAIT`, and determine whether it is normal closing behavior or a sign of packet loss along the path.
