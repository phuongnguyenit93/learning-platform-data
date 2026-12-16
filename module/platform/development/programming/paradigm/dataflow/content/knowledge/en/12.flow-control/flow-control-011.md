# Propagating Flow Control Across Asynchronous or Network Boundaries

In an in-process dataflow pipeline, a node can pass backpressure signals directly to its upstream node. For instance, a subscriber requests additional items after finishing earlier ones, or a producer waits when a bounded queue fills up. Yet when two nodes communicate across an **asynchronous queue, message broker, RPC, or network**, the throttling signal is no longer a direct function call.

An asynchronous boundary can keep accepting data after the original producer has returned. A network boundary adds latency, disconnects, retries, and multi-layer buffers. Consequently, for backpressure to propagate end-to-end, both sides need a **flow-control protocol**: the receiver advertises acceptance capacity; the sender transmits only within granted limits; and acceptance allowance is replenished as data is consumed or processed under contract.

This lesson belongs to the **Flow Control** chapter of the `DATAFLOW_PROGRAMMING` module. It focuses on propagating demand/capacity across asynchronous and network boundaries, distinguishing application-level backpressure from TCP flow control, and designing limits on items, bytes, in-flight requests, and ACK/cancellation lifecycles.

## 1. Why do asynchronous boundaries make backpressure harder?

Consider a pipeline with three stages: event ingestion, processing, and persistence. When all stages run within one control thread, the consumer can block the producer or request more only after completion. Once an async queue is inserted, the producer can push data into the queue and move on:

```mermaid
flowchart LR
    P["Producer"] --> Q["Async queue"]
    Q --> C["Consumer"]
    C --> D["Database"]
    D -.->|"Capacity / demand"| C
    C -.->|"Backpressure must propagate"| Q
    Q -.->|"Throttle upstream"| P
```

If the queue is unbounded, consumer signals stop at the queue. The consumer lags while the producer keeps pushing; the queue turns into a backlog reservoir. Latency and memory rise even though each individual node appears healthy.

A network boundary typically spans multiple buffers:

- Queue in the sending application.
- Serializer and RPC client buffers.
- Kernel socket send buffer on the sender machine.
- Network and intermediate hardware buffers.
- Kernel socket receive buffer on the receiver machine.
- Queue in the receiving application.
- Executor queues and consumer state.

**Blocking a single socket write does not mean the entire pipeline is throttled.** Data may already be sitting inside earlier buffer layers. To protect memory and downstream systems, bound total unprocessed data at the application layer.

## 2. Three concepts to distinguish

| Concept | What is regulated | Scope |
|---|---|---|
| **Application backpressure** | Items/bytes downstream is ready to accept and process | Between operators or services in a pipeline |
| **TCP flow control** | Bytes the TCP receiver can accept into its receive buffer | One TCP connection between two endpoints |
| **TCP congestion control** | Sending rate matching network congestion state | Network path, driven by congestion signals |

TCP flow control protects the peer's receive buffer, and TCP congestion control eases load when the network congests. Neither **knows** whether a message is a payment, how many records sit inside a batch, or how much capacity the downstream database has left.

For example, the receiver can drain bytes very quickly off the socket into an unbounded application queue. TCP sees the application reading data and keeps allowing more sends—meanwhile, the database behind it is overloaded. Application-level backpressure must propagate capacity from the database/consumer back to the producer via an explicit protocol.

Likewise, a successful `write()` on a socket usually means only that data entered a local buffer layer. It **does not prove** the peer received, decoded, or durably committed the business operation.

## 3. Demand and credits: representing remote acceptance capacity

A simple protocol can use **credits** (permission to send). The consumer grants initial credits; the producer consumes credits when transmitting. As the consumer finishes processing, it grants credits back.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    participant W as Worker / Sink
    R->>S: CREDIT(3)
    S->>R: DATA(seq=1)
    S->>R: DATA(seq=2)
    S->>R: DATA(seq=3)
    Note over S: Out of credits, pause sending
    R->>W: Hand off data
    W-->>R: Finished seq=1
    R->>S: CREDIT(1)
    S->>R: DATA(seq=4)
