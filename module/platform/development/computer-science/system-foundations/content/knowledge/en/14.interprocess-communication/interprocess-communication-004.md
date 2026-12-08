# Message Queues and Preserving Message Boundaries

## 1. Why Are Message Queues Needed?

Processes often need to exchange data to coordinate work. One process may generate a request, while another processes it and returns a result. For example, a UI application submits print jobs to a print service; the background service receives requests, schedules them, and drives the printer. If the two processes had to run at the exact same moment and invoke each other directly, they would be tightly coupled to each other's lifecycles and states.

A **message queue** is a communication mechanism that allows one process to place messages into a queue and another process to retrieve messages for processing. The queue acts as an intermediary buffer: the sender can complete the send operation before the receiver finishes processing, while the receiver pulls each message when ready.

A message queue typically provides two fundamental operations:

- **Enqueue / send:** places a message at the tail or appropriate position in the queue according to system policy.
- **Dequeue / receive:** retrieves a message from the queue for processing; this operation usually removes the message from the queue.

The key point is that message queues preserve **message boundaries**. Each send creates a distinct unit of data; the receiver retrieves one message per unit. This differs from a byte stream, where data is just a continuous sequence of bytes and the application must determine where each message starts and ends.

This lesson focuses on message queues in interprocess communication (IPC), how boundaries are preserved, ordering and priorities, queue limits, producer–consumer synchronization, operating system APIs, and principles for reliable message design.

## 2. How Do Message Queues Work?

### 2.1. The Producer–Consumer Model

A **producer** process creates messages and submits them to the queue. One or more **consumer** processes receive messages and process them.

    Producer A ----\
                    \
    Producer B ------> [ Message Queue ] ----> Consumer 1
                    /                    ----> Consumer 2
    Producer C ----/

The queue decouples the time work is created from the time work is processed. The producer does not have to wait for the consumer to finish all processing before continuing, as long as the queue still has capacity to accept more messages.

For example, an image ingestion service can enqueue thumbnail generation requests. Workers pull individual requests, generate smaller images, and store the results. If request volume spikes suddenly, the queue absorbs part of the load while workers catch up.

### 2.2. Send and Receive Steps

A basic lifecycle:

1. The producer builds the payload and required metadata.
2. The producer invokes the send operation; the operating system or message broker checks permissions and queue limits.
3. If the queue has room, the message is added; if full, the operation may block or return an error depending on mode.
4. The consumer waits on or checks the queue.
5. When a message is available, the consumer receives a data unit along with associated metadata such as length or priority.
6. The consumer processes the message and may then persist results or send a reply message.

In local IPC, queues are typically managed by the kernel. In architectures using a message broker, an intermediary service manages queues and may offer durable storage, delivery acknowledgments, retries, or routing. Both models share the idea of message-based communication, yet differ in scope, durability, and delivery semantics.

### 2.3. A Queue Is an Intermediary, Not Business Processing

A successful enqueue usually only indicates that the system accepted the message into the queue. It does not prove that a consumer has received, processed, or durably persisted the outcome.

Likewise, a consumer's successful dequeue does not mean the business operation is complete. A consumer can crash after pulling a message but before saving results. Therefore, systems must distinguish these milestones:

- The message has been sent.
- The message has been accepted by the queue.
- A consumer has received the message.
- The consumer has processed it successfully.
- The outcome has been durably persisted or acknowledged to the sender.

For kernel IPC queues, the receive operation typically retrieves and immediately removes the message from the queue. If the consumer crashes after receiving it, the message does not automatically return unless the application implements state persistence or uses a system with acknowledgment/redelivery.

## 3. Message Boundaries and Byte Streams

### 3.1. Message-Oriented vs. Stream-Oriented

Two common communication styles:

- **Message-oriented:** data is transmitted as independent messages; a receive operation returns one message.
- **Stream-oriented:** data is a continuous byte stream; a receive operation may return any available portion of the stream.

