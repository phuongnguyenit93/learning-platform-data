# Application-Layer ACK, NACK, and Retransmission Mechanisms

In the `NETWORK_PROTOCOL_TCP_UDP` module, we examine the differences between TCP's connection-oriented byte stream and UDP's independent datagram delivery. TCP manages byte sequence numbers, ACKs, retransmissions, flow control, and congestion control automatically. UDP provides a lightweight datagram service: it does not acknowledge arrived datagrams, automatically retransmit on loss, reorder datagrams, or eliminate duplicates.

When an application uses UDP yet still needs to know whether data arrived, reliability mechanisms must be built at the application layer. Common components include **ACK (Acknowledgment)** to confirm receipt, **NACK (Negative Acknowledgment)** to report missing or rejected data, timers to detect missing responses, and **retransmission** to resend data. The design must account for packet loss, delayed packets, duplicates, out-of-order packets, and network congestion.

## 1. UDP does not provide ACKs or retransmission

UDP prepends an 8-byte header to each datagram and hands it down to IP. When an application calls `sendto()`, a successful send usually only means the operating system accepted the data for transmission; it does not prove the datagram reached the destination host or that the target application processed it.

A UDP datagram may:

- Arrive at the destination normally.
- Be lost in transit or dropped by a router, firewall, or receiving host.
- Arrive after a datagram that was sent later.
- Arrive multiple times due to network duplication or application-initiated retransmission.
- Reach the destination but fail to be processed by the application due to malformed format, resource exhaustion, or logic errors.

UDP sends no automatic ACK to the sender in these cases. If the application needs delivery status, both ends must agree on an application-layer protocol.

For example, a client sends a `READ_SENSOR` request to a server:

```text
Client                            Server
   |                                |
   |------ UDP: READ_SENSOR ------->|
   |                                | receive and process request
   |<----- UDP: ACK message_id -----|
   |                                |
```

The ACK in the diagram is a UDP datagram created by the server application. It is not a TCP ACK and is not generated automatically by UDP.

## 2. What does an ACK confirm?

An ACK is an application-protocol message or field indicating that a unit of data was received under a defined rule. The most important aspect of designing ACKs is clearly defining **how far the ACK confirms**.

An ACK can represent different levels:

| Confirmation level | Meaning | What is not yet guaranteed |
|---|---|---|
| Datagram reached socket | The receiver's network stack delivered the datagram to the application. | Content may not have been validated or processed yet. |
| Message valid | The application verified format, length, and basic preconditions. | Business work may not be complete. |
| Operation processed | The application executed the requested action. | Result may not be durable if not yet committed. |
| Result committed | Result was persisted with the durability promised by the protocol. | Does not inherently guarantee external systems have also completed. |

For instance, if the server sends an ACK immediately upon receiving the datagram before writing to the database, the client may mistakenly assume the data is safely persisted. If the server crashes after the ACK but before committing, data can be lost even though the client stopped retransmitting.

Therefore, the protocol must specify whether an ACK confirms receipt, validation, processing, or durable storage. The name "ACK" alone does not convey that commitment level.

### ACKs must reference the exact message

An ACK needs an identifier so the sender knows which data it confirms. For example, a message might contain:

```text
version       = 1
message_type  = DATA
session_id    = 0x7A21
message_id    = 1042
payload       = ...
```

The corresponding response:

```text
version       = 1
message_type  = ACK
session_id    = 0x7A21
ack_message_id= 1042
```

The sender only marks message `1042` confirmed if the ACK matches the active session and the pending message. An ACK without clear identification can be misassociated with another request when multiple datagrams are in flight simultaneously.

## 3. NACK and how it differs from timeouts

A NACK (Negative Acknowledgment) is a message reporting that part of the data is missing, invalid, or cannot be processed. Depending on the protocol, a NACK can specify:

- A message ID that was not received or is incomplete.
- A missing range of sequence numbers.
- Fragments or blocks needing retransmission.
- A rejection reason, such as invalid format or unsupported version.

Example:

```text
Sender                          Receiver
   |                               |
   |------ DATA id=20 ------------>|
   |------ DATA id=21 ------------>|
   |                               | detects missing id=20
   |<----- NACK id=20 -------------|
   |                               |
   |------ DATA id=20 ------------>|
   |<----- ACK id=20 --------------|
```

NACKs can trigger early retransmission without waiting for a full timeout. However, a NACK is itself a UDP datagram, so the NACK can also be lost or delayed. Therefore, NACKs do not replace timers. If the sender does not receive a valid ACK before the deadline, it still needs timeout handling.

