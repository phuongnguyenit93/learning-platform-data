# Choosing Reliability Based on Message Requirements

UDP sends each datagram independently and does not inherently guarantee that datagrams will arrive, arrive in order, or arrive only once. However, that does not mean every UDP application must accept data loss. An application can add ACKs, timeouts, retransmission, sequence numbers, deduplication, or error-correction mechanisms to achieve an appropriate level of reliability.

The key point is that **not every message requires the same level of reliability**. A newer position update may supersede an older one; a control command requiring confirmation may need to be processed exactly once at the business level; an audio packet arriving too late may no longer have value. Good design selects policies based on message semantics and deadlines rather than defaulting to retransmitting every datagram until an ACK is received.

## 1. UDP provides best-effort datagrams

UDP preserves datagram boundaries but lacks built-in reliability mechanisms like TCP:

- No transport ACK to acknowledge individual datagrams.
- No automatic retransmission when a datagram is lost.
- No transport sequence numbers to reorder out-of-order datagrams.
- No mechanism to eliminate duplicate datagrams for the application.
- No flow control or congestion control equivalent to TCP.

If an application receives a datagram, it can process it; if not, UDP does not automatically notify the sender. A successful `sendto()` call typically only indicates that the operating system accepted the data for transmission; it does not prove that the datagram reached the peer or was processed by the peer application.

## 2. Determine message semantics before adding reliability

Before choosing ACK/retry, answer three questions:

1. **Is losing a message acceptable?** If one update is lost but the next message contains the latest state, retries may be unnecessary.
2. **How long does a message remain valuable?** If a message expires quickly, retransmitting past its deadline only increases load and can trigger stale actions.
3. **Does duplicate processing cause side effects?** If the receiver performs state-changing operations, sender retries can cause the operation to execute multiple times without deduplication or idempotency.

Examples of differing requirements:

| Message type | Losing one message | Out-of-order arrival | Is retry appropriate? |
| --- | --- | --- | --- |
| Latest position in a game | Acceptable if a newer update replaces it | Older updates can be dropped | Usually do not retry stale messages |
| Periodic telemetry | Small loss rate may be acceptable | Usually handled by timestamp | Can batch or resend if complete data is needed |
| Real-time audio | Can partially conceal packet loss | Overly late packets are usually useless | Usually prioritize deadline; avoid late retries |
| Device control command | Losing the command may be unacceptable | Command order needs determination | Bounded ACK/retry and duplicate protection |
| Business transaction | Must not be treated as complete without a clear result | Order may affect state | Requires application confirmation, idempotency, and result lookup |

Do not apply a single global retry policy to every message type simply because they all run over UDP.

## 3. Common reliability levels

Policies can be designed across multiple levels. These levels are application-layer choices, not built-in modes provided by UDP.

| Level | Mechanism | Suitable when |
| --- | --- | --- |
| Best effort | Send once, no ACK, no retry | Newer messages replace older ones or partial data loss is acceptable |
| Feedback without retry | Receiver sends ACK or response; sender records it without resending | Need to measure reception health without guaranteeing every message |
| Bounded retry | ACK, timeout, max attempts, and deadline | Message is important but only valuable within a finite time window |
| Ordered reliability | Sequence numbers, ACK, reorder buffer, retransmission | Messages form a sequence where processing order matters |
| Business-level reliability | Request ID, idempotency, result ACK, status lookup | Commands or transactions with side effects requiring confirmed outcomes |

An application can combine levels per message type. For example, the same UDP connection can send best-effort telemetry and ACK/retry control commands, provided the protocol clearly defines the type and policy for each.

## 4. What should an ACK confirm?

An application ACK is a separate datagram defined by the application protocol. An ACK should contain at least an identifier so the sender knows which message it is acknowledging.

A simple message header may include:

| Field | Purpose |
| --- | --- |
| Message type | Distinguishes DATA, ACK, ERROR, or other message types |
| Message ID | Uniquely identifies a request within a session or client scope |
| Sequence number | Indicates order if the message belongs to an ordered stream |
| Timestamp/deadline | Helps evaluate whether the message is still valid or expired |
| Payload length | Validates content length |

More importantly, the protocol must define which stage the ACK confirms:

- **Received:** the datagram arrived and was accepted by the receiver at the protocol layer.
- **Validated:** the content passed format checks, authentication, and authorization.
- **Processed:** the application executed the requested operation.
- **Committed:** the result was durably persisted or reached the business completion point.

These levels are not equivalent. If the receiver sends an ACK immediately after reading the datagram from the socket but before executing the operation, the sender only knows the message was received, not that the operation succeeded. For critical transactions, a result ACK or a business status query API is needed.

## 5. Retry, timeout, and deadline