```

Credits are a form of demand transmitted over a protocol. Credits can be granted by:

- **Item count:** at most `N` unacknowledged messages/records.
- **Byte count:** at most `B` unreleased bytes.
- **Request count:** at most `K` concurrent requests.
- **Batch count:** at most `M` batches, provided batch size is also bounded.

When message sizes vary, capping only message count may be insufficient. For instance, 100 small messages may take 100 KiB, while 100 large messages take 500 MiB. Systems often need both **max in-flight messages** and **max in-flight bytes**.

### 3.1. When should credits be returned?

This depends on the contract. There are at least three distinct milestones:

1. **Received into buffer:** the receiver read the frame and queued it.
2. **Dispatched to worker:** the task was pulled from the queue, though it may still be running.
3. **Processed/committed:** the requested effect completed per contract.

If credits return immediately upon reading the socket, the receiver can keep accepting frames even when downstream queues are full. If the goal is bounding unprocessed work, return credits only when workers free the corresponding capacity.

In multi-queue pipelines, each layer can have its own credits: network receivers grant credits per receive buffer, workers per task slot, and sinks per write request. Bounds must align so no unbounded queue forms in between.

## 4. Item-count and byte-based credit models

A credit window can track two independent budgets:

```text
availableMessages = messageWindow - inFlightMessages
availableBytes    = byteWindow - inFlightBytes

Send message only when:
  availableMessages >= 1
  AND availableBytes >= encodedMessageSize
```

When sending a message of size `S` bytes:

- Subtract 1 from message credits.
- Subtract `S` from byte credits.
- Increment in-flight message and byte counters.

Upon receiving a resource-release confirmation:

- Decrement in-flight counts by the acknowledged messages/bytes.
- Replenish the corresponding credits.

**Never grant byte credits from mismatched size estimates.** If sender and receiver count differently (payload bytes vs. frame bytes, with/without headers), the window can exceed budget. Contracts must define the byte unit: encoded payload, full frame, or size measured at a specific layer.

Guard against overflow, negative credits, over-limit credits, and messages larger than the entire byte window. If a message exceeds the byte window, the protocol must reject, split, or dedicate special handling; merely waiting for more credits would hang forever.

## 5. Propagating demand through Reactive Streams

In Java Reactive Streams, `Flow.Subscription.request(n)` grants the publisher permission to emit up to `n` items. When publisher and subscriber share a JVM, demand travels via interface calls. Across two machines, an adapter translates demand into protocol messages such as `CREDIT(n)`.

```mermaid
flowchart LR
    S["Flow.Subscriber"] -->|"request(n)"| A["Network adapter"]
    A -->|"CREDIT(n)"| P["Remote publisher"]
    P -->|"DATA messages"| A
    A -->|"onNext(item)"| S
