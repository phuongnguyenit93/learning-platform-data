# Duplicate Prevention with Request IDs and Idempotency

UDP sends independent datagrams and does not automatically guarantee that a datagram arrives, arrives only once, or arrives in order. Consequently, applications often must handle resending when waiting too long. However, resending creates a tricky scenario: the server may have already executed the request, and only the response was lost. If the client resends the request as a brand-new operation, the server may apply the same side effect a second time.

For example, a client sends a request to create an order, the server creates the order successfully and sends a response, and the response is lost on the network. Not knowing the order was created, the client retries. If the server creates a new order for every datagram received, a single user action can produce two orders.

A common solution is attaching a stable **request ID** to each logical operation and designing server-side operations with **idempotency**. When receiving a request carrying the same ID again, the server recognizes it as a retry and returns the previously recorded result instead of repeating the side effect.

## Objectives

After this lesson, you will be able to:

- Explain why retrying over UDP can cause a request to be processed multiple times.
- Generate and preserve a request ID across all retries of the same operation.
- Distinguish duplicate suppression from operation idempotency.
- Design a server-side store for idempotency keys and processing results.
- Handle concurrent duplicates, request ID reuse with different payloads, and server restarts.
- Choose key retention periods, retry policies, and result verification strategies aligned with business risk.

## 1. Why can UDP cause an operation to execute multiple times?

UDP has no built-in ACK or retransmission at the transport layer. If an application needs to know whether a request was processed, it typically defines an application-layer response message.

A simple exchange flow:

~~~text
Client                         Server
  |                               |
  |------ Request ID = R -------->|
  |                               | process request
  |                               | write result
  |<----- Response ID = R --------|
  |                               |
~~~

If the response never reaches the client, the client cannot know for sure whether the request was lost or the server processed it and the response was lost. This is the **unknown outcome** state.

~~~text
Client                         Server
  |                               |
  |------ Request ID = R -------->|
  |                               | create order
  |                               | persist order successfully
  |<----- Response ID = R --------|  X response lost
  |                               |
  | timeout                       |
  |------ Request ID = R -------->|
  |                               | receive same request again
  |                               | look up stored result
  |<----- Response ID = R --------| return previous result
  |                               |
~~~

If the client generates a new request ID on retry, the server may treat it as a completely new operation. Therefore, a request ID must be generated once per logical operation and kept unchanged across every retry of that operation.

A timeout only indicates that the client has not received a response within the wait period. It does not prove the server never received or never executed the request.

## 2. Request ID identifies a logical operation

A Request ID is a unique identifier used to identify an application-layer request. It is sent inside the UDP payload alongside the operation type and input data.

Example message:

~~~json
{
  "version": 1,
  "request_id": "01J8M5W4QZ7R3P2A6N9T0X1BCD",
  "operation": "create_order",
  "payload": {
    "customer_id": "customer-42",
    "item_id": "item-17",
    "quantity": 2
  }
}
~~~

The server should scope uniqueness for the key, such as combining:

- Authenticated tenant or account.
- Service name or operation type.
- Client-generated Request ID.

Do not rely on short IDs that might collide across clients. Random UUIDs, ULIDs, or sufficiently long random tokens can be used. The ID must be generated once when initiating the operation, persisted if the client needs to resume after a process restart, and kept unchanged on retries.

Distinguish two cases:

| Scenario | Request ID |
|---|---|
| Resending due to timeout, outcome unknown | Keep the original ID. |
| User explicitly initiates a new operation | Generate a new ID. |
| Client restarts and resumes an operation with unknown outcome | Reload the saved ID and continue using it. |
| Same operation sent across multiple paths or workers | All transmissions must carry the same ID. |

A Request ID only identifies an operation. It is not a password, does not prove authorization to perform the operation, and does not inherently prevent spoofing. The server must still authenticate the client and check permissions on every request.

## 3. What is idempotency?

An operation is idempotent if executing it once or repeating it multiple times with the same input leads to the same final state as defined by business rules.

Examples:

- Setting device state to OFF: resending the request still leaves the device in the OFF state.
- Setting target temperature to 22°C: resending keeps the setting at 22°C.
- Recording a payment: if the operation creates a new transaction every time, it is not naturally idempotent; a deduplication key is needed so one request ID creates only one transaction.

Comparison:

| Operation | Naturally idempotent? | Reason |
|---|---|---|
| SET state = OFF | Usually yes | Repeating still sets the same state. |
| SET setting = 22 | Usually yes | Final value does not change after the first run. |
| INCREMENT balance by 10 | No | Each execution increases balance by another 10. |
| Create a new order | No | Each execution may create a new order. |
| Mark a record as read | Design-dependent | Can be idempotent if it only sets a flag to true; not if each run triggers side effects. |