When the sender needs to ensure a message is received, it can store the message awaiting an ACK and start a timer. If a matching ACK arrives before timeout, the sender marks the message complete. If a timeout occurs, the sender considers resending.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: DATA id=42
    Note over S: Wait for ACK until deadline
    alt ACK arrives on time
        R-->>S: ACK id=42
        Note over S: Mark as completed
    else No ACK received
        Note over S: Timeout, check retry budget
        S->>R: DATA id=42 (retry)
        R-->>S: ACK id=42
        Note over S: Complete if ACK is valid
    end
```

A retry policy should include:

- **Response timeout:** how long to wait for an ACK on a single send attempt.
- **Retry budget:** maximum number of retries or total time allowed for attempts.
- **Absolute deadline:** the final point in time when the message remains valid.
- **Backoff:** increasing the wait interval between attempts to reduce pressure when the network is impaired.
- **Jitter:** adding randomness to the retry schedule so multiple clients do not retry simultaneously.
- **Cancellation:** stopping retries if the message is canceled or becomes stale.

For example, a configuration update command with a 10-second deadline might retry with increasing intervals but must stop when the deadline expires. A game position packet with a 100 ms lifetime can be dropped immediately upon expiration, even without an ACK.

## 6. Exponential backoff and congestion control

If many senders retry simultaneously on a fixed period, they can create a new traffic wave right when the network is congested. This increases packet loss and triggers a retry storm.

Exponential backoff multiplies the wait interval exponentially, for example `100 ms`, `200 ms`, `400 ms`, `800 ms`, with an upper cap. Jitter spreads retry timing across clients.

However, backoff alone does not replace congestion control. UDP applications sending significant data need a way to adapt sending rates to network conditions, enforce rate limits, or use a higher-layer protocol that already has congestion control. Operational guidelines for UDP on the Internet are described in RFC 8085.

Practical rules:

- Limit sending rate and the number of outstanding messages.
- Never retry indefinitely.
- Reduce rate when observing packet loss or rising RTT.
- Avoid retransmitting messages past their deadline.
- Add jitter to the retry schedule.
- Use pacing to avoid large bursts.

## 7. Handling duplicate messages: Message ID and deduplication

An ACK can be lost even when the receiver already processed the message. The sender will time out and resend. Therefore, the receiver can receive the same message multiple times.

The receiver should use a Message ID to identify already-processed requests. When receiving an existing ID again:

1. Check which client/session the ID belongs to and whether it is still within the deduplication storage window.
2. If already processed, do not perform the side effect again.
3. Resend the ACK or stored result for that request.
4. If the ID is new, validate, process, and store the state and result consistently.

```text
Sender                         Receiver
  |                               |
  |---- DATA id=42 -------------->|
  |                               | Process id=42
  |<--- ACK id=42 (lost) ---------X
  |                               |
  |---- DATA id=42 (retry) ------>|
  |                               | ID already processed
  |<--- ACK id=42 (resent) -------|
```

Deduplication must retain IDs long enough to cover the retry window and potential delays. If IDs are only unique per client, combine them with client/session IDs to prevent collisions. For distributed systems or across server restarts, deduplication state may need durable storage.

## 8. Idempotency and the limits of “exactly once”

An operation is **idempotent** if repeating the same request does not change the final outcome beyond the first execution. For example, setting a device state to `ON` is usually easier to make idempotent than a “toggle state” command.

| Operation type | What is the retry risk? | How to design |
| --- | --- | --- |
| `SET temperature=20` | Repeating usually yields the same final state | Safe to retry with request ID and version check |
| `TOGGLE light` | Each retry may flip the state again | Use an explicit state-setting command instead of toggle, or deduplicate |
| `CHARGE account 100` | Retries may deduct money multiple times | Idempotency key, persist result, and check transaction state |
| `INCREMENT counter` | Retries may increment multiple times | Unique request ID and atomic update operation |

Over a network, it is impossible to reliably distinguish between “the request was lost” and “the request was processed but the ACK was lost” using timeouts alone. Therefore, a protocol can provide retries and deduplication, but ensuring exactly-once business effects requires coordination with storage and transaction logic. A common design is at-least-once delivery combined with idempotency/deduplication to achieve an effectively-once outcome within a defined business scope.

## 9. Ordering: when is ordering needed?

UDP can deliver datagrams out of order. If messages are independent, the receiver can process them immediately upon arrival. If messages depend on one another, the application needs sequence numbers or versions.

Example:

```text
Sender sends:     seq=10, state=A
                  seq=11, state=B
                  seq=12, state=C