Comparison table:

| Feature | Message Queue | Byte Stream (Pipe / TCP Stream) |
|---|---|---|
| Unit of data | Distinct message | Continuous sequence of bytes |
| Boundaries | Preserved by the queue mechanism | Application must define framing itself |
| Receive operation | Retrieves one message | Retrieves up to the requested number of available bytes |
| Multiple sends | Each send creates a distinct message | Sends may be coalesced or split on read |
| Size | Usually has a maximum size per message | Constrained by buffers, APIs, and resources; readable in chunks |
| Typical use cases | Jobs, events, IPC commands | Continuous data transfer, files, TCP communication |

For example, a producer sends two messages `"START"` and `"STOP"` into a message queue. The consumer receives two separate messages in turn. With TCP, if the application calls `send()` twice with those two strings, the receiver might observe `"STARTSTOP"`, `"STA"` followed by `"RTSTOP"`, or another segmentation. TCP preserves byte order, not send-call boundaries.

### 3.2. Preserved Boundaries Do Not Imply Structured Payloads

A message queue preserves the boundary of the sent unit, but it does not automatically understand fields inside the payload. If a message contains JSON, a binary struct, or multiple fields, the application must still define a schema and serialization format.

For example, a message might contain:

```json
{
  "type": "thumbnail.create",
  "message_id": "msg-1024",
  "image_id": "img-42",
  "width": 320,
  "height": 240
}
```

The consumer receives an intact message according to the queue boundary, yet still must parse the payload and validate data types, required fields, sizes, and schema version.

### 3.3. Framing in Streams vs. Message Boundaries in Queues

When using pipes or TCP streams, applications can implement framing in one of several ways:

- Prepending a length field to each message.
- Using a delimiter and an escaping mechanism.
- Using a structured format with an end marker.
- Closing the stream when all content finishes, if the protocol only needs a single data transfer.

With a message queue, queue-level boundaries already exist, so the consumer knows one receive corresponds to one message. However, if a large payload is split across multiple messages, the application still needs rules to reassemble chunks, detect missing parts, and verify ordering.

### 3.4. Do Pipes Preserve Message Boundaries?

Pipes and FIFOs transfer data as a byte stream. One `write()` is not equivalent to a message that one `read()` will receive intact. POSIX has the `PIPE_BUF` rule: writes no larger than `PIPE_BUF` are guaranteed not to interleave with data from other writers under certain conditions, but that does not turn a pipe into a message queue or guarantee that one read corresponds to one write.

If multiple writers must send records over a pipe, the application must still design framing and handle partial or coalesced reads. This is an important distinction between write atomicity and preserving message boundaries.

## 4. Message Ordering and Priority

### 4.1. FIFO

A FIFO (First In, First Out) queue processes messages in the order they entered the queue: earlier messages are retrieved first.

FIFO suits workloads that must preserve arrival order, such as sequential steps of a task or records in an event stream.

However, with multiple concurrent producers, "arrived first" is typically determined by the order in which the system actually accepted the enqueue, not necessarily when a producer began constructing the message. Two processes with separate clocks cannot rely on local timestamps to assert global ordering without additional mechanisms.

### 4.2. Priority

Some queues support priorities. A consumer can receive a high-priority message before a low-priority message, even if the high-priority message was sent later.

Example:

| Message | Send Time | Priority |
|---|---:|---:|
| Job A | 10:00:00 | 1 |
| Job B | 10:00:01 | 5 |
| Job C | 10:00:02 | 2 |

If the system prioritizes larger numbers, the receive order may be B, C, A instead of A, B, C. Exact rules depend on the API. In POSIX message queues, higher-priority messages are received first; messages of the same priority are received in FIFO order.

### 4.3. Starvation

If high-priority messages are continuously sent, low-priority messages may wait indefinitely or never get processed. This phenomenon is called **starvation**.

Ways to mitigate this risk:

- Limit the number of priority levels.
- Dedicate resources or workers to low-priority groups.
- Use aging to raise priority over wait time if the system supports it.
- Monitor message age and alert when thresholds are exceeded.
- Design priority policies around SLAs and avoid marking everything high priority.

Priorities help process urgent work first, but fairness and latency for other groups must be balanced.

### 4.4. Ordering Across Multiple Consumers

If multiple consumers pull from the same queue, each message is usually taken by only one consumer. However, processing start order and completion order can differ. Consumer A might take the first message and take a long time; consumer B takes the next message and finishes first.

Therefore, queue-level FIFO does not automatically guarantee business completion order. If processing order matters, you may need a single sequential consumer, key-based partitioning, version sequence numbers, or explicit serialization mechanisms.

## 5. Queue Bounds and Backpressure

### 5.1. Why Do Queues Need Bounds?

Memory is a finite resource. If producers generate messages faster than consumers process them over a sustained period, the queue will grow until the system runs out of memory or rejects requests.

Queues typically bound:

- Maximum number of messages.
- Maximum size per message.
- Total data volume or memory allowed.
- Number of producers/consumers or access permissions, depending on the mechanism.

Bounds give the system predictable behavior under overload and prevent a single producer from exhausting all resources.

### 5.2. Queue Full: Block or Return Error

When the queue is full, a send operation can:

- **Blocking:** wait until a consumer removes messages and frees space.
- **Non-blocking:** return immediately with an error such as `EAGAIN` so the producer can decide to retry, drop, or record a failure.
- **Timeout-based:** wait for a bounded duration and return an error if still full, if supported by the API.

Blocking provides natural backpressure, though it can stall the sending thread for a long time. Non-blocking gives the thread more control, but requires retry and rate-limiting policies.

### 5.3. Backpressure

**Backpressure** is how a system slows down or throttles producers when consumers cannot keep up. A bounded queue is a basic backpressure mechanism: when the queue fills up, the producer must wait or receive an error.

A system that handles load well may combine:

- Queue size limits.
- Rate limits on messages sent per second by producers.
- Concurrency limits on active tasks.
- Early rejection of work exceeding service capacity.
- Coalescing or dropping replaceable events, if business rules permit.
- Scaling up consumers while sufficient resources remain.

Do not simply increase queue size unboundedly to mask slow consumers. Overly large queues increase wait latency and cause the system to hold more stale work than it can process.

### 5.4. Measuring Queue Health

Useful metrics include:

| Metric | Meaning |
|---|---|
| Queue depth | Number of waiting messages |
| Oldest message age | Age of the longest-waiting message |
| Enqueue rate | Rate at which producers send |
| Dequeue/consume rate | Rate at which consumers receive and process |
| Queue full / send failures | Count of sends blocked or failed due to full queue |
| Processing latency | Time from receipt to processing completion |
| Retry / redelivery count | Count of retries or redeliveries |

Low queue depth does not necessarily mean a healthy queue if consumers are hung and producers have also stopped sending. Message age, ingress/egress rates, and error rates give a fuller picture.

## 6. Producer–Consumer Synchronization

### 6.1. Blocking Receive

A consumer can invoke a blocking receive operation. If the queue is empty, the consumer sleeps or waits in the kernel until a message arrives or a termination condition occurs. This saves CPU compared to a tight polling loop.

### 6.2. Non-blocking Receive

In non-blocking mode, receive returns immediately if the queue is empty, typically with `EAGAIN` in POSIX message queues. The consumer can pair this with an event loop, event waiting, or scheduled checks. Continuous polling without backoff can consume substantial CPU.

### 6.3. Multiple Consumers and Contention

When multiple consumers wait on the same queue, the OS or broker coordinates so a single message is not delivered to two consumers simultaneously under standard queue semantics. However, which consumer is woken, fairness, and selection order depend on the implementation.

If a consumer receives a message and crashes, a simple IPC queue usually does not know business processing is incomplete. Systems needing redelivery require acknowledgments and persisted state, or a broker supporting redelivery.