Idempotency must consider all business side effects, not just the primary database write. For example, an API setting a device state to OFF might be repeatable safely in the database yet trigger a billing notification on every call. In that case, the overall operation is still not idempotent.

For non-idempotent operations like creating orders or crediting balances, the server needs deduplication keyed by request ID. Business-level idempotency and a request ID store are commonly used together.

## 4. Server-side deduplication workflow

A basic design stores the request ID, a fingerprint of the request, processing status, and the generated response.

| Data field | Purpose |
|---|---|
| Scope / Client ID | Restricts the uniqueness scope of the request ID. |
| Request ID | Identifies a logical operation. |
| Request hash | Detects same ID with different request contents. |
| Status | Indicates whether the request is in progress or completed. |
| Response | Stores the result to return upon duplicate arrival. |
| Created / Expires At | Manages creation timestamp and key retention window. |

Processing flow:

1. Authenticate the client, check authorization, and validate datagram structure.
2. Extract the request ID and compute a hash over canonicalized request content.
3. Look up the key scoped by client, operation type, and request ID.
4. If absent, atomically claim processing ownership for the key.
5. Apply the business change and save the result along with the idempotency record in a consistent transaction.
6. When finished, return the response carrying the same request ID.
7. If the same request ID and matching request hash arrive again, return the stored result without re-executing the side effect.
8. If the same request ID arrives with a different request hash, reject with a conflict error.

This workflow must run on the server. If only the client remembers its request ID while the server stores no deduplication state, the server can still execute an operation multiple times.

## 5. Atomic result persistence to avoid crash bugs

The hardest point is the gap between executing the side effect and recording the request ID. If those two steps are separated, the server can crash in between.

Failure example:

~~~text
1. Server creates the order successfully.
2. Server has not yet saved the processed request ID.
3. Process terminates or server restarts.
4. Client retries with the same request ID.
5. Server finds no key and creates a second order.
~~~

When the data resides in the same relational database, place the idempotency record, business mutation, and response result in a single transaction. A UNIQUE constraint on the idempotency key ensures only one worker claims the right to create the record for a given request ID.

Example SQL table schema:

~~~sql
CREATE TABLE idempotency_records (
    client_scope   TEXT NOT NULL,
    operation      TEXT NOT NULL,
    request_id     TEXT NOT NULL,
    request_hash   TEXT NOT NULL,
    status         TEXT NOT NULL,
    response_json  TEXT,
    created_at     TIMESTAMP NOT NULL,
    expires_at     TIMESTAMP,
    PRIMARY KEY (client_scope, operation, request_id)
);
~~~

Server-side handling pseudocode:

~~~text
handle(request):
    authenticate_and_authorize(request)

    key = (client_scope, operation, request.request_id)
    digest = hash(canonicalize(request))

    BEGIN TRANSACTION

    record = find_idempotency_record(key)

    if record exists:
        if record.request_hash != digest:
            ROLLBACK
            return CONFLICT

        if record.status == COMPLETED:
            saved_response = record.response
            COMMIT
            return saved_response

        if record.status == IN_PROGRESS:
            COMMIT
            return IN_PROGRESS

    else:
        insert_record(key, digest, status=IN_PROGRESS)

    result = apply_business_change(request)
    response = build_response(request.request_id, result)

    update_record(
        key,
        status=COMPLETED,
        response=response
    )

    COMMIT
    return response
~~~

This is a conceptual flow; real implementations must handle UNIQUE contention, row locking, isolation levels, and transaction errors per the specific database engine. Two workers must never simultaneously observe an absent key and both execute the side effect.

For transactions with side effects outside the database—such as calling a payment gateway or controlling hardware—a single SQL transaction cannot guarantee atomicity across external services. In such cases, add mechanisms such as transactional outbox, receiver-side inbox, external-service idempotency keys, or reconciliation workflows. Define clearly which boundaries are protected against duplicates.

## 6. Handling concurrent duplicate arrivals

Two datagrams with the same request ID can reach the server almost simultaneously. A simple “check if absent then create” pattern is insufficient:

~~~text
Worker A: lookup -> not found
Worker B: lookup -> not found
Worker A: create order
Worker B: create order
~~~

Both workers can pass the check before either inserts the key. The result is duplicated side effects.

An atomic claim mechanism is required, such as:

- Primary key or UNIQUE constraint on the idempotency key tuple.
- INSERT with conflict handling.
- Transaction with row locks or an appropriate isolation level.
- An `IN_PROGRESS` record where only one worker obtains permission to proceed with execution.

When a duplicate arrives while the first request is still processing, the server can return `IN_PROGRESS` so the client waits and retries later, or hold the request briefly awaiting the result. Once completed, subsequent duplicates receive the same saved response.

Transaction note: in the single-short-transaction model above, an uncommitted `IN_PROGRESS` record is normally not visible to other transactions. Concurrent duplicates will either block on the UNIQUE constraint or the first worker's transaction; once that transaction commits, the other worker reads the `COMPLETED` result. An `IN_PROGRESS` state is only visible early to other workers if the design explicitly commits a separate placeholder record before performing the work. Those two models have different locking and recovery flows and should not be mixed.

Do not hold database transactions or locks open across unbounded network waits. If an operation is long-running, design leases, heartbeats, dead-worker recovery, and rules governing when an `IN_PROGRESS` record may be taken over. Takeover must guarantee the old worker can no longer cause side effects after losing ownership.

## 7. Same request ID with different payload

A common design bug is checking only the request ID without checking request content. A client might accidentally reuse an ID for a different operation, or an untrusted sender might intentionally send different content under an existing ID.

Example:

~~~text
Request ID = R
Attempt 1: create_order, item = A, quantity = 1
Attempt 2: create_order, item = B, quantity = 5
~~~

The server must neither return Attempt 1's result as if it were the result for Attempt 2, nor execute Attempt 2 under the old key. The server should compute a request hash from a canonical representation of the operation and payload, then compare hashes when receiving the same key again.

If the ID matches but the hash differs, return a conflict error such as `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST`. The client must investigate its ID management bug and generate a new request ID for the new logical operation.

Canonicalization must follow clear rules: identical requests must not produce different hashes merely due to JSON field ordering, whitespace, or equivalent representations. Normalize structure, protocol version, and meaningful fields before hashing. Exclude transient fields such as retry timestamps if they are not part of business content.

## 8. Client retries with the same request ID

The client must separate new operations from retries. The request ID must be generated before the first transmission and bound to the full operation data. On timeout, the client resends the exact same request ID and business content.

Python example illustrating retrying a UDP message:

~~~python
import json
import socket
import uuid

request = {
    "version": 1,
    "request_id": str(uuid.uuid4()),
    "operation": "set_device_state",
    "payload": {
        "device_id": "device-17",
        "state": "OFF"
    }
}

wire_data = json.dumps(
    request,
    separators=(",", ":"),
    sort_keys=True
).encode("utf-8")

server_address = ("192.0.2.10", 9000)
attempt_delays = [1.0, 2.0, 4.0]

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.settimeout(attempt_delays[0])

    for attempt, delay in enumerate(attempt_delays, start=1):
        sock.sendto(wire_data, server_address)

        try:
            response_data, source = sock.recvfrom(2048)
            response = json.loads(response_data.decode("utf-8"))

            if response.get("request_id") != request["request_id"]:
                continue

            print("Result:", response)
            break
        except socket.timeout:
            if attempt == len(attempt_delays):
                print("Outcome unknown; keep request ID for later reconciliation")
                break

            sock.settimeout(attempt_delays[attempt])
~~~

In this example, the exact same byte sequence is resent so the request ID and payload remain unchanged. This is a minimal retry example; production applications also need:

- Validating responses and matching the exact request ID.
- Verifying source address or cryptographic authentication per the security model.
- Enforcing an overall deadline and bounded retry attempts.
- Adding jitter so multiple clients do not retry simultaneously.
- Respecting rate limits and application-layer congestion control.
- Persisting the request ID alongside operation state if recovery across client restarts is needed.

When retries are exhausted, do not automatically generate a new request ID to retry an operation whose outcome is unknown. Keep an `UNKNOWN` state and reuse the same key to query status or continue retrying within allowed policy.

## 9. Idempotency key retention period

The deduplication store cannot delete keys too early. If a client may retry for 24 hours but the server deletes keys after 5 minutes, a late retry can be processed as a brand-new operation.

Retention period should be based on:

- How long clients are permitted to retry.
- Maximum duration datagrams or duplicates may linger in the system.
- Outage, queuing, and service recovery times.
- Business requirements against duplicates, such as payments or order creation.
- Data retention and privacy policies.

| Policy | Consequence |
|---|---|
| TTL too short | Key expires before retry arrives; operation may execute again. |
| TTL matching retry horizon | Retries within the allowed window are recognized. |
| Durable business retention | Suitable when duplicates carry high impact and need long-term reconciliation. |
| Deleting key right after sending response | Dangerous because the response may be lost and the client will still retry. |

