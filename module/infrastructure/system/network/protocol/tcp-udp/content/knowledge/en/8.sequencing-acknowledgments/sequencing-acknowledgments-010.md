# ACK Confirms TCP Received Data, Not That Business Processing Completed

In TCP, an ACK (*acknowledgment*) confirms progress in receiving bytes within the data stream. When a client sends data and receives an ACK, it indicates that the TCP stack at the other end has received the corresponding portion of sequence space. An ACK **does not prove the application has read the data, processed the request, or durably saved the result**.

This distinction is critical when designing APIs, transferring files, processing payments, creating orders, or sending commands that mutate data. To know whether a business operation has completed, the application needs an application-layer response with clearly defined semantics. If the response is lost, the system must also handle the possibility that the server executed the operation while the client does not yet know the outcome.

## 1. Three Levels of Confirmation Have Different Meanings

When sending a request over TCP, three levels of confirmation can be distinguished:

| Level | Signal | What can be concluded | What cannot yet be concluded |
|---|---|---|---|
| Sent at client | `send()` or `sendall()` returns successfully | Data was accepted into the client OS's send buffer (per API semantics) | That the server received it, the server application read it, or business logic completed |
| Received at server TCP | Client receives a TCP ACK covering the sent bytes | The TCP stack at the other end acknowledged the corresponding byte portion in the stream | That the application read, validated, processed, or saved the data |
| Confirmed at application | Client receives an application response corresponding to the request | Whatever the application protocol guarantees in the response, e.g., accepted, processed, or committed | Stronger guarantees than the response states, such as durability if the protocol does not guarantee it |

You should not substitute these three signals for one another. A successful `send()` only speaks to the local sending side. A TCP ACK speaks to data reception at the TCP layer. Only an application response can confirm the processing state the application cares about.

## 2. What Does a TCP ACK Confirm?

TCP numbers by byte. When the ACK flag is set, the `Acknowledgment Number` field typically contains the sequence number of the next byte the ACK sender expects. Thus, a cumulative ACK confirms that all contiguous bytes prior to that number have been received at the TCP layer.

For example, the client sends 500 bytes starting at `Sequence Number = 1000`. The sent byte range is 1000–1499. If the server contiguously receives all the data, it can send `ACK = 1500`:

```text
Client -> Server
  Data: Seq = 1000, Length = 500

Server -> Client
  ACK: Ack = 1500
```

`ACK 1500` indicates the next position the server's TCP is waiting for. It confirms sequence space up through byte 1499, but does not indicate whether the server application has called `recv()`, parsed the content, or performed any operation.

In typical implementations, TCP can acknowledge data after the TCP stack has accepted and stored the data in the kernel receive buffer. The application may not have been scheduled to run or read those bytes yet. This buffer typically resides in memory; an ACK does not by itself create a guarantee that data was written to disk or will survive a server power loss or restart.

An ACK also does not necessarily appear as a separate packet immediately after every data packet. TCP can delay ACKs within protocol limits, coalesce acknowledgments for multiple segments, or carry an ACK along with data traveling in the reverse direction. Read the ACK field and stream context rather than assuming every sent packet always gets its own corresponding ACK packet.

## 3. Why Does an ACK Not Prove the Application Processed Data?

TCP and the application have different responsibilities:

- TCP receives segments, verifies checksums, orders bytes by sequence number, handles duplicate data, and provides an ordered byte stream to the application.
- The application reads bytes from the socket, decodes message formats, checks permissions and input data, and executes business logic.
- Storage systems or downstream services may need to write data, commit transactions, emit events, or update another system.

Steps after the ACK may not have occurred yet. For instance, the server receives all bytes of an order creation request and TCP sends an ACK. The application process may be busy, not yet reading from the socket, rejecting the data due to invalid format, or encountering an error after reading when writing to the database.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Server TCP
    participant A as Server Application
    participant DB as Database
    C->>T: Send request bytes
    T-->>C: TCP ACK confirms bytes received
    Note over C,T: ACK does not confirm business processing
    T->>A: Deliver bytes via socket when application reads
    A->>A: Decode, authenticate, and validate request
    A->>DB: Execute update
    DB-->>A: Commit succeeds
    A-->>C: Application response: completed