```

A proper adapter tracks the relationship among:

- Demand granted by the subscriber.
- Credits sent across the network.
- Messages in transit on the wire.
- Messages received and queued for processing.
- Remaining demand after downstream consumption.

If an adapter receives 10 messages and enqueues them, it must not keep requesting endlessly from the remote publisher just because `onNext` returned. `onNext` returning may only mean "enqueued," not "finished processing." Define explicitly whether demand consumption corresponds to **received** or **processed**.

### `request(n)` is not a business ACK

`request(n)` is a demand signal in the Reactive Streams protocol. It does not confirm that a record was written to a database or committed in a transaction. If processing confirmation is required before granting more capacity, the adapter must tie credit replenishment to downstream work completion, not merely to the `onNext` call.

## 6. Brokers: pull, prefetch, acknowledgements, and consumer lag

Many message brokers expose pull or batch-fetch consumer APIs. Consumers control how many messages they fetch at once, yet after fetching, messages can sit in consumer memory awaiting processing.

Key parameters to manage:

- **Fetch/batch size:** messages or bytes fetched per poll.
- **Prefetch:** messages the broker may deliver ahead of consumer acknowledgement.
- **In-flight/unacked limit:** delivered messages awaiting ACK.
- **Consumer concurrency:** messages processed concurrently.
- **Offset/commit:** recorded progress position to resume after restart.
- **Consumer lag:** gap between available data and processed/committed data.

If a consumer ACKs before writing to the database, crashing after ACK loses business effects because the broker will not redeliver. If the database commits first and the ACK is lost, the broker redelivers and the consumer must handle duplicates safely via idempotency.

**ACK must have unambiguous semantics.** It might mean "received," "enqueued," "processed," or "committed." Never use a vague ACK without defining the completion milestone.

With pull brokers, pausing fetches throttles intake. With push brokers or large prefetch, cap unacked/in-flight messages so excessive data is not pushed into the consumer.

## 7. Credits per stream, partition, and tenant

One connection can multiplex multiple logical streams. With a single shared credit window, one heavy stream can consume all capacity. Consider credit scoping:

| Credit scope | Benefit | Risk |
|---|---|---|
| **Connection-wide** | Simple, caps total in-flight work | One stream can monopolize the window |
| **Per stream** | Isolates logical streams | Requires managing multiple windows |
| **Per partition/key** | Fits ordering and state ownership | High partition cardinality |
| **Per tenant** | Fairness across customers | Needs quotas and capacity-sharing rules |
| **Per message type** | Prioritizes critical data | Needs priority and anti-starvation policies |

You can combine a global byte cap with per-stream quotas. Sub-credits must never exceed global capacity. When one stream underuses its quota, idle capacity can be shared under defined rules.

With fan-in from multiple sources, consider fairness: one fast source must not fill the entire buffer and starve others. Round-robin, weighted fair scheduling, or per-source credits are common options.

## 8. What happens when the network is slow or disconnected?

When a connection slows, messages may linger in socket buffers, retransmission queues, or application memory. When a connection drops, the sender does not know for certain whether the last message reached the receiver.

Protocols must define:

1. **Timeouts:** how long without ACK/credit before declaring a connection or stream stalled?
2. **Reconnect:** from which sequence/offset does a new connection resume?
3. **Credit reset:** do old credits stay valid, or must they be renegotiated?
4. **In-flight recovery:** are unacked messages resent, queried for status, or discarded?
5. **Ordering:** can retried messages arrive after newer ones?
6. **Idempotency:** if the receiver committed yet the ACK was lost, do retries cause duplicate side effects?

Use stream/session IDs and sequence numbers to distinguish sessions. Never blindly carry old session credits into a new session; doing so can double-count credits and let the sender exceed limits.

Protocols must prevent **credit leaks** (credits never returned after errors) and **credit inflation** (credits granted twice). On reconnect, both sides need explicit state reconciliation—such as issuing a new epoch/session and restarting the window after verifying committed offsets.

## 9. Cancellation and errors must also cross boundaries

Backpressure is only part of flow control. When downstream cancels a subscription or a node fails, that signal must propagate to upstream and pending tasks.

A protocol might include control messages such as:

| Message/control | Purpose |
|---|---|
| `OPEN(streamId, schema, limits)` | Open a stream and negotiate capabilities/limits |
| `CREDIT(streamId, messages, bytes)` | Grant additional send allowance |
| `DATA(streamId, sequence, payload)` | Send data |
| `ACK(streamId, sequence, status)` | Acknowledge at the defined milestone |
| `CANCEL(streamId, reason)` | Cancel a stream |
| `ERROR(streamId, code, retryable)` | Signal an error |
| `COMPLETE(streamId, lastSequence)` | Signal source finished emitting |
| `RESET(streamId, epoch)` | Resynchronize state after error/reconnect |

This is an illustrative design, not a mandatory standard protocol. Real systems must specify authentication, schemas, framing, timeouts, versioning, and duplicate handling.

Upon receiving `CANCEL`, the sender should stop emitting new data for that stream, free queues, and cancel cancellable tasks. However, an already-dispatched database call or HTTP request may continue executing; cancellation does not undo side effects automatically. Sinks need transactions or idempotency for retries.

## 10. Setting total in-flight limits across layers

Suppose an event traverses a sender queue, network, receiver queue, and worker. If each layer has its own capacity, total retained data can far exceed a single queue's limit.

A simple budget:

```text
totalInFlight =
    senderQueued
  + transportBuffered
  + receiverQueued
  + processing
  + sinkPending
```

In bytes:

```text
totalInFlightBytes =
    senderQueueBytes
  + encodedFrames
  + receiverQueueBytes
  + activePayloadBytes
  + sinkRequestBytes