### 6.4. Race Conditions and Payload Synchronization

A queue protects enqueue/dequeue operations per its API, but does not automatically protect every resource referenced by a payload. For example, if a message only contains a pointer to a shared memory region and the producer frees that memory before the consumer uses it, the consumer may access invalid memory.

With IPC across processes, you cannot send a virtual pointer from one process and expect another process to dereference the same address. Two processes have separate address spaces. Payloads should contain self-describing data or valid handles/offsets inside a separately established shared memory region.

## 7. Common Message Queue APIs

### 7.1. POSIX Message Queues

POSIX message queues provide APIs such as:

- `mq_open()`: opens or creates a queue.
- `mq_send()`: sends a message.
- `mq_receive()`: receives a message.
- `mq_getattr()` and `mq_setattr()`: reads or modifies certain attributes.
- `mq_notify()`: registers for notification when a message arrives under API conditions.
- `mq_close()`: closes the descriptor in the process.
- `mq_unlink()`: removes the queue name so no new processes can open it by that name; the object is freed once no references remain per system rules.

POSIX `mq_notify()` notifications are one-shot: once a notification is delivered, the registration is removed and the application must re-register if it wants subsequent notifications. This mechanism is designed to signal when a message arrives at an empty queue while no process is blocked in `mq_receive()`. If a consumer is already waiting directly on the queue, the message may be delivered to that consumer instead of triggering a notification. Thus, notification does not replace checking and draining all pending messages. Consumers must coordinate re-registration with draining the queue in a safe sequence—typically registering first and then reading non-blockingly until the queue is empty—to avoid races between checking and a new message arriving.

POSIX message queue names usually start with `/`, such as `/worker_jobs`. A queue has access permissions and attributes like maximum message count and maximum message size. On Linux, POSIX queues are typically managed in the kernel and can be inspected via the corresponding system interface.

POSIX message queues preserve message boundaries; `mq_receive()` retrieves one message. The receive buffer must be at least as large as the queue's `mq_msgsize` attribute; if smaller than the maximum allowed size, the call can fail with `EMSGSIZE`. Messages have priorities; higher priorities are received first, and messages with equal priority follow FIFO order.

### 7.2. POSIX Example: Producer Sending a Message

The following example shows a producer creating a queue if it does not exist and sending one message. Production programs must handle cases where the queue already exists with different attributes and permission errors.

```c
#include <mqueue.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>

int main(void) {
    struct mq_attr attr = {
        .mq_flags = 0,
        .mq_maxmsg = 10,
        .mq_msgsize = 256,
        .mq_curmsgs = 0
    };

    mqd_t q = mq_open("/worker_jobs",
                      O_CREAT | O_WRONLY,
                      0600,
                      &attr);
    if (q == (mqd_t)-1) {
        perror("mq_open");
        return 1;
    }

    const char message[] = "thumbnail.create:img-42";
    if (mq_send(q, message, sizeof(message), 2) == -1) {
        perror("mq_send");
        mq_close(q);
        return 1;
    }

    mq_close(q);
    return 0;
}
```

The last argument to `mq_send()` is priority. In this example, the message is sent with priority 2. `sizeof(message)` includes the `NUL` string terminator, so the consumer can treat the payload as a C string after validating the received data.

### 7.3. POSIX Example: Consumer Receiving a Message