No single TTL fits every system. For operations with financial consequences, a durable business transaction identifier and long-lived uniqueness constraint may be required even after the idempotency response cache expires.

## 10. Duplicate suppression does not equal an exactly-once guarantee

In distributed systems, a client cannot always know whether an operation executed solely from the absence of a response. Nor can UDP guarantee a datagram is delivered exactly once.

Terms to distinguish:

- **At-most-once:** the system tries not to execute an operation more than once; a request may go unexecuted if packets drop or errors occur.
- **At-least-once:** the client retries until receiving a result or exhausting its retry policy; the server may receive multiple copies.
- **Effectively-once:** the system may receive and process multiple deliveries, using idempotency and atomic state persistence to produce a single business effect within defined guarantee boundaries.
- **Exactly-once end-to-end:** should not be claimed based solely on UDP retries and request IDs; external side effects, crashes, timeouts, and transaction boundaries can still introduce uncertainty.

A practical design usually accepts at-least-once delivery within retry limits, then applies idempotency keys to prevent repeated side effects. The result is an effectively-once effect within the protected data scope and retention window, rather than a promise that the network transmitted only a single datagram.

## 11. Security and request ID abuse

A Request ID is not an authentication mechanism. If a server accepts any datagram merely because it carries a valid ID, an attacker can spoof requests, hijack another client's key, or fill up the idempotency store.

Considerations:

- Authenticate messages with HMAC or digital signatures, or use a secure channel like DTLS when datagram security is required.
- Bind keys to authenticated client identity, tenant, and operation type.
- Limit payload size, new key creation count, and request rate.
- Never allow one client to look up or retrieve another client's stored results.
- Enforce anti-replay policies and reasonable time bounds when required by the protocol.
- Never use predictable request IDs as proof of access rights.

A duplicate request ID can come from a legitimate retry or from a spoofed source. The server must authenticate the sender before disclosing a saved response or executing business logic.

## 12. Testing and troubleshooting

To verify duplicate prevention, test these scenarios in a test environment:

| Scenario | Expected outcome |
|---|---|
| Send the same request ID and payload twice sequentially | Business side effect occurs only once; second call returns saved result. |
| Send two copies concurrently | Only one worker executes the side effect; the other returns `IN_PROGRESS` or the completed result. |
| Same request ID with different payload | Server returns conflict error without executing the second operation. |
| Lost response after server commit | Client retries same ID; server returns saved response. |
| Server restarts after commit | Keys and results survive if backed by durable storage. |
| Client restarts while outcome is unknown | Client restores old request ID and continues querying or retrying. |
| Retry after key TTL expires | Behavior matches business policy; must not unexpectedly create duplicate effects. |

Use `tcpdump` to verify retries actually carry the identical request ID in the payload. Wireshark helps inspect datagram counts, timestamps, source/destination addresses, and responses. However, packet captures cannot prove a database transaction committed; correlate with application logs and idempotency records.

Logs should record request ID, client scope, operation, processing status, outcome, and timestamps. Avoid logging secrets or full sensitive payloads. When investigating, a log trace sharing one request ID separates a single retried operation from multiple distinct operations.

## 13. Common misconceptions

- **“UDP sends one datagram so duplicate processing cannot happen.”** False; applications retry, and networks can also create duplicate deliveries.
- **“Every retry must generate a new request ID.”** False; retries of the same operation must preserve the original ID.
- **“Storing just the request ID is enough.”** Insufficient; you must scope the key, validate payload hashes, track status, and store results.
- **“Checking the key first and then processing is safe with multiple workers.”** False; atomic ownership acquisition is required to stop two workers from executing together.
- **“Resending the same ID is always safe.”** Only safe if the server binds the ID to identical content and persists side effects and results properly.
- **“A timeout means the server never executed the operation.”** False; the response may have been lost after the server committed.
- **“An idempotency key can replace authentication.”** False; it only identifies the operation and proves neither sender identity nor permissions.
- **“Having idempotency guarantees exactly-once.”** False; guarantees hold only within the designed transaction, service, and retention boundaries.

## Conclusion

UDP does not inherently provide exactly-once delivery. When applications need retries, generate one request ID per logical operation and preserve it across every retry. The server must bind the ID to the client, operation type, and payload hash; claim processing ownership atomically; persist business effects together with the result; and return the cached result on duplicates. Combining bounded retry policies, appropriate key retention, and message authentication enables systems to handle lost responses without unintended repeated business side effects.