```

Exact instantaneous counts across every layer may not be observable, yet the architecture must define **an aggregate limit** alongside sub-limits. If the sender permits 10,000 messages, the transport buffers 100 MB, and the receiver queues 10,000 messages, total footprint can easily overshoot intended budgets.

One pattern is having the receiver grant credits based on remaining queue and worker capacity while the sender emits strictly within those credits. The receiver withholds returning credits for received messages until releasing resources at the agreed milestone.

## 11. Java 17 example: simulating a credit window across an async boundary

The following example simulates a sender and receiver connected via a bounded queue acting as a wire channel. The sender must acquire a credit before sending. The receiver returns the credit only after finishing processing. Thus, uncompleted messages stay bounded even if the sender emits rapidly.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.Semaphore;

public class CreditWindowDemo {
    record Message(int sequence, boolean end) {
        static Message data(int sequence) {
            return new Message(sequence, false);
        }

        static Message end() {
            return new Message(-1, true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int window = 3;

        // Simulates a bounded transport/receiver queue.
        BlockingQueue<Message> wire = new ArrayBlockingQueue<>(2);

        // Each permit represents one message allowed in-flight.
        Semaphore credits = new Semaphore(window);

        Thread receiver = new Thread(() -> {
            try {
                while (true) {
                    Message message = wire.take();

                    if (message.end()) {
                        return;
                    }

                    System.out.println("Received " + message.sequence());

                    // Simulate downstream processing, not just socket read.
                    Thread.sleep(180);
                    System.out.println("Committed " + message.sequence());

                    // Return credit after completion per contract.
                    credits.release();
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "receiver");

        Thread sender = new Thread(() -> {
            try {
                for (int sequence = 1; sequence <= 10; sequence++) {
                    credits.acquire(); // Wait if out of credits.
                    wire.put(Message.data(sequence));
                    System.out.println("Sent " + sequence);
                }

                // Wait for all data messages to finish processing at receiver.
                credits.acquire(window);
                wire.put(Message.end());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "sender");

        receiver.start();
        sender.start();

        sender.join();
        receiver.join();
    }
}
```

Save as `CreditWindowDemo.java`, run `javac CreditWindowDemo.java`, and then `java CreditWindowDemo` (Java 17 or later). Interleaving of `Sent`, `Received`, and `Committed` logs may vary, though each message commits in the example queue's FIFO order.

**How to read this example:**

- The window is 3, so the sender can have at most three messages awaiting completion acknowledgement from the receiver.
- The `wire` queue holds at most two waiting messages; the third may already have been taken by the receiver and be in processing.
- The receiver releases the permit after simulating commit—the credit-return milestone chosen for this example.
- The sender re-acquires all three permits before sending the end marker, ensuring no data messages remain in-flight.
- `Semaphore` simulates credits within one JVM; real network systems send `CREDIT`/`ACK` messages and require sequence numbers, session IDs, timeouts, reconnects, and duplicate handling.

This example is not a complete network protocol—it omits authentication, serialization, retries, crash recovery, or real transactions. If the receiver dies after committing yet before returning credits, the sender could wait forever; real systems rely on timeouts and reconnects to determine committed messages and restore credits without duplicate processing.

## 12. Batching and credits: which unit to bound?

Batching cuts communication overhead, yet makes one credit represent much more data. If one message carries a 500-record batch, granting 20 message credits authorizes 10,000 in-flight records.

Bound simultaneously:

- Max records per batch.
- Max bytes per batch.
- Max batch wait time.
- Max in-flight batches.
- Max in-flight records/bytes stream-wide.
- Credit-return milestone: upon receiving a batch, processing individual records, or committing the entire batch?

If the sink reports per-record results, the protocol can ACK batches with a bitmap or success/failure list, at the cost of complexity. If ACKing whole batches only, ensure full-batch retries do not produce duplicate writes.

A byte limit is usually essential when record sizes vary. Never grant credits for an unsized batch without a `maxBytes` cap; otherwise, a sender can transmit a payload exceeding the receiver's budget.

## 13. Observing and diagnosing cross-network backpressure

Measure per stream and per direction:

| Metric | Meaning | Abnormal sign |
|---|---|---|
| Available credits | Remaining send allowance | Stuck at 0 for long periods |
| In-flight messages/bytes | Sent data not yet released | Continuously hitting window cap |
| Sender queue depth/age | Data waiting to be sent | Growing continuously |
| Receiver queue depth/age | Received data awaiting processing | Growing even while TCP reads fast |
| ACK/commit latency | Time from send to confirmation milestone | P95/P99 climbing |
| Credit round-trip time | Time to grant and consume credits | High due to network or downstream |
| TCP send/receive buffers | Transport-layer buffers | Does not capture full app backlog |
| Broker lag/unacked | Data not yet processed/committed by consumer | Climbing over time |
| Retries/resets | Retransmissions and session resets | Can cause duplicates or credit leaks |
| Rejections/timeouts | Work not accepted on time | Overload or overly tight quotas |

Do not look solely at TCP throughput. A connection can move plenty of bytes while the application consumer fails to process messages. Correlate sequence numbers, stream IDs, queue age, and commit latency to locate which layer is stalled.