```c
#include <mqueue.h>
#include <fcntl.h>
#include <stdio.h>
#include <sys/types.h>
#include <stdlib.h>
#include <errno.h>

int main(void) {
    mqd_t q = mq_open("/worker_jobs", O_RDONLY);
    if (q == (mqd_t)-1) {
        perror("mq_open");
        return 1;
    }

    struct mq_attr attr;
    if (mq_getattr(q, &attr) == -1) {
        perror("mq_getattr");
        mq_close(q);
        return 1;
    }

    char *buffer = malloc((size_t)attr.mq_msgsize + 1);
    if (buffer == NULL) {
        perror("malloc");
        mq_close(q);
        return 1;
    }

    unsigned int priority;
    ssize_t n = mq_receive(q, buffer, (size_t)attr.mq_msgsize,
                           &priority);
    if (n == -1) {
        perror("mq_receive");
        free(buffer);
        mq_close(q);
        return 1;
    }

    buffer[n] = '\0';
    printf("priority=%u message=%s\n", priority, buffer);

    free(buffer);
    mq_close(q);
    return 0;
}
```

This example receives one message and exits. In a worker program, the consumer usually loops receiving messages, validates payloads, handles errors, and supports an orderly shutdown mechanism. If multiple consumers open the same queue, each message is received by one consumer via dequeue; the queue does not automatically broadcast messages to all consumers.

On some older Linux systems, programs may need to link against the realtime library with `-lrt`; requirements depend on the libc version and platform.

### 7.4. System V Message Queues

System V IPC provides operations such as:

- `msgget()`: creates or retrieves a queue identifier.
- `msgsnd()`: sends a message.
- `msgrcv()`: receives a message by type.
- `msgctl()`: queries, modifies, or deletes a queue.

System V message queues have a message type field (`mtype`) allowing consumers to select by type. For example, `msgrcv()` can receive the first message, a message of a specific type, or apply other selection rules depending on parameter values. This mechanism differs from POSIX message queue priorities.

System V queues are typically managed by kernel-assigned identifiers, whereas POSIX queues use names. Both APIs preserve message boundaries, though they differ in interface, lifecycle management, and semantic details.

### 7.5. Message Queues on Windows and Message Brokers

Windows has several IPC mechanisms and APIs, such as named pipes, mailslots, RPC, and other message-oriented mechanisms. Named pipes can operate in byte mode or message mode depending on configuration, so the chosen mode must be checked carefully.

Systems such as RabbitMQ, Apache Kafka, or cloud queue services are application-level middleware/brokers. They can add durable storage, consumer groups, acknowledgments, redelivery, dead-letter queues, and routing. Those properties are not automatically present in POSIX message queues or every local IPC queue.

## 8. Reliability and Delivery Semantics

### 8.1. At-Most-Once, At-Least-Once, and Duplicate Handling

In queue/broker systems, distinguish these delivery semantics:

- **At-most-once:** a message is not redelivered after one delivery attempt; it can be lost if the consumer fails after removing the message from the queue.
- **At-least-once:** a message is redelivered until acknowledged; consumers may receive duplicates and must handle them idempotently.
- **Exactly-once:** usually a guarantee within specific system scopes and conditions, and should not be interpreted as meaning all external side effects automatically occur once.

With basic POSIX message queues, receiving removes the message from the queue; it does not provide broker-style acknowledgment and redelivery out of the box. If a consumer crashes after `mq_receive()`, the application must build its own recovery mechanism if losing work is unacceptable.

### 8.2. Acknowledgment

In a broker, a consumer can receive a message without acknowledging it yet. After processing and durably persisting the result, the consumer sends an ACK. If the consumer dies before ACK, the broker can redeliver the message.

The ACK must be placed after the work that needs to be guaranteed. If ACK occurs before persisting results, the consumer may lose the message after acknowledging but before completing business work. If results are saved but the ACK is lost, the broker may redeliver; thus the consumer needs idempotency or deduplication.

### 8.3. Poison Messages and Dead-Letter Queues

A **poison message** is a message that repeatedly causes processing failures—for example, a payload with an invalid schema or data that crashes workers. If retried indefinitely, that message can consume resources and block progress.

Brokers can support retry limits and move failing messages to a **dead-letter queue (DLQ)** for investigation. With simple IPC queues, the application must record errors itself, move the message to an error store, or decide to drop/route it to another queue.

Failing messages should not be silently discarded if the data has business significance. Record the reason, message ID, attempt count, and provide a way to replay after fixing the bug.