Receiver gets:    seq=12, seq=10, seq=11
```

The receiver can choose one of the following policies:

- **Process immediately:** process as soon as received; suitable for independent messages.
- **Reorder buffer:** hold early-arriving messages until the missing sequence arrives.
- **Latest-wins:** apply only newer versions; discard older messages arriving late.
- **Deadline-based ordering:** wait for a short period, then skip missing pieces after the deadline and continue.

A reorder buffer needs bounded capacity and wait time. Waiting indefinitely for a lost sequence stalls all subsequent messages. For real-time state, latest-wins is usually better than trying to recover every stale update.

## 10. Choosing reliability by deadline and data value

Reliability is not merely “retry or not.” A message may arrive so late that it has lost its value. Consider the deadline and the consequences of data loss:

| Message | Common appropriate policy | Reason |
| --- | --- | --- |
| Real-time audio frame | No retry past deadline; use concealment/FEC if suitable | Late packets cannot restore already-played audio |
| Player position | Latest-wins, sequence/version; drop old updates | Newer state supersedes older state |
| Periodic telemetry | Best effort or batched with ACK | A single sample can be lost while aggregate data remains useful |
| Device on/off command | ACK, bounded retry, request ID, and idempotency | Must confirm command applied and avoid duplicate execution |
| Large file or config | Chunking, checksum, block ACKs, and selective retry | Need to detect missing/corrupt data and selectively recover |

Forward Error Correction (FEC) is another option: the sender adds redundant data so the receiver can recover some lost packets without a round trip to retry. FEC consumes extra bandwidth and fits scenarios where retransmission latency is unacceptable.

## 11. Example UDP protocol with ACK and bounded retry

The simple example below illustrates a sender sending a request with an ID, waiting for an ACK, and retrying a limited number of times. This is educational code; a real protocol requires authentication, size limits, server-side deduplication, concurrency handling, congestion control, and an overall deadline.

```python
import socket
import time
import uuid

server = ("127.0.0.1", 9001)
request_id = uuid.uuid4().hex
message = f"DATA {request_id} set-mode=eco".encode()

base_timeout = 0.25
max_attempts = 4

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    for attempt in range(max_attempts):
        sock.sendto(message, server)
        sock.settimeout(base_timeout * (2 ** attempt))

        try:
            response, peer = sock.recvfrom(2048)
        except socket.timeout:
            continue

        if peer == server and response == f"ACK {request_id}".encode():
            print("Request acknowledged")
            break
    else:
        raise TimeoutError("No ACK received within retry budget")
```

This example lacks jitter and uses a simple peer address check for illustration. In production, you must verify the responding endpoint, authenticate the ACK, enforce an absolute deadline, avoid retrying after expiration, and handle late-arriving ACKs. The server must also persist processed request IDs to return the stored result without re-executing the side effect.

## 12. Common root causes and troubleshooting guide

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Sender times out, but receiver logs show request processed | ACK lost or filtered | Capture both ends; check ACK and request ID |
| Receiver processes the same request multiple times | Missing deduplication or unstable ID | Log request ID, dedup store, and sender retries |
| Messages arrive out of order | Packet reordering or parallel worker processing | Sequence number, timestamp, reorder buffer, and latest-wins policy |
| Retries spike when the network slows down | Timeout too short or missing backoff/jitter | RTT, retry schedule, rate limit, and congestion signals |
| Receiver drops messages despite capture showing arrival | Full socket receive buffer, truncation, or parser rejection | `recvfrom`/`recvmsg`, `MSG_TRUNC`, socket drop counters, and parser logs |
| Message is ACKed, but business action is incomplete | ACK confirms too early at receipt layer | Redefine ACK semantics and add processing/commit result |
| Requests retry after losing validity | Deadline not checked | Timestamp, application TTL, and cancellation policy |

Troubleshooting workflow:

1. Log message ID, message type, sequence/version, and deadline on both sender and receiver.
2. Compare sent datagrams, received datagrams, and corresponding ACKs via packet captures.
3. Verify whether the ACK confirms receipt, validation, processing, or commit.
4. Check for duplicates, reordering, truncation, or socket queue drops.
5. Inspect retry budget, backoff, jitter, and overall sending rate.
6. For business side effects, cross-check request ID against persisted state to determine the outcome before retrying.

## 13. Key takeaways

- Basic UDP provides only best-effort datagrams; the application decides whether ACK, retry, ordering, and deduplication are needed.
- Choose reliability based on the impact of message loss, value past deadline, and duplicate processing risk.
- An ACK must identify the message and clearly specify whether it confirms receipt, processing, or commit.
- Retries require timeouts, a retry budget, a deadline, backoff, and jitter; never retry indefinitely.
- UDP senders need appropriate pacing and congestion control; per-request backoff does not replace overall flow load control.
- Message IDs and deduplication prevent the receiver from re-executing an already-processed request.
- Idempotency makes retries safer; exactly-once business effects require coordination between application logic and storage.
- Sequence numbers, reorder buffers, or latest-wins should only be used when message ordering requirements demand them.
- For real-time data, dropping expired messages or using FEC can be better than late retransmission.
- When troubleshooting, combine packet captures with logs of message IDs, ACK semantics, deadlines, and application processing results.