NACKs also require clear identification and semantics. For example, “missing message 20” differs from “message 20 arrived but was rejected due to invalid data.” Resending identical bytes on a format error will not help; the protocol should distinguish transient retryable errors from permanent errors requiring the application to fix the request.

## 4. Stop-and-wait: send one message and wait for ACK

A simple way to add reliability is **stop-and-wait**. The sender keeps only one unacknowledged message in flight at a time:

1. Assign a unique message ID to the message.
2. Send a DATA datagram containing the ID and payload.
3. Start an ACK timer.
4. If a matching ACK arrives before timeout, mark the message complete.
5. If a valid NACK arrives, act on the reason: resend missing parts or report an error to the application.
6. On timeout, resend the same message with the same ID, within the configured attempt limit and deadline.

Diagram:

```text
Sender                             Receiver
   |                                  |
   |-------- DATA id=42 ------------->|
   |                                  | process DATA
   |<------- ACK id=42 ---------------|
   |                                  |
   |-------- DATA id=43 ------------->|
   |                                  | ACK lost
   |          (timeout)               |
   |-------- DATA id=43 ------------->| receive resend
   |                                  | detect duplicate
   |<------- ACK id=43 ---------------|
```

Stop-and-wait is easy to implement and reason about, but throughput is low on high-latency links. While waiting for an ACK, the sender transmits no new messages, leaving the link idle most of the time.

## 5. Timeouts and retransmission

A sender cannot be certain a datagram was lost merely because no ACK arrived. DATA may have been lost, the ACK may have been lost, the ACK may still be in transit, or the receiver may be processing slowly. A timeout only indicates **no confirmation arrived within the wait period**; it does not prove DATA was lost.

On timeout, the sender typically retransmits the message. Retransmission creates the possibility that the receiver sees the same message multiple times:

```text
Sender                             Receiver
   |                                  |
   |-------- DATA id=77 ------------->| process first time
   |                                  |
   |<------- ACK id=77 ---X           | ACK lost
   |                                  |
   | (timeout)                        |
   |-------- DATA id=77 ------------->| receive duplicate
   |<------- ACK id=77 ---------------| resend ACK
```

The receiver needs to recognize retransmissions via message ID or sequence number. If the ID has already been processed, it can resend the ACK without executing the operation a second time.

### Choosing timeouts

An overly short timeout causes the sender to retransmit when the datagram or ACK is merely delayed. This increases traffic and generates unnecessary duplicates. An overly long timeout makes the application slow to detect missing responses.

For adaptive protocols, you can estimate round-trip time (RTT) from non-retransmitted messages and update the timer based on observed RTT. A common implementation uses smoothed average RTT and RTT variance to calculate the timeout. When a timeout occurs, apply exponential backoff and random jitter so multiple clients do not retransmit at the exact same instant.

Illustrative wait schedule:

| Wait attempt | Illustrative timeout |
|---:|---:|
| 1 | 500 ms |
| 2 | 1,000 ms |
| 3 | 2,000 ms |
| 4 | 4,000 ms |

These figures are examples only, not suitable defaults for every application. The protocol must define an upper bound, max attempts, overall request deadline, and final error reporting to the caller.

Not every message should be retransmitted indefinitely. For expired real-time data, dropping stale updates can be better than sending them late. For critical transactions, the application may need status queries or dedicated recovery mechanisms rather than blind resends.

## 6. Duplicates, ordering, and idempotency

UDP can deliver datagrams duplicated or out of order. Application-layer retransmission makes duplicates even more likely. The receiver must decide how to handle each message ID.

A common approach is maintaining a table of processed IDs scoped to a session or time window:

- If the ID is new and valid, process according to the protocol and persist state.
- If the ID is already processed, do not repeat the operation; resend the ACK or return the stored result.
- If an old ID falls outside the acceptance window, reject or ignore it per protocol rules.
- If an ID is reused with a different payload, treat it as a conflict or protocol error.

For operations with side effects—such as deducting funds, creating orders, or toggling devices—duplicate detection needs to pair with **idempotency**. An idempotent operation can execute multiple times with the same final outcome as executing once. For example, “set device state to OFF” can be idempotent; “subtract 10 from balance” is typically not idempotent if repeated.

For non-idempotent operations, the server should use an idempotency key or transaction record to ensure a single request does not produce repeated side effects. The deduplication store must be persisted durably if guarantees must survive restarts.

### Sequence numbers and handling out-of-order data

When sending multiple data pieces, sequence numbers help the receiver determine logical order. For example, if the receiver gets message IDs `100`, `102`, `101`, it can:

- Deliver each message immediately to the application if order does not matter.
- Hold `102` in a buffer until `101` arrives if ordered delivery is needed.
- Send a NACK for `101` upon detecting a gap if the protocol supports retransmit requests.
- Drop overly old messages once past the reorder window or deadline.

Message ID identifies a message; sequence number defines position in a series. A protocol can use a single field for both purposes, provided it clearly specifies scope, increment rules, wraparound, and how new sessions are distinguished from stale data.

## 7. Cumulative ACK, selective ACK, and NACK

When multiple messages are in flight simultaneously, per-message ACKs are simple but consume extra control datagrams. Protocols can use alternative acknowledgment styles:

| Type | Representation | Useful when |
|---|---|---|
| Individual ACK | Confirms one specific message ID. | Small message counts or independent confirmation needed. |
| Cumulative ACK | Confirms all contiguous sequences up to a point. | Delivering ordered data while reducing ACK count. |
| Selective ACK | Lists IDs or sequence ranges received out of order. | Many packets in flight and only missing parts should be resent. |
| NACK | Indicates unreceived or invalid IDs or data ranges. | Gaps can be detected prior to timeout. |

For example, the sender transmits messages `10`, `11`, `12`, `13`. The receiver gets `10`, `11`, `13` but misses `12`:

```text
Cumulative ACK: next_expected = 12
Selective ACK:  received = [13]
NACK:           missing = [12]
```

These three lines describe the same state differently. Cumulative ACK confirms contiguous data prior to 12; selective ACK reports that 13 arrived; NACK requests retransmission of 12. Even with selective ACK or NACK, the application must still handle loss of the control messages themselves.

## 8. From stop-and-wait to sliding window

To improve throughput, a sender can allow multiple unacknowledged messages to be in flight concurrently. This mechanism is commonly called a **sliding window**. The sender maintains a window of sequences awaiting confirmation; as ACKs arrive, the window advances and allows sending additional data.

Example with a 4-message window:

```text
Initial burst: send 20, 21, 22, 23
Received:      ACK 20, ACK 21, ACK 23
Missing:       22
Next:          hold or buffer 23, retransmit 22 per policy
When ACK 22:   window advances and can send 24, 25...
```

Sliding windows utilize RTT wait time better than stop-and-wait, at the cost of increased complexity: managing buffers, IDs, out-of-order ACKs, retransmissions, receive windows, and session state. The window must also be bounded by receiver capacity and path bandwidth.

Application-layer **flow control** can cap unacknowledged messages or bytes so the receiver's buffers do not overflow. **Congestion control** must adapt the sending rate to network conditions, avoiding increased load during packet loss or rising latency. A UDP application running over the Internet must not transmit at unbounded rates simply because UDP lacks TCP's built-in congestion control.

## 9. An application-layer reliable send/receive loop

The pseudocode below illustrates basic rules for a single message. It is not a complete protocol; packet encryption, authentication, session management, timers, and state synchronization must be added per real requirements.

```text
SENDER:
  id = allocate_message_id()
  packet = encode(DATA, session_id, id, payload)
  attempts = 0
  timeout = initial_timeout

  while attempts < MAX_ATTEMPTS and before_deadline():
      send_udp(packet)
      wait_for_ack_or_nack(id, timeout)

      if valid_ack_for(session_id, id):
          mark_completed(id)
          return SUCCESS

      if valid_nack_for(session_id, id):
          if nack_is_permanent():
              return REJECTED
          # Transient NACK may request immediate resend or missing pieces.

      attempts += 1
      timeout = min(timeout * 2, MAX_TIMEOUT) + jitter()

  return TIMEOUT_OR_FAILURE

RECEIVER:
  packet = receive_udp()
  validate_format_and_size(packet)
  authenticate_if_required(packet)

  if already_processed(packet.session_id, packet.message_id):
      resend_previous_ack_or_result(packet.message_id)
      return

  result = process_once(packet.payload)
  persist_result_and_message_id_if_required(packet.message_id, result)
  send_ack(packet.session_id, packet.message_id, result_status=result.status)
```

The key point in this example is that the sender retransmits the same message ID, while the receiver checks for duplicates before executing the work. In a real system, persisting the result and the message ID must be atomic or use equivalent recovery; crashing mid-way can lead to duplicate execution or ACKing an incomplete operation.

## 10. Limitations and risks of building reliability yourself

Adding ACKs and retransmission does not automatically make UDP equivalent to TCP. The application must design and operate many capabilities:

- **Lost ACK:** sender retransmits even though receiver already processed; requires deduplication.
- **Lost NACK:** sender does not know what is missing; timeouts remain necessary.
- **Out-of-order delivery:** needs sequence numbers, reorder buffers, or stale-drop policies.
- **Overloaded receiver:** needs flow control, queue limits, and overload feedback.
- **Congested network:** needs rate control, pacing, backoff, and reaction to rising loss/RTT.
- **Restarts:** needs session rules, IDs safe from collision with old requests, and durable dedup state.
- **Spoofed ACKs:** needs authenticated control messages; never trust an ACK solely because it came from an expected IP/port.
- **Traffic amplification:** avoid large responses to small unauthenticated requests and rate-limit responses.

If you need a general-purpose reliable protocol with full congestion control, ordering, and flow control already implemented, TCP or an appropriate higher-layer protocol greatly reduces custom logic. UDP fits when the application has a clear reason to use datagrams and can accept or manage those trade-offs.

## 11. Observing ACK, NACK, and retransmission in Wireshark

Because ACKs/NACKs in this lesson are application-layer messages, Wireshark cannot automatically interpret their meaning unless the application protocol is decoded. You can capture UDP and filter by service port:

```text
udp.port == 9000
```

If the application protocol contains message type, message ID, and sequence number fields, use a suitable dissector or inspect the payload in hex/ASCII. An illustrative layout:

```text
Type=0x01  DATA
Type=0x02  ACK
Type=0x03  NACK
Session ID: 4 bytes
Message ID: 4 bytes
Payload:    remainder (DATA only)
```

When analyzing a capture, look for:

1. Any DATA without a corresponding ACK during the observation window.
2. Message IDs appearing multiple times, potentially indicating retransmissions.
3. Whether ACKs reference the right session and message ID.
4. Which missing range or rejection reason a NACK reports.
5. Whether intervals between the initial send and resends align with timeout/backoff.
6. Whether sending rate spikes abnormally as loss or RTT rises.

Note that a repeated DATA packet is an intentional application retransmission, not UDP retransmitting automatically. Examine payload, ID, and timestamps to determine this. With TCP, Wireshark detects retransmissions using sequence numbers and stream state; those rules do not apply directly to UDP datagrams.

## 12. Troubleshooting workflow when a UDP application receives no ACK

Suppose a client sends a UDP request but receives no ACK:

1. **Confirm DATA left the sender:** capture on the client, verify destination address, port, payload, and message ID.
2. **Confirm DATA reached the receiver:** capture on the server or nearby; if absent, inspect routing, ACLs, NAT, and firewalls.
3. **Check receiver processing:** verify the socket binds to the right address/port, the application reads datagrams, and does not reject them for format or size limits.
4. **Confirm ACK generation:** check server logs or captures; does the ACK carry the right session ID and message ID?
5. **Trace ACK on the return path:** if the server sent the ACK but the client never sees it, check firewalls, NAT, asymmetric routing, and destination port.
6. **Check timeout and retransmission:** verify the sender retries with the same ID, backoff works, and attempt limits are enforced.
7. **Verify duplicate handling:** if the server receives multiple DATA packets with the same ID, verify the operation runs only once and the ACK is resent for duplicates.
8. **Assess network load:** inspect sending rate, loss, RTT, and queues; slow down when congestion signals appear.

A missing ACK in a single capture is not enough to conclude DATA was lost. DATA may have arrived and been processed while the ACK was lost; or the ACK may have arrived after the client's timeout. Observe both directions and match message IDs to isolate the fault.

## 13. Key takeaways

- UDP does not automatically provide ACKs, NACKs, retransmissions, ordering, or deduplication.
- An ACK is an application message; define whether it confirms receipt, validation, processing, or durable commit.
- NACKs report missing or rejected data, but NACKs can also be lost, so timeouts remain essential.
- Retransmissions can create duplicates; use message ID/session ID and deduplication to prevent executing actions multiple times.
- Stop-and-wait is simple to build but limits throughput; sliding windows allow multiple messages awaiting ACKs.
- Timeouts should account for RTT and delay variance; backoff and jitter reduce synchronized retransmission storms.
- Sequence numbers, cumulative ACKs, selective ACKs, and NACKs help detect gaps or out-of-order delivery.
- UDP applications must manage their own flow control, congestion control, retry limits, ACK security, and session state.
- When troubleshooting, capture both directions and correlate DATA/ACK/NACK by session ID, message ID, and timestamps.

Designing reliability over UDP means designing an application protocol with explicit state. Determine what an ACK guarantees, how loss is detected, how duplicates are identified, and how sending rates back off under congestion before implementing retransmission.