### 8.4. Durability and Queue Lifecycle

Kernel queues such as POSIX message queues are local IPC mechanisms and should not be treated as durable storage surviving machine reboots. `mq_unlink()` removes the queue name; the object remains while open descriptors exist per system rules, and is then freed.

Brokers can write messages to disk or replicate them to survive restarts, though durability depends on configuration, queue type, acknowledgment mode, and provider guarantees. Producers must know whether send success means the broker accepted it into RAM, flushed a durable log, or replicated to a quorum.

## 9. Payload Design and Message Contracts

### 9.1. Message Envelope

A message should separate common metadata (the envelope) from the business payload. An envelope may include:

| Field | Purpose |
|---|---|
| `message_id` | Unique identifier for tracing and deduplication |
| `message_type` | Identifies the event or command type |
| `schema_version` | Payload structure version |
| `created_at` | Creation timestamp, for observability or expiration policies |
| `correlation_id` | Links back to the originating request or business operation |
| `trace context` | Connects logs and spans across processes |
| `payload` | Actual business data |

Not every field is mandatory for every IPC use case. However, when multiple producers and consumers evolve independently, a clear envelope simplifies schema evolution and incident investigation.

### 9.2. Schema Evolution

Producers and consumers may be deployed at different times. If a producer adds a required field or changes a data type that an older consumer does not understand, processing can fail.

Compatibility principles:

- Prefer adding optional fields with default values.
- Never reuse an old field name with a different meaning.
- Bump the schema version when breaking changes are necessary.
- Validate required fields and data types in the consumer.
- Deploy consumers capable of reading both old and new versions during transitions.
- Enforce payload size limits and validate data before allocating memory.

### 9.3. Message ID and Idempotency

If a message can be redelivered, the consumer should have a way to detect already-processed messages. A deduplication table can store the message ID along with its result or status. Persisting the business result and recording the message ID must be coordinated atomically to avoid a failure window between the two operations.

Idempotency means processing the same logical request multiple times produces the same effect as processing it once. For example, a command to "set order status to SHIPPED" is more naturally idempotent than "decrement inventory count by 1." For increment/decrement operations, a message ID and deduplication are needed to prevent repeated application.

### 9.4. Deadlines and Message Expiration

Some messages are only meaningful within a time window, such as presence updates or temporary control commands. A system can attach a deadline or TTL (time to live). Consumers should check expiration before executing, as stale messages may no longer be valid.

TTL does not automatically guarantee exact-time deletion across all queues. Expiration policies depend on the API or broker; applications should define behavior for expired messages and how dropped messages are logged.

## 10. Security and Access Control

A queue is a communication boundary between processes, so it is necessary to control who can send, who can receive, and what data is accepted.

- **Queue permissions:** POSIX queues have access permissions following platform filesystem/IPC rules; choose an appropriate mode and avoid overly broad permissions.
- **Sender authentication:** if multiple components can write to a queue, the consumer must not trust every payload as if it came from a valid producer.
- **Payload validation:** validate schema, size, data types, and allowed value ranges.
- **Resource limits:** cap message count, message size, worker count, and processing time to mitigate resource exhaustion.
- **Protecting sensitive data:** avoid sending unnecessary passwords, tokens, or personal data; restrict read access to queues and logs.
- **Monitoring and auditing:** log message IDs, message types, outcomes, and retry counts without dumping full sensitive contents into logs.

A queue does not automatically create a trust boundary. A process with write access to a queue can still send malformed or malicious data; the consumer must authenticate and validate inputs just as it would for network traffic.

## 11. Synthesis Example: Queue-Based Print Service

Suppose multiple applications submit print requests to a background service:

1. An application creates a message containing a job ID, document path, copy count, and paper options.
2. The producer sends the message to the `print_jobs` queue.
3. The print service receives one message and validates document access permissions and option validity.
4. A worker submits the job to the printer driver or spooler.
5. Upon completion, the service records job status and emits a result event.
6. The user interface queries or receives notifications about the status.