```

The diagram illustrates a case where the application returns a success response only after the database commits. Another application might respond earlier, such as immediately upon enqueuing the job. Both approaches can be valid if the protocol clearly specifies the meaning of the returned status.

## 4. Application Responses Must Specify the Completion Level

An application response does not automatically mean business processing is finished. Its meaning depends on the protocol contract. Distinguish at least the following states:

| Response state | Meaning that should be defined |
|---|---|
| `received` | The application received the message at the application layer |
| `validated` | Structure, permissions, and input preconditions have been verified |
| `accepted` or `queued` | Work was accepted or placed in a queue; execution may not be finished yet |
| `processing` | Work is currently being processed |
| `committed` or `completed` | The operation reached a defined completion condition, e.g., transaction committed |
| `rejected` or `failed` | The application rejected or could not complete the operation; response should include an error code and appropriate details |

For example, if a server returns `202 Accepted`, the application usually only promises it accepted the request for asynchronous processing. The client needs a status polling mechanism or a subsequent result notification. If the server returns `committed`, the contract must specify exactly which data was committed and what level of durability is guaranteed.

For a critical operation, the response should be tied to a unique request identifier so the client knows which operation the response belongs to. Do not return just a generic message like `OK` if the connection can carry multiple concurrent in-flight requests.

## 5. Difficult Scenario: Server Committed but Response Was Lost

A common problem occurs when the client does not receive a response and does not know whether the request was executed. Consider this sequence:

1. The client sends an order creation request.
2. The server's TCP receives the bytes and sends an ACK.
3. The server application creates the order and commits the transaction successfully.
4. The server sends a `committed` response.
5. The application response is lost due to a dropped connection or client timeout.

From the client's perspective, the outcome is **indeterminate**. The client knows TCP acknowledged the data, but did not receive a business response. If it resends the request as a new operation, the server may create a second order.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant DB as Database
    C->>S: Order creation request (request_id = R42)
    S-->>C: TCP ACK
    S->>DB: Create order and commit
    DB-->>S: Commit succeeds
    S-->>C: Committed response (R42)
    Note over C: Response lost; client times out
    C->>S: Resend request with request_id = R42
    S->>DB: Look up request_id = R42
    DB-->>S: Already processed, return stored result
    S-->>C: Committed response (R42)
```

TCP retransmission automatically handles resending unacknowledged segments within an active connection. However, if the connection has failed and the application creates a new request, TCP cannot automatically know that two requests on two connections represent the same business operation. Duplicate detection and handling must be performed at the application layer.

## 6. Using Request IDs and Idempotency to Handle Retries

For operations with side effects such as creating orders, charging payments, or provisioning resources, applications should design mechanisms to prevent duplicate execution. A common approach is using a unique **idempotency key** or `request_id` for each logical operation.

Client-side workflow:

1. Generate a `request_id` for the new operation.
2. Send the request accompanied by `request_id`.
3. Wait for an application response with the same `request_id`.
4. If a timeout or connection drop occurs before receiving a response, treat the outcome as indeterminate.
5. Query status or resend the same request with the **same `request_id`** per the API's retry policy.

Server-side workflow:

1. Check whether `request_id` has already been processed.
2. If already processed, return the stored result instead of executing the side effect again.
3. If not yet processed, validate and execute the operation.
4. Store the result linked to `request_id` consistently with the business change, then commit.
5. Only after reaching the defined completion condition, return the corresponding response.

Example JSON message:

```json
{
  "type": "request",
  "request_id": "R42",
  "operation": "create_order",
  "payload": {
    "product_id": "P17",
    "quantity": 2
  }
}
```

The response can be:

```json
{
  "type": "result",
  "request_id": "R42",
  "status": "committed",
  "order_id": "O9001"
}
```

If the client resends `R42`, the server returns the same result `O9001`. If it is a new `request_id`, the server can treat it as a new operation per the API contract.

To truly prevent duplicates, recording `request_id` and committing the business change must be designed consistently. If the processed marker is saved in a separate step, the server could fail between the two steps and still produce an inconsistent outcome. For operations spanning multiple services, coordination mechanisms such as a transactional outbox, stateful workflow, or compensating process are needed depending on requirements.

Idempotency does not mean every request runs exactly once at every layer. It ensures multiple submissions of the same logical operation yield an equivalent business outcome per the defined contract. The system still needs a retention period for idempotency keys, key scope, matching checks on request payloads, and handling for two identical requests arriving concurrently.

## 7. When Should a Success Response Be Sent?

When to return a response depends on what the caller needs to know:

| Goal | When response can be returned | Guaranteed commitment |
|---|---|---|
| Confirm message receipt | After the application reads and decodes the message | The application received the message; execution not yet committed |
| Confirm queued | After the queue system confirms acceptance per its storage policy | The job will be processed per the queue's guarantees; not necessarily finished |
| Confirm processing complete | After processing logic finishes | The job is complete as defined by the service |
| Confirm data committed | After the transaction commits and meets the storage system's durability requirements | The change is committed per the published durability policy |

Do not return a `completed` status immediately after merely receiving bytes or enqueuing a job. If the system processes asynchronously, return `accepted` with a job ID, then provide a separate endpoint or message to query the final status.

For databases, `COMMIT` generally means the transaction was confirmed by the database management system. Durability across crashes also depends on durability settings, replication, and the system's acknowledgment policy. Application responses should accurately express the actual guarantee.

## 8. Distinguishing TCP ACK, Application ACK, and Storage Confirmation

| Signal | Layer | Example | What is it used to decide? |
|---|---|---|---|
| TCP ACK | Transport | `Ack = 1500` | TCP has contiguously received bytes up to the position before 1500 |
| Application ACK | Application | `received`, `accepted` | The application received or accepted the message as defined |
| Business outcome | Application | `completed`, `rejected`, `committed` | Processing state of the business operation |
| Storage confirmation | Storage/service | Commit or durable write confirmation | Data has reached the storage level the system promises |

These signals can appear within the same TCP connection yet carry distinct meanings. For example, a TCP ACK may arrive before the application response. An `accepted` response may arrive before a worker finishes processing. A `committed` response only carries strong meaning when the service genuinely sends it after the specified commit condition is met.

## 9. TCP ACK, Timeouts, and Application-Layer Retries

When an application does not receive a response, several different situations can occur:

| Situation | What the client knows | Handling approach |
|---|---|---|
| `send()` fails immediately | Data was not fully accepted by the API; amount sent depends on API and returned byte count | Handle error locally; do not assume the request reached the server |
| `send()` succeeds but no TCP ACK observed | No evidence from ACK in capture; data may be in transit or ACK lost | Let TCP handle retransmissions within the connection; investigate connection if it times out |
| TCP ACK arrived but no application response | Remote TCP acknowledged bytes; business status unknown | Wait per reasonable timeout, query status, or retry with idempotency |
| Server returns `accepted` | Request was accepted per contract | Track the job ID to final status if needed |
| Connection drops after sending request, before final response | Outcome may be indeterminate, even if server committed | Query or resend with same request ID; avoid creating an uncontrolled new operation |

Do not try to drive business retries solely by observing TCP ACKs. TCP can retransmit segments within the same connection, but application-layer retry is a separate decision and must account for the request's side effects.

## 10. Example Exchange Flow With Business Confirmation

Suppose a client sends a request to save a document. The application protocol defines:

- `request_id`: unique identifier of the logical operation.
- `accepted`: the server validated and placed the document in a processing queue.
- `completed`: the document was written and confirmed per the service's storage policy.
- `failed`: the operation did not complete, with an actionable error code.