## 14. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating TCP window as app backpressure | Receiver reads socket yet queues keep growing | Message- or byte-level credit/demand |
| Returning credits immediately on socket read | Downstream still overloaded while sender keeps emitting | Return credits at the defined capacity-release milestone |
| Bounding only message count | Large payloads blow memory budget | Bound both message count and bytes |
| ACKing before commit | Crash loses business effects | ACK after commit or use proper transactions |
| Committing while ACK is lost | Broker/sender redelivers message | Idempotency keys and deduplication state |
| Double-counting credits on reconnect | Sender exceeds in-flight limit | Session/epoch and sequence-based reconciliation |
| Not returning credits on task cancel/error | Credit leak, stream stops sending | Release/retry/reset rules on all terminal paths |
| One stream hogs global window | Other streams starve | Per-stream quotas and fair scheduling |
| Batches without max bytes | One huge batch overflows capacity | Max records, max bytes, and max wait |
| `CANCEL` only stops sending without cleanup | Tasks/queues retain resources | Propagate cancellation and drain/clean up |
| Unbounded receiver queue | Backpressure halts at network boundary | Bounded queues and credits tied to downstream capacity |

## 15. Protocol design workflow for flow control

When connecting two nodes across an asynchronous or network boundary, define:

1. **Credit unit:** message, record, batch, request, or byte?
2. **Initial budget:** how much data and how many tasks can the receiver hold?
3. **Credit-return milestone:** received, enqueued, processed, or committed?
4. **Aggregate bounds:** cover sender queue, transport, receiver queue, in-flight tasks, and sink.
5. **Fairness:** are credits scoped per connection, stream, partition, or tenant?
6. **Ordering:** which sequence must hold; can retries arrive out of order?
7. **Reconnect:** how are sessions/epochs, sequences, and old credits reconciled?
8. **Failure/cancellation:** how do errors, timeouts, cancellations, and shutdowns release resources?
9. **Delivery semantics:** what does ACK guarantee; can retries duplicate; is the sink idempotent?
10. **Observability:** track credits, in-flight bytes, queue age, commit latency, lag, and resets.

A sound protocol propagates downstream's **true acceptance capacity** upstream rather than merely signaling "the socket is open." Backpressure is trustworthy only when every intermediate boundary is bounded and has explicit rules when capacity runs out.

## 16. Applied exercise

A producer sends events over TCP to a receiver. The receiver queues events, processes them, and writes to a database. Parameters:

- Producer emits an average of 2,000 events/second.
- Database stage handles 1,200 events/second.
- Receiver queue capacity is 4,000 events.
- Average frame size is 1.5 KiB.
- The protocol grants credits for at most 500 uncommitted events.

**Questions:**

1. Without backpressure and with an initially empty queue, how many events/second does backlog grow by?
2. Roughly how long until the 4,000-event queue fills under steady rates?
3. Roughly how many MiB of payload does the full queue occupy, excluding overhead?
4. Does the 500-event credit window cap total data across all system buffers at 500 events?
5. If the receiver returns credits right after reading from the socket, what can go wrong?
6. Does TCP flow control replace an application-level credit protocol?
7. If the database commits yet the ACK is lost and the producer resends the event, what mechanism does the receiver need?
8. On reconnect, why must old credits not be blindly added back?

**Suggested answers:**

1. Backlog grows by roughly `2,000 - 1,200 = 800` events/second.
2. Roughly `4,000 / 800 = 5` seconds.
3. `4,000 × 1.5 KiB = 6,000 KiB ≈ 5.86 MiB` of payload.
4. No. Only if the credit window covers every uncommitted message on the stream under contract. Other buffers, upstream queues, and batches can retain additional data; an aggregate budget is needed.
5. The sender keeps transmitting while the receiver queue and database stage can still overload; credits must tie to the appropriate capacity-release milestone.
6. No. TCP throttles bytes between two endpoints and network congestion; it does not understand business processing capacity or queues behind the receiver.
7. Use event IDs/idempotency keys and idempotent sink operations or transactions so retries do not duplicate side effects.
8. Credits may already have been consumed in the old session; re-adding them without sequence/commit reconciliation grants duplicate send authority and overflows the window.

### Key takeaways

**Backpressure across asynchronous or network boundaries requires an application-level demand/credit protocol.** TCP protects byte buffers and network links; it does not replace bounds on messages, queues, batches, and uncommitted work. Define the credit unit, credit-return milestone, in-flight budgets in both counts and bytes, session/sequence reconciliation on reconnect, and rules for ACKs, retries, and cancellation so downstream pressure genuinely propagates back to the producer.