If the printer is busy, the queue buffers jobs and applies backpressure when full. If a worker crashes after receiving a message, a simple IPC queue may not redeliver it; the service needs persisted job state or a broker with acknowledgments if recovery is required. If a job is resent, a message ID helps avoid duplicate printing when the operation can be identified and deduplicated.

Message boundaries allow workers to receive each print request independently. A schema helps workers interpret the data; priority can expedite urgent jobs; queue bounds prevent unbounded acceptance; status and ACKs distinguish receiving a message from completing printing.

## 12. When Should You Use a Message Queue?

A message queue is suitable when:

- Producers and consumers need to operate decoupled in time.
- Work can be processed asynchronously or in batches.
- Multiple producers need to dispatch work to a pool of workers.
- Individual request or event boundaries must be preserved.
- Load spikes should be absorbed within bounded resources.
- Senders should be decoupled from consumer processing details.

A queue may not be suitable if:

- Very low-latency transfer of large data is needed; shared memory may be better with clear synchronization and lifecycle management.
- A continuous byte stream is needed; pipes or stream sockets may fit better.
- Immediate synchronous responses are required for every operation; RPC may be simpler, even if RPC uses queues internally.
- The same message must be broadcast to every consumer; competing-consumer queues typically deliver each message to one consumer, so pub/sub or fan-out is needed.
- Long-term durable storage is required; a durable message broker or database fits better than a kernel IPC queue.

The choice should be based on data boundaries, latency, durability, producer/consumer counts, failure policies, and operational complexity.

## 13. Common Misconceptions

**"One send always equals one receive in every IPC mechanism."** This holds for message queues under message-oriented semantics, but not for pipes or TCP streams. Streams require application-layer framing.

**"Message queues automatically guarantee consumers process messages exactly once."** A queue only provides receive operations according to its semantics. If a consumer fails after dequeue, messages can be lost; brokers with ACK/redelivery can also deliver duplicates.

**"FIFO guarantees processing completion order."** FIFO only governs the dequeue order per queue policy. Multiple consumers processing in parallel can finish in a different order.

**"Bigger queues are always better."** Large queues absorb short-term load but also increase wait times, memory usage, and job age. Bounds and backpressure are needed.

**"High priority always improves service."** Priority can starve low-priority messages if no fairness policy is enforced.

**"Sending a pointer through a message queue shares data."** A sender's virtual pointer has no direct meaning in the receiver's address space. Send the data itself, or an offset or handle to a properly established shared region.

**"A successful enqueue means the work is finished."** It only means the queue accepted the message. A consumer still has to receive, process, and confirm the result per the application contract.

## 14. Connections to Computer System Foundations

Message queues connect topics across operating systems, memory, networking, and distributed systems:

- **Processes and threads:** producers and consumers are independent threads or processes that must coordinate state and lifecycles.
- **Operating system:** the kernel manages IPC queues, access permissions, waiting, wakeups, and synchronization.
- **Memory:** payloads are copied or referenced via memory regions depending on the mechanism; size limits and buffers affect performance.
- **Devices and I/O:** background services can receive messages and dispatch work to drivers or devices.
- **Network programming:** message brokers extend the same producer–consumer model over a network, introducing latency, partial failures, and connection management.
- **Distributed systems:** ACKs, retries, idempotency, ordering, and durability become critical when producers and consumers span multiple nodes.
- **Observability:** message IDs, correlation IDs, and trace contexts link send, receive, processing, and outcome events.

When designing interprocess communication, determine whether data is transferred as a byte stream or as messages; who owns the message after sending; how the queue handles ordering and priority; what happens when the queue is full or a consumer fails; and what degree of ACK, deduplication, or durable storage the application needs. Answering these questions helps select the right IPC mechanism and avoid confusing a successful send with completed work.