A flow can proceed as follows:

```text
Client                             Server
   |                                 |
   |--- request R42 ---------------->| TCP receives bytes
   |<-- TCP ACK ---------------------| Confirms sequence space
   |<-- accepted: R42 ---------------| Application accepts
   |                                 | Processes and stores document
   |<-- completed: R42 --------------| Reaches completion condition
   |                                 |
```

If the `completed` response is lost, the client queries `R42` or resends the request with `R42`. The server returns the stored status without creating a second document. If the response was only `accepted`, the client still needs to track the job's status.

TCP is a byte-stream protocol and does not preserve application message boundaries. When building a protocol like the example above, use explicit framing such as a length prefix, delimiter, or header-based frame format. Never assume one `send()` corresponds to one `recv()` or one TCP packet.

## 11. Observing With Wireshark and Application Logs

### In Wireshark

To inspect ACKs at the TCP layer:

```text
tcp.flags.ack == 1
tcp.len > 0
tcp.analysis.retransmission
tcp.stream == 0
```

Select a packet and cross-check `Sequence Number`, `Acknowledgment Number`, `TCP Segment Len`, addresses/ports, and timestamps. If the ACK advances to the next byte after the data, TCP has acknowledged that sequence space. Wireshark cannot deduce from the ACK field that the application has committed business logic.

### Cross-Checking With Application Logs

A helpful investigation technique is logging the same `request_id` on both client and server at key milestones:

1. Client creates and sends the request.
2. Server reads and decodes the request.
3. Server authenticates and accepts or rejects it.
4. Worker starts and finishes processing.
5. Database commits or returns an error.
6. Server creates and sends the response.
7. Client receives and inspects the response.

By aligning logs with packet captures, you can separate transport issues from processing issues. For example, a capture showing TCP ACK arrival while server logs show no processing event directs investigation toward socket queues, application scheduling, or data-reading threads. If logs show a commit occurred while the client timed out, inspect the response return path and retry/idempotency mechanisms.

Avoid logging sensitive data or entire payloads unnecessarily. `request_id`, status, timestamps, and error codes are usually enough to correlate steps without exposing business content.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `send()` succeeding means the server received the data | It usually only means data was accepted into the local send buffer. |
| TCP ACK means the application read the request | ACK confirms bytes at the TCP layer; the application may not have read the socket yet. |
| TCP ACK means data was saved to disk | ACK does not guarantee data was durably written. |
| Receiving no response means the server did not execute the request | The server may have committed, with the response lost. |
| Retrying after a timeout is always safe | Retrying an operation with side effects can create duplicate results without idempotency. |
| An `accepted` response means processing is finished | `accepted` usually only confirms intake; track final status. |
| TCP guarantees a business operation executes exactly once | TCP guarantees a reliable byte stream within a connection; operation uniqueness must be designed at the application layer. |

## 13. Self-Check

1. **Client sends 100 bytes and receives an ACK confirming all 100 bytes.** You can conclude the server's TCP confirmed those bytes; you cannot yet conclude the application processed the request.
2. **`sendall()` returns while the server has not read the socket yet.** This can happen because the data was accepted into the local send buffer.
3. **Server sends `accepted` immediately after putting the job into a queue.** The client knows the job was accepted per contract, but does not yet know the final processing result.
4. **Server commits an order and then the response is lost.** The client cannot infer the operation failed; it must query or retry using the same idempotency key.
5. **Client resends the same `request_id` after a timeout.** The server should return the stored result if that operation was already processed, rather than executing side effects again.
6. **Wireshark displays `Ack = 1500`.** This is the next byte position TCP expects in the acknowledged direction, not a business confirmation code.

When evaluating a TCP request, separate data sent from the client, bytes acknowledged by the server's TCP, messages received by the application, and whether the operation reached its completion condition. Only an application response with a clear contract tells the client the business status; request IDs and idempotency enable safe handling when responses are lost and retries are needed.
